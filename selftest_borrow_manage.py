"""图书馆藏与借阅管理系统 —— 借阅 + 管理功能端到端验证
全程在 transaction.atomic() 内执行，结束回滚，不改动演示数据。
"""
import io
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "library.settings")
sys.path.insert(0, r"C:\Users\30343\Desktop\信息管理系统(1)")
django.setup()

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.test import Client
from openpyxl import Workbook

from app01.models import Book, BorrowRecord, Category, User

RESULTS = []


def check(name, cond, extra=""):
    RESULTS.append((bool(cond), name, extra))
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(extra)) if extra else ""))


def login(username):
    user = User.objects.get(username=username)
    c = Client()
    s = c.session
    s["user_id"] = user.id
    s["user_name"] = user.username
    s.save()
    return c, user


admin_client, admin = login("粮食猪")
reader_client, reader = login("wg")

# 保证有一个干净分类用于测试
with transaction.atomic():
    cat, _ = Category.objects.get_or_create(name="验证用分类", defaults={"description": "自动化验证"})

    print("\n===== A. 图书管理（管理员） =====")

    # A1 新增图书
    r = admin_client.post("/book/add/", {
        "title": "验证图书甲", "author": "验证作者", "publisher": "验证出版社",
        "isbn": "9990000000001", "price": "45.50", "stock": "2",
        "publish_date": "2024-05-01", "status": "1", "category": cat.id,
    })
    j = r.json()
    book_a = Book.objects.filter(isbn="9990000000001").first()
    check("新增图书成功并落库", j["status"] and book_a is not None and book_a.stock == 2)

    # A2 重复 ISBN 被拦（字段级错误）
    r = admin_client.post("/book/add/", {
        "title": "验证图书甲二", "author": "验证作者", "isbn": "9990000000001",
        "price": "10", "stock": "1", "status": "1", "category": cat.id,
    })
    j = r.json()
    check("重复 ISBN 被拦并回填 isbn 字段错误", (not j["status"]) and "isbn" in (j.get("errors") or {}))

    # A3 书名单字被拦
    r = admin_client.post("/book/add/", {
        "title": "书", "author": "验证作者", "isbn": "9990000000002",
        "price": "10", "stock": "1", "status": "1", "category": cat.id,
    })
    j = r.json()
    check("书名单字被拦（至少 2 字符）", (not j["status"]) and "title" in (j.get("errors") or {}))

    # A4 详情回显
    r = admin_client.get("/book/detail/%d/" % book_a.id)
    j = r.json()
    check("图书详情回显正确", j["status"] and j["data"]["isbn"] == "9990000000001")

    # A5 编辑：改库存与书名
    r = admin_client.post("/book/edit/%d/" % book_a.id, {
        "title": "验证图书甲（改）", "author": "验证作者", "publisher": "验证出版社",
        "isbn": "9990000000001", "price": "48.00", "stock": "3",
        "publish_date": "2024-05-01", "status": "1", "category": cat.id,
    })
    book_a.refresh_from_db()
    check("编辑图书成功（库存 2→3）", r.json()["status"] and book_a.stock == 3)

    print("\n===== B. 读者自助借阅 =====")

    # B1 借阅
    r = reader_client.post("/book/borrow/%d/" % book_a.id)
    j = r.json()
    book_a.refresh_from_db()
    rec = BorrowRecord.objects.filter(book=book_a, borrower=reader).exclude(status=2).first()
    check("读者自助借阅成功", j["status"] and rec is not None, j.get("message"))
    check("借阅后库存 3→2 且状态变借出", book_a.stock == 2 and book_a.status == 2,
          "stock=%s status=%s" % (book_a.stock, book_a.status))
    check("借阅记录已绑定借阅人=当前登录人", rec.borrower_id == reader.id)

    # B2 重复借阅
    r = reader_client.post("/book/borrow/%d/" % book_a.id)
    check("同一读者重复借阅被拦", (not r.json()["status"]) and "已借阅" in r.json()["error"])

    # B3 列表按钮状态
    html = reader_client.get("/book/list/?keyword=验证图书甲").content.decode()
    check("图书目录对该书显示「已在借」禁用态", "已在借" in html)

    # B4 库存为 0 拦截：把 stock 改成 1（当前已借 1 册 = 在借数）
    book_a.stock = 1
    book_a.save(update_fields=["stock"])
    other_reader_client, _ = login("王俊杰")
    r = other_reader_client.post("/book/borrow/%d/" % book_a.id)
    check("无可借库存时被拦", (not r.json()["status"]) and "无可借库存" in r.json()["error"])
    book_a.refresh_from_db()

    # B5 遗失拦截
    book_a.status = 3
    book_a.save(update_fields=["status"])
    r = other_reader_client.post("/book/borrow/%d/" % book_a.id)
    check("遗失图书不可借阅", (not r.json()["status"]) and "遗失" in r.json()["error"])
    book_a.status = 2
    book_a.save(update_fields=["status"])

    # B6 自助归还
    r = reader_client.get("/borrow/return/%d/" % rec.id)
    rec.refresh_from_db()
    book_a.refresh_from_db()
    check("读者自助归还成功", r.json()["status"] and rec.status == 2 and rec.return_date is not None)
    check("归还后库存 +1 且所有未还清空→在架",
          book_a.stock == 2 and book_a.status == 1, "stock=%s status=%s" % (book_a.stock, book_a.status))

    # B7 重复归还被拦
    r = reader_client.get("/borrow/return/%d/" % rec.id)
    check("重复归还被拦", (not r.json()["status"]) and "已归还" in r.json()["error"])

    print("\n===== C. 管理员借阅登记 / 批量归还 =====")

    # C1 管理员登记借阅
    r = admin_client.post("/borrow/add/", {
        "book": book_a.id, "borrow_date": "2026-12-01", "due_date": "2026-12-31",
        "status": "1", "remark": "管理员登记",
    })
    j = r.json()
    admin_rec = BorrowRecord.objects.filter(book=book_a, borrower=admin).exclude(status=2).first()
    book_a.refresh_from_db()
    check("管理员登记借阅成功", j["status"] and admin_rec is not None)
    check("登记后库存 2→1、状态借出", book_a.stock == 1 and book_a.status == 2)

    # C2 应还日期早于借阅日期被拦
    r = admin_client.post("/borrow/add/", {
        "book": book_a.id, "borrow_date": "2026-12-10", "due_date": "2026-12-01", "status": "1",
    })
    check("应还日期早于借阅日期被拦", not r.json()["status"])

    # C3 批量归还
    r = admin_client.post("/borrow/batch/return/", {"ids": str(admin_rec.id)})
    j = r.json()
    admin_rec.refresh_from_db()
    book_a.refresh_from_db()
    check("批量归还成功并回补库存", j["status"] and admin_rec.status == 2 and book_a.stock == 2)

    print("\n===== D. 图书删除 / 批量删除 =====")

    # D1 新增一本无借阅记录的书，用于删除
    admin_client.post("/book/add/", {
        "title": "验证图书乙（待删）", "author": "验证作者", "isbn": "9990000000009",
        "price": "20", "stock": "1", "status": "1", "category": cat.id,
    })
    book_b = Book.objects.filter(isbn="9990000000009").first()
    r = admin_client.get("/book/delete/%d/" % book_b.id)
    check("删除无借阅记录的图书成功", r.json()["status"] and not Book.objects.filter(id=book_b.id).exists())

    # D2 删除有借阅记录的书被拒
    r = admin_client.get("/book/delete/%d/" % book_a.id)
    check("有借阅记录的图书禁止删除", (not r.json()["status"]) and "不能删除" in r.json()["error"])

    # D3 批量删除：一本有记录（跳过），一本无记录（删除）
    admin_client.post("/book/add/", {
        "title": "验证图书丙（待删）", "author": "验证作者", "isbn": "9990000000010",
        "price": "20", "stock": "1", "status": "1", "category": cat.id,
    })
    book_c = Book.objects.filter(isbn="9990000000010").first()
    r = admin_client.post("/book/batch/delete/", {"ids": "%d,%d" % (book_a.id, book_c.id)})
    j = r.json()["data"]
    check("批量删除：删除 1 本、跳过 1 本", j["deleted"] == 1 and j["skipped"] == 1, j)

    print("\n===== E. 搜索 / 筛选 / 导出 / 导入 =====")

    r = admin_client.get("/book/list/?keyword=验证图书甲&status=1&price_min=40&price_max=50")
    check("多条件组合筛选返回 200 且命中该书", r.status_code == 200 and "验证图书甲" in r.content.decode())

    r = admin_client.get("/book/list/?status=abc")   # 非法状态值不应 500
    check("非法 status 参数容错（不报 500）", r.status_code == 200)

    r = admin_client.get("/book/export/?keyword=验证图书甲")
    check("图书导出返回 xlsx",
          r.status_code == 200 and "spreadsheetml" in r["Content-Type"], r["Content-Type"])

    r = admin_client.get("/borrow/export/")
    check("借阅记录导出返回 xlsx",
          r.status_code == 200 and "spreadsheetml" in r["Content-Type"], r["Content-Type"])

    # 导入：构造 2 行，其中 1 行 ISBN 与已有重复 → 新增 1 跳过 1
    wb = Workbook()
    ws = wb.active
    ws.append(["书名", "作者", "出版社", "ISBN", "定价", "馆藏数量", "分类名称", "出版日期"])
    ws.append(["导入图书一", "导入作者", "导入出版社", "9990000000100", 33, 2, cat.name, None])
    ws.append(["导入图书二", "导入作者", "导入出版社", "9990000000001", 33, 2, cat.name, None])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    upload = SimpleUploadedFile("import.xlsx", buf.getvalue(),
                                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r = admin_client.post("/book/multi/", {"exc": upload})
    j = r.json()
    check("Excel 批量导入：新增 1、跳过重复 1",
          j["status"] and j["data"]["created"] == 1 and j["data"]["skipped"] == 1, j.get("data"))

    print("\n===== F. 状态联动口径 =====")

    # F1 库存=0 且无未还 → 借出
    book_c2 = Book.objects.create(title="状态联动测试", author="作者", isbn="9990000000200",
                                  price=10, stock=0, category=cat)
    from app01.utils.book_status import resolve_status, sync_book_status
    check("库存为 0 且无未还记录 → 判为借出", resolve_status(book_c2) == 2)
    # F2 有未还记录 → 借出
    book_c2.stock = 5
    book_c2.save(update_fields=["stock"])
    BorrowRecord.objects.create(book=book_c2, borrower=reader, borrow_date="2026-12-01",
                                due_date="2026-12-31", status=1)
    check("存在未归还记录 → 判为借出", resolve_status(book_c2) == 2)
    # F3 遗失优先
    book_c2.status = 3
    check("遗失状态优先于借阅记录", resolve_status(book_c2) == 3)
    # F4 恢复在架
    book_c2.status = 1
    book_c2.borrowrecord_set.all().delete()
    check("无未还记录且库存>0 → 在架", sync_book_status(book_c2) == 1)

    print("\n===== G. 权限隔离 =====")

    for url, label in [("/book/add/", "新增图书"), ("/book/delete/1/", "删除图书"),
                       ("/book/export/", "图书导出"), ("/borrow/export/", "借阅导出"),
                       ("/user/list/", "用户管理"), ("/log/list/", "操作日志")]:
        r = reader_client.get(url)
        check("读者访问「%s」被拦（403/JSON拒绝）" % label,
              r.status_code == 403 or (r.get("Content-Type", "").startswith("application/json")
                                       and not r.json().get("status")),
              "status=%s" % r.status_code)

    # 读者只能看到自己的借阅记录
    BorrowRecord.objects.create(book=book_a, borrower=admin, borrow_date="2026-12-02",
                                due_date="2027-01-02", status=1)
    html = reader_client.get("/borrow/list/").content.decode()
    check("读者借阅列表不含他人记录", "粮食猪" not in html)

    # 读者不能借别人名下（借阅人由后端绑定）
    r = reader_client.post("/borrow/add/", {
        "book": book_a.id, "borrow_date": "2026-12-05", "due_date": "2027-01-05",
        "status": "1", "borrower": admin.id,
    })
    last = BorrowRecord.objects.filter(book=book_a).order_by("-id").first()
    check("读者登记借阅时借阅人被强制为本人",
          r.json()["status"] and last.borrower_id == reader.id, "borrower=%s" % last.borrower_id)

    transaction.set_rollback(True)

ok = sum(1 for r in RESULTS if r[0])
print("\n===== 汇总 =====")
print("通过 %d / %d" % (ok, len(RESULTS)))
if ok != len(RESULTS):
    print("失败项：")
    for passed, name, extra in RESULTS:
        if not passed:
            print(" -", name, extra)
print("回滚后图书数（应恢复原值）：", Book.objects.count())