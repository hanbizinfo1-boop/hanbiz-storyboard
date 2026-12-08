# 프롬프트 쓰는 법 — 이미지 · 모션 · 인물 유지

보드에 쓰는 것은 컷마다 두 가지다: `이미지프롬프트`(시작프레임 한 장) · `모션`(그 그림이 어떻게 움직이나).
`python sb.py prompts <폴더>` 가 이것들을 모아 `이미지_요청서.md` · `영상_발주표.md` 로 내보낸다.

## 1. 이미지 프롬프트

한 컷의 완성 프롬프트는 자동으로 이렇게 붙는다:

```
[인물 고정 서술문] + [컷의 이미지프롬프트] + [화풍] + [금지]
```

그래서 컷에는 **그 컷만의 것**을 쓴다. 인물 생김새·화풍·`no text` 를 컷마다 되풀이하지 않는다.

- **보이는 것을 쓴다.** 누가 · 어디서 · 무엇을 하는 중인지 · 빛이 어디서 오는지 · 화면의 어디에 있는지.
- **뜻이 흐린 말을 쓰지 않는다.** `beautiful` · `cinematic` · `stunning` 은 아무것도 정하지 않는다(점검이 잡는다). «따뜻한 주황색 오븐 불빛이 왼쪽에서» 처럼 쓴다.
- **화면 안 자리를 적는다.** `her face in the upper third of the frame` — 자막 자리(화면 58% 근처)와 안전 영역을 비워 두려면 주인공이 어디 있어야 하는지 먼저 정한다.
- **화면 방향을 적는다.** 세로면 `Vertical frame.` 으로 시작한다.
- **가장자리 10~15% 는 여백.** 피사체가 화면을 꽉 채우면 영상에서 카메라가 움직일 곳이 없다.
- **글자는 넣지 않는다.** 꼭 있어야 자연스러운 곳(메뉴판·지폐)만 «그 글자 그대로»라고 적는다. 서류·화면 속 글자는 편집에서 얹는다.

### 시작프레임 구도가 움직임을 정한다

카메라를 다룰 수단은 시작프레임 한 장과 글뿐이다. 구도가 안 맞으면 글로 시켜도 그 움직임이 안 나온다.

| 쓸 움직임 | 시작프레임을 이렇게 |
|---|---|
| 밀고 들어감 · 줌인 | 가운데가 가장 자세하게. 들어갈 곳에 볼 것이 있어야 한다 |
| 좌우로 돌림(팬) | 양쪽 모두에 볼 것. 한쪽이 비면 돌릴 곳이 없다 |
| 앞뒤로 이동(돌리) | 앞 · 가운데 · 뒤 깊이층을 분명히 나눈다 |
| 둘레를 돎(오빗) | 피사체를 가운데, 둘레에 돌 공간 |

### 화풍 본보기(보드의 `화풍` 에 넣는다)

- 다큐 사진: `Ordinary documentary photo shot on a full-frame camera, 35mm, available light, low natural saturation, real material textures, slight film grain. No CG, no illustration, no advertising gloss.`
- 방송 자료화면: `News b-roll frame shot on a handheld broadcast camera, flat fluorescent or overcast light, low saturation, slightly soft focus. No CG, no illustration.`

실제처럼 보여야 하는 컷에 «고급스럽게 · 영화처럼» 을 더하면 광고 포스터 결이 되어 반려된다.

## 2. 인물 유지

1. `인물` 에 **고정 서술문**을 영어로 못박는다 — 나이대 · 머리 · 옷 색과 재질 · 눈에 띄는 특징.
   `A Korean woman in her late 40s, black hair tied back under a white cotton cap, flour-dusted white apron over a grey long-sleeve shirt, calm tired eyes, no makeup.`
