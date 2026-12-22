from app import config
from app.schemas import (Diagram, DimensionScore, Mistake, Passage, Question, ReadingSet, RequirementCheck,
                         WritingGrade)
from app.services import generation, grading, scoring, speech, textutil
from app.specs import WRITING_DIMENSIONS, spec_for


# ---------------- textutil ----------------

def test_word_count_ignores_punctuation_tokens():
    assert textutil.word_count("Hello , world - it's well-known.") == 4
    assert textutil.word_count("") == 0


def test_paragraph_count_handles_single_newlines():
    assert textutil.paragraph_count("Dear Sir,\n\nFirst.\n\nSecond.") == 3
    assert textutil.paragraph_count("Dear Sir,\nFirst.\nSecond.") == 3


def test_quote_in_is_punctuation_and_case_insensitive():
    hay = "The gym opens at 6 a.m. — and it’s “free” for members!"
    assert textutil.quote_in("it's \"free\" for members", hay)
    assert textutil.quote_in("THE GYM opens at 6 a.m.", hay)
    assert textutil.quote_in("The gym ... for members", hay)
    assert not textutil.quote_in("closes at 6", hay)
    assert not textutil.quote_in("", hay)


# ---------------- scoring ----------------

def test_overall_level_rounds_half_up():
    assert scoring.overall_level({"a": 9, "b": 9, "c": 10, "d": 10}) == (10, 9.5)
    assert scoring.overall_level({"a": 8, "b": 9, "c": 9, "d": 9}) == (9, 8.75)


def test_clb_label():
    assert scoring.clb_label(9) == "CLB 9"
    assert scoring.clb_label(11) == "CLB 10+"
    assert scoring.clb_label(3) == "Below CLB 4"


def test_objective_level_scales_to_38():
    r = scoring.objective_level("reading", 11, 11)
    assert r["raw38"] == 38 and r["label"] == "10–12"
    r = scoring.objective_level("listening", 7, 8)  # 33.25 -> 33 -> level 9
    assert r["raw38"] == 33 and r["level"] == 9


def test_clamp_level():
    assert scoring.clamp_level(15) == 12
    assert scoring.clamp_level(0) == 1
    assert scoring.clamp_level("x") == 1


# ---------------- speech metrics ----------------

def _words(spec):
    out, t = [], 0.4
    for token, dur, gap, p in spec:
        out.append({"w": token, "start": round(t, 2), "end": round(t + dur, 2), "p": p})
        t += dur + gap
    return out


def test_fluency_metrics():
    words = _words([("I", .2, .1, .9), ("um", .3, .1, .9), ("think", .3, 2.0, .9), ("cities", .4, .1, .3),
                    ("should", .3, .1, .95), ("invest", .4, .1, .9)])
    m = speech.fluency_metrics(words, allowed_seconds=60, audio_seconds=60)
    assert m["word_count"] == 5 and m["filler_count"] == 1
    assert m["long_pauses"] == 1 and m["longest_pause"] == 2.0
    assert m["start_delay_seconds"] == 0.4
    assert [w["word"] for w in m["low_confidence_words"]] == ["cities"]
    assert 0 < m["time_used_pct"] < 10


def test_fluency_metrics_empty():
    m = speech.fluency_metrics([], 60, 12.0)
    assert m["word_count"] == 0 and m["time_used_pct"] == 0


# ---------------- grading aggregation & caps ----------------

def _grade(scores, reqs=("fully", "fully", "fully")):
    dim = lambda s: DimensionScore(evidence=["x"], reasoning="r", score=s, next_level_tip="t")  # noqa: E731
    return WritingGrade(
        requirements_check=[RequirementCheck(requirement=f"r{i}", addressed=a, note="") for i, a in enumerate(reqs)],
        content_coherence=dim(scores[0]), vocabulary=dim(scores[1]), readability=dim(scores[2]), task_fulfillment=dim(scores[3]),
        mistakes=[Mistake(quote="a", category="grammar", fix="b", why="c", impact="low")], strengths=[], model_answer="m",
    )


def test_aggregate_median_and_spread():
    agg = grading.aggregate([_grade([9, 8, 9, 10]), _grade([10, 8, 8, 10]), _grade([7, 9, 9, 11])], WRITING_DIMENSIONS)
    assert agg["medians"] == {"content_coherence": 9, "vocabulary": 8, "readability": 9, "task_fulfillment": 10}
    assert agg["spread"]["content_coherence"] == 3
    assert agg["primary"].content_coherence.score == 9  # the pass closest to the medians


def test_aggregate_clamps_out_of_range_scores():
    agg = grading.aggregate([_grade([14, 0, 9, 9])], WRITING_DIMENSIONS)
    assert agg["medians"]["content_coherence"] == 12 and agg["medians"]["vocabulary"] == 1


