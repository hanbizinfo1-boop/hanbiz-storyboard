# -*- coding: utf-8 -*-
"""컷의 «다 나온 모습» 정지 화면 — 바탕 그림 + 틀 + 자막을 층으로 만들고 합친다.

층을 나눠 두는 이유: PDF 는 합친 그림을 쓰고, 애니매틱은 바탕만 천천히 움직이고 틀·자막은 가만히 둔다.
"""
import io
import os
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from . import draw
from .draw import font, tw

MW = 540                       # 미리보기 폭(px). 높이는 화면 비율대로


def msize(board):
    w, h = board["size"]
    return MW, int(round(MW * h / w))


# ---------------------------------------------------------------- 바탕 그림
def grab(video, t):
    """영상의 t 초 프레임 한 장(ffmpeg)."""
    try:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-map", "0:v:0", "-frames:v", "1",
                              "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
        return Image.open(io.BytesIO(raw)).convert("RGB")
    except (OSError, subprocess.CalledProcessError, Image.UnidentifiedImageError):
        return None


def source(cut):
    """컷의 바탕 그림(RGB) — 그림 파일 → 영상 프레임 → 없으면 None."""
    if cut.get("_image"):
        return Image.open(cut["_image"]).convert("RGB")
    if cut.get("_video") and Path(cut["_video"]).exists():
        return grab(cut["_video"], cut["at"])
    return None


# ---------------------------------------------------------------- 자막(강조 *낱말*)
def tokens(text):
    """«*5억* 탕감» → [(낱말, 강조?, 앞에 띄어쓰기?)]."""
    toks, hl, buf, space = [], False, "", False

    def push():
        nonlocal buf, space
        if buf:
            toks.append((buf, hl, space))
            space = False
        buf = ""

    for ch in text:
        if ch == "*":
            push()
            hl = not hl
        elif ch == " ":
            push()
            space = True
        else:
            buf += ch
    push()
    return toks


def layout_lines(text, f, width):
    """낱말을 폭에 맞춰 줄로 나눈다. 글에 줄바꿈(\\n)이 있으면 그대로 따른다."""
    sp = tw(" ", f)
    lines = []
    for para in text.split("\n"):
        cur, cw = [], 0.0
        for word, hl, space in tokens(para):
            w = tw(word, f)
            add = w + (sp if (space and cur) else 0)
            if cur and space and cw + add > width:
                lines.append((cur, cw))
                cur, cw, add = [], 0.0, w
            cur.append((word, hl, space and bool(cur)))
            cw += add
        if cur:
            lines.append((cur, cw))
    return lines


def balanced(text, f, width):
    """두 줄이 되면 길이가 비슷하게 나눈다(한 줄에 낱말 하나만 남는 모양을 피함)."""
    lines = layout_lines(text, f, width)
    if len(lines) != 2 or "\n" in text:
        return lines
    best = lines
    lo = max(lines[0][1], lines[1][1])
    w = width
    for _ in range(12):
        w *= 0.93
        trial = layout_lines(text, f, w)
        if len(trial) != 2:
            break
        m = max(trial[0][1], trial[1][1])
        if m < lo:
            best, lo = trial, m
    return best


