# -*- coding: utf-8 -*-
"""프롬프트 내보내기 — ① 이미지 요청서(시작프레임·인물 기준) ② 영상 발주표.

이미지 요청서는 «자기완결형»이다: 이 저장소 사정을 모르는 이미지 도구(Codex CLI 등)에 통째로 넘겨도 되게 쓴다.
"""
from . import check
from .draw import KINDS


def image_size(board):
    """시작프레임 크기 — 뉴스 틀(가로 영상 자리)은 가로, 전체 화면 틀은 세로."""
    if board["layout"] == "news":
        a, b = (float(x) for x in str(board["news"]["window"]).replace("x", ":").split(":"))
        return ("1536×1024 (가로)", "landscape") if a >= b else ("1024×1536 (세로)", "portrait")
    w, h = board["size"]
    return ("1024×1536 (세로)", "portrait") if h >= w else ("1536×1024 (가로)", "landscape")


def cut_prompt(board, cut):
    """컷 프롬프트 한 덩어리 = 인물 고정 서술문 + 컷 고유 서술 + 화풍 + 금지."""
    cast = {c["id"]: c for c in board["cast"]}
    parts = [cast[x]["desc"] for x in cut["cast"] if x in cast and cast[x]["desc"]]
    parts.append(cut["image_prompt"])
    if board["style"]:
        parts.append(board["style"])
    if board["avoid"]:
        parts.append(board["avoid"].rstrip(".") + ".")
    return " ".join(p.strip() for p in parts if p.strip())


def image_request(board, only_missing=True):
    size, orient = image_size(board)
    out_dir = board["images_dir"]
    L = [f"# 이미지 요청서 — {board['title']}", "",
         "이 문서 하나만 보고 만들 수 있게 썼다. 아래 그림을 **한 번에 한 장씩, 위에서부터 차례로** 만든다.", "",
         "## 공통 규칙", "",
         f"- 크기: {size}. 사진처럼 보여야 한다(일러스트·CG·광고 포스터 느낌 금지 — 따로 적힌 컷만 예외).",
         "- 그림 안에 글자·숫자·로고·워터마크·자막 상자를 넣지 않는다(프롬프트에 «글자 그대로»라고 적힌 것만 넣는다). 글자는 나중에 편집에서 얹는다.",
         "- 화면 가장자리 10~15% 는 여백으로 둔다(영상으로 만들 때 카메라가 움직일 자리).",
         "- 인물 기준 그림이 있는 컷은 **그 파일을 먼저 열어 참고로 물린 뒤** 만든다 — 얼굴·옷·나이가 컷마다 같아야 한다.",
         f"- 만든 파일은 **반드시 아래 «저장» 경로로 복사**한다. 폴더: `{out_dir}`",
         "- 다 만든 뒤 파일 목록과 각 그림에서 프롬프트와 달라진 점(있으면)을 한 줄씩 보고한다.", ""]
    n = 0
    todo_cast = [c for c in board["cast"] if not (only_missing and c["_image"])]
    if todo_cast:
        L += ["## 1. 인물 기준(먼저 만든다)", ""]
        for c in todo_cast:
            n += 1
            L += [f"### {c['name']} ({c['id']})", "",
                  f"- 저장: `{out_dir / ('master_' + c['id'] + '.png')}`",
                  "- 구도: 정면 상반신, 고른 조명, 단순한 배경. 이 그림은 다른 컷의 기준으로만 쓴다.", "",
                  "```", f"{c['desc']} Front-facing upper-body portrait, even neutral light, plain background. {board['style']} {board['avoid']}".strip(), "```", ""]
    cuts = [c for c in board["cuts"] if c["kind"] in ("ai", "photo") and c["image_prompt"] and not (only_missing and c["_image"])]
    if cuts:
        L += ["## 2. 컷별 그림", ""]
        cast = {c["id"]: c for c in board["cast"]}
        for c in cuts:
            n += 1
            L += [f"### {c['id']} — {c['screen'] or KINDS[c['kind']][0]}", "",
                  f"- 저장: `{out_dir / (c['id'].lower() + '.png')}`"]
            refs = [str(cast[x]["_image"] or out_dir / ("master_" + x + ".png")) for x in c["cast"] if x in cast]
            if refs:
                L.append("- 먼저 열어 참고로 물릴 그림: " + " · ".join(f"`{r}`" for r in refs))
            if c["kind"] == "ai" and c["motion"]:
                L.append(f"- 이 그림은 영상의 첫 장면이 된다. 이어질 움직임: {c['motion']}")
            L += ["", "```", cut_prompt(board, c), "```", ""]
    if n == 0:
        L += ["만들 그림이 없습니다 — 모든 컷에 그림이 이미 있습니다. (전부 다시 뽑으려면 `--all`)", ""]
    return "\n".join(L), n


def video_orders(board):
    c = check.cost(board)
    vm = board["video_model"]
    per = board["cost"].get("per_sec")
    L = [f"# 영상 발주표 — {board['title']}", "",
         f"모델: {vm['name']} · AI 컷 {c['cuts']}개 · 합계 {c['sec']:g}초"
         + (f" · 예상 약 {c['total']:,.0f} {c['unit']} (초당 {per:g})" if per else " · 예상 비용: 초당 값을 보드의 비용(cost)에 적으면 계산됩니다"), "",
         "## 발주 전 확인", "",
         "- [ ] 시작프레임 전부를 사람이 보고 통과시켰다(영상은 컷마다 돈이 든다 — 그림 단계에서 고친다)",
         "- [ ] 컷당 **한 번만** 발주한다(여러 개 뽑아 고르기 금지 — 후보 비교는 그림 단계에서 끝낸다)",
         "- [ ] 발주 전에 도구가 알려 주는 실제 금액을 확인했다 · 소리 옵션은 끈다",
         "- [ ] 한 컷 먼저 → 결과를 눈으로 확인 → 나머지",
         "- [ ] 받은 뒤: 컷 안에서 장면이 뚝 바뀌지 않는지 · 손가락·글자 뭉개짐 · 인물이 같은 사람인지", "",
         "| 컷 | 쓸 구간 | 만들 길이 | 시작프레임 | 모션 지시(영어) |" + (" 예상 |" if per else ""),
         "|---|---|---|---|---|" + ("---|" if per else "")]
    for x in board["cuts"]:
        if x["kind"] != "ai":
            continue
        img = x["_image"].name if x["_image"] else "(없음 — 먼저 만들 것)"
        row = f"| {x['id']} | {x['t0']:.2f}~{x['t1']:.2f}초 ({x['dur']:.2f}초) | {x['gen']:g}초 | {img} | {x['motion'] or '(없음)'} |"
        if per:
            row += f" {x['gen'] * float(per):,.0f} |"
        L.append(row)
    L += ["", "## 모션 지시 쓰는 법", "",
          "- 20~40낱말, **움직임만** 적는다(시작프레임에 이미 보이는 것은 다시 묘사하지 않는다).",
          "- 한 컷에 카메라 움직임 하나. `static camera with fast push-in` 처럼 어긋나는 지시는 실패한다.",
          "- 한 컷으로 이어져야 하면 `single continuous take, no cuts, no scene changes` 를 넣고 끝 이미지는 주지 않는다.",
          "- 만든 길이 그대로(1배속 ±5%) 쓴다. 빠르게·느리게 바꾸면 멈칫거려 보인다 — 길이가 안 맞으면 그 길이로 다시 만든다.", ""]
    return "\n".join(L)
