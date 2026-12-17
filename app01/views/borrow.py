"""
借阅记录视图（功能 6：业务记录 + 状态 choices + 外键关联 + 自动绑定登录用户
              扩展：多条件筛选、导出 Excel、批量归还）

- 借阅人 borrower 从 Session 取当前登录用户，不由前端选择；
- 外键关联图书 Book；状态使用 choices，列表显示中文；
- 管理员可查看全部并维护；普通读者只看自己的记录；
- 筛选：关键字（书名/借阅人）+ 状态 + 借阅日期范围；
- 库存联动：借阅扣减、归还/删除/改书回补，避免库存与在借数量不一致。
"""
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.shortcuts import render

from app01.models import Book, BorrowRecord
from app01.forms import BorrowRecordModelForm
from app01.utils.book_status import STATUS_LOST, active_borrow_count, sync_book_status
from app01.utils.excel import make_xlsx, xlsx_response
from app01.utils.oplog import write_log
from app01.utils.response import json_fail, json_form_errors, json_ok
from app01.utils.pagination import Pagination
from app01.utils.scope import scope_borrows, require_admin, can_manage, is_admin

STATUS_TEXT = dict(BorrowRecord.STATUS_CHOICES)

# 读者自助借阅的默认借期（天），与图书目录的「借阅」按钮保持一致
SELF_BORROW_DAYS = 30


def _filters(request):
    """借阅记录的筛选条件（列表与导出共用）"""
    return {
        "keyword": request.GET.get("keyword", "").strip(),
        "status": request.GET.get("status", ""),
        "date_from": request.GET.get("date_from", ""),
        "date_to": request.GET.get("date_to", ""),
    }


def _filtered_borrows(user, filters):
    """按数据范围 + 多条件筛选取借阅记录"""
    queryset = scope_borrows(user)
    keyword = filters.get("keyword")
    if keyword:
        queryset = queryset.filter(
            Q(book__title__icontains=keyword) | Q(borrower__username__icontains=keyword)
        )
    if filters.get("status"):
        queryset = queryset.filter(status=filters["status"])
    if filters.get("date_from"):
        queryset = queryset.filter(borrow_date__gte=filters["date_from"])
    if filters.get("date_to"):
        queryset = queryset.filter(borrow_date__lte=filters["date_to"])
    return queryset


def borrow_list(request):
    """借阅记录列表（分页 + 多条件筛选）"""
    filters = _filters(request)
    queryset = _filtered_borrows(request.current_user, filters)

    page_object = Pagination(request, queryset, page_size=8)
    return render(request, "app01/borrow_list.html", {
        "borrow_list": page_object.page_queryset,
        "page_string": page_object.html(),
        "status_choices": BorrowRecord.STATUS_CHOICES,
        "book_list": Book.objects.filter(stock__gt=0).exclude(status=STATUS_LOST).order_by("title"),
        "can_manage": can_manage(request.current_user),
        "is_admin": is_admin(request.current_user),
        "total_count": page_object.total_count,
        **filters,
    })


