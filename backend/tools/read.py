"""Read sample claims with the AI and save one reading for each. This costs money.

From the backend folder:

    .venv/bin/python -m tools.read data/readings/first-prompt --dry-run   # free: shows the plan
    .venv/bin/python -m tools.read data/readings/first-prompt             # one claim, to see the real cost
    .venv/bin/python -m tools.read data/readings/first-prompt --all       # the rest of the 20 tuning claims

A claim that was already read is skipped, so nothing is paid for twice. The run
stops when it reaches --budget. Use a new folder for each prompt or model.

It needs a Claude API key in backend/.env, as ANTHROPIC_API_KEY=..., or a
sign-in with `ant auth login`.
"""

import argparse
import os
import sys
from pathlib import Path

import anthropic

from app import reader
from app.rules import load_answer_keys

BACKEND = Path(__file__).resolve().parent.parent
DOCUMENTS = BACKEND / "documents"

# A rough guess for one claim, only for --dry-run: two readings of three pages.
GUESS = reader.Spent(input_tokens=17_000, output_tokens=6_000)


def load_env(path: Path) -> None:
    """Take the key from .env. A key that is already set in the terminal wins."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, found, value = line.strip().partition("=")
        if found and name.strip() == "ANTHROPIC_API_KEY" and value.strip():
            os.environ.setdefault("ANTHROPIC_API_KEY", value.strip().strip("\"'"))


def choose(args: argparse.Namespace) -> list[str]:
    """The claims to read now. The answers in the key are never passed on."""
    split = "held_back" if args.held_back else "tune"
    allowed = [key["id"] for key in load_answer_keys() if key["split"] == split]
    if wrong := [claim for claim in args.claims if claim not in allowed]:
        sys.exit(f"Not {split.replace('_', '-')} claims: {', '.join(wrong)}.")
    waiting = [claim for claim in args.claims or allowed if not (args.run / f"{claim}.json").exists()]
    return waiting if args.all or args.claims else waiting[:1]


def main(argv: list[str] | None = None, client: anthropic.Anthropic | None = None) -> None:
    parser = argparse.ArgumentParser(description="Read sample claims with the AI. This costs money.")
    parser.add_argument("run", type=Path, help="folder for the readings, such as data/readings/first-prompt")
    parser.add_argument("--claims", nargs="+", default=[], metavar="ID", help="read only these claims")
    parser.add_argument("--all", action="store_true", help="read every claim that is still waiting, not just one")
    parser.add_argument("--held-back", action="store_true", help="read the 30 held-back claims, for the final result")
    parser.add_argument("--model", choices=reader.PRICES, default=reader.DEFAULT_MODEL)
    parser.add_argument("--effort", choices=["low", "medium", "high"], default="medium")
    parser.add_argument("--budget", type=float, default=0.50, help="stop after this many US dollars (default 0.50)")
    parser.add_argument("--dry-run", action="store_true", help="show what would be read, without calling the AI")
    args = parser.parse_args(argv)

    claims = choose(args)
    if not claims:
        sys.exit("Every claim was already read in this run.")
    if missing := [claim for claim in claims if not (DOCUMENTS / claim / "summary.png").exists()]:
        sys.exit(f"No pictures for {', '.join(missing[:3])}. Draw them with: .venv/bin/python -m tools.make_documents")

    setup, setup_file = reader.setup(args.model, args.effort), args.run / "setup.json"
    if setup_file.exists() and setup_file.read_text(encoding="utf-8") != setup:
        sys.exit(f"{args.run} was read with another prompt, model or effort. Use a new folder, so each score is for one setup.")

    if args.dry_run:
        print(f"Would read {len(claims)} {'claim' if len(claims) == 1 else 'claims'} twice with {args.model}: {', '.join(claims)}")
        print(f"A rough guess is ${GUESS.usd(args.model) * len(claims):.3f}, and it stops at ${args.budget:.2f}. Nothing was sent.")
        return

    load_env(BACKEND / ".env")
    spent, read, failed = reader.Spent(), 0, []
    try:
        client = client or anthropic.Anthropic()
        for claim in claims:
            if spent.usd(args.model) >= args.budget:
                print(f"Stopped at the ${args.budget:.2f} budget, with {len(claims) - read - len(failed)} claims left.")
                break
            try:
                result = reader.read_claim(client, DOCUMENTS / claim, spent, args.model, args.effort)
            except reader.ReadError as error:
                failed.append(claim)
                print(f"{claim}  not read: {error}")
                continue
            args.run.mkdir(parents=True, exist_ok=True)
            setup_file.write_text(setup, encoding="utf-8")
            (args.run / f"{claim}.json").write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
            read += 1
            print(f"{claim}  ${result.cost_usd:.4f}  doubts: {', '.join(result.doubts) or 'none'}")
    except anthropic.AuthenticationError:
        sys.exit("Claude did not accept the API key. Check ANTHROPIC_API_KEY in backend/.env.")
    except anthropic.RateLimitError:
        sys.exit("Too many requests, or a spend limit was reached. What was read is saved; run this again later.")
    except anthropic.APIStatusError as error:
        sys.exit(f"Claude returned an error ({error.status_code}): {error.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach Claude. Check the internet connection.")
    except (anthropic.AnthropicError, TypeError) as error:
        if "auth" not in str(error).lower():
            raise
        sys.exit("No Claude API key found. Put ANTHROPIC_API_KEY=... in backend/.env.")
    finally:
        if spent.input_tokens:
            print(f"\nRead {read} claims for ${spent.usd(args.model):.4f}")
    if read:
        print(f"Score it with: .venv/bin/python -m tools.score {args.run}{' --held-back' if args.held_back else ''}")


if __name__ == "__main__":
    main()
