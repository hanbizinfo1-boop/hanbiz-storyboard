# -*- coding: utf-8 -*-
"""PDF 쪽 만들기 — 표지(방향·정할 것·시간 막대·점검) → 한눈에 보기 → 인물 기준 → 컷별 쪽."""
from PIL import Image, ImageDraw

from . import check, draw, mock
from .draw import BLUE, GREY, INK, LINE, RED, font, tw, wrap

PW, PH = 1654, 2339            # A4 세로(200dpi)
MX = 80                        # 좌우 여백
TOP, BOTTOM = 200, PH - 90     # 본문 위·아래 끝
CW = PW - 2 * MX


def new_page(title, sub):
    pg = Image.new("RGB", (PW, PH), (255, 255, 255))
    d = ImageDraw.Draw(pg)
    d.text((MX, 70), title, font=_fit(title, "K", 54, CW), fill=INK, anchor="lm")
    d.text((MX, 128), sub, font=_fit(sub, "R", 26, CW), fill=GREY, anchor="lm")
    d.line([(MX, 160), (PW - MX, 160)], fill=RED, width=4)
    return pg


def _fit(text, weight, size, width):
    f = font(weight, size)
    while tw(text, f) > width and f.size > 14:
        f = font(weight, f.size - 2)
    return f


def para_height(text, f, width, gap=1.4):
    return int(len(wrap(text, f, width)) * f.size * gap)


def para(d, x, y, text, f, width, fill=INK, gap=1.4):
    lh = int(f.size * gap)
    for ln in wrap(text, f, width):
        d.text((x, y), ln, font=f, fill=fill)
        y += lh
    return y


def block(d, x, y, label, text, width, f=None, fill=(30, 32, 38), lab=RED):
    f = f or font("R", 23)
    if label:
        d.text((x, y), label, font=font("S", 21), fill=lab)
        y += 30
    return para(d, x, y, text, f, width, fill) + 10


def block_h(label, text, width, f=None):
    f = f or font("R", 23)
    return (30 if label else 0) + para_height(text, f, width) + 10


class Flow:
    """위에서 아래로 쌓다가 쪽이 차면 새 쪽을 연다."""

    def __init__(self, title, sub):
        self.title, self.sub, self.pages = title, sub, []
        self._open()

    def _open(self):
        n = len(self.pages)
        self.pg = new_page(self.title if n == 0 else f"{self.title} (이어서)", self.sub)
        self.d = ImageDraw.Draw(self.pg)
        self.pages.append(self.pg)
        self.y = TOP

    def need(self, h):
        if self.y + h > BOTTOM and self.y > TOP:
            self._open()

    def heading(self, text):
        self.need(90)
        self.y += 14
        self.d.text((MX, self.y), text, font=font("B", 30), fill=INK)
        self.y += 52

    def text(self, label, text, f=None, lab=RED, fill=(30, 32, 38)):
        self.need(block_h(label, text, CW, f))
        self.y = block(self.d, MX, self.y, label, text, CW, f, fill, lab)

    def image(self, im, gap=24):
        self.need(im.height + gap)
        self.pg.paste(im, (MX, self.y))
        self.y += im.height + gap


