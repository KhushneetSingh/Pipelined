"""
Authentication dependency for FastAPI.

Provides `get_current_user` which extracts the Bearer token from the
Authorization header, verifies it with Supabase, and returns the user object.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from utils.supabase_client import supabase

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """
    Verify the JWT token via Supabase and return the authenticated user.

    Raises:
        HTTPException 401 – if the token is missing, invalid, or expired.
    """
    token = credentials.credentials

    try:
        # Verify the token with Supabase Auth
        user_response = supabase.auth.get_user(token)
        user = user_response.user

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Fetch the full profile (includes role, full_name, etc.)
        profile_response = (
            supabase.table("profiles")
            .select("*")
            .eq("id", str(user.id))
            .execute()
        )
        
        profile = profile_response.data[0] if profile_response.data else None

        return {
            "id": str(user.id),
            "email": user.email,
            "full_name": profile.get("full_name") if profile else None,
            "role": profile.get("role") if profile else "member",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Could not validate credentials: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
