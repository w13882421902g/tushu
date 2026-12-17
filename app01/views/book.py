"""
图书视图（功能 3 / 4 / 8 / 9 + 扩展：多条件组合筛选、导出 Excel、批量删除）

- 列表：分页 + 关键字（书名/作者/ISBN）+ 分类 + 在架状态 + 价格区间；
- 新增/编辑：ModelForm 校验，封面 ImageField 以 FormData Ajax 上传，列表预览封面；
- 删除：确认后异步删除；批量删除同一接口思路，返回删除/跳过数量；
- 导出：按当前筛选条件导出 xlsx；
- 批量导入：openpyxl 解析 Excel，ISBN 重复则跳过；
- 自助借阅：读者在图书目录点“借阅”即可借出，借阅人由后端绑定当前登录人。
"""
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Case, Count, Exists, IntegerField, OuterRef, Q, Value, When
from django.shortcuts import render
from openpyxl import load_workbook

from app01.models import Book, BorrowRecord, Category
from app01.forms import BookModelForm
from app01.utils.book_status import (
    STATUS_LOST,
    STATUS_OUT,
    STATUS_SHELF,
    UNRETURNED_STATUS,
    active_borrow_count,
    resolve_status,
    resolve_status_text,
    sync_book_status,
)
from app01.utils.excel import make_xlsx, xlsx_response
from app01.utils.oplog import write_log
from app01.utils.response import json_fail, json_form_errors, json_ok
from app01.utils.pagination import Pagination
from app01.utils.scope import require_admin, can_manage, is_admin

STATUS_TEXT = dict(Book.SHELF_CHOICES)

# 合法的在架状态值（字符串形式），非法参数一律视为“全部”，避免 500
VALID_STATUS = {str(value) for value, _ in Book.SHELF_CHOICES}

# 自助借阅默认借期（天）
BORROW_DAYS = 30


