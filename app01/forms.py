"""
表单校验层（功能 4 / 5：ModelForm 生成 + 后端校验 + 字段级错误回显）
"""
import re

from django import forms

from app01.models import Category, Book, BorrowRecord, User, Role
from app01.utils.uploads import UploadError, validate_image


def _validate_image(file_object):
    try:
        return validate_image(file_object)
    except UploadError as error:
        raise forms.ValidationError(str(error))


class CategoryModelForm(forms.ModelForm):
    """图书分类表单"""

    class Meta:
        model = Category
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "请输入分类名称"}),
            "description": forms.TextInput(attrs={"class": "form-control", "placeholder": "分类描述（可选）"}),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("分类名称至少 2 个字符")
        queryset = Category.objects.filter(name=name)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError("该分类已存在")
        return name


class BookModelForm(forms.ModelForm):
    """图书表单：含封面 ImageField 上传、出版日期日期控件"""

    class Meta:
        model = Book
        fields = ["title", "author", "publisher", "isbn", "price", "stock",
                  "publish_date", "status", "category", "cover"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "请输入书名"}),
            "author": forms.TextInput(attrs={"class": "form-control", "placeholder": "请输入作者"}),
            "publisher": forms.TextInput(attrs={"class": "form-control", "placeholder": "出版社（可选）"}),
            "isbn": forms.TextInput(attrs={"class": "form-control", "placeholder": "如 9787111498617"}),
            "price": forms.NumberInput(attrs={"class": "form-control", "min": "0", "step": "0.01"}),
            "stock": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "publish_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "status": forms.Select(attrs={"class": "form-control"}),
            "category": forms.Select(attrs={"class": "form-control"}),
            "cover": forms.FileInput(attrs={"class": "form-control", "accept": "image/*"}),
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 2:
            raise forms.ValidationError("书名至少 2 个字符")
        return title

    def clean_author(self):
        author = self.cleaned_data["author"].strip()
        if not author:
            raise forms.ValidationError("作者不能为空")
        return author

    def clean_isbn(self):
        isbn = self.cleaned_data["isbn"].strip()
        if not re.match(r"^[0-9\-]{10,20}$", isbn):
            raise forms.ValidationError("ISBN 格式错误（10~20 位数字或连字符）")
        queryset = Book.objects.filter(isbn=isbn)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError("该 ISBN 已存在")
        return isbn

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price < 0:
            raise forms.ValidationError("定价不能为负数")
        return price

    def clean_stock(self):
        stock = self.cleaned_data["stock"]
        if stock < 0:
            raise forms.ValidationError("馆藏数量不能为负数")
        # 馆藏数量不能少于当前未归还（在借）的册数
        if self.instance.pk:
            active = self.instance.borrowrecord_set.exclude(status=2).count()
            if stock < active:
                raise forms.ValidationError(f"馆藏数量不能少于在借 {active} 册")
        return stock

    def clean_cover(self):
        cover = self.cleaned_data.get("cover")
        # 编辑时未重新选图，cover 可能为空文件对象，允许保留旧封面
        if cover and getattr(cover, "name", None):
            return _validate_image(cover)
        return cover


class BorrowRecordModelForm(forms.ModelForm):
    """借阅记录表单；借阅人 borrower 由后端绑定当前登录用户，不在前端选择"""

    class Meta:
        model = BorrowRecord
        fields = ["book", "borrow_date", "due_date", "status", "remark"]
        widgets = {
            "book": forms.Select(attrs={"class": "form-control"}),
            "borrow_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "due_date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "status": forms.Select(attrs={"class": "form-control"}),
            "remark": forms.TextInput(attrs={"class": "form-control", "placeholder": "备注（可选）"}),
        }

    def clean(self):
        cleaned = super().clean()
        borrow_date = cleaned.get("borrow_date")
        due_date = cleaned.get("due_date")
        if borrow_date and due_date and due_date < borrow_date:
            raise forms.ValidationError({"due_date": "应还日期不能早于借阅日期"})
        return cleaned


class UserModelForm(forms.ModelForm):
    """用户表单（密码单独设置，不在此表单）"""

    class Meta:
        model = User
        fields = ["username", "email", "is_active", "is_superuser", "roles"]
        widgets = {
            "roles": forms.CheckboxSelectMultiple(),
        }


class RoleModelForm(forms.ModelForm):
    """角色表单"""

    class Meta:
        model = Role
        fields = ["title", "permissions"]
        widgets = {
            "permissions": forms.CheckboxSelectMultiple(),
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 2:
            raise forms.ValidationError("角色名称至少 2 个字符")
        queryset = Role.objects.filter(title=title)
        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError("该角色已存在")
        return title
