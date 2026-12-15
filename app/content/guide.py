"""Study guide: level samples and templates for Writing and Speaking, score tables and tips for
Reading and Listening. All samples are illustrative (written for this app), not official CELPIP material."""

from ..services import scoring, textutil
from ..specs import DIMENSION_LABELS, LISTENING_PARTS, READING_PARTS, SPEAKING_TASKS, WRITING_TASKS
from .guide_speaking import SPEAKING_GUIDE_1
from .guide_speaking2 import SPEAKING_GUIDE_2
from .guide_writing import WRITING_GUIDE

GRADED = {**WRITING_GUIDE, **SPEAKING_GUIDE_1, **SPEAKING_GUIDE_2}
LEVELS = [5, 7, 9, 11]
NOTE = ("These samples were written for this app to show what typically separates each level. They are not official "
        "CELPIP samples, and their levels are careful estimates based on the same rubric the grader uses.")

READING_TIPS = {
    "general": [
        "There is no penalty for wrong answers: never leave a question blank.",
        "Correct answers usually paraphrase the text; an option that repeats the exact words is often a trap.",
        "Watch the timer per part. If a question takes over a minute, choose your best guess and move on.",
    ],
    "r1": ["Read the whole first message before the questions, so you know who wants what and why.",
           "For the blanks in the reply, read the full sentence: the answer must fit both the grammar and the meaning."],
    "r2": ["Study the diagram's headings and rows first, then read the email.",
           "Blanks usually combine a fact from the diagram with the writer's needs (budget, dates, conditions such as \"weekends only\")."],
    "r3": ["Skim paragraphs A–D for their main topic before you read the statements.",
           "Choose E (not given) only when no paragraph contains the idea, not just when the exact words are missing."],
    "r4": ["Track each person's opinion and the writer's attitude words (fortunately, critics argue, admittedly).",
           "The comment's blanks test whether you followed the article's arguments, so check each answer against the article."],
}
LISTENING_TIPS = {
    "general": [
        "The recording plays only once. Read the question carefully and pick the best answer even when unsure.",
        "Answers are usually paraphrased, so listen for meaning rather than matching words.",
        "Keep track of who says what. Many wrong options are things a different speaker said.",
    ],
    "l1": ["Note who has the problem and which solution they finally choose. People often change their minds."],
    "l2": ["Listen for the speakers' relationship, plans and decisions."],
    "l3": ["Note numbers, times, places and conditions. This part is full of specific details."],
    "l4": ["Focus on who, what, when, where and why, and separate the main point from the details."],
    "l5": ["Three speakers: track who holds which opinion and who agrees or disagrees with whom."],
    "l6": ["Separate the speaker's own view from views they report (\"some people say…\", \"critics argue…\")."],
}


def _level_rows(bands):
    rows = []
    for minimum, level, label in bands:
        if level < 3:
            continue
        rows.append({"level": label, "min_correct_of_38": minimum, "percent": round(minimum / 38 * 100)})
    return rows


def kinds() -> list[dict]:
    out = []
    for code, spec in {**WRITING_TASKS, **SPEAKING_TASKS}.items():
        if code in GRADED:
            out.append({"kind": code, "section": "writing" if code in WRITING_TASKS else "speaking", "name": spec["name"]})
    out.append({"kind": "reading", "section": "reading", "name": "Reading: scores and strategies"})
    out.append({"kind": "listening", "section": "listening", "name": "Listening: scores and strategies"})
    return out


def get(kind: str) -> dict:
    if kind in ("reading", "listening"):
        parts = READING_PARTS if kind == "reading" else LISTENING_PARTS
        tips = READING_TIPS if kind == "reading" else LISTENING_TIPS
        bands = scoring.READING_BANDS if kind == "reading" else scoring.LISTENING_BANDS
        return {
            "kind": kind,
            "section": kind,
            "name": f"{kind.title()}: scores and strategies",
            "levels": _level_rows(bands),
            "general_tips": tips["general"],
            "parts": [{"kind": code, "name": p["name"], "questions": p["questions"], "tips": tips.get(code, [])}
                      for code, p in parts.items()],
            "note": ("The real test has 38 scored questions in each of these sections. The app scales your score on a "
                     "single part to 38 and converts it with these approximate tables (not official)."),
        }
    if kind not in GRADED:
        raise KeyError(kind)
    data = GRADED[kind]
    is_writing = kind in WRITING_TASKS
    spec = (WRITING_TASKS if is_writing else SPEAKING_TASKS)[kind]
    samples = []
    for s in data["samples"]:
        scores = s["scores"]
        overall = scoring.round_half_up(sum(scores.values()) / len(scores))
        samples.append({
            **s,
            "overall": overall,
            "clb": scoring.clb_label(overall),
            "word_count": textutil.word_count(s["text"]),
            "dimensions": [{"key": k, "label": DIMENSION_LABELS[k], "score": v} for k, v in scores.items()],
        })
    timing = (f"{spec['minutes']} minutes · {spec['min_words']}–{spec['max_words']} words" if is_writing else
              (f"{spec['choose']} s to choose · " if spec.get("choose") else "") +
              f"{spec['prep']} s to prepare · {spec['speak']} s to speak")
    return {
        "kind": kind,
        "section": "writing" if is_writing else "speaking",
        "name": spec["name"],
        "timing": timing,
        "prompt": data["prompt"],
        "samples": samples,
        "template": data["template"],
        "note": NOTE + ("" if is_writing else " Speaking samples are transcripts: pronunciation, rhythm and intonation "
                        "also count towards Listenability but can't be shown in writing."),
    }