def borrow_add(request):
    """新增借阅记录；借阅人自动绑定当前登录用户，校验库存与重复借阅

    整个“写记录 + 扣库存 + 同步图书状态”放在一个事务里，
    并锁住图书行，避免并发借阅导致库存/状态对不上。
    """
    form = BorrowRecordModelForm(data=request.POST)
    if not form.is_valid():
        return json_form_errors(form)

    book_id = form.cleaned_data["book"].pk
    with transaction.atomic():
        book = Book.objects.select_for_update().get(pk=book_id)
        if book.status == STATUS_LOST:
            return json_fail("该图书已标记遗失，不可借阅", errors={"book": "图书已遗失"})

        # 同一读者不能对同一本书重复借阅中
        duplicated = BorrowRecord.objects.filter(
            book=book, borrower=request.current_user
        ).exclude(status=2).exists()
        if duplicated:
            return json_fail("您已借阅该书且尚未归还", errors={"book": "不可重复借阅"})
        if active_borrow_count(book) >= book.stock:
            return json_fail("该书馆藏已全部借出，无可借库存", errors={"book": "无可借库存"})

        record = form.save(commit=False)
        record.book = book
        record.borrower = request.current_user  # 后端从 Session 绑定，前端不可指定
        # 读者自助登记时，状态与借期由系统决定：
        # 否则前端伪造 status=2（已归还）会造成“库存 -1 却没有未还记录”，库存与在借数对不上
        if not is_admin(request.current_user):
            record.status = 1
            record.borrow_date = date.today()
            record.due_date = date.today() + timedelta(days=SELF_BORROW_DAYS)
        record.save()

        # 库存与在架状态联动：可借 -1，有未还记录 → 借出
        book.stock -= 1
        book.save(update_fields=["stock"])
        sync_book_status(book)

    write_log(request, "create", "借阅记录",
              f"登记借阅《{book.title}》，应还 {record.due_date}，借阅人 {record.borrower.username}")
    return json_ok(message="借阅登记成功")


def borrow_detail(request, pk):
    """回显单条借阅记录，供编辑弹窗回填"""
    record = scope_borrows(request.current_user).filter(id=pk).first()
    if not record:
        return json_fail("记录不存在或无权查看")
    return json_ok(data={
        "id": record.id,
        "book_id": record.book_id,
        "borrow_date": record.borrow_date.strftime("%Y-%m-%d"),
        "due_date": record.due_date.strftime("%Y-%m-%d"),
        "status": record.status,
        "remark": record.remark,
    })


def borrow_edit(request, pk):
    """编辑借阅记录（仅管理员）；改书时回补旧书、扣减新书库存"""
    guard = require_admin(request)
    if guard:
        return guard
    record = BorrowRecord.objects.filter(id=pk).first()
    if not record:
        return json_fail("记录不存在或已被删除")

    old_book = record.book
    form = BorrowRecordModelForm(data=request.POST, instance=record)
    if not form.is_valid():
        return json_form_errors(form)

    new_book = form.cleaned_data["book"]
    # 更换了图书：旧书回补一本，新书扣减一本（新书需有库存），全部在事务里完成
    with transaction.atomic():
        if new_book.pk != old_book.pk:
            old_book = Book.objects.select_for_update().get(pk=old_book.pk)
            new_book = Book.objects.select_for_update().get(pk=new_book.pk)
            if new_book.status == STATUS_LOST:
                return json_fail("新图书已标记遗失，不可借阅", errors={"book": "图书已遗失"})
            if active_borrow_count(new_book) >= new_book.stock:
                return json_fail("新书馆藏已全部借出，无可借库存", errors={"book": "无可借库存"})
            old_book.stock += 1
            old_book.save(update_fields=["stock"])
            sync_book_status(old_book)  # 旧书全部归还后自动回到在架

            new_book.stock -= 1
            new_book.save(update_fields=["stock"])
            sync_book_status(new_book)  # 新书有未还记录 → 借出
        form.save()
    write_log(request, "update", "借阅记录",
              f"修改借阅记录 #{record.id}：{record.book.title}／{record.borrower.username}，"
              f"状态 {STATUS_TEXT.get(record.status, '')}")
    return json_ok(message="借阅记录已更新")


def borrow_delete(request, pk):
    """删除借阅记录（仅管理员）；未归还的记录删除时回补库存"""
    guard = require_admin(request)
    if guard:
        return guard
    record = BorrowRecord.objects.filter(id=pk).first()
    if not record:
        return json_fail("记录不存在或已被删除")

    # 未归还（借阅中/逾期）的记录删除，需把库存回补给图书
    with transaction.atomic():
        if record.status != 2:
            book = Book.objects.select_for_update().get(pk=record.book_id)
            book.stock += 1
            book.save(update_fields=["stock"])
            sync_book_status(book)  # 没有未还记录后回到在架
        detail = f"删除借阅记录 #{record.id}：{record.book.title}／{record.borrower.username}"
        record.delete()

    write_log(request, "delete", "借阅记录", detail)
    return json_ok(message="记录已删除")


