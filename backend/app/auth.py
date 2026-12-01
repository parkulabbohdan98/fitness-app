"""Вхід за логіном і паролем: хеш пароля, сесія в cookie, ліміт спроб входу, перевірка власника.

Пароль — scrypt зі стандартної бібліотеки (сіль на кожного користувача). Сесія — випадковий токен у
cookie `wt_session` (HttpOnly, SameSite=Lax); у БД лежить лише його sha256, тож витік таблиці не дає
увійти. Cookie, а не заголовок Authorization: так <video src> теж іде з авторизацією.
"""

import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from backend.app.db import get_db
from backend.app.models import AuthSession, User

SESSION_COOKIE = "wt_session"
SESSION_DAYS = 30

# scrypt: ~16 МБ пам'яті й десятки мс на перевірку — дорого для перебору, непомітно для людини
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
SALT_BYTES = 16
_DUMMY_SALT = b"\0" * SALT_BYTES

MAX_FAILED_LOGINS = 5
FAILED_LOGIN_WINDOW_S = 15 * 60
# На один логін з будь-яких IP: IP можна міняти, а пароль однієї людини підбирати не дамо
MAX_FAILED_LOGINS_PER_ACCOUNT = 20


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        # Той самий scrypt, що й для справжнього пароля: за часом відповіді не видно, чи є такий логін
        hashlib.scrypt(password.encode(), salt=_DUMMY_SALT, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
        return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p))
    except ValueError:
        return False
    return hmac.compare_digest(actual.hex(), digest)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _is_https(request: Request) -> bool:
    # За проксі Railway / Caddy сам запит до застосунку — http, схему передає X-Forwarded-Proto
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return proto.split(",")[0].strip().lower() == "https"


def start_session(db: Session, user: User, request: Request, response: Response) -> None:
    """Нова сесія для user: запис у БД і cookie у відповіді."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=SESSION_DAYS)
    # Прострочені сесії користувача більше не потрібні — прибираємо, щоб таблиця не росла
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.expires_at <= now).delete()
    db.add(AuthSession(token_hash=_token_hash(token), user_id=user.id, expires_at=expires))
    db.commit()
    response.set_cookie(
        SESSION_COOKIE, token, max_age=SESSION_DAYS * 24 * 3600, httponly=True, samesite="lax",
        secure=_is_https(request), path="/",
    )


def end_session(db: Session, request: Request, response: Response) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        db.query(AuthSession).filter(AuthSession.token_hash == _token_hash(token)).delete()
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")


def _aware(dt: datetime) -> datetime:
    # SQLite повертає час без зони
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def current_user_optional(request: Request, db: Session = Depends(get_db)) -> User | None:
    """Користувач з cookie або None (не увійшов, сесія прострочена чи невідома)."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    session = db.get(AuthSession, _token_hash(token))
    if session is None or _aware(session.expires_at) <= datetime.now(timezone.utc):
        return None
    return db.get(User, session.user_id)


def current_user(user: User | None = Depends(current_user_optional)) -> User:
    if user is None:
        raise HTTPException(401, "Увійди, щоб побачити свою історію")
    return user


def can_see(owner_id, user: User | None) -> bool:
    """Аналіз чи план без власника відкривається за посиланням (UUID); з власником — лише йому."""
    return owner_id is None or (user is not None and user.id == owner_id)


class LoginLimiter:
    """Невдалі входи за FAILED_LOGIN_WINDOW_S: ≤ MAX_FAILED_LOGINS на пару (логін, IP)
    і ≤ MAX_FAILED_LOGINS_PER_ACCOUNT на логін з усіх IP разом.

    У пам'яті процесу: після перезапуску лічильник скидається — для MVP з одним процесом цього досить.
    """

    def __init__(self, limit: int = MAX_FAILED_LOGINS, account_limit: int = MAX_FAILED_LOGINS_PER_ACCOUNT,
                 window_s: float = FAILED_LOGIN_WINDOW_S):
        self.limit = limit
        self.account_limit = account_limit
        self.window_s = window_s
        self._failures: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _count(self, key, now):
        failures = self._failures.get(key)
        if failures is None:
            return 0
        while failures and now - failures[0] > self.window_s:
            failures.popleft()
        if not failures:  # не тримаємо порожні ключі — інакше випадкові IP роздувають пам'ять
            del self._failures[key]
            return 0
        return len(failures)

    def blocked(self, key: tuple[str, str]) -> bool:
        login, _ = key
        with self._lock:
            now = time.monotonic()
            return (self._count(key, now) >= self.limit
                    or self._count((login, "*"), now) >= self.account_limit)

    def failed(self, key: tuple[str, str]) -> None:
        login, _ = key
        with self._lock:
            now = time.monotonic()
            self._failures[key].append(now)
            self._failures[(login, "*")].append(now)

    def succeeded(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.pop(key, None)


login_limiter = LoginLimiter()
