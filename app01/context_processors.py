"""
模板上下文处理器：注入当前登录用户 + 数据范围 + 导航菜单

导航按角色生成：
    管理员 -> 全部菜单
    读者   -> 首页、图书目录、我的借阅
"""
from django.middleware.csrf import get_token

from app01.utils.scope import ADMIN, READER, scope_of, scope_label, can_manage

# 导航结构：单项 (标题, 地址, 高亮前缀)；分组 (None, 分组标题, [子项...])
NAV_ADMIN = [
    ("首页", "/home/", "/home/"),
    (None, "馆藏管理", [
        ("图书分类", "/category/list/", "/category/"),
        ("图书目录", "/book/list/", "/book/"),
    ]),
    (None, "借阅管理", [
        ("借阅记录", "/borrow/list/", "/borrow/"),
    ]),
    (None, "统计与系统", [
        ("数据统计", "/chart/", "/chart/"),
        ("操作日志", "/log/list/", "/log/"),
        ("用户管理", "/user/list/", "/user/"),
        ("角色管理", "/role/list/", "/role/"),
    ]),
]

NAV_READER = [
    ("首页", "/home/", "/home/"),
    ("图书目录", "/book/list/", "/book/"),
    ("我的借阅", "/borrow/list/", "/borrow/"),
]


def nav_context(request):
    user = getattr(request, "current_user", None)
    if not user:
        return {}

    scope = scope_of(user)
    raw_nav = NAV_ADMIN if scope == ADMIN else NAV_READER

    # 任何页面都保证下发 csrftoken，Ajax 才能直接发 POST
    get_token(request)

    nav_items = []
    for item in raw_nav:
        if item[0] is None:
            _, group_title, children = item
            child_active = any(prefix in request.path for _, _, prefix in children)
            nav_items.append({
                "type": "dropdown", "title": group_title,
                "children": [
                    {"title": t, "url": u, "prefix": p} for t, u, p in children
                ],
                "active": child_active,
            })
        else:
            title, url, prefix = item
            nav_items.append({
                "type": "link", "title": title, "url": url, "prefix": prefix,
                "active": prefix in request.path,
            })

    return {
        "current_user": user,
        "scope": scope,
        "is_admin": scope == ADMIN,
        "is_reader": scope == READER,
        "scope_label": scope_label(user),
        "can_manage": can_manage(user),
        "nav_items": nav_items,
    }
