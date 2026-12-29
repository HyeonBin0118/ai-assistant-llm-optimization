"""Offline reusable speech worker. Only PCM samples in memory, no voice files."""
import os
import io
import re
import numpy as np
from pathlib import Path
import json
import sys

cuda = __name__ == "__main__" and "--cuda" in sys.argv
if cuda and os.name == "nt":
    folder = os.environ.get("DAYLINE_CUDA_LIB")
    if folder and Path(folder).is_absolute() and (Path(folder) / "cublas64_12.dll").is_file():
        handle = os.add_dll_directory(folder)
        os.environ["PATH"] = folder + os.pathsep + os.environ["PATH"]

from faster_whisper import WhisperModel
from faster_whisper.audio import decode_audio


HINT = "한국어 일정 관리. 오늘, 내일, 오전, 오후, 일정 조회, 회의, 약속, 알림."
ALT_HINT = "오늘, 내일, 모레, 이번 주, 다음 주, 오전, 오후, 저녁, 일정, 약속, 회의, 알림, 예약."


def possible_echo(text, hint=HINT):
    words = re.findall(r"[가-힣]+", text)
    return (len(set(words)) >= 3 and not re.search(r"[0-9a-zA-Z]", text)
            and set(words) <= set(re.findall(r"[가-힣]+", hint)))


def decode(audio, model, hint):
    segments, _ = model.transcribe(audio, language="ko", beam_size=3, vad_filter=True,
                                   initial_prompt=hint, condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segments).strip()


def transcribe(data, model, alternate=False):
    audio = decode_audio(io.BytesIO(data))
    if len(audio) > 16000 * 17:
        raise ValueError("Audio too long")
    hint = ALT_HINT if alternate else HINT
    text = decode(audio, model, hint)
    quiet = alternate and (not len(audio) or float(np.mean(audio ** 2)) < 10 ** (-36 / 10))
    if text and (quiet or possible_echo(text, hint)):
        check = decode(audio, model, None)
        if re.sub(r"[\W_]", "", check) != re.sub(r"[\W_]", "", text):
            return ""
    return text


if __name__ == "__main__":
    engine = WhisperModel(sys.argv[1], device="cuda" if cuda else "cpu",
                          compute_type="float16" if cuda else "int8",
                          cpu_threads=4, local_files_only=True)
    if "--stream" not in sys.argv:
        print(json.dumps({"text": transcribe(sys.stdin.buffer.read(), engine)}))
    else:
        source = sys.stdin.buffer
        while True:
            header = source.read(4)
            if len(header) != 4:
                break
            size = int.from_bytes(header, "big")
            # Top bit selects the experimental prompt for this frame only.
            alternate = bool(size & (1 << 31))
            size &= 0x7fffffff
            if not 0 < size <= 1_500_000:
                break
            data = source.read(size)
            if len(data) != size:
                break
            try:
                print(json.dumps({"text": transcribe(data, engine, alternate), "device": "GPU" if cuda else "CPU"}), flush=True)
            except Exception:
                if cuda:
                    # A runtime/driver failure may leave the GPU context unusable.
                    break
                print('{"error":"decode"}', flush=True)
            finally:
                del data
