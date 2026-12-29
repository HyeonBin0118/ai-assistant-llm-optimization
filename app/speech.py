"""Local-only speech input. No file uploads to external services."""
import asyncio
import json
import os
from pathlib import Path
import subprocess

from fastapi import Depends, HTTPException, Request


class SpeechSession:
    """One single-flight local worker. Discard the pipe on timeout or cancellation."""
    def __init__(self, python, model, idle=180):
        self.command = [str(python), "-I", "-B", str(Path(__file__).with_name("speech_worker.py")),
                        str(model), "--stream"]
        self.cuda = os.getenv("DAYLINE_DEVICE", "cpu").lower() == "cuda"
        self.device = None
        self.idle = idle
        self.timer = None
        self.process = None
        self.lock = asyncio.Lock()

    def disarm(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None

    async def stop(self):
        self.disarm()
        proc, self.process = self.process, None
        if proc is not None:
            proc.stdin.close()
            try:
                await asyncio.wait_for(proc.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                if proc.returncode is None:
                    try:
                        proc.kill()
                    except ProcessLookupError:
                        pass
                await proc.wait()
            try:
                await proc.stdin.wait_closed()
                await proc.stdout.read()
            except (BrokenPipeError, ConnectionResetError):
                pass

    async def expire(self, handle):
        async with self.lock:
            if self.timer is handle:
                await self.stop()

    def arm(self):
        loop = asyncio.get_running_loop()
        handle = loop.call_later(self.idle, lambda: loop.create_task(self.expire(handle)))
        self.timer = handle

    async def ensure(self):
        self.disarm()
        if self.process is None or self.process.returncode is not None:
            await self.stop()
            self.process = await asyncio.create_subprocess_exec(
                *self.command, *(["--cuda"] if self.cuda else []),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                env={**os.environ, "HF_HUB_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"})
        return self.process

    async def prepare(self):
        async with self.lock:
            await self.ensure()
            self.arm()

    async def exchange(self, data, alternate=False):
        proc = await self.ensure()
        header = len(data) | (int(alternate) << 31)
        proc.stdin.write(header.to_bytes(4, "big"))
        proc.stdin.write(data)
        await proc.stdin.drain()
        reply = await proc.stdout.readline()
        if not reply:
            raise BrokenPipeError("Speech process exited")
        result = json.loads(reply)
        self.device = result.get("device")
        return result["text"].strip()

    async def recognize(self, data, alternate=False):
        async with self.lock:
            try:
                # If a cached process died, retry once with a clean pipe.
                try:
                    return await asyncio.wait_for(self.exchange(data, alternate), timeout=45)
                except (BrokenPipeError, ConnectionResetError):
                    await self.stop()
                    self.cuda = False
                    return await asyncio.wait_for(self.exchange(data, alternate), timeout=8)
            except BaseException:
                await self.stop()
                raise
            finally:
                if self.process is not None:
                    self.arm()


def attach(app, user):
    home = Path.home() / "Desktop" / "windows-ai-assistant"
    python = Path(os.getenv("DAYLINE_SPEECH_PYTHON", home / ".venv/Scripts/python.exe"))
    model = Path(os.getenv("DAYLINE_SPEECH_MODEL", home / "data/speech-models/small"))
    session = SpeechSession(python, model)
    busy = asyncio.Lock()

    def ready():
        return python.is_file() and all((model / f).is_file() for f in
                                        ("model.bin", "tokenizer.json", "config.json"))

    @app.get("/speech", dependencies=[Depends(user)])
    def availability():
        return {"available": ready()}

    @app.post("/speech/prepare", dependencies=[Depends(user)])
    async def prepare():
        if not ready():
            return {"available": False}
        if busy.locked():
            raise HTTPException(409, "앞선 음성을 처리하고 있어요.")
        try:
            await session.prepare()
        except OSError:
            raise HTTPException(503, "로컬 음성 환경을 시작하지 못했어요.") from None
        return {"available": True}

    @app.post("/speech", dependencies=[Depends(user)])
    async def recognize(request: Request, alternate: bool = False):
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
                text = await session.recognize(data, alternate)
            except (OSError, ValueError, KeyError, asyncio.TimeoutError):
                raise HTTPException(422, "음성을 해석하지 못했어요. 모델과 녹음 상태를 확인해 주세요.") from None
            if not text:
                raise HTTPException(422, headers={"X-Dayline-Empty": "1"}, detail="음성을 확실히 구분하지 못했어요. 마이크를 확인하고 다시 읽어 주세요.")
            return {"text": text, "device": session.device}

    return session
