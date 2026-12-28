from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from src.api.render import token_css

router = APIRouter(include_in_schema=False)


def _dist() -> Path:
    return Path(__file__).resolve().parents[2] / "web" / "dist"


@router.get("/app")
def app_root(request: Request) -> RedirectResponse:
    query = request.url.query
    return RedirectResponse(f"/app/?{query}" if query else "/app/", status_code=status.HTTP_308_PERMANENT_REDIRECT)


@router.get("/app/")
@router.get("/app/index.html")
def index(request: Request) -> HTMLResponse:
    page = (_dist() / "index.html").read_text().replace("{{bot}}", request.app.state.services.settings.bot_username)
    return HTMLResponse(page, headers={"Cache-Control": "no-cache"})


@router.get("/app/assets/{name}")
def asset(name: str) -> FileResponse:
    if "\x00" in name:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    folder = (_dist() / "assets").resolve()
    file = (folder / name).resolve()
    if file.parent != folder or not file.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.get("/app/early.js")
def early() -> FileResponse:
    return FileResponse(
        _dist() / "early.js", media_type="text/javascript", headers={"Cache-Control": "public, max-age=3600"}
    )


@router.get("/app/highlight.css")
async def highlight_css() -> Response:
    return Response(token_css(), media_type="text/css", headers={"Cache-Control": "public, max-age=86400"})
