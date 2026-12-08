# -*- coding: utf-8 -*-
"""보드 파일(board.yaml / .json) 읽기 — 한글 키를 받아 주고, 시각·그림 경로를 채운다."""
import json
import re
from pathlib import Path

# 한글 키 → 안에서 쓰는 이름 (둘 다 쓸 수 있다)
TOP = {
    "제목": "title", "부제": "subtitle", "크기": "size", "틀": "layout", "컷": "cuts", "인물": "cast",
    "방향": "brief", "정할것": "decide", "화풍": "style", "비용": "cost", "목소리": "audio", "자막": "caption",
    "뉴스": "news", "안전영역": "safe_zone", "안전영역표시": "show_safe", "그림폴더": "images_dir",
    "쪽당컷": "per_page", "영상모델": "video_model", "금지": "avoid",
}
CUT = {
    "번호": "id", "길이": "dur", "시작": "t0", "끝": "t1", "종류": "kind", "말": "voice", "자막": "caption",
    "화면": "screen", "얹을것": "overlay", "효과음": "sfx", "그림": "image", "영상": "video", "시각": "at",
    "인물": "cast", "이미지프롬프트": "image_prompt", "모션": "motion", "생성초": "gen", "메모": "note",
    "소스": "source", "말하는사람": "speaker", "자막위치": "caption_y", "중심": "focus", "자막시각": "captions",
}
KIND = {"ai영상": "ai", "ai": "ai", "실촬영": "live", "촬영": "live", "live": "live", "그래픽": "graphic",
        "모션그래픽": "graphic", "graphic": "graphic", "사진": "photo", "이미지": "photo", "photo": "photo"}
SAFE = {"meta": (0.14, 0.35, 0.06), "none": (0.0, 0.0, 0.0)}      # 위 · 아래 · 좌우 (화면 비율)
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


class SpecError(Exception):
    pass


def _rename(d, table):
    return {table.get(str(k).replace(" ", ""), k): v for k, v in d.items()}


def syllables(text):
    """읽는 길이 어림 — 한글 음절 1 · 숫자 1 · 영어 낱말 2."""
    text = re.sub(r"\*", "", str(text or ""))
    n = len(re.findall(r"[가-힣]", text)) + len(re.findall(r"\d", text))
    return n + 2 * len(re.findall(r"[A-Za-z]+", text))


def load(path):
    path = Path(path).resolve()
    if path.is_dir():
        for name in ("board.yaml", "board.yml", "board.json", "보드.yaml"):
            if (path / name).exists():
                path = path / name
                break
        else:
            raise SpecError(f"보드 파일이 없습니다: {path} 안에 board.yaml 을 만들어 주세요 (python sb.py new …)")
    if not path.exists():
        raise SpecError(f"보드 파일이 없습니다: {path}")
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        raw = json.loads(text)
    else:
        try:
            import yaml
        except ImportError:
            raise SpecError("YAML 을 읽으려면 pyyaml 이 필요합니다:  pip install pyyaml")
        try:
            raw = yaml.safe_load(text)
        except yaml.YAMLError as e:
            raise SpecError(f"보드 파일 문법 오류 — {e}\n  (글에 : 이나 # 이 들어가면 그 줄을 따옴표로 감싸 주세요)")
    if not isinstance(raw, dict):
        raise SpecError("보드 파일 맨 위는 «제목: …» 같은 항목 목록이어야 합니다")
    return normalize(_rename(raw, TOP), path)


