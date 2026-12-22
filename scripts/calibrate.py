"""Measure grading accuracy against officially scored samples (added in Settings → Calibration samples).

Each sample is graded WITHOUT itself as an anchor (leave-one-out), then compared with the official levels.
This calls Claude once per sample (or N times in precise mode) and costs money.

Usage:  python scripts/calibrate.py [--section writing|speaking]
"""

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db  # noqa: E402
from app.services import grading, scoring  # noqa: E402
from app.schemas import SpeakingGrade, WritingGrade  # noqa: E402
from app.specs import SPEAKING_DIMENSIONS, WRITING_DIMENSIONS  # noqa: E402


def main() -> None:
    db.init_db()
    parser = argparse.ArgumentParser()
    parser.add_argument("--section", choices=["writing", "speaking"])
    args = parser.parse_args()
    sql, params = "SELECT * FROM calibration_samples", ()
    if args.section:
        sql, params = sql + " WHERE section=?", (args.section,)
    samples = db.query(sql, params)
    if not samples:
        print("No calibration samples yet. Add some in Settings → Calibration samples.")
        return

    errors_overall, errors_dim = [], {}
    for s in samples:
        writing = s["section"] == "writing"
        dims = WRITING_DIMENSIONS if writing else SPEAKING_DIMENSIONS
        others = [a for a in db.query(
            "SELECT * FROM calibration_samples WHERE section=? AND kind=? AND id<>? ORDER BY id DESC LIMIT 3",
            (s["section"], s["kind"], s["id"]))]
        system = grading._rubric(s["section"])
        if others:
            system += "\n\n# Calibration anchors\n" + "\n".join(
                f"\n## Anchor\nTask: {o['prompt']}\nResponse:\n{o['response']}\nOfficial overall level: {o['official'].get('overall')}"
                for o in others)
        label = "Response" if writing else "Transcript"
        user = f"# Task\n{s['prompt']}\n\n# {label}\n<response>\n{s['response']}\n</response>"
        grades, _usages = grading._grade_passes(WritingGrade if writing else SpeakingGrade, system, user, "calibrate")
        agg = grading.aggregate(grades, dims)
        level, _ = scoring.overall_level(agg["medians"])
        official = s["official"]
        diff = level - int(official["overall"])
        errors_overall.append(abs(diff))
        line = f"#{s['id']} {s['kind']}: official {official['overall']}, grader {level} ({diff:+d})"
        for d in dims:
            if official.get(d):
                e = agg["medians"][d] - int(official[d])
                errors_dim.setdefault(d, []).append(abs(e))
                line += f" | {d} {agg['medians'][d]} vs {official[d]}"
        print(line)

    print(f"\nModel: {config.get('claude_model')}  precise_mode: {config.get('precise_mode')}")
    print(f"Overall MAE: {statistics.fmean(errors_overall):.2f} levels over {len(errors_overall)} samples")
    print(f"Exact overall matches: {sum(1 for e in errors_overall if e == 0)}/{len(errors_overall)}; within 1: "
          f"{sum(1 for e in errors_overall if e <= 1)}/{len(errors_overall)}")
    for d, errs in errors_dim.items():
        print(f"  {d}: MAE {statistics.fmean(errs):.2f} (n={len(errs)})")


if __name__ == "__main__":
    main()
