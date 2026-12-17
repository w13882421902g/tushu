"""
分级数据范围与权限工具（扩展：用户角色与权限区分）

规则：
    管理员（admin）：看全部图书/分类/借阅记录，可维护数据、管理用户与角色
    普通读者（reader）：只能看到自己的借阅记录，图书目录可浏览只读
"""
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render

from app01.models import User, BorrowRecord

# 两种数据范围
ADMIN = "admin"
READER = "reader"

ADMIN_ROLE_TITLE = "管理员"
READER_ROLE_TITLE = "读者"

SCOPE_LABEL = {
    ADMIN: "管理员 · 可见全部数据",
    READER: "普通读者 · 仅可见本人借阅记录",
}


def is_admin(user):
    """是否管理员：is_superuser 标记 或 拥有“管理员”角色"""
    if not user:
        return False
    if getattr(user, "is_superuser", False):
        return True
    return user.roles.filter(title=ADMIN_ROLE_TITLE).exists()


def scope_of(user):
    return ADMIN if is_admin(user) else READER


def can_manage(user):
    """是否具备维护（增删改）权限：仅管理员"""
    return is_admin(user)


def scope_label(user):
    return SCOPE_LABEL.get(scope_of(user), SCOPE_LABEL[READER])


def deny(request, message="你没有权限访问该功能"):
    """越权统一拦截：Ajax 返回 JSON，普通访问返回 403 页面"""
    payload = {"status": False, "error": message}
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse(payload)
    return render(request, "app01/no_permission.html", {"message": message}, status=403)


def require_admin(request, message="该功能仅管理员可用"):
    """管理员功能统一入口校验：通过返回 None，否则返回拒绝响应"""
    if is_admin(getattr(request, "current_user", None)):
        return None
    return deny(request, message)


def scope_borrows(user):
    """借阅记录数据范围：管理员看全部，读者只看自己"""
    queryset = BorrowRecord.objects.select_related("book", "borrower", "book__category")
    if is_admin(user):
        return queryset
    return queryset.filter(borrower_id=user.id)
