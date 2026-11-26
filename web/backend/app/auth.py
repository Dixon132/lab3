from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Usuario

ALGORITHM = "HS256"
bearer_scheme = HTTPBearer(auto_error=False)


import requests as http_requests


def verificar_google_id_token(token: str) -> dict:
    """Valida el ID Token (Web/Android) o Access Token OAuth 2.0 de Google."""
    req = google_requests.Request()
    last_err = None
    audiences = settings.google_client_ids or [None]
    for aud in audiences:
        try:
            info = google_id_token.verify_oauth2_token(token, req, audience=aud)
            if info.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
                raise ValueError("Emisor inválido")
            return info
        except Exception as e:
            last_err = e
    # Respaldo oficial Google OAuth2 userinfo (para access_token de Flutter Web)
    try:
        r = http_requests.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        if r.ok:
            data = r.json()
            if data.get("email") and data.get("email_verified", True):
                return data
    except Exception:
        pass
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=f"Token de Google inválido: {last_err}",
    )


def crear_jwt(usuario: Usuario) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": str(usuario.id),
        "email": usuario.email_google,
        "rol": usuario.rol,
        "exp": exp,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=ALGORITHM)


def _resolver_usuario_desde_token(token: str, db: Session) -> Usuario:
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[ALGORITHM])
        uid = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión inválida o expirada")
    usuario = db.query(Usuario).filter(Usuario.id == uid, Usuario.activo.is_(True)).first()
    if not usuario:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cuenta no autorizada o desactivada")
    return usuario


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Usuario:
    if creds is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Autenticación requerida")
    return _resolver_usuario_desde_token(creds.credentials, db)


def get_current_user_sse(
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> Usuario:
    """EventSource en navegadores no permite headers Authorization; se valida por query param."""
    return _resolver_usuario_desde_token(token, db)


def require_admin(usuario: Usuario = Depends(get_current_user)) -> Usuario:
    if usuario.rol != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo administradores pueden realizar esta acción")
    return usuario