def caption_layer(board, text, cy=None, speaker=None, win=None):
    """자막 층(RGBA, 미리보기 크기)과 자막 상자 (x0, y0, x1, y1). 글이 없으면 (None, None)."""
    w, h = msize(board)
    cap = board["caption"]
    text = (text or "").strip()
    if not text or cap["style"] == "none":
        return None, None
    s = w / board["size"][0]
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    side = board["safe_zone"][2] * w
    if board["layout"] == "news":
        return _news_caption(board, lay, d, text, speaker, win)
    size = cap["size"] * s
    f = font("K", size, cap.get("font"))
    lines = balanced(text, f, w - 2 * max(side, 0.06 * w))
    lh = size * 1.22
    cy = (cap["y"] if cy is None else cy) * h
    total = lh * len(lines)
    y = cy - total / 2 + lh / 2
    col, hi = tuple(cap["color"]), tuple(cap["highlight"])
    sp = tw(" ", f)
    maxw = max(lw for _, lw in lines)
    box = (w / 2 - maxw / 2, cy - total / 2, w / 2 + maxw / 2, cy + total / 2)
    if cap["style"] == "bar":
        px, py = size * 0.42, size * 0.24
        d.rounded_rectangle([box[0] - px, box[1] - py, box[2] + px, box[3] + py], radius=size * 0.2, fill=(52, 52, 56, 255))
        box = (box[0] - px, box[1] - py, box[2] + px, box[3] + py)
        stroke = 0
    else:
        stroke = max(2, int(round(size * 0.11)))
        box = (box[0] - stroke, box[1] - stroke, box[2] + stroke, box[3] + stroke)
    for toks, lw in lines:
        x = w / 2 - lw / 2
        for word, hl, space in toks:
            if space:
                x += sp
            d.text((x, y), word, font=f, fill=(hi if hl else col) + (255,), anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
            x += tw(word, f)
        y += lh
    return lay, box


# ---------------------------------------------------------------- 뉴스 틀
THEMES = {
    "dark": dict(bg0=(16, 18, 24), bg1=(34, 38, 48), line=(255, 255, 255), key=(255, 212, 56), accent=(214, 32, 39), h1=(255, 255, 255), logo=(255, 255, 255)),
    "light": dict(bg0=(246, 246, 248), bg1=(229, 231, 236), line=(20, 22, 28), key=(206, 24, 30), accent=(206, 24, 30), h1=(17, 19, 24), logo=(17, 19, 24)),
}


def news_geom(board):
    """뉴스 틀 자리(미리보기 px) — 900×1600 에서 통과한 배치를 화면 크기에 맞춰 줄인다."""
    w, h = msize(board)
    u = w / 900
    a, b = (float(x) for x in str(board["news"]["window"]).replace("x", ":").split(":"))
    wh = 900 * b / a
    top = 452
    bar = (54, top + wh + 10, 846, top + wh + 110)
    return dict(u=u, win=tuple(int(round(v * u)) for v in (0, top, 900, top + wh)), bar=tuple(v * u for v in bar),
                h1=262 * u, h2=361 * u, logo=max(1450, bar[3] + 150) * u)


def _fit(text, weight, size, width):
    f = font(weight, size)
    while tw(text, f) > width and f.size > 12:
        f = font(weight, f.size - 2)
    return f


@lru_cache(maxsize=8)
def _news_frame(key):
    w, h, u, win, h1y, h2y, logoy, head1, head2, theme, logo, accent = key
    th = dict(THEMES[theme])
    if accent:
        th["accent"] = accent
    can = draw.vgrad(w, h, th["bg0"], th["bg1"])
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([-200 * u, -340 * u, 1100 * u, 240 * u], fill=th["accent"] + (55,))
    can.alpha_composite(glow.filter(ImageFilter.GaussianBlur(150 * u)))
    lines = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lines)
    for k in range(-6, 14):
        dl.line([(k * 90 * u, 0), ((k * 90 + 420) * u, h)], fill=th["line"] + (8,), width=max(1, int(2 * u)))
    can.alpha_composite(lines)
    d = ImageDraw.Draw(can)
    m = 54 * u
    d.text((w / 2, h1y), head1, font=_fit(head1, "B", 66 * u, w - 2 * m), fill=th["h1"] + (255,), anchor="mm")
    d.text((w / 2, h2y), head2, font=_fit(head2, "K", 82 * u, w - 2 * m), fill=th["key"] + (255,), anchor="mm")
    if logo:
        lg = _logo(logo, th, 1.3 * u)
        can.alpha_composite(lg, (int(w / 2 - lg.width / 2), int(logoy - lg.height / 2)))
    can.paste((0, 0, 0, 0), win)
    return can