def normalize(b, path):
    root = path.parent
    b["_path"], b["_root"] = path, root
    b.setdefault("title", path.parent.name + " 스토리보드")
    b.setdefault("subtitle", "")
    size = b.get("size") or [1080, 1920]
    if isinstance(size, str):
        size = [int(x) for x in re.findall(r"\d+", size)]
    b["size"] = [int(size[0]), int(size[1])]
    b["layout"] = {"전체": "full", "뉴스": "news"}.get(str(b.get("layout", "full")), str(b.get("layout", "full")))
    if b["layout"] not in ("full", "news"):
        raise SpecError(f"틀(layout)은 full(전체 화면) 또는 news(뉴스 틀) 입니다 — 받은 값: {b['layout']}")
    sz = b.get("safe_zone", "meta")
    if isinstance(sz, str):
        if sz not in SAFE:
            raise SpecError("안전영역(safe_zone)은 meta · none 또는 [위, 아래, 좌우] 비율입니다")
        sz = SAFE[sz]
    b["safe_zone"] = tuple(float(x) for x in sz)
    cap = dict(b.get("caption") or {})
    cap = _rename(cap, {"모양": "style", "위치": "y", "글자크기": "size", "색": "color", "강조색": "highlight", "글꼴": "font"})
    cap.setdefault("style", "outline")
    cap["style"] = {"테두리": "outline", "띠": "bar", "없음": "none"}.get(cap["style"], cap["style"])
    cap.setdefault("y", 0.58)
    cap.setdefault("size", round(b["size"][0] * 0.063))
    cap.setdefault("color", [255, 255, 255])
    cap.setdefault("highlight", [255, 222, 40])
    if cap.get("font"):
        cap["font"] = str((root / cap["font"]).resolve())
    b["caption"] = cap
    news = _rename(dict(b.get("news") or {}), {"제목1": "head1", "제목2": "head2", "영상비율": "window", "색": "theme", "로고": "logo", "강조색": "accent"})
    news.setdefault("head1", "첫째 줄 제목")
    news.setdefault("head2", "둘째 줄 제목")
    news.setdefault("window", "4:3")
    news["theme"] = {"어둡게": "dark", "밝게": "light"}.get(news.get("theme", "dark"), news.get("theme", "dark"))
    news.setdefault("logo", "NEWS")
    b["news"] = news
    cost = _rename(dict(b.get("cost") or {}), {"초당": "per_sec", "단위": "unit", "메모": "note"})
    cost.setdefault("unit", "크레딧")
    b["cost"] = cost
    vm = _rename(dict(b.get("video_model") or {}), {"이름": "name", "최소초": "min", "최대초": "max"})
    vm.setdefault("name", "영상 생성 모델")
    vm.setdefault("min", 3)
    vm.setdefault("max", 15)
    b["video_model"] = vm
    b["images_dir"] = root / str(b.get("images_dir", "그림"))
    b["per_page"] = int(b.get("per_page", 2))
    b.setdefault("show_safe", False)
    b["brief"] = _pairs(b.get("brief"))
    b["decide"] = [str(x) for x in (b.get("decide") or [])]
    b["style"] = str(b.get("style") or "").strip()
    b["avoid"] = str(b.get("avoid") or "no text, no letters, no logos, no watermark").strip()
    if b.get("audio"):
        b["audio"] = (root / str(b["audio"])).resolve()

    cast = []
    for c in b.get("cast") or []:
        c = _rename(dict(c), {"번호": "id", "이름": "name", "그림": "image", "서술": "desc", "고정서술": "desc"})
        if "id" not in c:
            raise SpecError("인물(cast)마다 번호(id)가 필요합니다")
        c["id"] = str(c["id"])
        c.setdefault("name", c["id"])
        c["desc"] = str(c.get("desc") or "").strip()
        c["_image"] = _find_image(b, c.get("image"), "master_" + c["id"])
        cast.append(c)
    b["cast"] = cast

    cuts = b.get("cuts")
    if not cuts:
        raise SpecError("컷(cuts)이 하나도 없습니다")
    t, out, seen = 0.0, [], set()
    for i, c in enumerate(cuts, 1):
        if not isinstance(c, dict):
            raise SpecError(f"{i}번째 컷이 항목 목록이 아닙니다 — «- 번호: C01» 처럼 써 주세요")
        c = _rename(dict(c), CUT)
        c["id"] = str(c.get("id") or f"C{i:02d}")
        if c["id"] in seen:
            raise SpecError(f"컷 번호가 겹칩니다: {c['id']}")
        seen.add(c["id"])
        kind = str(c.get("kind", "ai")).replace(" ", "").lower()
        if kind not in KIND:
            raise SpecError(f"{c['id']} 종류(kind)는 ai · live(실촬영) · graphic(그래픽) · photo(사진) 중 하나입니다 — 받은 값: {c.get('kind')}")
        c["kind"] = KIND[kind]
        for k in ("voice", "caption", "screen", "overlay", "sfx", "image_prompt", "motion", "note", "source", "speaker"):
            c[k] = str(c.get(k) or "").strip()
        c["caption"] = c["caption"].replace("\\n", "\n")          # 따옴표 없이 쓴 역슬래시-n 도 줄바꿈으로
        t0 = float(c["t0"]) if c.get("t0") is not None else t
        if c.get("t1") is not None:
            t1 = float(c["t1"])
        elif c.get("dur") is not None:
            t1 = t0 + float(c["dur"])
        else:
            n = syllables(c["voice"] or c["caption"])
            if not n:
                raise SpecError(f"{c['id']} 에 길이(dur)가 없고, 길이를 어림할 말(voice)도 없습니다")
            t1 = t0 + round(n / 5.5, 2)
            c["_dur_guess"] = True
        if t1 <= t0:
            raise SpecError(f"{c['id']} 끝 시각이 시작보다 앞입니다 ({t0} → {t1})")
        c["t0"], c["t1"], c["dur"] = round(t0, 3), round(t1, 3), round(t1 - t0, 3)
        t = t1
        if c["kind"] == "ai" and c.get("gen") is None:
            c["gen"] = max(vm["min"], min(vm["max"], int(-(-c["dur"] // 1))))
            c["_gen_guess"] = True
        c["gen"] = float(c["gen"]) if c.get("gen") is not None else 0.0
        cc = c.get("cast") or []
        c["cast"] = [str(x) for x in (cc if isinstance(cc, list) else [cc])]
        f = c.get("focus") or [0.5, 0.5]
        c["focus"] = [float(f[0]), float(f[1])]
        c["_image"] = _find_image(b, c.get("image"), c["id"])
        if c.get("video"):
            c["_video"] = (root / str(c["video"])).resolve()
            c["at"] = float(c.get("at", 0))
        out.append(c)
    b["cuts"] = out
    b["duration"] = round(max(c["t1"] for c in out), 3)
    return b


def _pairs(v):
    """방향(brief) — {제목: 글} · [[제목, 글], …] · [글, …] 어느 모양이든 [(제목, 글)] 으로."""
    if not v:
        return []
    if isinstance(v, dict):
        return [(str(k), str(x)) for k, x in v.items()]
    out = []
    for x in v:
        if isinstance(x, dict):
            out += [(str(k), str(y)) for k, y in x.items()]
        elif isinstance(x, (list, tuple)) and len(x) == 2:
            out.append((str(x[0]), str(x[1])))
        else:
            out.append(("", str(x)))
    return out


def _find_image(b, given, stem):
    """적어 준 경로 → 없으면 그림 폴더에서 번호와 같은 이름(c01.png 등)을 찾는다."""
    root = b["_root"]
    if given:
        p = (root / str(given)).resolve()
        return p if p.exists() else None
    d = b["images_dir"] if isinstance(b["images_dir"], Path) else root / str(b["images_dir"])
    if d.is_dir():
        want = stem.lower()
        for p in sorted(d.iterdir()):
            if p.suffix.lower() in IMG_EXT and p.stem.lower() == want:
                return p
    return None


def caption_segments(cut):
    """자막을 « / » 로 나눠 컷 안에서 읽는 길이만큼 시간을 나눈다 → [(t0, t1, 글)]. 자막시각(captions)을 적었으면 그대로."""
    if cut.get("captions"):
        return [(float(a), float(b_), str(s)) for a, b_, s in cut["captions"]]
    text = cut["caption"]
    if not text or text.startswith("("):
        return []
    parts = [p.strip() for p in text.split(" / ") if p.strip()]
    w = [max(1, syllables(p)) for p in parts]
    tot, t, out = sum(w), cut["t0"], []
    for p, k in zip(parts, w):
        d = cut["dur"] * k / tot
        out.append((round(t, 3), round(t + d, 3), p))
        t += d
    return out
