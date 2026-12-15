"""The level samples and templates in the Guide stay consistent with the scoring rules."""
import pytest
from helpers import local_client

from app.content import guide
from app.main import app
from app.specs import SPEAKING_TASKS, WRITING_TASKS

GRADED_KINDS = list(WRITING_TASKS) + [k for k in SPEAKING_TASKS if k != "s0"]  # s0 is the unscored practice task


def test_every_graded_task_has_a_guide():
    kinds = [k["kind"] for k in guide.kinds()]
    for kind in GRADED_KINDS:
        assert kind in kinds
    assert "reading" in kinds and "listening" in kinds


@pytest.mark.parametrize("kind", GRADED_KINDS)
def test_samples_cover_each_level_and_match_their_scores(kind):
    g = guide.get(kind)
    assert [s["target"] for s in g["samples"]] == guide.LEVELS
    for s in g["samples"]:
        # The overall shown is computed from the dimension scores the same way real grades are.
        assert s["overall"] == s["target"], (kind, s["target"], s["scores"])
        assert len(s["dimensions"]) == 4
        assert s["text"].strip() and s["why"] and s["next"]
    if kind in WRITING_TASKS:
        spec = WRITING_TASKS[kind]
        top = [s for s in g["samples"] if s["target"] >= 9]
        for s in top:  # strong samples respect the official word range
            assert spec["min_words"] <= s["word_count"] <= spec["max_words"], (kind, s["target"], s["word_count"])


@pytest.mark.parametrize("kind", GRADED_KINDS)
def test_templates_have_structure_skeleton_and_ladder(kind):
    t = guide.get(kind)["template"]
    assert t["structure"] and t["skeleton"] and t["tips"]
    for row in t["ladder"]:
        assert {"move", "7", "9", "11"} <= set(row)


def test_objective_guides_list_levels_and_parts():
    for kind in ("reading", "listening"):
        g = guide.get(kind)
        assert g["levels"] and g["parts"] and g["general_tips"]


def test_guide_api():
    client = local_client(app)
    assert client.get("/api/guide").json()["levels"] == guide.LEVELS
    assert client.get("/api/guide/w2").json()["kind"] == "w2"
    assert client.get("/api/guide/zz").status_code == 404


def test_app_code_is_always_revalidated():
    # After an update the browser must not mix cached old modules with new ones.
    client = local_client(app)
    assert client.get("/static/js/dom.js").headers["cache-control"] == "no-cache"
    assert client.get("/").headers["cache-control"] == "no-cache"
