import os
from functools import lru_cache
from uuid import UUID
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

bearer = HTTPBearer(auto_error=False)

@lru_cache(maxsize=4)
def jwks_client(url: str):
    return jwt.PyJWKClient(url, timeout=5)

def current_owner(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> UUID:
    issuer = os.getenv("AUTH_ISSUER")
    audience = os.getenv("AUTH_AUDIENCE")
    jwks = os.getenv("AUTH_JWKS_URL")
    if not issuer or not audience or not jwks or not jwks.startswith("https://"):
        raise HTTPException(503, "Authentication not configured")
    if credentials is None:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        key = jwks_client(jwks).get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(credentials.credentials, key.key, algorithms=["RS256", "ES256"],
                            audience=audience, issuer=issuer,
                            options={"require": ["exp", "sub", "iss", "aud"]})
        return UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401, "Invalid access token", headers={"WWW-Authenticate": "Bearer"})
