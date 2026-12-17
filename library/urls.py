"""
URL 路由配置（书库借阅管理系统）
"""
from django.conf import settings
from django.conf.urls.static import static
from django.urls import path

from app01 import views

urlpatterns = [
    # ===== 认证（功能 1） =====
    path("", views.home),
    path("home/", views.home),
    path("login/", views.login),
    path("logout/", views.logout),
    path("image/code/", views.image_code),

    # ===== 图书分类（基础数据，功能 3 / 4） =====
    path("category/list/", views.category_list),
    path("category/add/", views.category_add),
    path("category/detail/<int:pk>/", views.category_detail),
    path("category/edit/<int:pk>/", views.category_edit),
    path("category/delete/<int:pk>/", views.category_delete),

    # ===== 图书管理（功能 3 / 4 / 8） =====
    path("book/list/", views.book_list),
    path("book/add/", views.book_add),
    path("book/detail/<int:pk>/", views.book_detail),
    path("book/edit/<int:pk>/", views.book_edit),
    path("book/delete/<int:pk>/", views.book_delete),
    path("book/borrow/<int:pk>/", views.book_borrow),
    path("book/multi/", views.book_multi_import),
    path("book/export/", views.book_export),
    path("book/batch/delete/", views.book_batch_delete),

    # ===== 借阅记录（业务记录，功能 6） =====
    path("borrow/list/", views.borrow_list),
    path("borrow/add/", views.borrow_add),
    path("borrow/detail/<int:pk>/", views.borrow_detail),
    path("borrow/edit/<int:pk>/", views.borrow_edit),
    path("borrow/delete/<int:pk>/", views.borrow_delete),
    path("borrow/return/<int:pk>/", views.borrow_return),
    path("borrow/export/", views.borrow_export),
    path("borrow/batch/return/", views.borrow_batch_return),

    # ===== 数据统计与可视化（功能 7） =====
    path("chart/", views.chart_index),
    path("chart/category/book/", views.chart_category_book),
    path("chart/borrow/status/", views.chart_borrow_status),
    path("chart/borrow/trend/", views.chart_borrow_trend),

    # ===== 操作日志（扩展功能 6） =====
    path("log/list/", views.log_list),

    # ===== 用户管理（扩展：角色与权限） =====
    path("user/list/", views.user_list),
    path("user/detail/<int:pk>/", views.user_detail),
    path("user/add/", views.user_add),
    path("user/edit/<int:pk>/", views.user_edit),
    path("user/reset/<int:pk>/", views.user_reset_pwd),
    path("user/delete/<int:pk>/", views.user_delete),

    # ===== 角色管理（扩展） =====
    path("role/list/", views.role_list),
    path("role/detail/<int:pk>/", views.role_detail),
    path("role/add/", views.role_add),
    path("role/edit/<int:pk>/", views.role_edit),
    path("role/delete/<int:pk>/", views.role_delete),
]

# 开发环境：通过 URL 访问上传的媒体文件
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