2. **인물 기준 그림을 먼저 만든다**(정면 상반신 · 고른 조명 · 단순한 배경). `그림/master_<번호>.png`.
3. 컷 그림을 만들 때 **기준 그림을 참고로 물린다.** 글 서술만으로는 얼굴이 유지되지 않는다. (이미지 요청서가 «먼저 열어 참고로 물릴 그림»을 컷마다 적어 준다.)
4. 다시 만들 때는 **한 번에 한 가지만** 바꾼다. 여러 가지를 같이 바꾸면 무엇이 효과였는지 모른다.

제품도 같다: 실제 제품 사진이 있으면 그 파일을 기준으로 쓴다.

## 3. 모션 지시

- **영어 20~40낱말, 움직임만.** 시작프레임에 이미 보이는 것은 다시 묘사하지 않는다.
- **한 컷에 카메라 움직임 하나.** `static camera with fast push-in` 처럼 어긋나면 실패한다(점검이 잡는다).
- **구체적인 동작.** `She blinks, then turns her head slightly toward the oven.` — «자연스럽게 움직인다» 는 아무것도 정하지 않는다.
- 지킬 것은 `Preserve …` 로: `Preserve her face and the apron.`
- 한 컷으로 이어져야 하면 `Single continuous take, no cuts, no scene changes.` 를 넣고 **끝 이미지는 주지 않는다**(시작·끝을 같이 주면 중간에 장면을 바꿔 붙이는 일이 있다).
- 빼고 싶은 것은 «없다»가 아니라 **원하는 것**으로 쓴다. `clean background` 대신 어떤 배경인지.

## 4. 영상으로 넘길 때

- **길이는 쓸 길이에 맞춰** 만든다(`생성초` ≥ `길이`, 모델 범위 안). 느리게 늘리거나 빠르게 줄이면 멈칫거린다.
- **소리 옵션은 끈다**(기본값이 켜져 있는 도구가 많다 — 효과음이 붙어 온다).
- **발주 전에 실제 금액을 확인**하고, 발주 뒤 누계를 적는다.
- **한 컷 먼저.** 결과를 눈으로 본 뒤 나머지를 낸다.
- 받은 뒤 볼 것: 컷 안에서 화면이 뚝 바뀌는 곳 · 손가락 · 뭉개진 글자 · 인물이 같은 사람인지 · 색이 앞뒤 컷과 이어지는지.
- 24fps 로 받은 영상을 60fps 타임라인에 그대로 놓으면 팬·회전이 계단처럼 끊긴다. 프레임 보간한 사본을 쓴다(`ffmpeg minterpolate`).

## 5. 이미지 요청서를 이미지 도구에 넘기기

`프롬프트/이미지_요청서.md` 는 자기완결형이다 — 저장 경로 · 크기 · 참고로 물릴 그림 · 완성 프롬프트가 컷마다 들어 있다.

- **Codex CLI**(내장 `image_gen` 은 구독 한도 안에서 돌아 장당 과금이 없다): 파일을 쓸 수 있는 샌드박스로, 작업 폴더를 보드가 있는 곳으로 두고 요청서를 프롬프트로 넘긴다.
  - bash: `codex exec --skip-git-repo-check -s workspace-write -C . < 프롬프트/이미지_요청서.md`
  - PowerShell: `Get-Content -Raw -Encoding utf8 프롬프트/이미지_요청서.md | codex exec --skip-git-repo-check -s workspace-write -C .`
  - 기본 샌드박스는 읽기 전용이라 `-s workspace-write` 가 없으면 그림을 저장하지 못한다. 처음이면 `codex login`.
  여러 장은 한 번에 몰아서(첫 장은 기동 시간이 붙는다). 동시에 두 개를 띄우지 않는다.
- **그 밖의 이미지 도구**: 요청서의 코드 상자를 한 장씩 붙여 넣고, 받은 그림을 «저장» 경로 이름으로 넣는다.

받은 그림은 `그림/` 에 컷 번호 이름으로 있으면 다음 `build` 에서 자동으로 들어간다.
