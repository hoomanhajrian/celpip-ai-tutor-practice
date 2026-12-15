"""Level arithmetic: overall levels, CLB mapping, approximate raw-score conversion for Reading/Listening."""

import math
import statistics

# Approximate CELPIP raw-score (out of 38) -> level bands, based on publicly circulated approximate charts.
# These are ESTIMATES: the real test equates scores across forms. Shown as "approx." in the UI.
LISTENING_BANDS = [(35, 10, "10–12"), (33, 9, "9"), (30, 8, "8"), (27, 7, "7"), (22, 6, "6"),
                   (17, 5, "5"), (11, 4, "4"), (7, 3, "3"), (0, 2, "M/below 3")]
READING_BANDS = [(33, 10, "10–12"), (31, 9, "9"), (28, 8, "8"), (24, 7, "7"), (19, 6, "6"),
                 (15, 5, "5"), (10, 4, "4"), (8, 3, "3"), (0, 2, "M/below 3")]


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def clamp_level(x) -> int:
    try:
        return max(1, min(12, int(x)))
    except (TypeError, ValueError):
        return 1


def overall_level(dim_scores: dict[str, int]) -> tuple[int, float]:
    mean = statistics.fmean(dim_scores.values())
    return round_half_up(mean), round(mean, 2)


def clb_label(level: float | int | None) -> str:
    if level is None:
        return "—"
    level = int(level)
    if level >= 10:
        return "CLB 10+"
    if level < 4:
        return "Below CLB 4"
    return f"CLB {level}"


def objective_level(section: str, correct: int, total: int) -> dict:
    """Scale a part score to the 38-question test and look up the approximate level band."""
    if total <= 0:
        return {"level": None, "label": "—", "raw38": 0}
    raw38 = round_half_up(correct / total * 38)
    bands = LISTENING_BANDS if section == "listening" else READING_BANDS
    for minimum, level, label in bands:
        if raw38 >= minimum:
            return {"level": level, "label": label, "raw38": raw38}
    return {"level": 2, "label": "M/below 3", "raw38": raw38}
