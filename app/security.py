import bcrypt
import jwt
from datetime import datetime, timedelta, timezone
from app.config import PIN_HASH, JWT_SECRET, DASHBOARD_AUTH_HOURS
from app.database import get_db


def verify_pin(pin: str) -> bool:
    return bcrypt.checkpw(pin.encode(), PIN_HASH.encode())


def create_token(channel_id: str = "web") -> tuple[str, datetime]:
    expires = datetime.now(timezone.utc) + timedelta(hours=DASHBOARD_AUTH_HOURS)
    token = jwt.encode(
        {"channel": "dashboard", "channel_id": channel_id, "exp": expires},
        JWT_SECRET,
        algorithm="HS256",
    )
    with get_db() as conn:
        conn.execute(
            "INSERT INTO auth_sessions (channel, channel_id, authenticated_at, expires_at) VALUES (?, ?, ?, ?)",
            ("dashboard", channel_id, datetime.now(timezone.utc).isoformat(), expires.isoformat()),
        )
    return token, expires


def verify_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
