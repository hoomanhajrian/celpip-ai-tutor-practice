"""Study guide: level samples and templates (static content, no Claude calls)."""

from fastapi import APIRouter, HTTPException

from ..content import guide

router = APIRouter(prefix="/api/guide")


@router.get("")
def list_guide():
    return {"kinds": guide.kinds(), "levels": guide.LEVELS, "note": guide.NOTE}


@router.get("/{kind}")
def get_guide(kind: str):
    try:
        return guide.get(kind)
    except KeyError:
        raise HTTPException(404, "No guide for this task") from None
