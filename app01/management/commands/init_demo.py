"""
初始化演示数据（功能 5：提供完整初始化数据，项目可直接运行演示）

用法：
    python manage.py init_demo

会创建：
    - 角色：管理员、读者；基础权限若干
    - 管理员账号：admin / 123456（超级管理员）
    - 读者账号：reader / 123456
    - 6 个图书分类、12 本图书、若干借阅记录
重复执行不会重复插入（按用户名 / ISBN / 分类名去重）。
"""
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from app01.models import User, Role, Permission, Category, Book, BorrowRecord
from app01.utils.book_status import sync_book_status


class Command(BaseCommand):
    help = "初始化书库借阅管理系统演示数据"

    def handle(self, *args, **options):
        # 1) 权限
        perm_names = ["查看图书", "维护图书", "维护分类", "登记借阅", "管理用户", "管理角色"]
        perms = {}
        for name in perm_names:
            perm, _ = Permission.objects.get_or_create(title=name, defaults={"url": "/"})
            perms[name] = perm

        # 2) 角色
        admin_role, _ = Role.objects.get_or_create(title="管理员")
        admin_role.permissions.set(perms.values())
        reader_role, _ = Role.objects.get_or_create(title="读者")

        # 3) 用户
        admin, created = User.objects.get_or_create(
            username="粮食猪",
            defaults={"is_superuser": True, "is_staff": True, "is_active": True},
        )
        admin.set_password("9178666")
        admin.is_superuser = True
        admin.is_staff = True
        admin.save()
        admin.roles.set([admin_role])

        # 兼容旧初始化：把历史遗留的 admin 账号改名并入粮食猪
        legacy = User.objects.filter(username="admin").first()
        if legacy and legacy.id != admin.id:
            legacy.delete()

        # 读者账号：王俊杰、谢道驰、灭建国、小浣熊，密码 123456
        reader_names = ["王俊杰", "谢道驰", "灭建国", "小浣熊"]
        readers = {}
        for name in reader_names:
            reader, created = User.objects.get_or_create(
                username=name,
                defaults={"is_active": True},
            )
            reader.set_password("123456")
            reader.is_superuser = False
            reader.save()
            reader.roles.set([reader_role])
            readers[name] = reader

        # 4) 分类
        categories = ["文学小说", "计算机技术", "历史人文", "经济管理", "科学科普", "艺术设计"]
        cat_objs = {}
        for name in categories:
            cat, _ = Category.objects.get_or_create(name=name)
            cat_objs[name] = cat

        # 5) 图书（书名, 作者, 出版社, ISBN, 定价, 馆藏, 分类, 出版日期）
        books = [
            ("活着", "余华", "作家出版社", "9787506365437", 39.00, 5, "文学小说", "2012-08-01"),
            ("百年孤独", "加西亚·马尔克斯", "南海出版公司", "9787544253994", 55.00, 4, "文学小说", "2011-06-01"),
            ("Python 编程：从入门到实践", "Eric Matthes", "人民邮电出版社", "9787115528913", 89.00, 6, "计算机技术", "2020-10-01"),
            ("Django 企业开发实战", "黄永祥", "人民邮电出版社", "9787115514756", 69.00, 3, "计算机技术", "2019-06-01"),
            ("JavaScript 高级程序设计", "Nicholas C. Zakas", "人民邮电出版社", "9787115526711", 129.00, 4, "计算机技术", "2020-03-01"),
            ("人类简史", "尤瓦尔·赫拉利", "中信出版社", "9787508647357", 68.00, 5, "历史人文", "2017-02-01"),
            ("万历十五年", "黄仁宇", "中华书局", "9787101006033", 26.00, 3, "历史人文", "2006-03-01"),
            ("原则", "瑞·达利欧", "中信出版社", "9787508684031", 98.00, 2, "经济管理", "2018-01-01"),
            ("穷查理宝典", "查理·芒格", "中信出版社", "9787508678917", 118.00, 2, "经济管理", "2016-08-01"),
            ("时间简史", "史蒂芬·霍金", "湖南科学技术出版社", "9787535732309", 35.00, 4, "科学科普", "2014-04-01"),
            ("物种起源", "达尔文", "商务印书馆", "9787100120686", 45.00, 2, "科学科普", "2017-05-01"),
            ("设计中的设计", "原研哉", "山东人民出版社", "9787209048035", 48.00, 3, "艺术设计", "2006-11-01"),
        ]
        book_objs = []
        for title, author, pub, isbn, price, stock, cat, pub_date in books:
            book, created = Book.objects.get_or_create(
                isbn=isbn,
                defaults={
                    "title": title, "author": author, "publisher": pub,
                    "price": price, "stock": stock, "category": cat_objs[cat],
                    "publish_date": pub_date, "status": 1,
                },
            )
            book_objs.append(book)

        # 6) 借阅记录（分配给四位读者，覆盖借阅中/逾期/已归还三种状态）
        if BorrowRecord.objects.count() == 0 and len(book_objs) >= 4:
            today = date.today()
            BorrowRecord.objects.create(
                book=book_objs[0], borrower=readers["王俊杰"],
                borrow_date=today - timedelta(days=10), due_date=today + timedelta(days=20),
                status=1, remark="读者借阅",
            )
            BorrowRecord.objects.create(
                book=book_objs[2], borrower=readers["谢道驰"],
                borrow_date=today - timedelta(days=30), due_date=today - timedelta(days=5),
                status=3, remark="已逾期未还",
            )
            BorrowRecord.objects.create(
                book=book_objs[8], borrower=readers["灭建国"],
                borrow_date=today - timedelta(days=40), due_date=today - timedelta(days=10),
                return_date=today - timedelta(days=12), status=2, remark="已归还",
            )
            BorrowRecord.objects.create(
                book=book_objs[11], borrower=readers["小浣熊"],
                borrow_date=today - timedelta(days=3), due_date=today + timedelta(days=27),
                status=1, remark="小浣熊借阅",
            )

            # 未归还的记录要同步扣减可借库存，并让图书状态变成“借出”
            for record in BorrowRecord.objects.all():
                if record.status == 2:
                    continue
                book = record.book
                book.stock = max(book.stock - 1, 0)
                book.save(update_fields=["stock"])
                sync_book_status(book)

        self.stdout.write(self.style.SUCCESS("演示数据初始化完成：管理员 粮食猪 / 9178666；读者 王俊杰/谢道驰/灭建国/小浣熊 / 123456"))