def _logo(text, th, s):
    """로고 — 첫 낱말은 기울인 강조색 판 안에, 나머지는 옆에. (실제 방송사 모양을 흉내 내지 않는다)"""
    parts = text.split(" ", 1)
    a, b = parts[0], (parts[1] if len(parts) > 1 else "")
    f1, f2 = font("K", 46 * s), font("K", 40 * s)
    bw, bh = int(tw(a, f1) + 30 * s), int(58 * s)
    out = Image.new("RGBA", (int(bw + (tw(b, f2) + 24 * s if b else 0)) + 2, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    sk = int(10 * s)
    d.polygon([(sk, 0), (bw, 0), (bw - sk, bh), (0, bh)], fill=th["accent"] + (255,))
    d.text((bw / 2, bh / 2 + s), a, font=f1, fill=(255, 255, 255, 255), anchor="mm")
    if b:
        d.text((bw + 12 * s, bh / 2 + s), b, font=f2, fill=th["logo"] + (255,), anchor="lm")
    return out


def _news_caption(board, lay, d, text, speaker, g):
    """뉴스 자막 — 내레이션은 영상 바로 아래 남색 판 / 말하는 사람이 있으면 영상 안 아래 흰 판 + 이름 꼬리표."""
    g = g or news_geom(board)
    u = g["u"]
    th = THEMES[board["news"]["theme"]]
    accent = tuple(board["news"]["accent"]) if board["news"].get("accent") else th["accent"]
    x0, x1 = g["bar"][0], g["bar"][2]
    text = text.replace("*", "")
    f = font("B", (36 if speaker else 38) * u)
    inner = x1 - x0 - 52 * u
    lines = balanced(text, f, inner)[:2]
    widest = max(lw for _, lw in lines)
    if widest > inner:
        f = font("B", f.size * inner / widest)
        lines = balanced(text, f, inner)[:2]
    lh = 46 * u
    w = lay.width
    if speaker:
        ph = 24 * u + lh * len(lines)
        y1 = g["win"][3] - 22 * u
        y0 = y1 - ph
        d.rectangle([x0, y0, x1, y1], fill=(246, 247, 250, 228))
        fill = (16, 30, 66, 255)
        ft = font("B", 24 * u)
        tag = tw(speaker, ft)
        d.rectangle([x0, y0 - 34 * u, x0 + tag + 28 * u, y0], fill=accent + (255,))
        d.text((x0 + 14 * u, y0 - 17 * u), speaker, font=ft, fill=(255, 255, 255, 255), anchor="lm")
        box = (x0, y0 - 34 * u, x1, y1)
    else:
        y0, y1 = g["bar"][1], g["bar"][3]
        d.rectangle([x0, y0, x1, y1], fill=(18, 32, 70, 215))
        fill = (255, 255, 255, 255)
        box = (x0, y0, x1, y1)
    cy = (y0 + y1) / 2 - (len(lines) - 1) * lh / 2 + u
    for toks, lw in lines:
        d.text((w / 2, cy), " ".join(t[0] for t in toks), font=f, fill=fill, anchor="mm")
        cy += lh
    return lay, box


# ---------------------------------------------------------------- 얼굴(선택 기능)
def faces(im):
    """얼굴 상자 목록 [(x0, y0, x1, y1)] — opencv 가 깔려 있을 때만. 없으면 빈 목록."""
    try:
        os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")
        import cv2
        import numpy as np
    except ImportError:
        return []
    a = np.array(im.convert("RGB"))[:, :, ::-1].copy()
    model = draw.KIT / "models" / "face_detection_yunet_2023mar.onnx"
    out = []
    if model.exists():
        try:                                                   # 한글 경로에서도 열리게 파일을 바이트로 읽어 넘긴다
            det = cv2.FaceDetectorYN.create("onnx", np.fromfile(str(model), dtype=np.uint8), np.array([], np.uint8),
                                            (a.shape[1], a.shape[0]), 0.7)
            _, res = det.detect(a)
            for r in (res if res is not None else []):
                x, y, fw, fh = r[:4]
                out.append((float(x), float(y), float(x + fw), float(y + fh)))
            return out
        except cv2.error:
            pass
    try:                                                       # 모델이 없으면 OpenCV 기본 검출기(판에 따라 없을 수 있다 → 그러면 얼굴 기능만 쉰다)
        xml = Path(getattr(cv2, "data", None).haarcascades) / "haarcascade_frontalface_default.xml"
        if not xml.exists():
            return []
        casc = cv2.CascadeClassifier(str(xml))
        if casc.empty():
            return []
        grey = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
        m = max(40, a.shape[1] // 8)
        for (x, y, fw, fh) in casc.detectMultiScale(grey, 1.1, 6, minSize=(m, m)):
            out.append((float(x), float(y), float(x + fw), float(y + fh * 1.08)))      # 이 검출기의 상자는 턱 위에서 끝난다
    except (cv2.error, AttributeError):
        return []
    return out


# ---------------------------------------------------------------- 층 만들기 · 합치기
def layers(board, cut, text=None, guide=None):
    """컷 하나의 층: base(바탕 그림, 자리 크기) · rect(자리) · frame(틀, 없으면 None) · cap(자막) · cap_box · face."""
    w, h = msize(board)
    src = source(cut)
    out = dict(size=(w, h), frame=None, face=None, has_image=src is not None)
    kind_name, kind_col = draw.KINDS[cut["kind"]]
    g = None
    if board["layout"] == "news":
        g = news_geom(board)
        n = board["news"]
        rect = g["win"]
        out["frame"] = _news_frame((w, h, g["u"], rect, g["h1"], g["h2"], g["logo"], n["head1"], n["head2"], n["theme"], n["logo"],
                                    tuple(n["accent"]) if n.get("accent") else None))
    else:
        rect = (0, 0, w, h)
    rw, rh = rect[2] - rect[0], rect[3] - rect[1]
    if src is None:
        base = draw.placeholder(rw, rh, f"{cut['id']} · {kind_name}", cut["screen"] or cut["voice"] or "(화면 설명을 적어 주세요)", kind_col,
                                cy=0.5 if board["layout"] == "news" else 0.28)
    else:
        base = draw.cover(src, rw, rh, *cut["focus"])
    out["base"], out["rect"] = base, rect
    cy = cut.get("caption_y")
    if src is not None and board["layout"] == "full":
        fs = faces(base)
        if fs:
            out["face"] = max(fs, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
    if isinstance(cy, str):
        if cy in ("chin", "턱아래") and out["face"]:
            cy = min(0.9, (out["face"][3] + board["caption"]["size"] * (w / board["size"][0]) * 1.0) / h)
        else:
            cy = None
    if text is None:
        text = cut["caption"].split(" / ")[0] if cut["caption"] and not cut["caption"].startswith("(") else ""
    out["cap"], out["cap_box"] = caption_layer(board, text, cy, cut["speaker"] or None, g)
    out["guide"] = board["show_safe"] if guide is None else guide
    return out


def safe_box(board):
    w, h = msize(board)
    t, b, s = board["safe_zone"]
    return (s * w, t * h, w - s * w, h - b * h)


def compose(board, L):
    """층을 합쳐 정지 화면 한 장(RGB)."""
    w, h = L["size"]
    can = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    can.paste(L["base"], (L["rect"][0], L["rect"][1]))
    if L["frame"] is not None:
        can.alpha_composite(L["frame"])
    if L["cap"] is not None:
        can.alpha_composite(L["cap"])
    if L.get("guide") and any(board["safe_zone"]):
        x0, y0, x1, y1 = safe_box(board)
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ds = ImageDraw.Draw(shade)
        for box in ((0, 0, w, y0), (0, y1, w, h), (0, y0, x0, y1), (x1, y0, w, y1)):
            ds.rectangle(box, fill=(255, 60, 60, 46))
        ds.rectangle([x0, y0, x1, y1], outline=(255, 80, 80, 230), width=2)
        ds.text((x0 + 8, y0 + 6), "글자·그래픽은 이 안에", font=font("S", 15), fill=(255, 255, 255, 235))
        can.alpha_composite(shade)
    return can.convert("RGB")


def mock(board, cut, text=None, guide=None):
    return compose(board, layers(board, cut, text, guide))
