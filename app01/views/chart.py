"""
数据统计与可视化（功能 7 + 扩展 5：时间范围筛选、点击图表联动明细）

- 独立统计页面；后端 Ajax 接口返回 JSON，数据来自数据库真实聚合查询；
- 三种图表：各分类图书数量（柱状）、借阅状态构成（饼图）、借阅/归还趋势（折线）；
- 折线图支持按月份区间筛选；柱状/饼图/折线点击后跳转到对应筛选的明细列表；
- ECharts 离线渲染。
"""
from datetime import date

from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.http import JsonResponse
from django.shortcuts import render

from app01.models import Category, BorrowRecord
from app01.utils.scope import require_admin, scope_borrows


def _json(data):
    return JsonResponse({"status": True, "data": data})


def _month_options(count=12):
    """生成最近 count 个月的可选月份（YYYY-MM），用于前端下拉"""
    today = date.today()
    options = []
    year, month = today.year, today.month
    for _ in range(count):
        options.append("%04d-%02d" % (year, month))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(options))


def _month_range(start_text, end_text):
    """解析 YYYY-MM 区间；非法或缺失时默认最近 6 个月"""
    months = _month_options(12)
    start = start_text if start_text in months else months[-6]
    end = end_text if end_text in months else months[-1]
    if start > end:
        start, end = end, start

    indexes = [months.index(start), months.index(end)]
    selected = months[indexes[0]:indexes[1] + 1]
    first = "%s-01" % selected[0]
    last_year, last_month = int(selected[-1][:4]), int(selected[-1][5:7])
    if last_month == 12:
        end_date = date(last_year + 1, 1, 1)
    else:
        end_date = date(last_year, last_month + 1, 1)
    return selected, first, end_date


def chart_index(request):
    """统计页面（管理员可见）"""
    guard = require_admin(request, "数据统计为管理功能，普通读者无权限查看")
    if guard:
        return guard
    return render(request, "app01/chart.html", {"month_options": _month_options(12)})


def chart_category_book(request):
    """各分类图书数量（柱状图数据）：按分类分组 + Count 聚合"""
    guard = require_admin(request)
    if guard:
        return guard

    rows = (
        Category.objects.annotate(count=Count("book"))
        .values("id", "name", "count")
        .order_by("-count")
    )
    data = [{"id": row["id"], "name": row["name"], "value": row["count"]} for row in rows]
    return _json(data)


def chart_borrow_status(request):
    """借阅状态构成（饼图数据）：按状态分组 + Count 聚合，状态转中文"""
    guard = require_admin(request)
    if guard:
        return guard

    status_map = dict(BorrowRecord.STATUS_CHOICES)
    rows = scope_borrows(request.current_user).values("status").annotate(count=Count("id"))
    data = [
        {"code": row["status"], "name": status_map.get(row["status"], "其他"), "value": row["count"]}
        for row in rows
    ]
    return _json(data)


def chart_borrow_trend(request):
    """借阅/归还趋势（折线图数据）：按月聚合，支持 start/end 月份区间筛选"""
    guard = require_admin(request)
    if guard:
        return guard

    months, first_date, end_date = _month_range(
        request.GET.get("start", ""), request.GET.get("end", "")
    )

    borrow_rows = (
        scope_borrows(request.current_user)
        .filter(borrow_date__gte=first_date, borrow_date__lt=end_date)
        .annotate(month=TruncMonth("borrow_date"))
        .values("month")
        .annotate(count=Count("id"))
    )
    return_rows = (
        scope_borrows(request.current_user)
        .filter(return_date__gte=first_date, return_date__lt=end_date)
        .annotate(month=TruncMonth("return_date"))
        .values("month")
        .annotate(count=Count("id"))
    )

    borrow_map = {row["month"].strftime("%Y-%m"): row["count"] for row in borrow_rows if row["month"]}
    return_map = {row["month"].strftime("%Y-%m"): row["count"] for row in return_rows if row["month"]}

    data = {
        "months": months,
        "borrow": [borrow_map.get(m, 0) for m in months],
        "returned": [return_map.get(m, 0) for m in months],
        "start": months[0],
        "end": months[-1],
        "total_borrow": sum(borrow_map.get(m, 0) for m in months),
        "total_return": sum(return_map.get(m, 0) for m in months),
    }
    return _json(data)
