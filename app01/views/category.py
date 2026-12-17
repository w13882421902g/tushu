"""
图书分类视图（基础数据模块，功能 3 / 4 / 5）

交互：列表页内嵌新增/编辑共用弹窗，Ajax 提交，后端统一返回 JSON；
删除走确认弹窗后异步请求；成功后局部刷新列表，不整页跳转。
"""
from django.shortcuts import render

from app01.models import Category
from app01.forms import CategoryModelForm
from app01.utils.oplog import write_log
from app01.utils.response import json_fail, json_form_errors, json_ok
from app01.utils.scope import require_admin, can_manage


def category_list(request):
    """分类列表 + 关键字搜索（翻页保留搜索条件）"""
    guard = require_admin(request)
    if guard:
        return guard

    keyword = request.GET.get("keyword", "").strip()
    queryset = Category.objects.all()
    if keyword:
        queryset = queryset.filter(name__icontains=keyword)

    # 每个分类下的图书数量，便于列表展示
    queryset = queryset.prefetch_related("book_set")
    rows = []
    for cat in queryset:
        rows.append({
            "id": cat.id,
            "name": cat.name,
            "description": cat.description,
            "book_count": cat.book_set.count(),
        })

    return render(request, "app01/category_list.html", {
        "rows": rows,
        "keyword": keyword,
        "can_manage": can_manage(request.current_user),
    })


def category_add(request):
    """新增分类（Ajax/JSON）"""
    guard = require_admin(request)
    if guard:
        return guard

    form = CategoryModelForm(data=request.POST)
    if not form.is_valid():
        return json_form_errors(form)
    category = form.save()
    write_log(request, "create", "图书分类", f"新增分类「{category.name}」")
    return json_ok(message="分类创建成功")


def category_detail(request, pk):
    """回显单条分类，供编辑弹窗回填"""
    guard = require_admin(request)
    if guard:
        return guard
    category = Category.objects.filter(id=pk).first()
    if not category:
        return json_fail("分类不存在或已被删除")
    return json_ok(data={
        "id": category.id,
        "name": category.name,
        "description": category.description,
    })


def category_edit(request, pk):
    """编辑分类（Ajax/JSON）"""
    guard = require_admin(request)
    if guard:
        return guard
    category = Category.objects.filter(id=pk).first()
    if not category:
        return json_fail("分类不存在或已被删除")

    form = CategoryModelForm(data=request.POST, instance=category)
    if not form.is_valid():
        return json_form_errors(form)
    form.save()
    write_log(request, "update", "图书分类", f"修改分类为「{category.name}」")
    return json_ok(message="分类已更新")


def category_delete(request, pk):
    """删除分类（Ajax/JSON）；分类下仍有图书时禁止删除"""
    guard = require_admin(request)
    if guard:
        return guard
    category = Category.objects.filter(id=pk).first()
    if not category:
        return json_fail("分类不存在或已被删除")
    if category.book_set.exists():
        return json_fail("该分类下仍有图书，不能删除")
    name = category.name
    category.delete()
    write_log(request, "delete", "图书分类", f"删除分类「{name}」")
    return json_ok(message="分类已删除")
