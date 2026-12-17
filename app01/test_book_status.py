"""
图书在架状态与借阅联动 · 底层回归测试

运行：python manage.py test app01.test_book_status -v 2
"""
from datetime import date, timedelta

from django.test import TestCase, Client

from app01.models import Book, BorrowRecord, Category, User
from app01.utils.book_status import resolve_status, sync_book_status, sync_books


class BookStatusSyncTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="测试分类")
        self.book = Book.objects.create(
            title="测试图书", author="作者", isbn="9780000000001",
            price=10, stock=3, status=1, category=self.category,
        )
        self.user = User.objects.create_user(username="测试读者", password="123456")
        self.admin = User.objects.create_superuser(username="测试管理员", password="123456")

        self.client = Client()
        session = self.client.session
        session["user_id"] = self.user.id
        session["user_name"] = self.user.username
        session.save()

    def _borrow(self, book=None):
        book = book or self.book
        today = date.today()
        return self.client.post("/borrow/add/", {
            "book": book.id,
            "borrow_date": today.strftime("%Y-%m-%d"),
            "due_date": (today + timedelta(days=30)).strftime("%Y-%m-%d"),
            "status": 1,
            "remark": "",
        })

    def test_borrow_turns_book_into_out(self):
        """借出一本后：可借库存 -1，状态立刻变“借出”"""
        self.assertEqual(self.book.status, 1)
        resp = self._borrow()
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["status"])

        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 2)
        self.assertEqual(self.book.status, 2, "有未归还记录时状态必须是借出")

    def test_return_restores_shelf(self):
        """归还后：库存回补，状态回到“在架”"""
        self._borrow()
        record = BorrowRecord.objects.get(book=self.book, borrower=self.user)

        resp = self.client.get("/borrow/return/%d/" % record.id)
        self.assertTrue(resp.json()["status"])

        self.book.refresh_from_db()
        record.refresh_from_db()
        self.assertEqual(record.status, 2)
        self.assertEqual(self.book.stock, 3)
        self.assertEqual(self.book.status, 1, "全部归还后状态必须回到在架")

    def test_repeat_return_blocked(self):
        """重复归还被拦截，库存不会多加"""
        self._borrow()
        record = BorrowRecord.objects.get(book=self.book, borrower=self.user)
        self.client.get("/borrow/return/%d/" % record.id)
        self.client.get("/borrow/return/%d/" % record.id)

        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 3)

    def test_partial_borrow_still_out(self):
        """还有可借库存但已被借走，也要显示借出（用户要求的同步口径）"""
        self._borrow()
        self.book.refresh_from_db()
        self.assertEqual(self.book.stock, 2)
        self.assertEqual(resolve_status(self.book), 2)

    def test_lost_book_cannot_be_borrowed(self):
        """遗失图书不能被借阅"""
        self.book.status = 3
        self.book.save(update_fields=["status"])
        resp = self._borrow()
        self.assertFalse(resp.json()["status"])

    def test_status_filter_matches_borrow_records(self):
        """列表状态筛选按借阅记录口径：借出里能看到，在架里看不到"""
        self._borrow()

        session = self.client.session
        session["user_id"] = self.admin.id
        session["user_name"] = self.admin.username
        session.save()

        html_out = self.client.get("/book/list/", {"status": "2"}).content.decode()
        html_shelf = self.client.get("/book/list/", {"status": "1"}).content.decode()
        self.assertIn("测试图书", html_out)
        self.assertNotIn("测试图书", html_shelf)

    def test_sync_books_repairs_stale_status(self):
        """历史脏数据：状态还写着在架，但已有未还记录 → 批量校正为借出"""
        BorrowRecord.objects.create(
            book=self.book, borrower=self.user,
            borrow_date=date.today(), due_date=date.today() + timedelta(days=30),
            status=1,
        )
        self.assertEqual(self.book.status, 1, "脏数据场景：手工造出不一致")

        total, changed = sync_books()
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, 2)
        self.assertEqual(changed, 1)

    def _login_admin(self):
        session = self.client.session
        session["user_id"] = self.admin.id
        session["user_name"] = self.admin.username
        session.save()

    def test_delete_book_without_records(self):
        """没有借阅记录的书可以直接删（前端不弹窗，后端也放行）"""
        self._login_admin()
        resp = self.client.get("/book/delete/%d/" % self.book.id)
        self.assertTrue(resp.json()["status"])
        self.assertFalse(Book.objects.filter(id=self.book.id).exists())

    def test_delete_book_with_records_blocked(self):
        """有借阅记录的书禁止删除，返回明确提示"""
        BorrowRecord.objects.create(
            book=self.book, borrower=self.user,
            borrow_date=date.today(), due_date=date.today() + timedelta(days=30),
            return_date=date.today(), status=2,
        )
        self._login_admin()
        resp = self.client.get("/book/delete/%d/" % self.book.id)
        self.assertFalse(resp.json()["status"])
        self.assertTrue(Book.objects.filter(id=self.book.id).exists())

    def test_sync_keeps_lost_status(self):
        """批量校正不能把“遗失”改回在架"""
        self.book.status = 3
        self.book.save(update_fields=["status"])
        sync_book_status(self.book)
        self.book.refresh_from_db()
        self.assertEqual(self.book.status, 3)