def test_caps_short_writing_and_missing_requirement():
    scores = {"content_coherence": 10, "vocabulary": 10, "readability": 10, "task_fulfillment": 11}
    capped, notes = grading.apply_caps(scores, {"word_count": 120}, [{"addressed": "fully"}], "writing")
    assert capped["task_fulfillment"] == 7 and notes
    capped, _ = grading.apply_caps(scores, {"word_count": 170}, [{"addressed": "no"}, {"addressed": "no"}], "writing")
    assert capped["task_fulfillment"] == 5
    capped, notes = grading.apply_caps(scores, {"word_count": 175}, [{"addressed": "fully"}], "writing")
    assert capped == scores and notes == []


def test_caps_speaking_time_used():
    scores = {"content_coherence": 9, "vocabulary": 9, "listenability": 9, "task_fulfillment": 10}
    capped, _ = grading.apply_caps(scores, {"word_count": 80, "time_used_pct": 60}, [], "speaking")
    assert capped["task_fulfillment"] == 8
    capped, _ = grading.apply_caps(scores, {"word_count": 10, "time_used_pct": 20}, [], "speaking")
    assert max(capped.values()) == 4


def test_caps_can_be_disabled():
    config.update({"apply_length_caps": False})
    try:
        scores = {"content_coherence": 9, "vocabulary": 9, "readability": 9, "task_fulfillment": 10}
        assert grading.apply_caps(scores, {"word_count": 50}, [], "writing") == (scores, [])
    finally:
        config.update({"apply_length_caps": True})


# ---------------- generation checks ----------------

def _q(qid, blank=False, answer=0, evidence="pool opens at 6", options=None, passage="p1"):
    return Question(id=qid, passage_id=passage, blank=blank, prompt="?", options=options or ["a", "b", "c", "d"],
                    answer_index=answer, evidence_quote=evidence, explanation="e")


def _reading(questions, text="The pool opens at 6 every morning. [[q2]] is great."):
    return ReadingSet(title="t", instructions="i", passages=[
        Passage(id="p1", label="Email", text=text, diagram=Diagram(title="Schedule", columns=["Day"], rows=[["Monday swim"]], notes=[]))],
        questions=questions)


def test_check_set_flags_bad_evidence_marker_and_range():
    s = _reading([_q("q1"), _q("q2", blank=True, evidence="Monday swim"), _q("q3", evidence="not in text"),
                  _q("q4", answer=7), _q("q5", blank=True)])
    issues, global_issues = generation.check_set("reading", "r1", s)
    assert set(issues) == {"q3", "q4", "q5"}
    assert "evidence_quote" in issues["q3"] and "out of range" in issues["q4"] and "[[q5]]" in issues["q5"]
    assert any("Expected 11 questions" in g for g in global_issues)


def test_check_set_allows_not_given_without_evidence():
    q = _q("q1", evidence="", options=["A", "B", "C", "D", "E: Not given in any of the paragraphs"], answer=4, passage="")
    issues, _ = generation.check_set("reading", "r3", _reading([q]))
    assert "q1" not in issues


def test_drop_questions_fills_blank_with_key():
    s = _reading([_q("q1"), _q("q2", blank=True, answer=1, options=["x", "Swimming", "y", "z"])])
    s = generation._drop_questions("reading", s, {"q2"})
    assert [q.id for q in s.questions] == ["q1"]
    assert "Swimming is great" in s.passages[0].text


def test_sanitize_svg_removes_scripts_and_external_refs():
    dirty = ('junk<svg viewBox="0 0 8 5"><script>alert(1)</script><rect onclick="x()" width="8"/>'
             '<image href="http://evil/x.png"/><use href="#ok"/></svg>tail')
    clean = generation.sanitize_svg(dirty)
    assert clean.startswith("<svg") and clean.endswith("</svg>")
    assert "script" not in clean and "onclick" not in clean and "evil" not in clean
    assert 'href="#ok"' in clean and 'xmlns="http://www.w3.org/2000/svg"' in clean


def test_specs_lookup():
    assert spec_for("s5")["choose"] == 60
    assert spec_for("r4")["questions"] == 10


# ---------------- provider errors ----------------

def test_missing_credentials_become_friendly_error(monkeypatch, tmp_path):
    import pytest
    from app.llm import claude
    from app.schemas import DrillCheck

    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))            # no `ant auth login` profile
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")  # never reach the real API
    monkeypatch.setattr(claude, "_clients", {})
    with pytest.raises(claude.LLMError) as err:
        claude.generate(DrillCheck, "s", "u", effort="low", purpose="test", max_tokens=100)
    assert "ANTHROPIC_API_KEY" in str(err.value) or "reach the Claude API" in str(err.value)
    monkeypatch.setattr(claude, "_clients", {})