def _to_float(value):
    """把查询参数安全转成 float，非法返回 None"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _base_queryset():
    """带“未归还借阅数 / 是否有借阅记录”标注的图书基础集（状态判定、列表共用）"""
    return Book.objects.select_related("category").annotate(
        active_borrows=Count(
            "borrowrecord",
            filter=Q(borrowrecord__status__in=UNRETURNED_STATUS),
        ),
        has_borrow=Exists(
            BorrowRecord.objects.filter(book=OuterRef("pk"))
        ),
    )


def _filter_by_status(queryset, status):
    """按与借阅记录同步后的状态过滤（不是直接读 status 字段）

    在架：没有被借走的未归还记录，且还有可借库存
    借出：有未归还记录，或可借库存已为 0
    遗失：管理员手工标记
    """
    if status == "1":
        return queryset.filter(status__lt=STATUS_LOST, active_borrows=0, stock__gt=0)
    if status == "2":
        return queryset.filter(status__lt=STATUS_LOST).filter(
            Q(active_borrows__gt=0) | Q(stock__lte=0)
        )
    if status == "3":
        return queryset.filter(status=STATUS_LOST)
    return queryset


def _search_books(keyword="", category_id="", status="", price_min="", price_max=""):
    """多条件组合筛选图书 QuerySet（状态口径已与借阅记录同步）"""
    queryset = _base_queryset()
    if keyword:
        queryset = queryset.filter(
            Q(title__icontains=keyword) | Q(author__icontains=keyword) | Q(isbn__icontains=keyword)
        )
    if category_id:
        queryset = queryset.filter(category_id=category_id)
    if status:
        queryset = _filter_by_status(queryset, status)
    low, high = _to_float(price_min), _to_float(price_max)
    if low is not None:
        queryset = queryset.filter(price__gte=low)
    if high is not None:
        queryset = queryset.filter(price__lte=high)
    if low is not None and high is not None and low > high:
        queryset = queryset.none()
    return queryset


def _filters(request):
    """从 GET 里取全部筛选条件（列表与导出共用）"""
    status = request.GET.get("status", "").strip()
    if status not in VALID_STATUS:
        status = ""
    return {
        "keyword": request.GET.get("keyword", "").strip(),
        "category_id": request.GET.get("category", ""),
        "status": status,
        "price_min": request.GET.get("price_min", ""),
        "price_max": request.GET.get("price_max", ""),
    }


def _status_tabs(base_queryset, current_status):
    """「全部 / 在架 / 借出 / 遗失」快捷筛选标签

    数量按“除状态以外的其他筛选条件”实时统计，
    这样点任一状态都能看到该类还有多少本，且互相切换不会丢条件。
    """
    tabs = [{
        "value": "",
        "label": "全部",
        "count": base_queryset.count(),
        "active": not current_status,
    }]
    for value, label in Book.SHELF_CHOICES:
        tabs.append({
            "value": str(value),
            "label": label,
            "count": _filter_by_status(base_queryset, str(value)).count(),
            "active": str(value) == current_status,
        })
    return tabs


def _category_tabs(mark_base, current_mark):
    """「全部分类 / 各分类」点选标签

    数量按当前关键字、在架状态、价格条件实时统计（不受分类筛选影响），
    点一下只做“标注”，列表内容不变。
    """
    tabs = [{
        "id": "",
        "name": "全部分类",
        "count": mark_base.count(),
        "active": not current_mark,
    }]
    for category in Category.objects.all():
        tabs.append({
            "id": str(category.id),
            "name": category.name,
            "count": mark_base.filter(category_id=category.id).count(),
            "active": str(category.id) == current_mark,
        })
    return tabs


def book_list(request):
    """图书列表（分页 + 多条件筛选 + 状态快捷标签 + 分类标注，翻页保留条件）"""
    filters = _filters(request)

    # 先按除“状态”以外的条件取基线，用于统计各状态数量
    base_queryset = _search_books(
        keyword=filters["keyword"],
        category_id=filters["category_id"],
        price_min=filters["price_min"],
        price_max=filters["price_max"],
    )
    status = filters["status"]
    # 状态筛选走“借阅记录同步后”的口径，不再只看 status 字段
    queryset = _filter_by_status(base_queryset, status)

    # 分类标注：mark 只影响高亮与排序（被标注的分类排到最前），不过滤掉其他书
    mark = request.GET.get("mark", "").strip()
    marked_category = Category.objects.filter(id=mark).first() if mark.isdigit() else None
    mark = str(marked_category.id) if marked_category else ""
    if mark:
        queryset = queryset.annotate(
            _mark_order=Case(
                When(category_id=int(mark), then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        ).order_by("_mark_order", "-id")

    # 分类数量：保留关键字/状态/价格，仅排除分类条件，便于对比各分类存量
    mark_base = _search_books(
        keyword=filters["keyword"],
        category_id="",
        status=status,
        price_min=filters["price_min"],
        price_max=filters["price_max"],
    )

    page_object = Pagination(request, queryset, page_size=8)

    # 当前登录人还没归还的书：列表里对应的“借阅”按钮置灰，避免重复借阅
    my_borrowed_ids = set(
        BorrowRecord.objects
        .filter(borrower=request.current_user)
        .exclude(status=2)
        .values_list("book_id", flat=True)
    )

    return render(request, "app01/book_list.html", {
        "book_list": page_object.page_queryset,
        "page_string": page_object.html(),
        "category_list": Category.objects.all(),
        "can_manage": can_manage(request.current_user),
        "is_admin": is_admin(request.current_user),
        "my_borrowed_ids": my_borrowed_ids,
        "total_count": page_object.total_count,
        "status_choices": Book.SHELF_CHOICES,
        "status_label": STATUS_TEXT.get(int(status)) if status else "",
        "status_tabs": _status_tabs(base_queryset, status),
        "category_tabs": _category_tabs(mark_base, mark),
        "marked_category_id": mark,
        **filters,
    })


def book_add(request):
    """新增图书（FormData Ajax，含封面上传）"""
    guard = require_admin(request)
    if guard:
        return guard

    form = BookModelForm(data=request.POST, files=request.FILES)
    if not form.is_valid():
        return json_form_errors(form)
    book = form.save()
    # 新建后按借阅记录校正状态（正常情况下无记录 → 在架）
    sync_book_status(book)
    write_log(request, "create", "图书", f"新增《{book.title}》ISBN={book.isbn} 馆藏{book.stock}")
    return json_ok(message="图书创建成功")


def book_detail(request, pk):
    """回显单本图书，供编辑弹窗回填"""
    guard = require_admin(request)
    if guard:
        return guard
    book = Book.objects.filter(id=pk).select_related("category").first()
    if not book:
        return json_fail("图书不存在或已被删除")
    data = {
        "id": book.id,
        "title": book.title,
        "author": book.author,
        "publisher": book.publisher,
        "isbn": book.isbn,
        "price": str(book.price),
        "stock": book.stock,
        "publish_date": book.publish_date.strftime("%Y-%m-%d") if book.publish_date else "",
        # 回显同步后的真实状态，编辑框和列表看到的一致
        "status": resolve_status(book),
        "category_id": book.category_id,
        "cover": book.cover.url if book.cover else "",
    }
    return json_ok(data=data)


def book_edit(request, pk):
    """编辑图书（FormData Ajax）"""
    guard = require_admin(request)
    if guard:
        return guard
    book = Book.objects.filter(id=pk).first()
    if not book:
        return json_fail("图书不存在或已被删除")

    old_title, old_stock = book.title, book.stock
    form = BookModelForm(data=request.POST, files=request.FILES, instance=book)
    if not form.is_valid():
        return json_form_errors(form)
    book = form.save()
    # 保存后按借阅记录校正状态：有未还记录就是借出，全部归还才是在架
    sync_book_status(book)
    write_log(request, "update", "图书",
              f"修改《{book.title}》ISBN={book.isbn}：馆藏 {old_stock}→{book.stock}")
    return json_ok(message="图书已更新")


def book_delete(request, pk):
    """删除图书（Ajax/JSON）；被借阅记录引用时禁止删除"""
    guard = require_admin(request)
    if guard:
        return guard
    book = Book.objects.filter(id=pk).first()
    if not book:
        return json_fail("图书不存在或已被删除")
    if book.borrowrecord_set.exists():
        return json_fail("该书存在借阅记录，不能删除")

    detail = f"删除《{book.title}》ISBN={book.isbn}"
    book.delete()
    write_log(request, "delete", "图书", detail)
    return json_ok(message="图书已删除")


def book_batch_delete(request):
    """批量删除图书（扩展功能 4）：有借阅记录的图书跳过并统计"""
    guard = require_admin(request)
    if guard:
        return guard

    raw_ids = request.POST.get("ids", "")
    ids = [int(i) for i in raw_ids.split(",") if i.strip().isdigit()]
    if not ids:
        return json_fail("请先勾选要删除的图书")

    deleted, skipped = 0, []
    for book in Book.objects.filter(id__in=ids):
        if book.borrowrecord_set.exists():
            skipped.append(book.title)
            continue
        book.delete()
        deleted += 1

    write_log(request, "batch", "图书",
              f"批量删除图书 {deleted} 本" + (f"，跳过 {len(skipped)} 本（存在借阅记录）" if skipped else ""))
    return json_ok(
        data={"deleted": deleted, "skipped": len(skipped), "skipped_titles": skipped},
        message=f"批量删除完成：删除 {deleted} 本，跳过 {len(skipped)} 本",
    )


def book_borrow(request, pk):
    """读者自助借阅（图书目录每行的“借阅”按钮）

    - 借阅人由后端绑定当前登录人，前端不能指定别人；
    - 默认借期 30 天，可在“我的借阅”里看到这条记录并自助归还；
    - 遗失、已借未还、无可借库存三种情况拦下并给出明确提示。
    """
    if not Book.objects.filter(id=pk).exists():
        return json_fail("图书不存在或已被删除")

    today = date.today()
    due_date = today + timedelta(days=BORROW_DAYS)

    with transaction.atomic():
        book = Book.objects.select_for_update().get(pk=pk)

        if book.status == STATUS_LOST:
            return json_fail("该图书已标记遗失，暂不可借阅", errors={"book": "图书已遗失"})

        # 同一读者对同一本书不能有两条未归还记录
        duplicated = (
            BorrowRecord.objects
            .filter(book=book, borrower=request.current_user)
            .exclude(status=2)
            .exists()
        )
        if duplicated:
            return json_fail("您已借阅该书且尚未归还", errors={"book": "不可重复借阅"})

        if active_borrow_count(book) >= book.stock:
            return json_fail("该书馆藏已全部借出，暂无可借库存", errors={"book": "无可借库存"})

        record = BorrowRecord.objects.create(
            book=book,
            borrower=request.current_user,
            borrow_date=today,
            due_date=due_date,
            status=1,
            remark="读者自助借阅",
        )

        book.stock -= 1
        book.save(update_fields=["stock"])
        sync_book_status(book)

    write_log(request, "create", "借阅记录",
              f"自助借阅《{book.title}》，应还 {due_date}，借阅人 {record.borrower.username}")
    return json_ok(
        data={"record_id": record.id, "due_date": due_date.strftime("%Y-%m-%d")},
        message=f"借阅成功，请于 {due_date.strftime('%Y-%m-%d')} 前归还",
    )


def book_export(request):
    """按当前筛选条件导出图书列表（扩展功能 1）"""
    guard = require_admin(request)
    if guard:
        return guard

    filters = _filters(request)
    queryset = _search_books(**filters).order_by("-id")

    rows = []
    for index, book in enumerate(queryset, start=1):
        rows.append([
            index,
            book.title,
            book.author,
            book.publisher,
            book.isbn,
            float(book.price),
            book.stock,
            book.category.name,
            # 导出同样走同步口径，避免“已借出仍写”在架
            resolve_status_text(book, book.active_borrows),
            book.publish_date.strftime("%Y-%m-%d") if book.publish_date else "",
        ])

    workbook = make_xlsx(
        "图书列表",
        ["序号", "书名", "作者", "出版社", "ISBN", "定价", "馆藏数量", "分类", "在架状态", "出版日期"],
        rows,
        widths=[8, 28, 18, 22, 20, 10, 12, 14, 12, 14],
        number_formats={6: "0.00"},
    )
    write_log(request, "export", "图书", f"导出图书列表 {len(rows)} 条（筛选：{_filter_text(filters)}）")
    return xlsx_response(workbook, "图书列表_%s.xlsx" % _stamp())


def _filter_text(filters):
    """把筛选条件拼成一句可读文本，写进导出日志"""
    parts = []
    for key, label in [("keyword", "关键字"), ("category_id", "分类"), ("status", "状态"),
                       ("price_min", "最低价"), ("price_max", "最高价")]:
        value = filters.get(key)
        if value:
            parts.append(f"{label}={value}")
    return "、".join(parts) if parts else "无"


def _stamp():
    from datetime import datetime
    return datetime.now().strftime("%Y%m%d%H%M")


def book_multi_import(request):
    """Excel 批量导入图书（openpyxl；ISBN 重复跳过）

    表格列顺序：书名、作者、出版社、ISBN、定价、馆藏数量、分类名称、出版日期(YYYY-MM-DD)
    从第 2 行开始读取；空行忽略。
    """
    guard = require_admin(request)
    if guard:
        return guard

    file_object = request.FILES.get("exc")
    if not file_object:
        return json_fail("请先选择要上传的 Excel 文件")

    filename = (file_object.name or "").lower()
    if not filename.endswith((".xlsx", ".xlsm")):
        return json_fail("只支持 .xlsx / .xlsm；老版 .xls 请先另存为 .xlsx")

    try:
        workbook = load_workbook(file_object, read_only=True, data_only=True)
        sheet = workbook.worksheets[0]
    except Exception:
        return json_fail("文件解析失败，请确认是有效的 Excel 文件")

    created = 0
    skipped = 0
    existing_isbn = set(Book.objects.values_list("isbn", flat=True))
    category_map = {c.name: c for c in Category.objects.all()}

    try:
        for row in sheet.iter_rows(min_row=2, max_col=8, values_only=True):
            if not row or all(cell is None or str(cell).strip() == "" for cell in row):
                continue
            title, author, publisher, isbn, price, stock, cat_name, pub_date = row
            title = str(title).strip() if title else ""
            author = str(author).strip() if author else ""
            publisher = str(publisher).strip() if publisher else ""
            isbn = str(isbn).strip() if isbn else ""
            if not title or not author or not isbn:
                skipped += 1
                continue
            if isbn in existing_isbn:
                skipped += 1
                continue

            category = category_map.get(str(cat_name).strip() if cat_name else "")
            if not category:
                # 分类不存在时归入“未分类”，没有则自动创建
                category, _ = Category.objects.get_or_create(name="未分类")
                category_map["未分类"] = category

            try:
                price = float(price) if price not in (None, "") else 0
                stock = int(stock) if stock not in (None, "") else 1
            except (TypeError, ValueError):
                price, stock = 0, 1

            Book.objects.create(
                title=title, author=author, publisher=publisher, isbn=isbn,
                price=price, stock=stock, category=category,
                publish_date=pub_date if hasattr(pub_date, "year") else None,
            )
            existing_isbn.add(isbn)
            created += 1
    finally:
        workbook.close()

    write_log(request, "import", "图书",
              f"Excel 导入图书：文件 {filename}，新增 {created} 本，跳过 {skipped} 本")
    return json_ok(data={"created": created, "skipped": skipped},
                   message=f"导入完成：新增 {created} 本，跳过重复/无效 {skipped} 本")
