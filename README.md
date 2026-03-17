# comfyui-audioslicer

ComfyUI custom node — **Audio Slicer 🎵✂️**

오디오를 넣으면 총 길이를 자동 계산하고,  
큐를 누를 때마다 interval씩 앞을 잘라서 출력합니다.  
마지막 구간이 끝나면 **자동으로 큐를 정지**합니다.  
**Seed Generator, ImpactQueueTrigger 외부 노드 불필요.**

---

## 설치

```bash
cd ComfyUI/custom_nodes/
git clone https://github.com/sujinkangdata11/audioslicer
```

또는 ComfyUI Manager → **Install via Git URL** →  
`https://github.com/sujinkangdata11/audioslicer`

---

## 노드: Audio Slicer 🎵✂️

### 입력

| 이름 | 타입 | 설명 |
|------|------|------|
| `audio` | AUDIO | 오디오 입력 |
| `interval` | INT | 한 구간 길이(초), 기본 20 |
| `reset` | BOOLEAN | ON → 카운터를 즉시 0으로 리셋 |

### 출력

| 이름 | 타입 | 설명 |
|------|------|------|
| `AUDIO` | AUDIO | 현재 skip ~ 끝까지의 오디오 |
| `queue_trigger` | BOOLEAN | True=계속 / False=마지막→정지. ImpactQueueTrigger에 연결 |
| `segment_index` | INT | 현재 구간 번호 (0-based) |
| `total_steps` | INT | 전체 구간 수 (오디오 총 길이 ÷ interval) |

---

## 워크플로우

```
[오디오 로드]
     │
     ▼
[Audio Slicer 🎵✂️]
     │              └─ queue_trigger ──► [ImpactQueueTrigger]
     ▼
[영상 생성 노드]
     │
     ▼
[Image Save]
```

Seed Generator 없이 노드 혼자서 카운터를 관리합니다.  
`queue_trigger` 출력을 ImpactQueueTrigger 의 `trigger` 입력에 연결하면  
마지막 구간에서 자동으로 큐가 멈춥니다.

---

## 4분(240초) 오디오 예시

- `interval` = 20 → `total_steps` = **12** 자동 출력

| 큐 횟수 | 구간 | queue_trigger |
|---------|------|--------------|
| 1 | 0s ~ 끝 | True |
| 2 | 20s ~ 끝 | True |
| 3 | 40s ~ 끝 | True |
| ... | ... | True |
| 12 | 220s ~ 끝 | **False → 정지** |

---

## 노드 미리듣기 & 콘솔 로그

노드 실행 후 오디오 플레이어가 노드 안에 바로 표시됩니다.

```
[AudioSlicer] 전체: 240.0s | 구간: 3/12 | 40s ~ 60s | 남은: 200.0s | ▶ 계속
[AudioSlicer] 전체: 240.0s | 구간: 12/12 | 220s ~ 240s | 남은: 20.0s | 🛑 LAST → 큐 정지
```
