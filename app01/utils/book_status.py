"""
图书在架状态与借阅记录联动（底层公共模块）

口径：
    遗失（STATUS_LOST）：管理员手工标记，同步时保持不动；
    借出（STATUS_OUT） ：存在未归还记录（借阅中/逾期），或可借库存已为 0；
    在架（STATUS_SHELF）：没有未归还记录，且还有可借库存。

说明：
    - 图书列表 / 详情 / 导出都按这里的口径判定，避免“状态字段”和借阅记录打架；
    - sync_book_status() 只在校验后写库，重复调用不会产生多余 UPDATE；
    - resolve_status() 支持传入已算好的未归还数量（列表注解 active_borrows），
      避免逐行再查一次数据库。
"""
from django.db.models import Count, Q

# 图书在架状态（与 Book.SHELF_CHOICES 保持一致）
STATUS_SHELF = 1
STATUS_OUT = 2
STATUS_LOST = 3

STATUS_TEXT = {
    STATUS_SHELF: "在架",
    STATUS_OUT: "借出",
    STATUS_LOST: "遗失",
}

# 借阅记录中“未归还”的状态：1=借阅中，3=逾期
UNRETURNED_STATUS = (1, 3)
# 借阅记录中“已归还”的状态
RETURNED_STATUS = 2


def active_borrow_count(book, active_borrows=None):
    """该图书当前未归还的借阅记录条数（可传入已注解的数量避免重复查询）"""
    if active_borrows is not None:
        return active_borrows
    return book.borrowrecord_set.filter(status__in=UNRETURNED_STATUS).count()


def resolve_status(book, active_borrows=None):
    """按借阅记录推导图书应有的在架状态，返回 1/2/3"""
    if book.status == STATUS_LOST:
        return STATUS_LOST

    if active_borrow_count(book, active_borrows) > 0:
        return STATUS_OUT

    if book.stock <= 0:
        return STATUS_OUT

    return STATUS_SHELF


def resolve_status_text(book, active_borrows=None):
    """推导状态的展示文案（在架 / 借出 / 遗失）"""
    return STATUS_TEXT.get(resolve_status(book, active_borrows), "")


def sync_book_status(book, active_borrows=None):
    """把推导出的状态写回图书；状态一致时不写库。返回最终状态值"""
    target = resolve_status(book, active_borrows)
    if book.status != target:
        book.status = target
        book.save(update_fields=["status"])
    return target


def sync_books(queryset=None, save=True):
    """批量校正图书状态，返回 (扫描总数, 实际变更数)

    queryset 不传时处理全库；save=False 时只统计不写库（预检用）。
    """
    from app01.models import Book

    if queryset is None:
        queryset = Book.objects.all()

    queryset = queryset.annotate(
        _active_borrows=Count(
            "borrowrecord",
            filter=Q(borrowrecord__status__in=UNRETURNED_STATUS),
        )
    )

    total = changed = 0
    for book in queryset:
        total += 1
        target = resolve_status(book, book._active_borrows)
        if book.status != target:
            changed += 1
            if save:
                book.status = target
                book.save(update_fields=["status"])
    return total, changed