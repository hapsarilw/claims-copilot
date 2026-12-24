"""Score one run of the AI reader against the answer keys.

A run is a folder with one reading for each claim, such as SC-001.json. From the
backend folder:

    .venv/bin/python -m tools.score data/readings/first-prompt

This scores the 20 tuning claims and saves score-tune.json in the same folder.

The other 30 claims are held back. Score them once, at the end, with
--held-back. If you change a prompt after seeing that score, those claims are no
longer a fair test, so a second held-back score needs --again.
"""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from app.rules import load_answer_keys
from app.scoring import CRITICAL, Reading, Report, score_run


def load_run(folder: Path, claim_ids: set[str]) -> dict[str, Reading]:
    readings = {}
    for path in sorted(folder.glob("SC-*.json")):
        if path.stem in claim_ids:
            try:
                readings[path.stem] = Reading.model_validate_json(path.read_text(encoding="utf-8"))
            except ValidationError as error:
                sys.exit(f"{path} is not a valid reading.\n{error}")
    return readings


def show(report: Report, read: int) -> None:
    print(f"{read} of {report.claims} claims read\n")
    print(f"{'':2}{'Field':<21}{'Right':>9}{'Flagged':>9}{'Silent':>8}{'Missing':>9}{'Extra doubts':>14}")
    for name, t in report.by_field.items():
        star = "*" if name in CRITICAL else " "
        print(f"{star} {name:<21}{f'{t.right}/{t.total}':>9}{t.flagged:>9}{t.silent:>8}{t.missing:>9}{t.extra_doubts:>14}")

    c = report.critical
    print("\n* Critical fields")
    print(f"  Right:                 {c.right} of {c.total}, needs {report.needed}")
    print(f"  Wrong with no warning: {c.silent}, needs 0")
    print(f"  {'PASS' if report.passed else 'NOT YET'}")

    shown = [mistake for mistake in report.mistakes if mistake.outcome != "missing"]
    if shown:
        print("\nMistakes, critical and silent ones first")
    for m in shown:
        print(f"  {m.claim} {m.field}, {m.outcome} ({m.kind})")
        print(f"      expected {m.expected or 'unreadable'}")
        print(f"      got      {m.got}   from “{m.quote}”")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Score one run of the AI reader against the answer keys.")
    parser.add_argument("run", type=Path, help="folder with the readings, such as data/readings/first-prompt")
    parser.add_argument("--held-back", action="store_true", help="score the 30 held-back claims, for the final result")
    parser.add_argument("--again", action="store_true", help="allow a second held-back score")
    args = parser.parse_args(argv)

    split = "held_back" if args.held_back else "tune"
    if not args.run.is_dir():
        sys.exit(f"There is no folder {args.run}.")
    earlier = sorted(args.run.resolve().parent.glob("*/score-held_back.json"))
    if args.held_back and earlier and not args.again:
        sys.exit(f"The held-back claims were already scored in {earlier[0].parent.name}. Add --again only if no prompt changed since.")

    keys = [key for key in load_answer_keys() if key["split"] == split]
    readings = load_run(args.run, {key["id"] for key in keys})
    if not readings:
        sys.exit(f"{args.run} has no readings for the {split.replace('_', '-')} claims.")

    try:
        report = score_run(keys, readings)
    except ValueError as error:
        sys.exit(str(error))
    show(report, len(readings))
    saved = args.run / f"score-{split}.json"
    saved.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved to {saved}")


if __name__ == "__main__":
    main()
