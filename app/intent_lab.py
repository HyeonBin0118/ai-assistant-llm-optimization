"""Launch a speech-only test service. This never opens the user's agenda."""
import argparse
import asyncio
import secrets
import webbrowser
from pathlib import Path
import uvicorn
from fastapi import Header, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from app.decision import inspect_save

class Candidate(BaseModel):
    text: str = Field(min_length=1, max_length=256)
    prediction: Literal["save","query","ask"]

from app.local_agenda import build_lab

async def serve(test_dir=None):
    token=secrets.token_urlsafe()
    app=build_lab(token)
    @app.post('/decision')
    async def classify(candidates: list[Candidate], authorization: str = Header(default="")):
        if not secrets.compare_digest(authorization.encode(), ("Bearer "+token).encode()):
            raise HTTPException(401)
        if not 1<=len(candidates)<=2:
            raise HTTPException(422)
        return [inspect_save(c.text,c.prediction) for c in candidates]

    port=18738 if test_dir else 18737
    if test_dir:
        test_dir.mkdir(parents=True,exist_ok=True)
        (test_dir/'session').write_text(token,encoding='ascii')

    @app.middleware("http")
    async def prevent_cache(request,call_next):
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["Referrer-Policy"]="no-referrer"
        return response

    instance=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,access_log=False))
    async def launch():
        while not instance.started:
            await asyncio.sleep(.1)
        webbrowser.open(f'http://127.0.0.1:{port}/static/intent-lab.html#local={token}')
    if not test_dir:
        asyncio.create_task(launch())
    await instance.serve()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--test-dir',type=Path)
    asyncio.run(serve(parser.parse_args().test_dir))
