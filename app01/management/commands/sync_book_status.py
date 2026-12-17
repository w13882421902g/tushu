"""
管理命令：把图书在架状态与借阅记录对齐

用法：
    python manage.py sync_book_status            # 全库校正
    python manage.py sync_book_status --dry-run  # 只统计不写库

规则：有未归还记录（借阅中/逾期）→ 借出；全部归还且仍有库存 → 在架；遗失保持。
"""
from django.core.management.base import BaseCommand

from app01.models import Book
from app01.utils.book_status import resolve_status


class Command(BaseCommand):
    help = "同步图书在架状态与借阅记录（有未还记录=借出，全部归还=在架，遗失保持）"

    def add_arguments(self, parser):
        parser.add_argument("--book-id", type=int, default=None, help="只处理指定图书 ID")
        parser.add_argument("--dry-run", action="store_true", help="只统计，不写库")

    def handle(self, *args, **options):
        queryset = Book.objects.all()
        if options["book_id"]:
            queryset = queryset.filter(id=options["book_id"])

        total = changed = 0
        changes = []
        for book in queryset:
            total += 1
            target = resolve_status(book)
            if book.status != target:
                changes.append((book.id, book.title, book.status, target))
                if not options["dry_run"]:
                    book.status = target
                    book.save(update_fields=["status"])
                changed += 1

        if options["dry_run"]:
            self.stdout.write(self.style.WARNING(f"预检：{total} 本，需要更新 {changed} 本"))
        else:
            self.stdout.write(self.style.SUCCESS(f"同步完成：{total} 本，更新 {changed} 本"))

        for book_id, title, before, after in changes[:50]:
            self.stdout.write(f"  #{book_id} 《{title}》 {before} → {after}")
