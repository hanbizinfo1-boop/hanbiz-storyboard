# -*- coding: utf-8 -*-
"""명령줄 —  python sb.py <명령> …   (명령 목록은  python sb.py  만 치면 나옵니다)"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import animatic, check, mock, pages, prompts, spec, split
from .draw import KIT

HELP = """스토리보드 키트 — 보드 파일(board.yaml) 하나로 스토리보드 PDF · 애니매틱 · 프롬프트를 만듭니다.

  python sb.py demo                         예시 보드를 만들어 봅니다(설치 확인)
  python sb.py new  <폴더> [--script 대본.txt] [--news] [--title 제목]
                                            새 보드 폴더와 board.yaml 초안(대본을 주면 컷으로 나눔)
  python sb.py build <폴더>  [--open] [--mp4] [--safe]
                                            PDF + 애니매틱(HTML) + 프롬프트 한 번에
  python sb.py check <폴더>                 점검만(길이 · 프롬프트 · 안전 영역 · 얼굴 가림 · 같은 그림)
  python sb.py prompts <폴더> [--all]       이미지 요청서 · 영상 발주표만
  python sb.py animatic <폴더> [--mp4]      애니매틱만
  python sb.py frames <영상> --at 1.5,4.2   영상에서 정지 화면 뽑기(실촬영 컷용)  /  --every 2 = 2초마다
  python sb.py install-skill                Claude Code 어디서나 «스토리보드 짜줘»가 되게 스킬 설치

