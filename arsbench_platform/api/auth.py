"""Simple admin token authentication for ARSBench API."""

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from .config import Settings, get_settings

# API key header for admin authentication
api_key_header = APIKeyHeader(name="X-Admin-Token", auto_error=False)


async def verify_admin_token(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> bool:
    """
    Verify admin token for protected endpoints.
    
    Raises HTTPException if token is missing or invalid.
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing admin token. Provide X-Admin-Token header.",
        )

    if not settings.admin_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin authentication not configured.",
        )

    if api_key != settings.admin_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin token.",
        )

    return True


async def optional_admin_token(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> bool:
    """
    Check if request has valid admin token (optional).
    
    Returns True if valid admin, False otherwise.
    Does not raise exceptions.
    """
    if not api_key or not settings.admin_token:
        return False
    return api_key == settings.admin_token
