# -*- coding: utf-8 -*-
"""자동 점검 — 만들기 전에 걸러야 반려·헛돈이 안 나는 것들. (등급, 컷, 글) 목록을 돌려준다.

등급: 오류 = 고쳐야 함 · 주의 = 보고 판단 · 알림 = 참고.
"""
import re

from . import mock
from .spec import caption_segments, syllables

VAGUE = ("beautiful", "cinematic", "stunning", "amazing", "epic", "masterpiece", "gorgeous", "breathtaking", "아름다운", "시네마틱", "멋진", "감성적인")
CAMERA = ("push in", "push-in", "pull back", "pull out", "zoom in", "zoom out", "pan ", "tilt", "orbit", "dolly", "tracking", "crane", "static")


def run(board):
    out = []
    add = lambda lv, cid, msg: out.append((lv, cid, msg))
    vm = board["video_model"]
    cuts = board["cuts"]
    names = {c["id"] for c in board["cast"]}

    prev = None
    for c in cuts:
        cid = c["id"]
        if prev and abs(c["t0"] - prev["t1"]) > 0.05:
            what = "빈 구간" if c["t0"] > prev["t1"] else "겹침"
            add("주의", cid, f"앞 컷({prev['id']}) 끝 {prev['t1']}초와 이 컷 시작 {c['t0']}초 사이에 {what} {abs(c['t0'] - prev['t1']):.2f}초")
        prev = c
        if c.get("_dur_guess"):
            add("알림", cid, f"길이를 말 길이로 어림함({c['dur']}초 — 음절 ÷ 5.5). 녹음이 있으면 실제 시각으로 바꿔 주세요")
        if c["dur"] < 0.6:
            add("주의", cid, f"{c['dur']}초 — 0.6초 못 되는 컷은 무엇인지 알아보기 전에 지나갑니다")
        n = syllables(c["voice"])
        if n and c["dur"] > 0 and n / c["dur"] > 7.5:
            add("주의", cid, f"말이 {n}음절인데 {c['dur']}초 — 초당 {n / c['dur']:.1f}음절(보통 5.5). 컷이 짧거나 말이 깁니다")

        if c["kind"] == "ai":
            if c["dur"] < vm["min"]:
                add("주의", cid, f"AI 컷이 {c['dur']}초 — {vm['name']} 최소 {vm['min']}초보다 짧습니다. {vm['min']}초로 만들어 잘라 쓰거나 옆 컷과 합치세요")
            if c["dur"] > 8:
                add("주의", cid, f"AI 컷이 {c['dur']}초 — 8초를 넘으면 지루합니다. 둘로 나누는 걸 권합니다")
            if c["gen"] < c["dur"] - 0.05:
                add("오류", cid, f"만들 길이({c['gen']:g}초)가 쓸 길이({c['dur']}초)보다 짧습니다 — 느리게 늘리면 뚝뚝 끊깁니다")
            if not (vm["min"] <= c["gen"] <= vm["max"]):
                add("오류", cid, f"만들 길이 {c['gen']:g}초가 {vm['name']} 범위({vm['min']}~{vm['max']}초) 밖입니다")
            if not c["_image"]:
                add("알림", cid, "시작프레임 그림이 아직 없습니다(글 판으로 대신 그림)")
            if not c["image_prompt"] and not c["_image"]:
                add("주의", cid, "이미지 프롬프트가 없습니다 — 시작프레임을 만들 수 없습니다")
            if not c["motion"]:
                add("주의", cid, "모션 지시가 없습니다 — 영상으로 만들 때 무엇이 움직일지 적어 주세요")
            else:
                words = len(c["motion"].split())
                if words > 45:
                    add("주의", cid, f"모션 지시가 {words}낱말 — 20~40낱말로, 움직임만 적습니다(시작프레임에 보이는 것은 다시 쓰지 않음)")
                low = " " + c["motion"].lower()
                moves = [k.strip() for k in CAMERA if k in low]
                if "static" in moves and len(moves) > 1:
                    add("주의", cid, f"카메라 지시가 서로 어긋납니다({', '.join(moves)}) — 한 컷에 카메라 움직임 하나")
        elif c["kind"] == "live":
            if not c["_image"] and not c.get("_video") and not c["source"]:
                add("주의", cid, "실촬영 컷인데 어느 클립·구간인지(소스) 없습니다")
            if c.get("_video") and not c["_video"].exists():
                add("오류", cid, f"영상 파일이 없습니다: {c['_video']}")
        for k in ("image_prompt", "motion"):
            low = c[k].lower()
            hit = [v for v in VAGUE if v in low]
            if hit:
                add("주의", cid, f"프롬프트에 뜻이 흐린 말({', '.join(hit)}) — 무엇이 어떻게 보이는지로 바꿔 주세요")
        for x in c["cast"]:
            if x not in names:
                add("오류", cid, f"인물 «{x}» 가 인물(cast) 목록에 없습니다")
        if c.get("image") and not c["_image"]:
            add("오류", cid, f"그림 파일이 없습니다: {c['image']}")
        if not c["screen"]:
            add("주의", cid, "화면 설명(screen)이 비어 있습니다")

    # 같은 그림 두 번
    seen = {}
    for c in cuts:
        if c["_image"]:
            seen.setdefault(c["_image"], []).append(c["id"])
    for p, ids in seen.items():
        if len(ids) > 1:
            add("주의", ids[1], f"같은 그림({p.name})을 {', '.join(ids)} 에서 씁니다 — 한 편에서 같은 그림을 두 번 쓰면 재탕으로 보입니다")

    # 자막 자리 — 안전 영역 · 얼굴
    if board["layout"] == "full" and board["caption"]["style"] != "none":
        sx0, sy0, sx1, sy1 = mock.safe_box(board)
        for c in cuts:
            for _, _, seg in caption_segments(c)[:1]:               # 컷마다 첫 줄만 그려 본다(빠르게)
                L = mock.layers(board, c, seg, guide=False)
                box = L["cap_box"]
                if not box:
                    continue
                if box[0] < sx0 - 1 or box[2] > sx1 + 1:
                    add("주의", c["id"], f"자막 «{seg.replace('*', '')}» 이 좌우 안전 영역을 넘습니다 — 줄을 나누거나(« / ») 글자를 줄이세요")
                if any(board["safe_zone"]) and (box[1] < sy0 - 1 or box[3] > sy1 + 1):
                    add("주의", c["id"], f"자막 «{seg.replace('*', '')}» 이 위아래 안전 영역 밖입니다(앱 버튼·설명글에 가려짐)")
                f = L["face"]
                if f and not (box[2] < f[0] or box[0] > f[2] or box[3] < f[1] or box[1] > f[3]):
                    add("주의", c["id"], "자막이 얼굴을 가립니다 — 자막위치(caption_y)를 옮기거나 «턱아래» 로 두세요")

    # 숫자 — 근거 확인용 목록
    nums = []
    for c in cuts:
        for m in re.findall(r"\d[\d,\.]*\s*(?:%|퍼센트|원|만\s*원|억\s*원|억|만|배|명|개|년|개월|일|시간|분|초|위|건|곳|채|km|KM|kg)", c["voice"] + " " + c["caption"]):
            m = re.sub(r"\s+", "", m)
            if m not in nums:
                nums.append(m)
    if nums:
        add("알림", "", "광고에 나오는 숫자 — 근거(공고·자료·계약)를 확인하세요: " + " · ".join(nums[:14]))
    if cuts and cuts[0]["kind"] == "graphic":
        add("알림", cuts[0]["id"], "첫 컷이 그래픽입니다 — 쇼츠 첫 3초는 사람 얼굴·실제 장면이 잘 멈춰 세웁니다")
    return out


def cost(board):
    """AI 컷 생성 초 합계와 예상 비용(초당 값이 있을 때)."""
    sec = sum(c["gen"] for c in board["cuts"] if c["kind"] == "ai")
    n = sum(1 for c in board["cuts"] if c["kind"] == "ai")
    per = board["cost"].get("per_sec")
    return dict(cuts=n, sec=sec, total=(sec * float(per) if per else None), unit=board["cost"]["unit"])


def grouped(items):
    """같은 말이 여러 컷에 걸리면 한 줄로 묶는다 → [(등급, «C01 · C02», 글)] (오류 → 주의 → 알림 순)."""
    order = {"오류": 0, "주의": 1, "알림": 2}
    seen = {}
    for lv, cid, msg in items:
        seen.setdefault((lv, msg), []).append(cid)
    out = [(lv, " · ".join(c for c in ids if c), msg) for (lv, msg), ids in seen.items()]
    return sorted(out, key=lambda x: order[x[0]])


def text(items):
    if not items:
        return "점검 통과 — 걸린 것이 없습니다."
    return "\n".join(f"[{lv}] {cid + ' — ' if cid else ''}{msg}" for lv, cid, msg in grouped(items))
