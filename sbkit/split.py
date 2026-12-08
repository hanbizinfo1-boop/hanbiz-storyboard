# -*- coding: utf-8 -*-
"""대본 → 컷 초안. 말을 뜻 단위로 자르고 읽는 길이(음절 ÷ 5.5음절/초)로 컷 길이를 어림한다.

3초보다 짧은 조각은 옆과 합치고, 8초보다 긴 조각은 쉼표에서 나눈다(AI 영상 한 컷은 보통 3~15초).
초안일 뿐이다 — 화면·프롬프트는 사람이(또는 Claude 가) 채운다.
"""
import re

from .spec import syllables

RATE = 5.5


def sentences(text):
    out = []
    for line in text.replace("\r", "").split("\n"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        out += [s.strip() for s in re.split(r"(?<=[.!?…])\s+", line) if s.strip()]
    return out


def _dur(s):
    return syllables(s) / RATE


def _halve(s):
    """긴 문장을 쉼표(없으면 가운데 띄어쓰기)에서 둘로."""
    mid = len(s) / 2
    spots = [m.end() for m in re.finditer(r",\s*", s)] or [m.end() for m in re.finditer(r"\s+", s)]
    if not spots:
        return [s]
    k = min(spots, key=lambda i: abs(i - mid))
    return [s[:k].strip(), s[k:].strip()]


def cuts(text, lo=3.0, hi=8.0):
    parts = []
    for s in sentences(text):
        stack = [s]
        while stack:
            x = stack.pop(0)
            halves = _halve(x) if _dur(x) > hi else [x]
            if len(halves) == 2 and all(halves):
                stack = halves + stack
            else:
                parts.append(x)
    merged = []
    for p in parts:
        if merged and (_dur(merged[-1]) < lo or _dur(p) < lo) and _dur(merged[-1] + " " + p) <= hi:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return [(p, round(max(_dur(p), 1.0), 1)) for p in merged]


def caption_of(voice, limit=13):
    """자막 초안 — 말에서 문장부호를 빼고 한 줄이 limit 자를 넘지 않게 « / » 로 나눈다."""
    words = re.sub(r"[.!?…,]", "", voice).split()
    lines, cur = [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > limit:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return " / ".join(lines)


def _q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


HEAD = """# 스토리보드 보드 파일 — 이 파일 하나가 정본입니다. 고치고  python sb.py build .  를 다시 돌리면 PDF 가 새로 나옵니다.
# 쓰는 법 전체: .claude/skills/storyboard/references/spec.md   ·   글에 : 이나 # 이 들어가면 그 줄을 따옴표로 감쌉니다.

제목: {title}
부제: 세로 9:16 · {dur:g}초 · {n}컷
크기: [1080, 1920]
틀: {layout}                 # full = 화면 전체 그림 위에 자막 / news = 뉴스 틀(위 제목 2줄 · 가운데 영상 · 아래 자막 판)
안전영역: meta           # 인스타·페이스북 릴스 광고에서 가려지는 자리(위 14% · 아래 35% · 좌우 6%)를 피함. 끄려면 none
{news}
자막:
  모양: 테두리           # 테두리 = 흰 굵은 글 + 검정 테두리 / 띠 = 어두운 띠 / 없음
  위치: 0.58             # 화면 높이의 몇 % 자리(0 맨 위 ~ 1 맨 아래)

# 모든 그림 프롬프트 끝에 붙는 공통 화풍(영어). 예는 «평범한 다큐 사진» 결입니다.
화풍: "Ordinary documentary photo, 35mm, natural light, low natural saturation, real material textures, slight film grain. No CG, no illustration."

영상모델: {{이름: "영상 생성 모델", 최소초: 3, 최대초: 15}}
비용: {{초당: , 단위: 크레딧}}      # 초당 값을 적으면 예상 비용이 표지에 계산됩니다

방향:
  - 누구에게: "(이 영상을 볼 사람)"
  - 한 줄 약속: "(보고 나서 남을 한 문장)"
  - 분위기: "(차분한 다큐 / 빠른 예능 / 뉴스 가운데 하나처럼 한 줄로)"

정할 것:
  - "(디렉터에게 물을 것을 여기에 — AI 영상 몇 컷까지? 배경음악은?)"

# 같은 사람이 여러 컷에 나오면 여기에 적고, 컷의 «인물» 에 번호를 넣습니다. 서술은 영어로 생김새·옷·색을 못박습니다.
인물: []
#  - 번호: owner
#    이름: 사장님
#    서술: "A Korean woman in her late 40s, hair tied back, black apron over a beige long-sleeve shirt"

컷:
"""

CUT = """  - 번호: {id}
    길이: {dur}                # 말 길이로 어림한 값(음절 ÷ 5.5). 녹음이 있으면 실제 길이로
    종류: ai                 # ai(AI 영상) · live(실촬영) · graphic(그래픽) · photo(사진·이미지)
    말: {voice}
    자막: {cap}
    화면: ""                 # 그 순간 화면에 무엇이 보이나(한국어) — 말을 그대로 그리지 말고 «그 말의 결과»를
    이미지프롬프트: ""       # 영어. 무엇이 어디에 어떻게 — beautiful·cinematic 같은 흐린 말 금지
    모션: ""                 # 영어 20~40낱말. 움직임만, 카메라 움직임 하나
"""

NEWS = """뉴스:
  제목1: 첫째 줄 제목
  제목2: 둘째 줄 제목(강조색)
  영상비율: "4:3"        # 가운데 영상 자리 — 16:9 · 3:2 · 4:3 · 1:1
  색: 어둡게             # 어둡게 / 밝게
  로고: K NEWS           # 지어낸 이름만(실제 방송사 이름·로고 금지)"""


def scaffold(title, script, layout="full"):
    items = cuts(script) if script else [("여기에 첫 컷에서 할 말을 적습니다.", 4.0), ("둘째 컷에서 할 말을 적습니다.", 4.0)]
    total = sum(d for _, d in items)
    out = HEAD.format(title=title, dur=round(total, 1), n=len(items), layout=layout, news=NEWS if layout == "news" else "")
    for i, (voice, d) in enumerate(items, 1):
        out += CUT.format(id=f"C{i:02d}", dur=d, voice=_q(voice), cap=_q(caption_of(voice)))
    return out
