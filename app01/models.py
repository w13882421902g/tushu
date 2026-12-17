"""
数据模型定义（书库借阅管理系统）

模型关系：
    Role  --<  User  >--  Role          角色与用户多对多
    Permission --< Role >-- Permission  权限与角色多对多
    Category 1--< Book                  图书分类下有多本图书
    Book 1--< BorrowRecord               一本图书可产生多条借阅记录
    User 1--< BorrowRecord               当前登录人自动关联借阅记录
"""
from django.db import models
from django.contrib.auth.models import AbstractUser


class Role(models.Model):
    """角色模型：区分系统管理员与普通读者"""
    title = models.CharField(verbose_name="角色名称", max_length=32, unique=True)
    permissions = models.ManyToManyField("Permission", verbose_name="权限", blank=True)

    class Meta:
        db_table = "lib_role"
        verbose_name = "角色"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.title


class Permission(models.Model):
    """权限模型"""
    title = models.CharField(verbose_name="权限名称", max_length=32)
    url = models.CharField(verbose_name="权限URL", max_length=128)

    class Meta:
        db_table = "lib_permission"
        verbose_name = "权限"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.title


class User(AbstractUser):
    """自定义用户模型：密码由 Django 安全哈希存储，不存明文"""
    roles = models.ManyToManyField("Role", verbose_name="角色", blank=True)

    class Meta:
        db_table = "lib_user"
        verbose_name = "用户"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.username


class Category(models.Model):
    """图书分类（基础数据模块）"""
    name = models.CharField(verbose_name="分类名称", max_length=32, unique=True)
    description = models.CharField(verbose_name="分类描述", max_length=128, blank=True)

    class Meta:
        db_table = "lib_category"
        verbose_name = "图书分类"
        verbose_name_plural = verbose_name
        ordering = ["id"]

    def __str__(self):
        return self.name


class Book(models.Model):
    """图书信息（含封面图片上传）"""
    SHELF_CHOICES = (
        (1, "在架"),
        (2, "借出"),
        (3, "遗失"),
    )
    title = models.CharField(verbose_name="书名", max_length=64)
    author = models.CharField(verbose_name="作者", max_length=32)
    publisher = models.CharField(verbose_name="出版社", max_length=64, blank=True)
    isbn = models.CharField(verbose_name="ISBN", max_length=20, unique=True)
    price = models.DecimalField(verbose_name="定价", max_digits=8, decimal_places=2, default=0)
    stock = models.IntegerField(verbose_name="馆藏数量", default=1)
    publish_date = models.DateField(verbose_name="出版日期", null=True, blank=True)
    status = models.SmallIntegerField(verbose_name="在架状态", choices=SHELF_CHOICES, default=1)
    category = models.ForeignKey("Category", verbose_name="所属分类", on_delete=models.CASCADE)
    cover = models.ImageField(verbose_name="封面", upload_to="cover/", null=True, blank=True)

    class Meta:
        db_table = "lib_book"
        verbose_name = "图书"
        verbose_name_plural = verbose_name
        ordering = ["-id"]

    def __str__(self):
        return self.title


class OperationLog(models.Model):
    """操作日志（扩展功能：记录谁在什么时间对哪条数据做了什么操作）"""
    ACTION_CHOICES = (
        ("login", "登录"),
        ("create", "新增"),
        ("update", "修改"),
        ("delete", "删除"),
        ("import", "导入"),
        ("export", "导出"),
        ("batch", "批量操作"),
    )
    user_name = models.CharField(verbose_name="操作人", max_length=32)
    user_id = models.IntegerField(verbose_name="操作人ID", null=True, blank=True)
    action = models.CharField(verbose_name="操作类型", max_length=16, choices=ACTION_CHOICES)
    target = models.CharField(verbose_name="操作对象", max_length=32)
    detail = models.CharField(verbose_name="操作详情", max_length=200, blank=True)
    ip = models.CharField(verbose_name="IP", max_length=48, blank=True)
    created_at = models.DateTimeField(verbose_name="操作时间", auto_now_add=True)

    class Meta:
        db_table = "lib_operation_log"
        verbose_name = "操作日志"
        verbose_name_plural = verbose_name
        ordering = ["-id"]
        indexes = [models.Index(fields=["action"]), models.Index(fields=["created_at"])]

    def __str__(self):
        return f"{self.user_name}-{self.get_action_display()}-{self.target}"


class BorrowRecord(models.Model):
    """借阅记录（业务记录：状态 choices + 外键关联图书 + 自动绑定当前登录人）"""
    STATUS_CHOICES = (
        (1, "借阅中"),
        (2, "已归还"),
        (3, "逾期"),
    )
    book = models.ForeignKey("Book", verbose_name="所借图书", on_delete=models.CASCADE)
    borrower = models.ForeignKey("User", verbose_name="借阅人", on_delete=models.CASCADE,
                                 related_name="borrow_records")
    borrow_date = models.DateField(verbose_name="借阅日期")
    due_date = models.DateField(verbose_name="应还日期")
    return_date = models.DateField(verbose_name="归还日期", null=True, blank=True)
    status = models.SmallIntegerField(verbose_name="借阅状态", choices=STATUS_CHOICES, default=1)
    remark = models.CharField(verbose_name="备注", max_length=128, blank=True)

    class Meta:
        db_table = "lib_borrow"
        verbose_name = "借阅记录"
        verbose_name_plural = verbose_name
        ordering = ["-id"]

    def __str__(self):
        return f"{self.book.title}-{self.borrower.username}"
