"""Profiles: pick who is practising, add, edit and remove profiles.

The chosen profile is remembered in a cookie that only this app's own pages can send (SameSite=Strict,
HttpOnly). These endpoints work without a chosen profile; everything else under /api needs one.
"""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from .. import profiles
from ..llm import auth

router = APIRouter(prefix="/api/profiles")
YEAR = 365 * 24 * 3600


def _select(response: Response, profile_id: str) -> None:
    response.set_cookie(profiles.COOKIE, profile_id, max_age=YEAR, httponly=True, samesite="strict", path="/")
    profiles.mark_active(profile_id)


def _listing(request: Request) -> dict:
    current = profiles.get(request.cookies.get(profiles.COOKIE))
    return {"profiles": [profiles.summary(p) for p in profiles.all_profiles()],
            "current": current["id"] if current else None,
            "computer_login_taken": profiles.computer_login_taken(), "colors": profiles.COLORS}


@router.get("")
def list_profiles(request: Request):
    return _listing(request)


class NewProfile(BaseModel):
    name: str
    computer_login: bool = False


@router.post("")
def create(body: NewProfile, response: Response):
    try:
        profile = profiles.create(body.name, body.computer_login)
    except profiles.ProfileError as e:
        raise HTTPException(400, str(e)) from None
    _select(response, profile["id"])
    return {"profile": profiles.summary(profile)}


@router.post("/{profile_id}/select")
def select(profile_id: str, response: Response):
    profile = profiles.get(profile_id)
    if not profile:
        raise HTTPException(404, "That profile no longer exists.")
    _select(response, profile_id)
    return {"profile": profiles.summary(profile)}


@router.post("/leave")
def leave(response: Response):
    """Back to the profile picker."""
    response.delete_cookie(profiles.COOKIE, path="/", httponly=True, samesite="strict")
    return {"ok": True}


class ProfileEdit(BaseModel):
    name: str | None = None
    color: str | None = None
    computer_login: bool | None = None  # True moves this computer's Claude sign-in to this profile


@router.patch("/{profile_id}")
def edit(profile_id: str, body: ProfileEdit):
    try:
        profile = profiles.update(profile_id, name=body.name, color=body.color, computer_login=body.computer_login)
        return {"profile": profiles.summary(profile)}
    except KeyError:
        raise HTTPException(404, "That profile no longer exists.") from None
    except profiles.ProfileError as e:
        raise HTTPException(400, str(e)) from None


@router.get("/{profile_id}/removal")
def removal_info(profile_id: str):
    """What deleting would leave behind: an API sign-in stored by `ant` outside the app."""
    profile = profiles.get(profile_id)
    if not profile:
        raise HTTPException(404, "That profile no longer exists.")
    name = profiles.ant_profile(profile)
    return {"ant_profile": name if name and auth.signed_in(name) else None}


@router.delete("/{profile_id}")
def delete(profile_id: str, request: Request, response: Response):
    try:
        profiles.delete(profile_id)
    except KeyError:
        raise HTTPException(404, "That profile no longer exists.") from None
    if request.cookies.get(profiles.COOKIE) == profile_id:
        response.delete_cookie(profiles.COOKIE, path="/", httponly=True, samesite="strict")
    return {"ok": True}
