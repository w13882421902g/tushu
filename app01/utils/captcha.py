"""
图片验证码工具（功能 1）：后端动态生成验证码图片与字符串

答辩演示版：图片里只有 1 个大写字母，照着输入这 1 个字母即可通过（不区分大小写）。
字符集去掉了容易看错的 I / L / O，避免演示时认错。
"""
import os
import random
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# 依次尝试的字体：优先常规西文字体，其次中文字体，全部缺失时退回 Pillow 内置字体
FONT_CANDIDATES = [
    "C:\\Windows\\Fonts\\arial.ttf",
    "C:\\Windows\\Fonts\\Arial.ttf",
    "C:\\Windows\\Fonts\\segoeui.ttf",
    "C:\\Windows\\Fonts\\msyh.ttc",
    "C:\\Windows\\Fonts\\simsun.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

# 验证码字符集：1 个字母即可通过，所以去掉易混淆的 I / L / O
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ"

# 默认图片尺寸与字符数（1 位字母）
DEFAULT_WIDTH = 110
DEFAULT_HEIGHT = 40
DEFAULT_LENGTH = 1


def _load_font(size):
    """按候选列表加载字体，找不到任何一种就用 Pillow 默认字体，保证验证码永远能生成"""
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def check_code(width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT, char_length=DEFAULT_LENGTH,
               font_file=None, font_size=26):
    """生成验证码图片和验证码字符串（默认 1 个字母，居中放大）"""
    code = []
    img = Image.new(mode='RGB', size=(width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img, mode='RGB')

    def rnd_color():
        return (random.randint(0, 120), random.randint(10, 120), random.randint(40, 140))

    if font_file and os.path.exists(font_file):
        try:
            font = ImageFont.truetype(font_file, font_size)
        except OSError:
            font = _load_font(font_size)
    else:
        font = _load_font(font_size)

    for i in range(char_length):
        char = random.choice(CODE_CHARS)
        code.append(char)

        # 逐字符居中：先量出字形尺寸，再把字符摆到自己的格子中间
        bbox = (0, 0, font_size * 0.6, font_size)
        try:
            bbox = draw.textbbox((0, 0), char, font=font)
        except Exception:  # 老版本 Pillow 没有 textbbox
            pass
        char_w, char_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        slot = width / float(char_length)
        x = i * slot + (slot - char_w) / 2 - bbox[0]
        y = (height - char_h) / 2 - bbox[1] + random.randint(-2, 2)
        draw.text((x, y), char, font=font, fill=rnd_color())

    # 干扰点 / 干扰线：保留少量，既能看出是验证码，又不影响辨认
    for _ in range(90):
        draw.point([random.randint(0, width), random.randint(0, height)], fill=rnd_color())
    for _ in range(2):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        draw.line((x1, y1, x2, y2), fill=rnd_color(), width=1)

    img = img.filter(ImageFilter.EDGE_ENHANCE_MORE)
    return img, ''.join(code)


def captcha_image_stream():
    """生成验证码图片字节流和验证码字符串"""
    img, code_str = check_code()
    stream = BytesIO()
    img.save(stream, 'png')
    return stream.getvalue(), code_str