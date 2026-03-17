# comfyui-audioslicer

ComfyUI custom node — **Audio Slicer 🎵✂️**

오디오를 일정 간격으로 자동 슬라이싱하는 노드입니다.  
Seed Generator(increment)와 연결해서 큐를 누를 때마다 다음 구간으로 자동 이동합니다.

---

## 설치

```bash
cd ComfyUI/custom_nodes/
git clone https://github.com/sujinkangdata11/comfyui-audioslicer
```

또는 ComfyUI Manager → **Install via Git URL** →  
`https://github.com/sujinkangdata11/comfyui-audioslicer`

---

## 노드: Audio Slicer 🎵✂️

### 입력

| 이름 | 타입 | 설명 |
|------|------|------|
| `audio` | AUDIO | 오디오 입력 |
| `skip_seconds` | INT | **Seed Generator(increment 20)** 를 연결 |
| `interval` | INT | 한 구간 길이(초). Seed Generator의 increment 값과 맞추기 (기본 20) |

### 출력

| 이름 | 타입 | 설명 |
|------|------|------|
| `AUDIO` | AUDIO | skip_seconds 이후 ~ 끝까지의 오디오 |
| `total_steps` | INT | 전체 몇 번 큐를 돌려야 하는지 (Seed Generator 최대값으로 활용) |

---

## 워크플로우 예시

```
[오디오 로드]
     │
     ▼
[Audio Slicer] ← skip_seconds ← [Seed Generator: start=0, increment=20]
     │
     ▼
[영상 생성 노드]
     │
     ▼
[Image Save / 저장]
     │
     ▼
[ImpactQueueTrigger] ← 자동 반복
```

### 4분(240초) 오디오 예시

- `interval` = 20
- `total_steps` 출력 = **12**  
- Seed Generator: start=**0**, increment=**20**, 12번 반복

| 큐 횟수 | skip_seconds | 구간 |
|---------|-------------|------|
| 1 | 0 | 0s ~ 끝 |
| 2 | 20 | 20s ~ 끝 |
| 3 | 40 | 40s ~ 끝 |
| ... | ... | ... |
| 12 | 220 | 220s ~ 끝 |

---

## 미리듣기

노드 실행 후 노드 안에 오디오 플레이어가 바로 표시됩니다.  
콘솔에도 구간 정보가 출력됩니다.

```
[AudioSlicer] 전체: 240.0s | 구간: 3/12 | 40s ~ 60s | 남은: 200.0s
```
