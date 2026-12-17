"""
用户管理（扩展：角色与权限区分）

仅管理员可进入；支持新增/编辑/重置密码/删除，角色多选。
"""
from django.shortcuts import render

from django.db.models import Q

from app01.models import User, Role
from app01.forms import UserModelForm
from app01.utils.oplog import write_log
from app01.utils.response import json_fail, json_form_errors, json_ok
from app01.utils.scope import require_admin, is_admin


def _guard(request):
    return require_admin(request, "用户管理仅管理员可用")


def user_list(request):
    guard = _guard(request)
    if guard:
        return guard
    keyword = request.GET.get("keyword", "").strip()
    queryset = User.objects.prefetch_related("roles")
    if keyword:
        queryset = queryset.filter(username__icontains=keyword)
    return render(request, "app01/user_list.html", {
        "user_list": queryset,
        "keyword": keyword,
        "role_list": Role.objects.all(),
    })


def user_detail(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    user = User.objects.filter(id=pk).first()
    if not user:
        return json_fail("用户不存在或已被删除")
    return json_ok(data={
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "roles": list(user.roles.values_list("id", flat=True)),
    })


def _active_admin_count():
    """当前有效（启用）的管理员数量：超级管理员标记 或 管理员角色"""
    return User.objects.filter(
        Q(is_active=True)
    ).filter(
        Q(is_superuser=True) | Q(roles__title="管理员")
    ).distinct().count()


def user_add(request):
    guard = _guard(request)
    if guard:
        return guard

    password = request.POST.get("password", "").strip()
    if len(password) < 6:
        return json_fail("密码至少 6 位", errors={"password": "密码至少 6 位"})

    # 用户名唯一校验（ModelForm 默认对 unique 字段校验，这里再兜底）
    username = request.POST.get("username", "").strip()
    if User.objects.filter(username=username).exists():
        return json_fail("用户名已存在", errors={"username": "用户名已存在"})

    form = UserModelForm(data=request.POST)
    if not form.is_valid():
        return json_form_errors(form)
    user = form.save(commit=False)
    user.set_password(password)  # 密码哈希存储，不存明文
    user.save()
    form.save_m2m()
    write_log(request, "create", "用户", f"新增用户「{user.username}」")
    return json_ok(message="用户创建成功")


def user_edit(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    user = User.objects.filter(id=pk).first()
    if not user:
        return json_fail("用户不存在或已被删除")

    current = request.current_user
    # 不允许管理员停用/降级自己，避免系统失去可用管理员
    if user.id == current.id:
        new_active = request.POST.get("is_active") in (True, "true", "on", "1")
        new_super = request.POST.get("is_superuser") in (True, "true", "on", "1")
        new_role_ids = request.POST.getlist("roles")
        has_admin_role = Role.objects.filter(id__in=new_role_ids, title="管理员").exists()
        still_admin = new_super or has_admin_role
        if not new_active or not still_admin:
            return json_fail("不能停用或取消当前登录管理员的管理员身份")

    password = request.POST.get("password", "").strip()
    form = UserModelForm(data=request.POST, instance=user)
    if not form.is_valid():
        return json_form_errors(form)
    user = form.save(commit=False)
    if password:
        if len(password) < 6:
            return json_fail("密码至少 6 位", errors={"password": "密码至少 6 位"})
        user.set_password(password)
    user.save()
    form.save_m2m()
    write_log(request, "update", "用户",
              f"修改用户「{user.username}」：{'启用' if user.is_active else '停用'}"
              f"{'（含密码重设）' if password else ''}")
    return json_ok(message="用户已更新")


def user_reset_pwd(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    user = User.objects.filter(id=pk).first()
    if not user:
        return json_fail("用户不存在或已被删除")
    user.set_password("123456")  # 重置为默认密码，登录后可自行修改
    user.save()
    write_log(request, "update", "用户", f"重置用户「{user.username}」密码为 123456")
    return json_ok(message="密码已重置为 123456")


def user_delete(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    user = User.objects.filter(id=pk).first()
    if not user:
        return json_fail("用户不存在或已被删除")
    if user.id == request.current_user.id:
        return json_fail("不能删除当前登录账号")
    if user.is_superuser:
        return json_fail("超级管理员不能删除")
    # 管理员角色至少保留一人
    if is_admin(user) and _active_admin_count() <= 1:
        return json_fail("至少保留一个管理员")
    username = user.username
    user.delete()
    write_log(request, "delete", "用户", f"删除用户「{username}」")
    return json_ok(message="用户已删除")
