import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


load_dotenv(Path(__file__).parent / ".env")

security = HTTPBearer(auto_error=False)


def require_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    supabase_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    supabase_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
    admin_ids = {
        value.strip()
        for value in os.getenv("ADMIN_USER_IDS", "").split(",")
        if value.strip()
    }

    if not supabase_url or not supabase_key or not admin_ids:
        raise HTTPException(
            status_code=503,
            detail="Administrator access is not configured.",
        )

    request = Request(
        f"{supabase_url}/auth/v1/user",
        headers={
            "apikey": supabase_key,
            "Authorization": f"Bearer {credentials.credentials}",
            "Accept": "application/json",
        },
    )

    try:
        with urlopen(request, timeout=10) as response:
            user = json.load(response)
    except HTTPError as error:
        if error.code in (401, 403):
            raise HTTPException(
                status_code=401,
                detail="Your session is invalid or expired. Sign in again.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from None

        raise HTTPException(
            status_code=503,
            detail="Unable to verify sign-in. Please try again.",
        ) from None
    except (URLError, TimeoutError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Unable to verify sign-in. Please try again.",
        ) from None

    if not isinstance(user, dict) or not user.get("id"):
        raise HTTPException(
            status_code=503,
            detail="Unable to verify the account.",
        )

    if user["id"] not in admin_ids:
        raise HTTPException(
            status_code=403,
            detail="This account does not have administrator access.",
        )

    return user