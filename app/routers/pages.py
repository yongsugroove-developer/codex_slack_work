from __future__ import annotations

import secrets

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from requests import RequestException

from app.repository import DEFAULT_USER_ID

router = APIRouter(tags=["pages"])


@router.get("/")
def dashboard_page(request: Request) -> object:
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "app_name": request.app.state.settings.app_name,
        },
    )


@router.get("/auth/google/login")
def google_login(request: Request) -> RedirectResponse:
    google_service = request.app.state.google_service
    if not google_service.is_configured():
        raise HTTPException(status_code=400, detail="Google OAuth 환경 변수가 설정되지 않았습니다.")

    state = secrets.token_urlsafe(24)
    request.app.state.oauth_states.add(state)
    return RedirectResponse(google_service.build_login_url(state), status_code=302)


@router.get("/auth/google/callback")
def google_callback(code: str, state: str, request: Request) -> RedirectResponse:
    if state not in request.app.state.oauth_states:
        raise HTTPException(status_code=400, detail="유효하지 않은 OAuth state 입니다.")

    request.app.state.oauth_states.discard(state)
    google_service = request.app.state.google_service
    repository = request.app.state.repository

    try:
        token_payload = google_service.exchange_code(code)
    except RequestException as error:
        raise HTTPException(status_code=502, detail=f"Google 인증 교환에 실패했습니다: {error}") from error

    repository.save_google_connection(
        access_token=token_payload["access_token"],
        refresh_token=token_payload.get("refresh_token"),
        token_expiry=token_payload.get("token_expiry"),
        scope=token_payload["scope"],
        user_id=DEFAULT_USER_ID,
    )
    return RedirectResponse(url="/?connected=google", status_code=302)
