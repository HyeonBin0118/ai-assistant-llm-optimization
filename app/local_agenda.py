"""Single-user desktop launcher. Run from the repository root."""
import argparse
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
import secrets
import webbrowser

import uvicorn
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware


def build(path, token):
    os.environ.update(DATABASE_URL="sqlite:///" + path.resolve().as_posix(),
                      SECRET_KEY=secrets.token_urlsafe(), OPENAI_API_KEY="")
    from app.core.deps import get_db, get_current_user, oauth2_scheme
    from app.database import Base, engine, SessionLocal
    from app.models.user import User
    from app.routers import schedules, notifications
    from app.services.scheduler import check_due_notifications, check_overdue_followups
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_dayline_owner_time ON schedules (user_id, start_at)")
    with SessionLocal.begin() as db:
        if not db.get(User, 1):
            db.add(User(id=1, email="local@example.invalid", hashed_password="disabled"))

    def owner(token_in=Depends(oauth2_scheme), db=Depends(get_db)):
        if not secrets.compare_digest(token_in.encode(), token.encode()):
            raise HTTPException(401)
        return db.get(User, 1)

    async def tick():
        while True:
            try:
                await asyncio.to_thread(check_due_notifications)
                await asyncio.to_thread(check_overdue_followups)
            except Exception:
                import logging
                logging.exception("Reminder check failed")
            await asyncio.sleep(5)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(tick())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            await speech.stop()
            engine.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    app.dependency_overrides[get_current_user] = owner
    from app.speech import attach
    speech = attach(app, owner)
    app.include_router(schedules.router)
    app.include_router(notifications.router)
    @app.middleware("http")
    async def fresh_assets(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.mount("/static", StaticFiles(directory="app/static"))
    return app


def build_lab(token):
    """Run the evaluation without opening the personal database or scheduling jobs."""
    from app.speech import attach
    bearer = OAuth2PasswordBearer(tokenUrl="/unused")

    def owner(value=Depends(bearer)):
        if not secrets.compare_digest(value.encode(), token.encode()):
            raise HTTPException(401)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await session.stop()

    server = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    server.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])
    session = attach(server, owner)
    server.mount("/static", StaticFiles(directory="app/static"))
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-dir", type=Path)
    parser.add_argument("--lab", action="store_true", default=os.getenv("DAYLINE_LAB") == "1")
    args = parser.parse_args()
    folder = args.test_dir or Path.home() / ".dayline"
    if args.test_dir or not args.lab:
        folder.mkdir(parents=True, exist_ok=True)
    key = secrets.token_urlsafe()
    server = build_lab(key) if args.lab else build(folder / "agenda.sqlite3", key)
    port = 18726 if args.test_dir else (18730 if args.lab else 18725)
    if args.test_dir:
        (folder / "session").write_text(key, encoding="ascii")

    async def serve():
        instance = uvicorn.Server(uvicorn.Config(server, host="127.0.0.1", port=port, access_log=False))
        async def launch():
            while not instance.started:
                await asyncio.sleep(.1)
            page = "speech-lab.html?standalone" if args.lab else "agenda.html"
            webbrowser.open(f"http://127.0.0.1:{port}/static/{page}{'&' if args.lab else '?'}v=34#local={key}")
        if not args.test_dir:
            asyncio.create_task(launch())
        await instance.serve()
    asyncio.run(serve())
