# -*- coding: utf-8 -*-
"""애니매틱 — 정지 스토리보드를 시간대로 흘려 본다. HTML 한 파일(브라우저) 또는 mp4.

정지 그림만 보면 길이·호흡을 놓친다. 컷 길이대로 넘기고(바탕은 천천히 확대) 자막을 그 시각에 띄워
«이 길이에 이 그림이 맞는지»를 돈 들이기 전에 본다. 목소리 파일이 있으면 같이 재생한다.
"""
import base64
import io
import json
import subprocess

from PIL import Image

from . import mock
from .draw import KINDS
from .spec import caption_segments

ZOOM = 0.06                    # 컷 동안 바탕이 커지는 양(정지 그림을 그냥 세워 두지 않는다)


def _uri(im, fmt="JPEG"):
    buf = io.BytesIO()
    if fmt == "JPEG":
        im.convert("RGB").save(buf, "JPEG", quality=84)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    im.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def timeline(board):
    """컷마다 층을 만든다 → [{cut, L(자막 없는 층), caps:[(t0, t1, 층 그림, 상자)]}]"""
    out = []
    for c in board["cuts"]:
        L = mock.layers(board, c, "", guide=False)
        caps = []
        for t0, t1, text in caption_segments(c):
            lay, box = mock.caption_layer(board, text, _cy(board, c, L), c["speaker"] or None)
            if lay is not None:
                caps.append((t0, t1, lay, box))
        out.append(dict(cut=c, L=L, caps=caps))
    return out


def _cy(board, cut, L):
    cy = cut.get("caption_y")
    if isinstance(cy, str):
        if cy in ("chin", "턱아래") and L["face"]:
            w, h = L["size"]
            return min(0.9, (L["face"][3] + board["caption"]["size"] * (w / board["size"][0])) / h)
        return None
    return cy


def html(board, embed_audio_limit=24 * 1024 * 1024):
    w, h = mock.msize(board)
    tl = timeline(board)
    frame = tl[0]["L"]["frame"]
    cuts = []
    for item in tl:
        c, L = item["cut"], item["L"]
        x0, y0, x1, y1 = L["rect"]
        caps = []
        for t0, t1, lay, box in item["caps"]:
            bx = [max(0, int(box[0]) - 4), max(0, int(box[1]) - 4), min(w, int(box[2]) + 5), min(h, int(box[3]) + 5)]
            caps.append(dict(t0=t0, t1=t1, src=_uri(lay.crop(bx), "PNG"), x=bx[0] / w, y=bx[1] / h, w=(bx[2] - bx[0]) / w))
        cuts.append(dict(id=c["id"], t0=c["t0"], t1=c["t1"], kind=KINDS[c["kind"]][0], color="#%02x%02x%02x" % KINDS[c["kind"]][1],
                         src=_uri(L["base"]), rect=[x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h],
                         voice=c["voice"], screen=c["screen"], overlay=c["overlay"], sfx=c["sfx"], caps=caps))
    audio = ""
    if board.get("audio") and board["audio"].exists():
        p = board["audio"]
        if p.stat().st_size <= embed_audio_limit:
            mime = {"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4", "aac": "audio/aac", "ogg": "audio/ogg"}.get(p.suffix.lower().lstrip("."), "audio/mpeg")
            audio = f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
        else:
            audio = p.as_uri()
    data = dict(title=board["title"], dur=board["duration"], ratio=w / h, zoom=ZOOM, cuts=cuts,
                frame=_uri(frame, "PNG") if frame is not None else "", audio=audio)
    return TEMPLATE.replace("__TITLE__", _esc(board["title"])).replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def _esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def mp4(board, out, fps=30):
    """애니매틱 mp4(미리보기 크기) — ffmpeg 필요. 목소리가 있으면 같이 넣는다."""
    w, h = mock.msize(board)
    w2, h2 = w - w % 2, h - h % 2
    tl = timeline(board)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w2}x{h2}", "-r", str(fps), "-i", "-"]
    has_audio = bool(board.get("audio") and board["audio"].exists())
    if has_audio:
        cmd += ["-i", str(board["audio"])]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast"]
    if has_audio:
        cmd += ["-c:a", "aac", "-b:a", "160k"]
    cmd += ["-t", f"{board['duration']:.3f}", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(board["duration"] * fps))
    black = Image.new("RGB", (w, h), (0, 0, 0))
    try:
        for i in range(n):
            t = i / fps
            item = next((x for x in tl if x["cut"]["t0"] <= t < x["cut"]["t1"]), None)
            if item is None:
                p.stdin.write(black.crop((0, 0, w2, h2)).tobytes())
                continue
            c, L = item["cut"], item["L"]
            k = 1 + ZOOM * (t - c["t0"]) / c["dur"]
            base = L["base"]
            bw, bh = base.size
            cw, ch = bw / k, bh / k
            z = base.resize((bw, bh), Image.BILINEAR, box=((bw - cw) / 2, (bh - ch) / 2, (bw + cw) / 2, (bh + ch) / 2))
            can = Image.new("RGBA", (w, h), (0, 0, 0, 255))
            can.paste(z, (L["rect"][0], L["rect"][1]))
            if L["frame"] is not None:
                can.alpha_composite(L["frame"])
            for t0, t1, lay, _ in item["caps"]:
                if t0 <= t < t1:
                    can.alpha_composite(lay)
            p.stdin.write(can.convert("RGB").crop((0, 0, w2, h2)).tobytes())
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode != 0:
        raise RuntimeError("ffmpeg 가 mp4 를 만들지 못했습니다")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__ — 애니매틱</title>
