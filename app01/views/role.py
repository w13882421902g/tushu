"""
角色管理（扩展）：角色与权限多对多维护，仅管理员可用。
"""
from django.shortcuts import render

from app01.models import Role, Permission
from app01.forms import RoleModelForm
from app01.utils.oplog import write_log
from app01.utils.response import json_fail, json_form_errors, json_ok
from app01.utils.scope import require_admin


def _guard(request):
    return require_admin(request, "角色管理仅管理员可用")


def role_list(request):
    guard = _guard(request)
    if guard:
        return guard
    return render(request, "app01/role_list.html", {
        "role_list": Role.objects.prefetch_related("permissions"),
        "permission_list": Permission.objects.all(),
    })


def role_detail(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    role = Role.objects.filter(id=pk).first()
    if not role:
        return json_fail("角色不存在或已被删除")
    return json_ok(data={
        "id": role.id,
        "title": role.title,
        "permissions": list(role.permissions.values_list("id", flat=True)),
    })


def role_add(request):
    guard = _guard(request)
    if guard:
        return guard
    form = RoleModelForm(data=request.POST)
    if not form.is_valid():
        return json_form_errors(form)
    role = form.save()
    write_log(request, "create", "角色", f"新增角色「{role.title}」")
    return json_ok(message="角色创建成功")


def role_edit(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    role = Role.objects.filter(id=pk).first()
    if not role:
        return json_fail("角色不存在或已被删除")
    form = RoleModelForm(data=request.POST, instance=role)
    if not form.is_valid():
        return json_form_errors(form)
    form.save()
    write_log(request, "update", "角色", f"修改角色「{role.title}」及其权限")
    return json_ok(message="角色已更新")


def role_delete(request, pk):
    guard = _guard(request)
    if guard:
        return guard
    role = Role.objects.filter(id=pk).first()
    if not role:
        return json_fail("角色不存在或已被删除")
    if role.user_set.exists():
        return json_fail("该角色下仍有用户，不能删除")
    title = role.title
    role.delete()
    write_log(request, "delete", "角色", f"删除角色「{title}」")
    return json_ok(message="角色已删除")
