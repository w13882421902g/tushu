"""
操作日志视图（扩展功能 6）

- 管理员专用；列表分页 + 按操作类型 / 关键字 / 日期范围筛选；
- 数据来自 OperationLog 表，由各业务视图写入。
"""
from django.db.models import Q
from django.shortcuts import render

from app01.models import OperationLog
from app01.utils.pagination import Pagination
from app01.utils.scope import require_admin


def log_list(request):
    """操作日志列表（分页 + 多条件筛选）"""
    guard = require_admin(request, "操作日志为管理功能，普通读者无权限查看")
    if guard:
        return guard

    keyword = request.GET.get("keyword", "").strip()
    action = request.GET.get("action", "")
    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")

    queryset = OperationLog.objects.all()
    if keyword:
        queryset = queryset.filter(
            Q(user_name__icontains=keyword)
            | Q(target__icontains=keyword)
            | Q(detail__icontains=keyword)
        )
    if action:
        queryset = queryset.filter(action=action)
    if date_from:
        queryset = queryset.filter(created_at__date__gte=date_from)
    if date_to:
        queryset = queryset.filter(created_at__date__lte=date_to)

    page_object = Pagination(request, queryset, page_size=12)
    return render(request, "app01/log_list.html", {
        "log_list": page_object.page_queryset,
        "page_string": page_object.html(),
        "keyword": keyword,
        "action": action,
        "date_from": date_from,
        "date_to": date_to,
        "action_choices": OperationLog.ACTION_CHOICES,
        "total_count": page_object.total_count,
    })