def borrow_return(request, pk):
    """归还图书：状态置为已归还，写归还日期，库存 +1；重复归还拦截

    事务内锁记录与图书行，避免重复点击导致库存多加。
    """
    with transaction.atomic():
        record = scope_borrows(request.current_user).filter(id=pk).first()
        if not record:
            return json_fail("记录不存在或无权操作")

        record = BorrowRecord.objects.select_for_update().get(pk=record.pk)
        if record.status == 2:
            return json_fail("该书已归还，请勿重复操作")

        book = Book.objects.select_for_update().get(pk=record.book_id)
        record.status = 2
        record.return_date = date.today()
        record.save(update_fields=["status", "return_date"])

        book.stock += 1
        book.save(update_fields=["stock"])
        sync_book_status(book)  # 没有未还记录 → 自动回到在架

    write_log(request, "update", "借阅记录",
              f"归还《{book.title}》，借阅人 {record.borrower.username}，库存回补为 {book.stock}")
    return json_ok(message="归还成功")


def borrow_batch_return(request):
    """批量归还（扩展功能 4：批量状态变更）；只处理本人可见且未归还的记录"""
    raw_ids = request.POST.get("ids", "")
    ids = [int(i) for i in raw_ids.split(",") if i.strip().isdigit()]
    if not ids:
        return json_fail("请先勾选要归还的记录")

    returned, skipped = 0, 0
    # 整批放在同一事务：要么全部归还，要么全部回滚
    with transaction.atomic():
        allowed_ids = list(
            scope_borrows(request.current_user)
            .filter(id__in=ids)
            .values_list("id", flat=True)
        )
        for record in BorrowRecord.objects.select_for_update().filter(id__in=allowed_ids).order_by("id"):
            if record.status == 2:
                skipped += 1
                continue
            book = Book.objects.select_for_update().get(pk=record.book_id)
            record.status = 2
            record.return_date = date.today()
            record.save(update_fields=["status", "return_date"])

            book.stock += 1
            book.save(update_fields=["stock"])
            sync_book_status(book)
            returned += 1

    write_log(request, "batch", "借阅记录",
              f"批量归还 {returned} 条，跳过已归还 {skipped} 条")
    return json_ok(data={"returned": returned, "skipped": skipped},
                   message=f"批量归还完成：归还 {returned} 条，跳过 {skipped} 条")


def borrow_export(request):
    """按当前筛选条件导出借阅记录（扩展功能 1）"""
    guard = require_admin(request)
    if guard:
        return guard

    filters = _filters(request)
    queryset = _filtered_borrows(request.current_user, filters).order_by("-id")

    rows = []
    for index, record in enumerate(queryset, start=1):
        rows.append([
            index,
            record.id,
            record.book.title,
            record.book.category.name,
            record.borrower.username,
            record.borrow_date.strftime("%Y-%m-%d") if record.borrow_date else "",
            record.due_date.strftime("%Y-%m-%d") if record.due_date else "",
            record.return_date.strftime("%Y-%m-%d") if record.return_date else "",
            STATUS_TEXT.get(record.status, ""),
            record.remark,
        ])

    workbook = make_xlsx(
        "借阅记录",
        ["序号", "记录ID", "图书", "分类", "借阅人", "借阅日期", "应还日期", "归还日期", "状态", "备注"],
        rows,
        widths=[8, 10, 26, 14, 14, 14, 14, 14, 12, 24],
    )
    write_log(request, "export", "借阅记录", f"导出借阅记录 {len(rows)} 条")
    return xlsx_response(workbook, "借阅记录_%s.xlsx" % date.today().strftime("%Y%m%d"))
