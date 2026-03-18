import torch
import torchaudio
import os
import uuid
import json
import math
import folder_paths


# ──────────────────────────────────────────────
# 상태 파일 (ComfyUI temp 폴더에 저장)
# ──────────────────────────────────────────────
def _state_path():
    return os.path.join(folder_paths.get_temp_directory(), "audio_slicer_state.json")


def _load_skip() -> float:
    try:
        with open(_state_path(), "r") as f:
            return float(json.load(f).get("current_skip", 0.0))
    except Exception:
        return 0.0


def _save_skip(value: float):
    try:
        os.makedirs(folder_paths.get_temp_directory(), exist_ok=True)
        with open(_state_path(), "w") as f:
            json.dump({"current_skip": value}, f)
    except Exception as e:
        print(f"[AudioSlicer] 상태 저장 실패: {e}")


def _save_preview(waveform, sample_rate):
    try:
        temp_dir = folder_paths.get_temp_directory()
        os.makedirs(temp_dir, exist_ok=True)
        filename = f"audio_slicer_{uuid.uuid4().hex[:8]}.flac"
        torchaudio.save(
            os.path.join(temp_dir, filename),
            waveform[0], sample_rate, format="flac"
        )
        return [{"filename": filename, "subfolder": "", "type": "temp"}]
    except Exception as e:
        print(f"[AudioSlicer] 미리듣기 저장 실패: {e}")
        return []


# ──────────────────────────────────────────────
# AudioSlicer 노드
# ──────────────────────────────────────────────
class AudioSlicer:
    """
    AudioSlicer 🎵✂️
    ─────────────────────────────────────────────────────────
    외부 Seed Generator 없이 혼자서 동작.

    ① 오디오를 연결하면 총 길이(초)를 자동 파악
    ② 큐를 누를 때마다 내부 카운터가 interval 씩 증가
    ③ 마지막 구간이 끝나면 queue_trigger = False 를 출력
       → ImpactQueueTrigger 에 연결하면 큐 자동 정지

    입력
      audio     : 오디오
      interval  : 한 구간 길이(초), 기본 20
      reset     : ON → 카운터를 즉시 0으로 리셋

    출력
      AUDIO           : 현재 skip ~ 끝까지의 오디오
      queue_trigger   : True(계속) / False(마지막→정지)
                        ImpactQueueTrigger.trigger 에 연결
      segment_index   : 현재 구간 번호 (0-based)
      total_steps     : 전체 구간 수 (오디오 길이 / interval)
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
                "interval": (
                    "INT",
                    {
                        "default": 20,
                        "min": 1,
                        "max": 9999,
                        "step": 1,
                        "tooltip": "한 구간 길이(초). 기본 20초.",
                    },
                ),
                "reset": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "label_on":  "↺ 처음부터",
                        "label_off": "▶ 계속 진행",
                    },
                ),
            }
        }

    RETURN_TYPES  = ("AUDIO", "INT", "INT")
    RETURN_NAMES  = ("AUDIO", "segment_index", "total_steps")
    FUNCTION      = "run"
    CATEGORY      = "audio"
    OUTPUT_NODE   = True   # 노드 자체 미리듣기 활성화

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        # 캐시 무시 → 매 큐마다 항상 재실행
        return float("nan")

    def run(self, audio, interval: int, reset: bool):
        waveform      = audio["waveform"]          # (batch, ch, samples)
        sample_rate   = audio["sample_rate"]
        total_samples = waveform.shape[-1]
        total_dur     = total_samples / sample_rate          # 오디오 총 길이(초)
        total_steps   = math.ceil(total_dur / interval)     # 전체 구간 수

        # ── ① 카운터 읽기 ────────────────────────────────
        if reset:
            current_skip = 0.0
            _save_skip(0.0)
        else:
            current_skip = _load_skip()

        # ── ② 모든 구간 완료 → 에러로 정지 (LoadImagesFromDir 방식) ──
        if current_skip >= total_dur:
            _save_skip(0.0)   # 다음번을 위해 리셋
            raise StopIteration(
                f"✅ AudioSlicer 완료! "
                f"총 {total_steps}구간 ({total_dur:.1f}s) 모두 처리했습니다."
            )

        seg_index = int(current_skip / interval)             # 0-based
        seg_end   = min(current_skip + interval, total_dur)

        # ── ③ 오디오 자르기 ──────────────────────────────
        skip_samples = int(current_skip * sample_rate)
        trimmed      = waveform[:, :, skip_samples:]
        result_audio = {"waveform": trimmed, "sample_rate": sample_rate}
        remaining    = trimmed.shape[-1] / sample_rate

        # ── ④ 다음 큐를 위해 카운터 저장 ────────────────
        _save_skip(current_skip + interval)

        # ── ⑤ 콘솔 로그 ──────────────────────────────────
        is_last = (seg_index + 1) >= total_steps
        print(
            f"[AudioSlicer] "
            f"전체: {total_dur:.1f}s | "
            f"구간: {seg_index + 1}/{total_steps} | "
            f"{current_skip:.0f}s ~ {seg_end:.0f}s | "
            f"남은: {remaining:.1f}s"
            + (" | 🛑 다음 큐에서 정지" if is_last else "")
        )

        # ── ⑥ 노드 안 텍스트 표시 + 미리듣기 ────────────
        preview = _save_preview(trimmed, sample_rate)
        ui_text = (
            f"{'🛑 LAST' if is_last else '🎵'}  "
            f"구간 {seg_index + 1} / {total_steps}  │  "
            f"{current_skip:.0f}s ~ {seg_end:.0f}s  │  "
            f"남은: {remaining:.1f}s"
        )

        return {
            "ui": {"audio": preview, "text": [ui_text]},
            "result": (result_audio, seg_index, total_steps),
        }


# ──────────────────────────────────────────────
NODE_CLASS_MAPPINGS = {
    "AudioSlicer": AudioSlicer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AudioSlicer": "Audio Slicer 🎵✂️",
}
