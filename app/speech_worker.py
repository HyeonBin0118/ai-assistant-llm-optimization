"""Offline one-shot speech worker. Only PCM samples in memory, no voice files."""
import io
import json
import sys

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio


def transcribe(data, model):
    audio = decode_audio(io.BytesIO(data))
    if len(audio) > 16000 * 17:
        raise ValueError("Audio too long")
    segments, _ = model.transcribe(audio, language="ko", beam_size=3, vad_filter=True,
                                   initial_prompt="한국어 일정 관리. 오늘, 내일, 오전, 오후, 일정 조회, 회의, 약속, 알림.",
                                   condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segments).strip()


if __name__ == "__main__":
    engine = WhisperModel(sys.argv[1], device="cpu", compute_type="int8",
                          cpu_threads=4, local_files_only=True)
    result = transcribe(sys.stdin.buffer.read(), engine)
    print(json.dumps({"text": result}, ensure_ascii=True))
