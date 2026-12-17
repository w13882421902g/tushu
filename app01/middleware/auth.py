"""
登录认证中间件（功能 1）

- 未登录访问受保护页面，强制跳转登录页；
- 登录页、验证码接口加入白名单；静态资源、上传媒体前缀放行；
- 登录后把当前用户挂到 request.current_user 上供视图/模板使用。
"""
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin

from app01.models import User


class AuthMiddleware(MiddlewareMixin):
    WHITE_LIST = ["/login/", "/image/code/"]
    WHITE_PREFIX = ["/static/", "/media/"]

    def process_request(self, request):
        if request.path_info in self.WHITE_LIST:
            return None
        for prefix in self.WHITE_PREFIX:
            if request.path_info.startswith(prefix):
                return None

        user_id = request.session.get("user_id")
        if user_id:
            user = User.objects.filter(id=user_id).first()
            if user and user.is_active:
                request.current_user = user
                return None
            request.session.flush()
            return redirect("/login/")

        return redirect("/login/")
