"""
认证相关视图：登录、注销、验证码、首页看板（功能 1 + 扩展：首页数据看板）
"""
from datetime import date

from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import redirect, render

from app01.models import User, Category, Book, BorrowRecord
from app01.utils.captcha import captcha_image_stream
from app01.utils.oplog import write_log
from app01.utils.scope import scope_borrows, scope_of


def image_code(request):
    """生成验证码图片（可点击刷新）"""
    image_bytes, code_str = captcha_image_stream()
    request.session["image_code"] = code_str
    return HttpResponse(image_bytes, content_type="image/png")


def login(request):
    """用户名 + 密码 + 图片验证码登录"""
    if request.method == "GET":
        return render(request, "app01/login.html")

    username = request.POST.get("username", "").strip()
    password = request.POST.get("password", "")
    # 验证码只有 1 个字母：去掉空格、统一大写后比对，输入正确即通过
    input_code = request.POST.get("img_code", "").replace(" ", "").upper()
    session_code = request.session.get("image_code", "")

    # 验证码一次性使用：校验后无论成败都清除，防止旧码被重复尝试
    if "image_code" in request.session:
        del request.session["image_code"]

    if not session_code or input_code != session_code.upper():
        return render(request, "app01/login.html",
                      {"error": "验证码错误，请输入图中的 1 个字母"})

    user = User.objects.filter(username=username).first()
    if not user:
        write_log(request, "login", "账号", "登录失败：用户名不存在", user_name=username or "匿名")
        return render(request, "app01/login.html", {"error": "用户名不存在"})

    if not user.check_password(password):
        write_log(request, "login", "账号", "登录失败：密码错误", user_name=username, user_id=user.id)
        return render(request, "app01/login.html", {"error": "密码错误"})

    if not user.is_active:
        write_log(request, "login", "账号", "登录失败：账号已停用", user_name=username, user_id=user.id)
        return render(request, "app01/login.html", {"error": "该账号已停用，请联系管理员"})

    request.session["user_id"] = user.id
    request.session["user_name"] = user.username
    write_log(request, "login", "账号", "登录成功", user_name=user.username, user_id=user.id)
    return redirect("/home/")


def logout(request):
    """注销登录，清空会话"""
    request.session.flush()
    return redirect("/login/")


def home(request):
    """首页数据看板：汇总图书、分类、借阅等关键指标"""
    user = request.current_user
    book_total = Book.objects.count()
    category_total = Category.objects.count()
    borrow_total = scope_borrows(user).count()
    borrowing = scope_borrows(user).filter(status=1).count()

    # 库存总数与馆藏价值（来自数据库真实聚合）
    stock_total = Book.objects.aggregate(s=Sum("stock"))["s"] or 0
    value_total = Book.objects.aggregate(v=Sum("price"))["v"] or 0

    # 看板补充指标：今日借阅、逾期未还、可借册数
    today_borrow = scope_borrows(user).filter(borrow_date=date.today()).count()
    overdue = scope_borrows(user).filter(status=3).count()
    available_stock = Book.objects.filter(stock__gt=0).count()

    # 最新借阅记录（管理员看最近 6 条，读者看自己最近 6 条）
    recent_borrows = scope_borrows(user).select_related("book", "borrower")[:6]

    # 各分类图书数量（看板侧边用）
    category_stats = (
        Category.objects.annotate(count=Count("book"))
        .values("name", "count")
        .order_by("-count")[:6]
    )

    return render(request, "app01/home.html", {
        "book_total": book_total,
        "category_total": category_total,
        "borrow_total": borrow_total,
        "borrowing": borrowing,
        "stock_total": stock_total,
        "value_total": round(float(value_total), 2),
        "today_borrow": today_borrow,
        "overdue": overdue,
        "available_stock": available_stock,
        "recent_borrows": recent_borrows,
        "category_stats": category_stats,
        "scope": scope_of(user),
    })
