import torch
import torchaudio
import os
import uuid
import math
import folder_paths


def _save_preview(waveform, sample_rate, prefix="audio_slicer"):
    try:
        temp_dir = folder_paths.get_temp_directory()
        os.makedirs(temp_dir, exist_ok=True)
        filename = f"{prefix}_{uuid.uuid4().hex[:8]}.flac"
        filepath = os.path.join(temp_dir, filename)
        torchaudio.save(filepath, waveform[0], sample_rate, format="flac")
        return [{"filename": filename, "subfolder": "", "type": "temp"}]
    except Exception as e:
        print(f"[AudioSlicer] 미리듣기 저장 실패: {e}")
        return []


class AudioSlicer:
    """
    AudioSlicer
    ───────────
    Seed Generator(increment 20) → skip_seconds 에 연결.
    큐를 누를 때마다 Seed Generator가 20씩 올려주면
    이 노드는 그 값만큼 앞을 잘라서 끝까지 출력.

    출력:
      AUDIO          - skip 이후 ~ 끝까지의 오디오
      total_steps    - 전체 몇 번 큐를 돌려야 하는지
                       (= Seed Generator 의 최대값으로 쓰면 됨)
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
                "skip_seconds": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 99999,
                        "step": 1,
                        "tooltip": "Seed Generator(increment 20)를 연결하세요.",
                    },
                ),
                "interval": (
                    "INT",
                    {
                        "default": 20,
                        "min": 1,
                        "max": 9999,
                        "step": 1,
                        "tooltip": "한 구간의 길이(초). Seed Generator의 increment와 같은 값으로 맞추세요.",
                    },
                ),
            }
        }

    RETURN_TYPES = ("AUDIO", "INT")
    RETURN_NAMES = ("AUDIO", "total_steps")
    FUNCTION = "run"
    CATEGORY = "audio"
    OUTPUT_NODE = True  # 노드 자체 미리듣기 활성화

    def run(self, audio, skip_seconds: int, interval: int):
        waveform = audio["waveform"]       # (batch, channels, samples)
        sample_rate = audio["sample_rate"]
        total_samples = waveform.shape[-1]
        total_duration = total_samples / sample_rate

        # 전체 구간 수 (= Seed Generator 가 몇 번 돌아야 하는지)
        total_steps = math.ceil(total_duration / interval)

        # 자르기
        skip_samples = int(skip_seconds * sample_rate)
        if skip_samples >= total_samples:
            trimmed = torch.zeros(
                waveform.shape[0], waveform.shape[1], 1, dtype=waveform.dtype
            )
        else:
            trimmed = waveform[:, :, skip_samples:]

        result_audio = {"waveform": trimmed, "sample_rate": sample_rate}

        # 현재 구간 정보
        seg_index = skip_seconds // interval + 1
        seg_end = min(skip_seconds + interval, total_duration)
        remaining = trimmed.shape[-1] / sample_rate

        print(
            f"[AudioSlicer] 전체: {total_duration:.1f}s | "
            f"구간: {seg_index}/{total_steps} | "
            f"{skip_seconds}s ~ {seg_end:.0f}s | "
            f"남은: {remaining:.1f}s"
        )

        # 미리듣기
        preview = _save_preview(trimmed, sample_rate)
        ui_text = (
            f"🎵  구간 {seg_index} / {total_steps}  |  "
            f"{skip_seconds}s ~ {seg_end:.0f}s  |  "
            f"남은: {remaining:.1f}s  |  total_steps = {total_steps}"
        )

        return {
            "ui": {"audio": preview, "text": [ui_text]},
            "result": (result_audio, total_steps),
        }


NODE_CLASS_MAPPINGS = {
    "AudioSlicer": AudioSlicer,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AudioSlicer": "Audio Slicer 🎵✂️",
}
