"""The Writing test's spell checker: underlines and suggestions, as on the real test (app/services/spelling.py)."""

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from ..services import spelling

router = APIRouter(prefix="/api/spelling")


class CheckIn(BaseModel):
    text: str = Field(max_length=20_000)


@router.post("/check")
def check(body: CheckIn):
    return {"misspelled": spelling.check(body.text)}


@router.get("/suggest")
def suggest(word: str = Query(max_length=spelling.MAX_WORD)):
    return {"word": word, "suggestions": spelling.suggest(word)}
