"""Local-only speech input. No file uploads to external services."""
import asyncio
import json
import os
from pathlib import Path
import subprocess

from fastapi import Depends, HTTPException, Request


def attach(app, user):
    home = Path.home() / "Desktop" / "windows-ai-assistant"
    python = Path(os.getenv("DAYLINE_SPEECH_PYTHON", home / ".venv/Scripts/python.exe"))
    model = Path(os.getenv("DAYLINE_SPEECH_MODEL", home / "data/speech-models/small"))
    worker = Path(__file__).with_name("speech_worker.py")
    busy = asyncio.Lock()

    def ready():
        return python.is_file() and all((model / f).is_file() for f in
                                        ("model.bin", "tokenizer.json", "config.json"))

    @app.get("/speech", dependencies=[Depends(user)])
    def availability():
        return {"available": ready()}

    @app.post("/speech", dependencies=[Depends(user)])
    async def recognize(request: Request):
        if not ready():
            raise HTTPException(503, "로컬 Whisper 모델 경로를 확인해 주세요.")
        if busy.locked():
            raise HTTPException(409, "앞선 음성을 처리하고 있어요.")
        if request.headers.get("content-type", "").split(";")[0] not in (
            "audio/webm", "audio/wav", "audio/ogg", "audio/mp4"):
            raise HTTPException(415, "지원하지 않는 오디오 형식입니다.")
        async with busy:
            data = bytearray()
            async for part in request.stream():
                if len(data) + len(part) > 1_500_000:
                    raise HTTPException(413, "15초 안에 말해 주세요.")
                data.extend(part)
            if not data:
                raise HTTPException(422, "음성이 비어 있어요.")
            try:
                proc = await asyncio.to_thread(
                    subprocess.run,
                    [str(python), "-I", "-B", str(worker), str(model)],
                    input=bytes(data), capture_output=True, timeout=50, check=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    env={**os.environ, "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"})
                text = json.loads(proc.stdout)["text"].strip()
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                raise HTTPException(422, "음성을 해석하지 못했어요. 모델과 녹음 상태를 확인해 주세요.") from None
            if not text:
                raise HTTPException(422, "목소리가 들리지 않았어요. 다시 시도해 주세요.")
            return {"text": text}
