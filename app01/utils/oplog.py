"""
操作日志工具（扩展功能 6：记录谁在什么时间新增/修改/删除了哪条数据）

用法：
    write_log(request, "create", "图书", f"新增《{book.title}》ISBN={book.isbn}")

设计要点：写日志失败绝不影响主业务，异常静默吞掉并打印到控制台。
"""
from app01.models import OperationLog


def client_ip(request):
    """取真实客户端 IP（优先 X-Forwarded-For 第一段）"""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:48]
    return (request.META.get("REMOTE_ADDR") or "")[:48]


def write_log(request, action, target, detail="", user_name=None, user_id=None):
    """写一条操作日志；user_name/user_id 不传时从 request.current_user 取"""
    try:
        user = getattr(request, "current_user", None)
        name = user_name or (user.username if user else "匿名")
        uid = user_id if user_id is not None else (getattr(user, "id", None) if user else None)
        OperationLog.objects.create(
            user_name=str(name)[:32],
            user_id=uid,
            action=action,
            target=str(target)[:32],
            detail=str(detail)[:200],
            ip=client_ip(request),
        )
    except Exception as error:  # 日志失败不能影响业务
        print("[oplog] 写入失败:", error)