<style>
*{box-sizing:border-box}html,body{margin:0;height:100%}
body{background:#14161b;color:#e9ebf0;font:15px/1.5 "Pretendard","Malgun Gothic","Apple SD Gothic Neo",sans-serif;display:flex;flex-direction:column}
header{padding:12px 20px;border-bottom:1px solid #2a2e37;display:flex;gap:16px;align-items:baseline;flex-wrap:wrap}
header h1{font-size:17px;margin:0}header span{color:#9aa1ae;font-size:13px}
main{flex:1;min-height:0;display:flex;gap:20px;padding:16px 20px}
#left{display:flex;flex-direction:column;align-items:center;gap:10px;min-width:0}
#stage{position:relative;height:min(74vh,calc((100vw - 40px) / var(--ratio)));aspect-ratio:var(--ratio);background:#000;overflow:hidden;border-radius:6px;flex:none}
#win{position:absolute;overflow:hidden}#win img{width:100%;height:100%;display:block;transform-origin:50% 50%}
#frame,#stage .cap{position:absolute;pointer-events:none}#frame{left:0;top:0;width:100%;height:100%}
#hud{position:absolute;left:8px;top:8px;background:rgba(0,0,0,.6);padding:2px 9px;border-radius:5px;font-size:12px;font-variant-numeric:tabular-nums}
#bar{position:relative;width:100%;height:26px;background:#22262e;border-radius:5px;cursor:pointer;overflow:hidden}
#bar i{position:absolute;top:0;height:100%;opacity:.75;border-right:2px solid #14161b}
#pos{position:absolute;top:0;width:2px;height:100%;background:#fff}
#ctl{display:flex;gap:8px;align-items:center;width:100%;font-variant-numeric:tabular-nums}
button,select{background:#2a2e37;color:#e9ebf0;border:0;border-radius:6px;padding:7px 14px;font:inherit;cursor:pointer}
button:hover{background:#353a45}#time{margin-left:auto;color:#9aa1ae}
#list{flex:1;min-width:260px;overflow:auto;border:1px solid #2a2e37;border-radius:8px}
.row{padding:10px 14px;border-bottom:1px solid #22262e;cursor:pointer}.row:hover{background:#1b1e25}.row.on{background:#232733}
.row b{display:inline-block;color:#fff;border-radius:4px;padding:0 7px;margin-right:8px;font-size:13px}
.row small{color:#9aa1ae}.row p{margin:4px 0 0}.row .v{color:#cfd3db}.row .s{color:#9aa1ae;font-size:13px}
footer{padding:6px 20px 12px;color:#727987;font-size:12px}
@media(max-width:820px){main{flex-direction:column}#stage{height:auto;width:min(100%,60vh*var(--ratio))}#list{min-height:200px}}
</style></head><body>
<header><h1>__TITLE__</h1><span>애니매틱 — 컷 길이대로 흘려 봅니다 · 스페이스 재생/멈춤 · ←→ 컷 이동</span></header>
<main><div id="left"><div id="stage"><div id="win"><img id="base" alt=""></div><img id="frame" alt="" hidden><div id="caps"></div><div id="hud"></div></div>
<div id="bar"><div id="pos"></div></div>
<div id="ctl"><button id="play">▶ 재생</button><select id="rate"><option value="1">1배속</option><option value="0.5">0.5배속</option><option value="1.5">1.5배속</option><option value="2">2배속</option></select><span id="time"></span></div></div>
<div id="list"></div></main>
<footer>그림은 자리와 흐름을 보는 용도입니다(최종 화질·움직임 아님). 주소 뒤에 ?t=3.2 를 붙이면 그 시각에서 멈춘 화면이 열립니다.</footer>
<audio id="au" preload="auto"></audio>
<script>
const D=__DATA__;const $=id=>document.getElementById(id);
document.documentElement.style.setProperty('--ratio',D.ratio);
const au=$('au');const hasAu=!!D.audio;if(hasAu)au.src=D.audio;
if(D.frame){$('frame').src=D.frame;$('frame').hidden=false}
let t=0,playing=false,last=0,cur=-1;
const esc=s=>String(s).replace(/[&<>]/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[m]));
D.cuts.forEach((c,i)=>{const e=document.createElement('i');e.style.left=(c.t0/D.dur*100)+'%';e.style.width=((c.t1-c.t0)/D.dur*100)+'%';e.style.background=c.color;$('bar').appendChild(e);
 const r=document.createElement('div');r.className='row';r.innerHTML=`<b style="background:${c.color}">${esc(c.id)}</b><small>${c.t0.toFixed(1)}~${c.t1.toFixed(1)}초 · ${esc(c.kind)}</small>`+(c.voice?`<p class="v">${esc(c.voice)}</p>`:'')+(c.screen?`<p class="s">화면 — ${esc(c.screen)}</p>`:'')+(c.overlay?`<p class="s">얹을 것 — ${esc(c.overlay)}</p>`:'')+(c.sfx?`<p class="s">효과음 — ${esc(c.sfx)}</p>`:'');
 r.onclick=()=>seek(c.t0+0.001);$('list').appendChild(r);
 c.caps.forEach(k=>{const m=document.createElement('img');m.className='cap';m.src=k.src;m.style.left=(k.x*100)+'%';m.style.top=(k.y*100)+'%';m.style.width=(k.w*100)+'%';m.hidden=true;$('caps').appendChild(m);k.el=m})});
$('bar').appendChild($('pos'));
function draw(){const i=D.cuts.findIndex(c=>t>=c.t0&&t<c.t1);const c=D.cuts[i];
 if(i!==cur){cur=i;document.querySelectorAll('.row').forEach((r,k)=>r.classList.toggle('on',k===i));
  if(c){$('base').src=c.src;const w=$('win').style;w.left=(c.rect[0]*100)+'%';w.top=(c.rect[1]*100)+'%';w.width=(c.rect[2]*100)+'%';w.height=(c.rect[3]*100)+'%';
   const on=document.querySelector('.row.on');if(on&&playing)on.scrollIntoView({block:'nearest'})}}
 $('win').style.visibility=c?'visible':'hidden';
 if(c)$('base').style.transform='scale('+(1+D.zoom*(t-c.t0)/(c.t1-c.t0)).toFixed(4)+')';
 D.cuts.forEach(x=>x.caps.forEach(k=>{k.el.hidden=!(t>=k.t0&&t<k.t1)}));
 $('hud').textContent=(c?c.id+' · ':'')+t.toFixed(2)+'s';$('pos').style.left=(t/D.dur*100)+'%';$('time').textContent=t.toFixed(1)+' / '+D.dur.toFixed(1)+'초'}
function seek(x){t=Math.max(0,Math.min(D.dur-0.001,x));if(hasAu)au.currentTime=t;draw()}
function setPlay(p){playing=p;$('play').textContent=p?'❚❚ 멈춤':'▶ 재생';if(hasAu){if(p){au.playbackRate=+$('rate').value;au.play().catch(()=>{})}else au.pause()}last=performance.now();if(p)requestAnimationFrame(tick)}
function tick(now){if(!playing)return;if(hasAu&&!au.paused){t=au.currentTime}else{t+=(now-last)/1000*+$('rate').value}last=now;
 if(t>=D.dur){t=D.dur-0.001;setPlay(false);draw();return}draw();requestAnimationFrame(tick)}
$('play').onclick=()=>{if(!playing&&t>=D.dur-0.05)seek(0);setPlay(!playing)};
$('rate').onchange=()=>{if(hasAu)au.playbackRate=+$('rate').value};
$('bar').onclick=e=>{const r=$('bar').getBoundingClientRect();seek((e.clientX-r.left)/r.width*D.dur)};
document.onkeydown=e=>{if(e.code==='Space'){e.preventDefault();$('play').onclick()}
 if(e.code==='ArrowRight'){const n=D.cuts.find(c=>c.t0>t+0.01);if(n)seek(n.t0+0.001)}
 if(e.code==='ArrowLeft'){const p=[...D.cuts].reverse().find(c=>c.t0<t-0.3);seek(p?p.t0+0.001:0)}};
const q=new URLSearchParams(location.search).get('t');seek(q?parseFloat(q):0);
</script></body></html>
"""
