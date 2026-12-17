"""
分页组件（功能 4）

用法：
    page_object = Pagination(request, queryset, page_size=10)
    page_object.page_queryset   # 当前页的数据（SQL LIMIT/OFFSET 切片）
    page_object.html()          # 页码 HTML（已 mark_safe，模板里直接 {{ page_string }}）

特性：上一页/下一页 + 页码省略；翻页保留原有查询参数（搜索词等）。
"""
import copy
import math

from django.utils.safestring import mark_safe


class Pagination(object):
    def __init__(self, request, queryset, page_size=10, page_param="page", plus=3):
        self.page_param = page_param
        self.page_size = page_size
        self.plus = plus

        page = request.GET.get(page_param, "1")
        page = int(page) if str(page).isdecimal() else 1

        self.total_count = queryset.count()
        self.total_page = math.ceil(self.total_count / page_size) if self.total_count else 1

        page = max(1, min(page, self.total_page))
        self.page = page

        self.start = (page - 1) * page_size
        self.end = page * page_size
        self.page_queryset = queryset[self.start:self.end]

        self.query_dict = copy.deepcopy(request.GET)
        self.query_dict._mutable = True

    def _url(self, page):
        self.query_dict.setlist(self.page_param, [page])
        return "?%s" % self.query_dict.urlencode()

    def html(self):
        if self.total_page <= 1:
            return ""

        items = []
        if self.page > 1:
            items.append("<li><a href='%s'>上一页</a></li>" % self._url(self.page - 1))
        else:
            items.append("<li class='disabled'><a href='#'>上一页</a></li>")

        for index in range(1, self.total_page + 1):
            if index == self.page:
                items.append("<li class='active'><a href='#'>%s</a></li>" % index)
                continue
            if index == 1 or index == self.total_page or abs(index - self.page) <= self.plus:
                items.append("<li><a href='%s'>%s</a></li>" % (self._url(index), index))
            elif index == 2 and self.page - self.plus > 2:
                items.append("<li class='disabled'><a href='#'>…</a></li>")
            elif index == self.total_page - 1 and self.page + self.plus < self.total_page - 1:
                items.append("<li class='disabled'><a href='#'>…</a></li>")

        if self.page < self.total_page:
            items.append("<li><a href='%s'>下一页</a></li>" % self._url(self.page + 1))
        else:
            items.append("<li class='disabled'><a href='#'>下一页</a></li>")

        return mark_safe("".join(items))
