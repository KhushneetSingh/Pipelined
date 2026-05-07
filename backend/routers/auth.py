"""
Auth router – signup, login, logout.

All endpoints delegate to Supabase Auth and keep the local
`profiles` table in sync.
"""

from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel, EmailStr
from utils.supabase_client import supabase
from utils.auth import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Request / Response schemas ───────────────────────────────────

class SignupRequest(BaseModel):
    full_name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# ── POST /auth/signup ────────────────────────────────────────────

@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup(payload: SignupRequest):
    """
    Register a new user via Supabase Auth and create a matching
    row in the `profiles` table.
    """
    try:
        # Create a fresh client for stateful auth operations
        from utils.supabase_client import SUPABASE_URL, SUPABASE_KEY
        from supabase import create_client
        auth_client = create_client(SUPABASE_URL, SUPABASE_KEY)

        # 1. Create the user in Supabase Auth
        auth_response = auth_client.auth.sign_up(
            {
                "email": payload.email,
                "password": payload.password,
            }
        )

        user = auth_response.user
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Signup failed – Supabase returned no user.",
            )

        # 2. Insert a profile row linked to the new auth user using the GLOBAL client (Admin)
        supabase.table("profiles").insert(
            {
                "id": str(user.id),
                "full_name": payload.full_name,
                "email": payload.email,
            }
        ).execute()

        return {
            "message": "Signup successful",
            "user_id": str(user.id),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Signup failed: {str(e)}",
        )


# ── POST /auth/login ────────────────────────────────────────────

@router.post("/login")
async def login(payload: LoginRequest):
    """
    Authenticate with email + password and return an access token
    together with the user's profile data.
    """
    try:
        # Create a fresh client for stateful auth operations
        from utils.supabase_client import SUPABASE_URL, SUPABASE_KEY
        from supabase import create_client
        auth_client = create_client(SUPABASE_URL, SUPABASE_KEY)

        auth_response = auth_client.auth.sign_in_with_password(
            {
                "email": payload.email,
                "password": payload.password,
            }
        )

        session = auth_response.session
        user = auth_response.user

        if session is None or user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        # Fetch the full profile to include role & full_name using GLOBAL client
        profile_response = (
            supabase.table("profiles")
            .select("*")
            .eq("id", str(user.id))
            .execute()
        )

        profile = profile_response.data[0] if profile_response.data else None

        return {
            "access_token": session.access_token,
            "user": {
                "id": str(user.id),
                "email": user.email,
                "full_name": profile.get("full_name") if profile else None,
                "role": profile.get("role", "member") if profile else "member",
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Login failed: {str(e)}",
        )


# ── POST /auth/logout ───────────────────────────────────────────

@router.post("/logout")
async def logout(current_user: dict = Depends(get_current_user)):
    """
    Sign the current user out. Requires a valid Bearer token.
    """
    try:
        # We don't really need to sign out on the backend if we aren't maintaining state,
        # but to be safe, we use a fresh client.
        from utils.supabase_client import SUPABASE_URL, SUPABASE_KEY
        from supabase import create_client
        auth_client = create_client(SUPABASE_URL, SUPABASE_KEY)
        auth_client.auth.sign_out()
        
        return {"message": "Logged out"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Logout failed: {str(e)}",
        )