# ---------------------------------------------------------------- 표지 부품
def stat_tiles(board, items):
    c = check.cost(board)
    ai = [x for x in board["cuts"] if x["kind"] == "ai"]
    tiles = [("전체 길이", f"{board['duration']:g}초"), ("컷", f"{len(board['cuts'])}개"),
             ("AI 영상", f"{len(ai)}컷 · {c['sec']:g}초 생성" if ai else "없음"),
             ("예상 비용", (f"약 {c['total']:,.0f} {c['unit']}" if c["total"] is not None else "초당 값 미입력") if ai else "유료 생성 없음"),
             ("자동 점검", "오류 %d · 주의 %d" % (sum(1 for i in items if i[0] == "오류"), sum(1 for i in items if i[0] == "주의")))]
    gap = 18
    w = (CW - gap * (len(tiles) - 1)) // len(tiles)
    im = Image.new("RGB", (CW, 132), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for i, (k, v) in enumerate(tiles):
        x = i * (w + gap)
        d.rounded_rectangle([x, 0, x + w, 130], radius=14, fill=(244, 245, 248))
        d.text((x + 22, 34), k, font=font("S", 21), fill=GREY, anchor="lm")
        d.text((x + 22, 86), v, font=_fit(v, "B", 32, w - 44), fill=INK, anchor="lm")
    return im


def timebar(board):
    im = Image.new("RGB", (CW, 150), (255, 255, 255))
    d = ImageDraw.Draw(im)
    L = board["duration"]
    for c in board["cuts"]:
        a, e = CW * c["t0"] / L, CW * c["t1"] / L
        d.rectangle([a + 2, 0, e - 2, 70], fill=draw.KINDS[c["kind"]][1])
        f = font("S", 22)
        if tw(c["id"], f) < e - a - 10:
            d.text(((a + e) / 2, 35), c["id"], font=f, fill=(255, 255, 255), anchor="mm")
        if e - a > 46:
            d.text((a + 2, 80), f"{c['t0']:.1f}", font=font("R", 18), fill=GREY)
    x = 0
    used = {c["kind"] for c in board["cuts"]}
    for k, (name, col) in draw.KINDS.items():
        if k in used:
            d.rectangle([x, 118, x + 22, 140], fill=col)
            d.text((x + 32, 129), name, font=font("R", 20), fill=INK, anchor="lm")
            x += 52 + tw(name, font("R", 20))
    d.text((CW, 129), f"끝 {L:g}초", font=font("R", 20), fill=GREY, anchor="rm")
    return im


def cover_pages(board, items):
    fl = Flow(board["title"], board["subtitle"])
    fl.image(stat_tiles(board, items))
    fl.image(timebar(board), gap=10)
    if board["brief"]:
        fl.heading("방향")
        for k, v in board["brief"]:
            fl.text(k, v)
    if board["decide"]:
        fl.heading("정할 것 — 여기만 답해 주시면 됩니다")
        for i, q in enumerate(board["decide"], 1):
            fl.text("", f"{i}. {q}", font("S", 24))
    c = check.cost(board)
    if c["cuts"]:
        fl.heading("유료 생성 계획")
        vm = board["video_model"]
        line = f"{vm['name']} · AI 컷 {c['cuts']}개 · 합계 {c['sec']:g}초"
        if c["total"] is not None:
            line += f" × 초당 {board['cost']['per_sec']:g} = 약 {c['total']:,.0f} {c['unit']}"
        fl.text("", line + " — 컷당 한 번만 발주하고, 발주 전에 실제 금액을 다시 확인합니다.")
        if board["cost"].get("note"):
            fl.text("", str(board["cost"]["note"]), fill=GREY)
    if items:
        fl.heading("자동 점검")
        col = {"오류": RED, "주의": (190, 110, 0), "알림": BLUE}
        for lv, cid, msg in check.grouped(items):
            fl.text("", f"[{lv}] {cid + ' — ' if cid else ''}{msg}", font("R", 21), fill=col[lv])
    return fl.pages


# ---------------------------------------------------------------- 한눈에 보기 · 인물
def sheet_pages(board, mocks):
    cols, gap = 5, 24
    w = (CW - gap * (cols - 1)) // cols
    h = int(w * mocks[0].height / mocks[0].width)
    rowh = h + 64
    per = max(1, (BOTTOM - TOP) // rowh) * cols
    pages = []
    for i in range(0, len(mocks), per):
        pg = new_page("한눈에 보기", "컷 순서대로 «다 나온 모습» — 흐름과 겹치는 그림이 없는지 먼저 봅니다")
        d = ImageDraw.Draw(pg)
        for k, (c, m) in enumerate(zip(board["cuts"][i:i + per], mocks[i:i + per])):
            x = MX + (k % cols) * (w + gap)
            y = TOP + (k // cols) * rowh
            pg.paste(m.resize((w, h), Image.LANCZOS), (x, y))
            d.rectangle([x, y, x + w, y + h], outline=LINE, width=1)
            d.rectangle([x, y + h + 10, x + 10, y + h + 34], fill=draw.KINDS[c["kind"]][1])
            d.text((x + 20, y + h + 22), f"{c['id']}  {c['t0']:.1f}~{c['t1']:.1f}초", font=font("S", 20), fill=INK, anchor="lm")
        pages.append(pg)
    return pages


def cast_pages(board):
    if not board["cast"]:
        return []
    pages, cols, gap = [], 2, 54
    w = (CW - gap) // cols
    for i in range(0, len(board["cast"]), cols):
        pg = new_page("인물 기준", "먼저 만든 기준 그림 — 컷마다 이 그림을 참고로 물리고, 고정 서술문을 모든 컷 프롬프트에 그대로 넣어 같은 사람으로 유지합니다")
        d = ImageDraw.Draw(pg)
        for k, c in enumerate(board["cast"][i:i + cols]):
            x = MX + k * (w + gap)
            if c["_image"]:
                im = Image.open(c["_image"]).convert("RGB")
                ih = min(1100, int(w * im.height / im.width))
                im = draw.cover(im, w, ih)
            else:
                im = draw.placeholder(w, int(w * 0.75), c["name"], "기준 그림이 아직 없습니다", BLUE)
            pg.paste(im, (x, TOP))
            y = TOP + im.height + 24
            d.text((x, y), f"{c['name']}  ({c['id']})", font=font("K", 32), fill=INK)
            block(d, x, y + 54, "고정 서술문", c["desc"] or "(생김새·옷·색을 영어 문장으로 적어 주세요)", w, font("R", 22), (60, 64, 74), BLUE)
        pages.append(pg)
    return pages


# ---------------------------------------------------------------- 컷별 쪽
FIELDS = [("voice", "말", RED, "R", 23), ("caption", "자막", RED, "R", 22), ("screen", "화면", RED, "S", 23), ("overlay", "얹을 것", RED, "R", 22),
          ("sfx", "효과음", RED, "R", 22), ("source", "소스", RED, "R", 21), ("image_prompt", "이미지 프롬프트", BLUE, "R", 19),
          ("motion", "모션 지시", BLUE, "R", 19), ("note", "메모", (190, 110, 0), "R", 21)]


def cut_row(board, cut, m, mock_h, warn):
    """컷 한 줄 — 왼쪽 완성 모습, 오른쪽 표."""
    mw = int(mock_h * m.width / m.height)
    tx = mw + 40
    twid = CW - tx
    name, col = draw.KINDS[cut["kind"]]
    news = board["layout"] == "news"
    blocks = [(lab, cut[k].replace("*", "") if k == "caption" else cut[k], c, font(w, s)) for k, lab, c, w, s in FIELDS if cut[k]]
    if cut["cast"]:
        nm = {c["id"]: c["name"] for c in board["cast"]}
        blocks.insert(3 if len(blocks) > 3 else len(blocks), ("나오는 인물", " · ".join(nm.get(x, x) for x in cut["cast"]), RED, font("R", 22)))
    for lv, msg in warn:
        blocks.append((f"자동 점검 · {lv}", msg, RED if lv == "오류" else (190, 110, 0), font("R", 20)))
    src = None
    if news and cut.get("_image") or (news and cut.get("_video")):
        s = mock.source(cut)
        if s is not None and s.width > s.height:               # 가로 원본만 따로 보여 준다(세로는 왼쪽 그림과 같다)
            sh = min(int(twid * s.height / s.width), int(mock_h * 0.42))
            src = draw.cover(s, int(sh * s.width / s.height), sh)
    th = 58 + (src.height + 18 if src else 0) + sum(block_h(lab, t, twid, f) for lab, t, _, f in blocks)
    h = max(mock_h, th)
    im = Image.new("RGB", (CW, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    im.paste(m.resize((mw, mock_h), Image.LANCZOS), (0, 0))
    d.rectangle([0, 0, mw - 1, mock_h - 1], outline=LINE, width=1)
    # 머리줄: 번호 판 + 종류 + 시각
    f_id = font("K", 26)
    cw_ = tw(cut["id"], f_id) + 28
    d.rounded_rectangle([tx, 0, tx + cw_, 42], radius=8, fill=col)
    d.text((tx + cw_ / 2, 21), cut["id"], font=f_id, fill=(255, 255, 255), anchor="mm")
    head = f"{cut['t0']:.2f} ~ {cut['t1']:.2f}초  ({cut['dur']:.2f}초)  ·  {name}"
    if cut["kind"] == "ai":
        head += f" {cut['gen']:g}초 생성"
    d.text((tx + cw_ + 16, 21), head, font=_fit(head, "B", 25, twid - cw_ - 16), fill=INK, anchor="lm")
    y = 58
    if src:
        im.paste(src, (tx, y))
        y += src.height + 18
    for lab, t, c, f in blocks:
        y = block(d, tx, y, lab, t, twid, f, (30, 32, 38) if c != BLUE else (60, 64, 74), c)
    return im


def cut_pages(board, mocks, items):
    per = max(1, min(4, board["per_page"]))
    mock_h = {1: 1500, 2: 960, 3: 640, 4: 470}[per]
    by = {}
    for lv, cid, msg in items:
        if cid and lv != "알림":
            by.setdefault(cid, []).append((lv, msg))
    rows = [cut_row(board, c, m, mock_h, by.get(c["id"], [])) for c, m in zip(board["cuts"], mocks)]
    pages, cur, y = [], [], TOP
    for r in rows:
        if cur and y + r.height > BOTTOM:
            pages.append(cur)
            cur, y = [], TOP
        cur.append((r, y))
        y += r.height + 46
    if cur:
        pages.append(cur)
    out = []
    sub = "왼쪽 = 그 순간 화면에 다 나온 모습 · 오른쪽 = 말 · 자막 · 화면에서 일어나는 일"
    for i, grp in enumerate(pages, 1):
        pg = new_page(f"컷별 — {i}/{len(pages)}", sub)
        d = ImageDraw.Draw(pg)
        for r, y in grp:
            pg.paste(r, (MX, y))
            d.line([(MX, y + r.height + 23), (PW - MX, y + r.height + 23)], fill=LINE, width=2)
        out.append(pg)
    return out


def build(board, mocks, items):
    pages = cover_pages(board, items) + sheet_pages(board, mocks) + cast_pages(board) + cut_pages(board, mocks, items)
    d = None
    for n, pg in enumerate(pages, 1):
        d = ImageDraw.Draw(pg)
        d.text((PW - MX, PH - 50), f"{n} / {len(pages)}", font=font("R", 20), fill=GREY, anchor="rm")
        d.text((MX, PH - 50), board["title"], font=font("R", 20), fill=GREY, anchor="lm")
    return pages
