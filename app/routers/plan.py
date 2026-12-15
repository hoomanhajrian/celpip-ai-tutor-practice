"""30-day study plan and its background practice bank."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import config
from ..services import plan

router = APIRouter(prefix="/api/plan")


@router.get("")
def get_plan():
    return plan.overview()


@router.post("/items/{item_id}/prepare")
def prepare(item_id: int):
    try:
        return plan.prepare_item(item_id)
    except KeyError:
        raise HTTPException(404, "Plan item not found") from None


class AutofillIn(BaseModel):
    on: bool


@router.post("/autofill")
def autofill(body: AutofillIn):
    config.update({"bank_autofill": body.on})
    if body.on:
        plan.start_filler()
        plan.wake()
    return plan.overview()["bank"]


@router.post("/reset")
def reset():
    plan.reset_plan()
    return plan.overview()
