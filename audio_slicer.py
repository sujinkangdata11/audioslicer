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

    입력
      audio           : 오디오
      interval        : 한 구간 길이(초), 기본 20
      start_from_clip : 몇 번째 클립부터 시작할지
                        1 = 첫번째 클립부터 (0초~)
                        2 = 두번째 클립부터 (20초~)
                        3 = 세번째 클립부터 (40초~) ...

    출력
      AUDIO           : 현재 구간 ~ 끝까지의 오디오
      segment_index   : 현재 구간 번호 (0-based)
      total_steps     : 전체 구간 수
      segment_info    : "3 / 12  (40s ~ 60s)" 형태 문자열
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
                "start_from_clip": (
                    "INT",
                    {
                        "default": 1,
                        "min": 1,
                        "max": 9999,
                        "step": 1,
                        "tooltip": "몇 번째 클립부터 시작. 1=처음부터, 2=두번째 클립부터, 3=세번째...",
                    },
                ),
            }
        }

    RETURN_TYPES  = ("AUDIO", "INT", "INT", "STRING")
    RETURN_NAMES  = ("AUDIO", "segment_index", "total_steps", "segment_info")
    FUNCTION      = "run"
    CATEGORY      = "audio"
    OUTPUT_NODE   = True

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def run(self, audio, interval: int, start_from_clip: int):
        waveform      = audio["waveform"]
        sample_rate   = audio["sample_rate"]
        total_samples = waveform.shape[-1]
        total_dur     = total_samples / sample_rate
        total_steps   = math.ceil(total_dur / interval)

        # ── ① start_from_clip 으로 시작점 계산 ──────────
        # 예: start_from_clip=3, interval=20 → start_skip=40초
        start_skip = float((start_from_clip - 1) * interval)
        saved_skip = _load_skip()

        # 저장된 값이 시작점보다 작으면 → 새 시작점으로 점프
        if saved_skip < start_skip:
            current_skip = start_skip
            _save_skip(start_skip)
        else:
            current_skip = saved_skip

        # ── ② 모든 구간 완료 → 에러로 정지 ─────────────
        if current_skip >= total_dur:
            _save_skip(0.0)
            raise StopIteration(
                f"✅ AudioSlicer 완료! "
                f"총 {total_steps}구간 ({total_dur:.1f}s) 모두 처리했습니다."
            )

        seg_index = int(current_skip / interval)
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

        # ── ⑥ 노드 안 텍스트 + 미리듣기 ─────────────────
        preview = _save_preview(trimmed, sample_rate)
        ui_text = (
            f"{'🛑 LAST' if is_last else '🎵'}  "
            f"구간 {seg_index + 1} / {total_steps}  │  "
            f"{current_skip:.0f}s ~ {seg_end:.0f}s  │  "
            f"남은: {remaining:.1f}s"
        )
        segment_info = f"{seg_index + 1} / {total_steps}  ({current_skip:.0f}s ~ {seg_end:.0f}s)"

        return {
            "ui": {"audio": preview, "text": [ui_text]},
            "result": (result_audio, seg_index, total_steps, segment_info),
        }


# ──────────────────────────────────────────────
NODE_CLASS_MAPPINGS = {
    "AudioSlicer": AudioSlicer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AudioSlicer": "Audio Slicer 🎵✂️",
}
