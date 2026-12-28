import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.breeze import BreezeError, BreezeLoginRequired, build_login_url, save_login

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/breeze", tags=["Breeze login"])


async def read_api_session(request: Request) -> str:
    """Find API_Session in the address, or in the form if Breeze posts it."""
    values = [*request.query_params.items()]
    if request.method == "POST":
        values += (await request.form()).items()
    for name, value in values:
        if name.lower().replace("_", "") == "apisession" and isinstance(value, str) and value:
            return value
    raise HTTPException(status_code=400, detail="Breeze did not send a session. Open /api/breeze/login to log in.")


@router.get("/login")
def login() -> RedirectResponse:
    """Open this in the browser to log in to Breeze."""
    try:
        return RedirectResponse(build_login_url())
    except BreezeLoginRequired as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.api_route("/callback", methods=["GET", "POST"], include_in_schema=False)
def callback(
    api_session: Annotated[str, Depends(read_api_session)], db: Annotated[Session, Depends(get_db)]
) -> HTMLResponse:
    """Breeze sends the browser here after login; this saves the session."""
    try:
        save_login(db, api_session)
    except BreezeLoginRequired as error:
        logger.error("Breeze login failed: %s", error)
        raise HTTPException(status_code=400, detail="Breeze did not accept this login. Please log in again.") from error
    except BreezeError as error:
        logger.error("Breeze login failed: %s", error)
        raise HTTPException(status_code=502, detail="Could not reach Breeze. Please try again.") from error
    return HTMLResponse("<h1>Breeze connected</h1><p>The session is saved. You can close this page.</p>")
