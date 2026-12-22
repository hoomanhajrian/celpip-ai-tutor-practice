"""Study plan (full practice tests until your test date) and its background practice bank."""

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import config
from ..services import plan

router = APIRouter(prefix="/api/plan")


@router.get("")
def get_plan():
    return plan.overview()


class PlanIn(BaseModel):
    test_date: str  # YYYY-MM-DD
    per_week: int


def _parse(body: PlanIn) -> tuple[date, list[date]]:
    try:
        test_date = date.fromisoformat(body.test_date)
    except ValueError:
        raise HTTPException(400, "Choose your test date.") from None
    try:
        return test_date, plan.schedule(date.today(), test_date, body.per_week)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


@router.post("/preview")
def preview(body: PlanIn):
    """The test dates a plan would get, without saving anything."""
    test_date, dates = _parse(body)
    return {"dates": [d.isoformat() for d in dates], "count": len(dates),
            "rest_day": (test_date - date.today()).days >= 3, "parts_per_test": len(plan.FULL_TEST)}


@router.post("/setup")
def setup(body: PlanIn):
    test_date, _ = _parse(body)
    plan.create_plan(test_date, body.per_week)
    plan.wake()
    return plan.overview()


@router.get("/tests/{n}")
def get_test(n: int):
    try:
        return plan.detail(n)
    except KeyError:
        raise HTTPException(404, "There's no such test in your plan.") from None


@router.post("/tests/{n}/prepare")
def prepare_test(n: int):
    """Write every part of test n that isn't ready yet, in the background, so the test runs without waiting."""
    try:
        return plan.prepare_test(n)
    except KeyError:
        raise HTTPException(404, "There's no such test in your plan.") from None


@router.post("/tests/{n}/retry-grading")
def retry_grading(n: int):
    """Grade again the parts of test n whose grading failed."""
    try:
        return {"job_ids": plan.retry_grading(n)}
    except KeyError:
        raise HTTPException(404, "There's no such test in your plan.") from None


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
    """Clear the plan, so the set-up form shows again."""
    plan.clear_plan()
    return plan.overview()
