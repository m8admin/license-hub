import time
from fastapi import APIRouter, HTTPException, Request, Response
from app.models import PinRequest, TokenResponse
from app.security import verify_pin, create_token, verify_token
from app.config import DASHBOARD_AUTH_HOURS

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/verify", response_model=TokenResponse)
def verify(req: PinRequest, response: Response):
    if not verify_pin(req.pin):
        raise HTTPException(status_code=401, detail="Invalid PIN")
    token, expires = create_token()
    response.set_cookie(
        "auth_token", token, httponly=True, samesite="strict",
        max_age=int(expires.timestamp() - time.time()),
    )
    return TokenResponse(token=token, expires_in=DASHBOARD_AUTH_HOURS * 3600)


def require_auth(request: Request):
    token = request.cookies.get("auth_token") or request.headers.get("Authorization", "").removeprefix("Bearer ")
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")
    payload = verify_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload
