"""
上传相关公共工具（功能 8：图片格式/体积校验、落盘）
"""
import os
import uuid

from django.conf import settings

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}
MAX_UPLOAD_SIZE = 5 * 1024 * 1024  # 5MB


class UploadError(Exception):
    """上传校验失败：视图转页面提示，Form 转 ValidationError"""


def validate_image(file_object):
    """校验非空、扩展名白名单、体积上限；通过则原样返回"""
    if not file_object:
        raise UploadError("请选择要上传的图片")
    ext = os.path.splitext(file_object.name)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise UploadError("只支持 jpg / png / gif / webp / bmp 格式")
    if file_object.size > MAX_UPLOAD_SIZE:
        raise UploadError("图片不能超过 5MB")
    return file_object


def media_dir(*parts):
    path = os.path.join(settings.MEDIA_ROOT, *parts)
    os.makedirs(path, exist_ok=True)
    return path


def new_filename(original_name):
    ext = os.path.splitext(original_name)[1].lower()
    return f"{uuid.uuid4().hex}{ext}"
