"""
Projects router – CRUD for projects and project membership.

Every endpoint requires a valid Bearer token (get_current_user dependency).
"""

from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel
from typing import Optional
from utils.supabase_client import supabase
from utils.auth import get_current_user

router = APIRouter(prefix="/projects", tags=["projects"])


# ── Request / Response schemas ───────────────────────────────────

class ProjectCreate(BaseModel):
    name: str
    description: str


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class MemberAdd(BaseModel):
    user_id: str
    role: str  # e.g. "admin", "member"


# ── Helpers ──────────────────────────────────────────────────────

def _get_membership(project_id: str, user_id: str):
    """Return the membership row or None."""
    resp = (
        supabase.table("project_members")
        .select("*")
        .eq("project_id", project_id)
        .eq("user_id", user_id)
        .execute()
    )
    return resp.data[0] if resp.data else None


def _get_project_or_404(project_id: str):
    """Return the project row or raise 404."""
    resp = (
        supabase.table("projects")
        .select("*")
        .eq("id", project_id)
        .execute()
    )
    if not resp.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )
    return resp.data[0]


def _require_member(project_id: str, user_id: str):
    """Raise 403 if the user is not a project member."""
    membership = _get_membership(project_id, user_id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this project.",
        )
    return membership


def _require_owner(project: dict, user_id: str):
    """Raise 403 if the user is not the project owner."""
    if project.get("owner_id") != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner can perform this action.",
        )


def _require_admin_or_owner(project: dict, user_id: str):
    """Raise 403 if the user is neither project owner nor admin member."""
    if project.get("owner_id") == user_id:
        return
    membership = _get_membership(project["id"], user_id)
    if not membership or membership.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only project admins or the owner can perform this action.",
        )


# ── GET /projects ────────────────────────────────────────────────

@router.get("/")
async def list_projects(current_user: dict = Depends(get_current_user)):
    """
    Return all projects where the current user is a member.
    """
    try:
        # Get project IDs the user belongs to
        memberships = (
            supabase.table("project_members")
            .select("project_id")
            .eq("user_id", current_user["id"])
            .execute()
        )

        project_ids = [m["project_id"] for m in memberships.data]

        if not project_ids:
            return []

        # Fetch the actual project rows
        projects = (
            supabase.table("projects")
            .select("*")
            .in_("id", project_ids)
            .execute()
        )

        return projects.data

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch projects: {str(e)}",
        )


# ── POST /projects ───────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: dict = Depends(get_current_user),
):
    """
    Create a new project and auto-add the creator as an admin member.
    """
    try:
        # 1. Insert the project
        project_resp = (
            supabase.table("projects")
            .insert(
                {
                    "name": payload.name,
                    "description": payload.description,
                    "owner_id": current_user["id"],
                }
            )
            .execute()
        )

        project = project_resp.data[0]

        # 2. Add creator to project_members as admin
        supabase.table("project_members").insert(
            {
                "project_id": project["id"],
                "user_id": current_user["id"],
                "role": "admin",
            }
        ).execute()

        return project

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to create project: {str(e)}",
        )


# ── GET /projects/{project_id} ──────────────────────────────────

@router.get("/{project_id}")
async def get_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Return project details + list of members.
    Only accessible if the current user is a member.
    """
    try:
        project = _get_project_or_404(project_id)
        _require_member(project_id, current_user["id"])

        # Fetch members with their profile info
        members_resp = (
            supabase.table("project_members")
            .select("user_id, role, joined_at, profiles(id, full_name, email)")
            .eq("project_id", project_id)
            .execute()
        )

        return {
            **project,
            "members": members_resp.data,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch project: {str(e)}",
        )


# ── PATCH /projects/{project_id} ────────────────────────────────

@router.patch("/{project_id}")
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    current_user: dict = Depends(get_current_user),
):
    """
    Update project name and/or description.
    Only allowed if the current user is the project owner.
    """
    try:
        project = _get_project_or_404(project_id)
        _require_owner(project, current_user["id"])

        # Build update dict from non-None fields
        updates = payload.model_dump(exclude_none=True)

        if not updates:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No fields to update.",
            )

        updated_resp = (
            supabase.table("projects")
            .update(updates)
            .eq("id", project_id)
            .execute()
        )

        return updated_resp.data[0]

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to update project: {str(e)}",
        )


# ── DELETE /projects/{project_id} ───────────────────────────────

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Delete a project. Only allowed if the current user is the project owner.
    """
    try:
        project = _get_project_or_404(project_id)
        _require_owner(project, current_user["id"])

        # Delete members first (foreign key), then the project
        supabase.table("project_members").delete().eq(
            "project_id", project_id
        ).execute()

        supabase.table("projects").delete().eq("id", project_id).execute()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete project: {str(e)}",
        )


# ── POST /projects/{project_id}/members ─────────────────────────

@router.post("/{project_id}/members", status_code=status.HTTP_201_CREATED)
async def add_member(
    project_id: str,
    payload: MemberAdd,
    current_user: dict = Depends(get_current_user),
):
    """
    Add a user to the project. Only allowed if the current user
    is the project owner or an admin member.
    """
    try:
        project = _get_project_or_404(project_id)
        _require_admin_or_owner(project, current_user["id"])

        # Check if user is already a member
        existing = _get_membership(project_id, payload.user_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User is already a member of this project.",
            )

        member_resp = (
            supabase.table("project_members")
            .insert(
                {
                    "project_id": project_id,
                    "user_id": payload.user_id,
                    "role": payload.role,
                }
            )
            .execute()
        )

        return member_resp.data[0]

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to add member: {str(e)}",
        )


# ── DELETE /projects/{project_id}/members/{user_id} ─────────────

@router.delete(
    "/{project_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_member(
    project_id: str,
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Remove a user from the project. Only allowed if the current user
    is the project owner or an admin member.
    """
    try:
        project = _get_project_or_404(project_id)
        _require_admin_or_owner(project, current_user["id"])

        # Ensure the target user is actually a member
        existing = _get_membership(project_id, user_id)
        if not existing:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User is not a member of this project.",
            )

        # Prevent removing the project owner from members
        if user_id == project.get("owner_id"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot remove the project owner from members.",
            )

        supabase.table("project_members").delete().eq(
            "project_id", project_id
        ).eq("user_id", user_id).execute()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to remove member: {str(e)}",
        )