<폴더> 자리에는 board.yaml 파일을 직접 줘도 됩니다. 결과는 <폴더>/보드/ 에 생깁니다.
"""


def out_dir(board):
    d = board["_root"] / "보드"
    d.mkdir(parents=True, exist_ok=True)
    return d


def safe_name(s):
    return "".join("_" if ch in '\\/:*?"<>|' else ch for ch in s).strip() or "스토리보드"


def save_over(im_or_bytes, path, **kw):
    """같은 이름에 덮어쓴다. 뷰어가 파일을 잡고 있으면 임시 파일로 쓴 뒤 바꿔치기, 그래도 안 되면 알린다."""
    tmp = path.with_name(path.stem + ".tmp" + path.suffix)
    try:
        if isinstance(im_or_bytes, (bytes, str)):
            tmp.write_bytes(im_or_bytes if isinstance(im_or_bytes, bytes) else im_or_bytes.encode("utf-8"))
        else:
            im_or_bytes.save(tmp, **kw)
        os.replace(tmp, path)
        return True
    except OSError:
        print(f"  ! {path.name} 을(를) 다른 프로그램이 열고 있어 못 덮어썼습니다 — 닫고 다시 돌려 주세요 (새 판은 {tmp.name} 에 있습니다)")
        return False


def open_folder(path):
    try:
        if sys.platform.startswith("win"):
            subprocess.Popen(["explorer", str(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except OSError:
        pass


def write_prompts(board, od, every=False):
    pd = board["_root"] / "프롬프트"
    pd.mkdir(exist_ok=True)
    text, n = prompts.image_request(board, only_missing=not every)
    (pd / "이미지_요청서.md").write_bytes(text.encode("utf-8"))
    (pd / "영상_발주표.md").write_bytes(prompts.video_orders(board).encode("utf-8"))
    return pd, n


def cmd_build(a):
    board = spec.load(a.board)
    if a.safe:
        board["show_safe"] = True
    od = out_dir(board)
    name = safe_name(board["title"])
    items = check.run(board)
    print(f"컷 {len(board['cuts'])}개 · {board['duration']:g}초 — 그리는 중…", flush=True)
    mocks = [mock.mock(board, c) for c in board["cuts"]]
    (od / "컷").mkdir(exist_ok=True)
    for c, m in zip(board["cuts"], mocks):
        save_over(m, od / "컷" / f"{c['id']}.jpg", quality=90)
    pgs = pages.build(board, mocks, items)
    pdf = od / f"{name}.pdf"
    ok = save_over(pgs[0], pdf, format="PDF", save_all=True, append_images=pgs[1:], resolution=200)
    (od / "쪽").mkdir(exist_ok=True)
    for old in (od / "쪽").glob("*.jpg"):
        old.unlink()
    for n, pg in enumerate(pgs, 1):
        pg.resize((pages.PW // 2, pages.PH // 2)).save(od / "쪽" / f"{n:02d}.jpg", quality=86)
    save_over(animatic.html(board), od / "애니매틱.html")
    if a.mp4:
        if shutil.which("ffmpeg"):
            animatic.mp4(board, od / "애니매틱.mp4")
        else:
            print("  ! ffmpeg 가 없어 mp4 는 건너뜁니다(HTML 애니매틱은 만들었습니다)")
    pd, n = write_prompts(board, od)
    print(check.text(items))
    c = check.cost(board)
    if c["cuts"]:
        print(f"AI 영상 {c['cuts']}컷 · {c['sec']:g}초" + (f" · 예상 약 {c['total']:,.0f} {c['unit']}" if c["total"] is not None else ""))
    print(f"\n{'저장' if ok else '저장 실패'}: {pdf}   ({len(pgs)}쪽)")
    print(f"애니매틱: {od / '애니매틱.html'}" + ("  +  애니매틱.mp4" if a.mp4 and (od / '애니매틱.mp4').exists() else ""))
    print(f"프롬프트: {pd}" + (f"   (아직 없는 그림 {n}장 → 이미지_요청서.md)" if n else ""))
    if a.open:
        open_folder(od)
    return 1 if any(i[0] == "오류" for i in items) else 0


def cmd_check(a):
    board = spec.load(a.board)
    items = check.run(board)
    print(check.text(items))
    c = check.cost(board)
    print(f"\n전체 {board['duration']:g}초 · 컷 {len(board['cuts'])}개 · AI {c['cuts']}컷 {c['sec']:g}초"
          + (f" · 예상 약 {c['total']:,.0f} {c['unit']}" if c["total"] is not None else ""))
    return 1 if any(i[0] == "오류" for i in items) else 0


def cmd_prompts(a):
    board = spec.load(a.board)
    pd, n = write_prompts(board, out_dir(board), every=a.all)
    print(f"이미지 요청서({n}장) · 영상 발주표 → {pd}")
    return 0


def cmd_animatic(a):
    board = spec.load(a.board)
    od = out_dir(board)
    save_over(animatic.html(board), od / "애니매틱.html")
    print(f"애니매틱: {od / '애니매틱.html'}")
    if a.mp4:
        if not shutil.which("ffmpeg"):
            print("ffmpeg 가 없어 mp4 를 만들 수 없습니다")
            return 1
        animatic.mp4(board, od / "애니매틱.mp4")
        print(f"          {od / '애니매틱.mp4'}")
    return 0


def cmd_new(a):
    d = Path(a.folder).resolve()
    f = d / "board.yaml"
    if f.exists():
        print(f"이미 있습니다: {f}  (덮어쓰지 않았습니다)")
        return 1
    script = Path(a.script).read_text(encoding="utf-8-sig") if a.script else ""
    d.mkdir(parents=True, exist_ok=True)
    (d / "그림").mkdir(exist_ok=True)
    f.write_bytes(split.scaffold(a.title or d.name + " 스토리보드", script, "news" if a.news else "full").encode("utf-8"))
    print(f"만들었습니다: {f}")
    print("다음: ① board.yaml 의 화면·프롬프트를 채운다  ② 그림을 그림/ 폴더에 컷 번호 이름(c01.png)으로 넣는다(없어도 됨)")
    print(f"      ③ python sb.py build \"{d}\" --open")
    return 0


def cmd_frames(a):
    if not shutil.which("ffmpeg"):
        print("ffmpeg 가 필요합니다")
        return 1
    src = Path(a.video).resolve()
    if not src.exists():
        print(f"영상이 없습니다: {src}")
        return 1
    od = Path(a.out).resolve() if a.out else Path.cwd() / "그림"
    od.mkdir(parents=True, exist_ok=True)
    if a.at:
        times = [float(x) for x in a.at.split(",") if x.strip()]
    else:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
                                   capture_output=True, text=True).stdout.strip() or 0)
        times, t = [], 0.0
        while t < dur:
            times.append(round(t, 3))
            t += a.every
    for t in times:
        im = mock.grab(src, t)
        if im is None:
            print(f"  ! {t}초 프레임을 못 뽑았습니다")
            continue
        p = od / f"{src.stem}_{t:07.3f}.jpg"
        im.save(p, quality=92)
        print(p)
    return 0


def cmd_install(a):
    src = KIT / ".claude" / "skills" / "storyboard"
    dst = Path.home() / ".claude" / "skills" / "storyboard"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    md = dst / "SKILL.md"
    text = md.read_text(encoding="utf-8").replace("python sb.py", f'python "{(KIT / "sb.py").as_posix()}"')
    text = text.replace("<!--KIT-->", f"> 키트 위치: `{KIT.as_posix()}` (이 스킬은 그 폴더의 도구를 부릅니다. 폴더를 옮겼으면 `python sb.py install-skill` 을 다시 돌리세요.)")
    md.write_bytes(text.encode("utf-8"))
    print(f"설치했습니다: {dst}")
    print("Claude Code 를 다시 켠 뒤, 아무 폴더에서나 «이 대본으로 스토리보드 짜줘» 라고 하면 됩니다.")
    return 0


def cmd_demo(a):
    for name in ("bakery", "news"):
        d = KIT / "examples" / name
        if d.exists():
            print(f"── 예시: {name}")
            code = cmd_build(argparse.Namespace(board=str(d), open=False, mp4=False, safe=False))
            if code:
                return code
    open_folder(KIT / "examples" / "bakery" / "보드")
    return 0


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="sb.py", description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter, add_help=True)
    sub = p.add_subparsers(dest="cmd")
    b = sub.add_parser("build")
    b.add_argument("board")
    b.add_argument("--open", action="store_true", help="끝나면 결과 폴더 열기")
    b.add_argument("--mp4", action="store_true", help="애니매틱 mp4 도 만들기(ffmpeg)")
    b.add_argument("--safe", action="store_true", help="안전 영역 표시를 그림 위에 얹기")
    b.set_defaults(fn=cmd_build)
    c = sub.add_parser("check")
    c.add_argument("board")
    c.set_defaults(fn=cmd_check)
    pr = sub.add_parser("prompts")
    pr.add_argument("board")
    pr.add_argument("--all", action="store_true", help="그림이 이미 있는 컷도 다시")
    pr.set_defaults(fn=cmd_prompts)
    an = sub.add_parser("animatic")
    an.add_argument("board")
    an.add_argument("--mp4", action="store_true")
    an.set_defaults(fn=cmd_animatic)
    n = sub.add_parser("new")
    n.add_argument("folder")
    n.add_argument("--script", help="대본 txt — 컷으로 나눠 초안을 채움")
    n.add_argument("--title")
    n.add_argument("--news", action="store_true", help="뉴스 틀로 시작")
    n.set_defaults(fn=cmd_new)
    fr = sub.add_parser("frames")
    fr.add_argument("video")
    fr.add_argument("--at", help="쉼표로 나눈 초 — 1.5,4.2,9")
    fr.add_argument("--every", type=float, default=2.0, help="--at 이 없을 때 몇 초마다")
    fr.add_argument("--out", help="저장 폴더(기본: 지금 폴더의 그림/)")
    fr.set_defaults(fn=cmd_frames)
    sub.add_parser("install-skill").set_defaults(fn=cmd_install)
    sub.add_parser("demo").set_defaults(fn=cmd_demo)
    a = p.parse_args(argv)
    if not a.cmd:
        print(HELP)
        return 0
    try:
        return a.fn(a)
    except spec.SpecError as e:
        print(f"보드 파일을 읽지 못했습니다 — {e}")
        return 2
