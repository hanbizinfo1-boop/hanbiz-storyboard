# -*- coding: utf-8 -*-
"""그리기 기본 도구 — 글꼴 · 줄바꿈 · 맞춰 자르기 · 빈 자리 판."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KIT = Path(__file__).resolve().parent.parent
FONT_DIR = KIT / "fonts" / "pretendard"
_WEIGHT = {"R": "Regular", "S": "SemiBold", "B": "Bold", "K": "Black"}

INK = (17, 19, 24)
GREY = (90, 94, 104)
LINE = (220, 222, 228)
RED = (206, 24, 30)
BLUE = (40, 90, 160)

# 컷 종류 — (표시 이름, 색)
KINDS = {
    "ai": ("AI 영상", (206, 24, 30)),
    "live": ("실촬영", (96, 102, 114)),
    "graphic": ("그래픽", (38, 110, 200)),
    "photo": ("사진·이미지", (30, 140, 90)),
}


@lru_cache(maxsize=None)
def font(weight="R", size=24, path=None):
    """묶어 둔 Pretendard(R 보통 · S 약간 굵게 · B 굵게 · K 가장 굵게). path 를 주면 그 글꼴 파일."""
    p = Path(path) if path else FONT_DIR / f"Pretendard-{_WEIGHT[weight]}.otf"
    return ImageFont.truetype(str(p), max(6, int(round(size))))


_D = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def tw(text, f):
    return _D.textlength(str(text), font=f)


def wrap(text, f, width):
    """띄어쓰기에서 줄을 바꾼다. 한 낱말이 폭보다 길면 글자에서 자른다."""
    out = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split(" "):
            trial = word if not cur else cur + " " + word
            if tw(trial, f) <= width:
                cur = trial
                continue
            if cur:
                out.append(cur)
            while tw(word, f) > width and len(word) > 1:
                n = len(word)
                while n > 1 and tw(word[:n], f) > width:
                    n -= 1
                out.append(word[:n])
                word = word[n:]
            cur = word
        out.append(cur)
    return out


def cover(im, w, h, fx=0.5, fy=0.5):
    """그림을 w×h 에 꽉 차게(넘치는 쪽은 잘라 냄). fx·fy = 남길 중심(0~1)."""
    w, h = int(w), int(h)
    k = max(w / im.width, h / im.height)
    nw, nh = max(w, int(round(im.width * k))), max(h, int(round(im.height * k)))
    im = im.resize((nw, nh), Image.LANCZOS)
    x0 = int(round((nw - w) * fx))
    y0 = int(round((nh - h) * fy))
    return im.crop((x0, y0, x0 + w, y0 + h))


def placeholder(w, h, title, text, color=(206, 24, 30), cy=0.5):
    """그림이 아직 없는 컷 — 무엇이 들어갈지 글로 적은 판."""
    w, h = int(w), int(h)
    im = Image.new("RGB", (w, h), (58, 62, 72))
    d = ImageDraw.Draw(im, "RGBA")
    step = max(28, w // 10)
    for x in range(0, w, step):
        d.line([(x, 0), (x, h)], fill=(255, 255, 255, 14), width=1)
    for y in range(0, h, step):
        d.line([(0, y), (w, y)], fill=(255, 255, 255, 14), width=1)
    d.rectangle([0, 0, w, max(4, h // 90)], fill=color + (255,))
    u = w / 540
    ft, fb = font("K", 44 * u), font("S", 24 * u)
    lines = wrap(text, fb, w * 0.82)[:7]
    lh = int(fb.size * 1.45)
    total = ft.size + 26 * u + lh * len(lines)
    y = max(h * 0.04, h * cy - total / 2)
    d.text((w / 2, y + ft.size / 2), title, font=ft, fill=(255, 255, 255, 255), anchor="mm")
    y += ft.size + 26 * u
    for ln in lines:
        d.text((w / 2, y + lh / 2), ln, font=fb, fill=(232, 234, 240, 255), anchor="mm")
        y += lh
    d.text((w / 2, h - 30 * u), "그림 없음 — 글로 적은 자리", font=font("R", 17 * u), fill=(255, 255, 255, 120), anchor="mm")
    return im


def vgrad(w, h, c0, c1):
    """위 c0 → 아래 c1 세로 그러데이션."""
    top = Image.new("RGB", (w, h), c0)
    bot = Image.new("RGB", (w, h), c1)
    mask = Image.linear_gradient("L").resize((w, h))
    return Image.composite(bot, top, mask).convert("RGBA")
