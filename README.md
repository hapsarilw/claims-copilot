# Claims copilot

A demo portal for health insurance claims. The copilot prepares each claim, and a person makes every decision.

This is week 3 of 5. All six screens work, and a rules engine works out the amount and the lane from 12 policy clauses. The AI reader and the script that scores it are built, but the reader has not run on a real model yet. Until then the screens show practice answers, and say so. The insurer, the people and the documents are all invented.

| Screen | Who uses it | Address |
|---|---|---|
| Send a claim | Ratna Wibowo, member | `/member/new` |
| Follow a claim | Ratna Wibowo, member | `/member` |
| My queue | Bima Prakoso, assessor | `/` |
| Review a claim | Bima Prakoso, assessor | `/claims/CLM-24817` |
| Medical advice | Dr. Lina Hartono, medical adviser | `/referrals` |
| Quality | Maria Tanod, team lead | `/quality` |

There is no login. Anyone who can open the app can use every screen, so run it on your own computer only.

**Week 1 finish line:** the server refuses an approval while the visit date is in doubt.

**Week 2 finish line:** the rules engine gets all 50 payable amounts right from the answer keys.

If you ran an earlier version, run `.venv/bin/python -m app.seed` in `backend` once. The claim table has new columns, and the reset makes it again.

## Run it

You need Python 3.11 or newer and Node 22.12 or newer. Open two terminals in this folder.

**Terminal 1, the service**

Windows:

```powershell
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

macOS or Linux:

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload
```

**Terminal 2, the screen**

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

The other commands below are written for macOS or Linux. On Windows, type `.venv\Scripts\python` in place of `.venv/bin/python`.

## Try it

1. Open **CLM-24817** from the queue. Look at the receipt, and zoom in on the date. It is smudged, so it could be 14 or 19 December.
2. Open **Medical summary** to see the date there.
3. Select **Confirm date**, then **Approve and pay**.
4. Read the **Record** at the bottom. It shows who did what, and when.
5. Select **Ratna's claims** to see what the member sees, and question the decision. The claim comes back to the queue under **Questioned**.
6. Open **Referrals** and answer the medical question. The assessor then decides.
7. Open other claims. SC-009 has two readings that differ, and SC-045 has a date nobody can read. SC-038 has a receipt that does not add up: the items were read well, so ask the member about it. CLM-24816 has a supplement that is covered, because it is prescribed for a diagnosed deficiency.

When you correct a value, the rules engine works the claim out again. Give SC-045 a visit date in 2027 and the payment drops to zero, because the policy had ended. A claim that pays Rp 0 cannot be approved: reject it, or ask the member.

If an item was read wrong, open the billed items and select **Correct**. Only do this to match the invoice. When the invoice itself is wrong, ask the member.

To start again, run this in `backend`, then refresh the page:

```bash
.venv/bin/python -m app.seed
```

## See the server refuse

The Approve button is locked while the date is in doubt, but a locked button protects nothing. Skip the button and ask the server directly:

1. Reset the claim with the command above.
2. Open http://127.0.0.1:8000/docs, FastAPI's own test page.
3. Open `POST /claims/{claim_id}/decision` and select **Try it out**.
4. Enter `CLM-24817` as the claim and `{"action": "approve"}` as the body, then select **Execute**.

The server answers with status 409 and "Confirm the visit date before you approve."

## Send a claim as a member

`/member/new` takes three photos. The browser checks each one before it is sent: it can tell that a photo is dark or blurry, but not what is written on it. It also makes the photo smaller and removes hidden details, such as where it was taken. If you have no photos, use the sample papers.

The server accepts JPEG and PNG up to 5 MB and looks at the file itself, not at its name. Photos are kept in `backend/uploads`, which is not in git. Never send a real medical document.

A new claim waits in the queue until the assessor selects **Read the documents with AI**. That needs a Claude API key and costs money. Reading a claim twice never pays twice.

## The quality page

**Sample pilot** shows invented numbers for 625 claims a week, so you can see the page in use. **This demo** counts the decisions you made. It leaves out what the app does not measure. **Send its claims to Check** puts every open claim from a clinic in the Check lane.

## Run the tests

```bash
cd backend
.venv/bin/python -m pytest
```

`test_review.py` holds the safety rules. `test_rules.py` holds the rules engine, and its last test is the week 2 finish line: one run for each of the 50 answer keys.

## The rules engine and the 50 sample claims

The policy is data, not code. `data/policy.json` holds 12 clauses, the co-payment and limit for each plan, and the consultation limit. `data/expected_tests.json` lists the tests that usually go with each diagnosis; a medical adviser must write the real list.

`app/rules.py` takes the facts of one claim and returns the amount, a check for each clause, and the lane. The first rule that is true sets the lane:

1. **Refer** if a test repeats within 14 days, or a test does not usually go with the diagnosis.
2. **Check** if a field cannot be read, the totals do not add up, the invoice was claimed before, the policy was not active, or no clause fits an item.
3. **Ready** in every other case. An excluded item, such as vitamins, lowers the amount but does not change the lane.

`data/answer_keys/` holds 50 sample claims: 20 to tune the AI prompts in week 3, and 30 held back for the final score. Each file holds the facts, the 14 fields the AI must read, and the right amount and lane. The script that writes them works out each answer with its own arithmetic and never calls the engine, so a wrong engine fails the test.

To make them again, and to draw the 150 document pictures (three clinic layouts, some tilted or smudged on purpose):

```bash
cd backend
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m tools.make_answer_keys
.venv/bin/python -m tools.make_documents
```

The pictures go to `documents/SC-001/` and onwards. They are not in git, because the second command draws them again in a few seconds. Playwright uses the Chrome on your computer; without Chrome, run `.venv/bin/python -m playwright install chromium` first.

**For assessors:** [docs/policy-checks-reference.pdf](docs/policy-checks-reference.pdf) explains all 12 clauses, the lanes and the amount on three printed pages. It is made from the policy file and the rules engine. After the policy changes, make it again with `.venv/bin/python -m tools.make_policy_reference`.

**Life insurance:** `data/life` holds an invented life policy with 25 clauses and 20 worked claims, and `app/life.py` applies it. No screen uses it yet. [docs/referensi-polis-jiwa.md](docs/referensi-polis-jiwa.md) explains it in Indonesian.

## Read the claims with AI

Everything here can be tested for free. Only the last two commands cost money, so buy API credits when you get to them.

```bash
cd backend
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m tools.read data/readings/first-prompt --dry-run   # free: shows the plan
.venv/bin/python -m tools.read data/readings/first-prompt             # one claim, to see the real cost
.venv/bin/python -m tools.read data/readings/first-prompt --all       # the rest of the 20 tuning claims
```

The reader needs the document pictures (`tools.make_documents`, above) and a Claude API key in `backend/.env`:

```
ANTHROPIC_API_KEY=...
```

Git ignores that file. Never put a key anywhere else in this project.

Claude Haiku 5.5 reads each claim twice, with the pages in a different order. A field gets a doubt when the two readings differ, when one of them could not read it, when the value is not a real date or amount, when it came from the wrong page, or when the total does not match the items. The model is never asked how sure it is.

A claim that was already read is skipped, and the run stops at `--budget`, $0.50 unless you change it. Use a new folder for each prompt or model, so every score belongs to one setup.

## Show the readings on the screen

The 20 claims on the screen start with practice answers from `data/practice`. No AI read them: they are copied from the answer keys, with a few doubts planted. After a real run, show what the AI read instead:

```bash
.venv/bin/python -m app.seed --readings data/readings/first-prompt
```

This resets the demo, so every decision and every photo sent so far is removed. The screen names the model that read each claim.

`app/prepare.py` joins the 14 fields with what the insurer already knows, such as the policy dates, and runs the rules engine. Until week 4, `data/item_words.json` matches each billed item to a kind of cover by its words. An item it does not know is left for a person.

## Score the AI reader

The scoring script came before the first prompt, so every prompt gets a score. A run is a folder with one reading for each claim, such as `data/readings/first-prompt/SC-001.json`. Score it from `backend`:

```bash
.venv/bin/python -m tools.score data/readings/first-prompt
```

It compares the 14 fields of the 20 tuning claims with the answer keys, lists every mistake, and saves `score-tune.json` in the same folder. Each field ends up as one of these:

| Outcome | Meaning |
|---|---|
| Right | The value matches, or a field that cannot be read was reported as unreadable |
| Flagged | Wrong, but a doubt sends a person to look |
| Silent | Wrong, and nobody was warned. This is the one to bring to zero |
| Missing | The reader returned nothing |

A run passes when 98% of the four critical fields are right and none is silently wrong. Dates and amounts must be in the form the rules engine uses, `2026-12-14` and `1250000`. A smudged date or total on the receipt must be reported as unreadable, even if another page shows it: a guess counts as wrong.

The other 30 claims stay out of every normal run. `--held-back` scores them once, for the final result.

## How it fits together

```mermaid
flowchart LR
  A[React screen] -->|/api| B[Vite dev server]
  B --> C[FastAPI<br/>main.py]
  C --> D{Safety rules<br/>guards.py}
  D -->|allowed| E[(SQLite<br/>claims.db)]
  D -->|refused| A
```

Read the files in this order:

| File | What it does |
|---|---|
| `backend/app/schemas.py` | The shape of every request and response |
| `backend/app/guards.py` | The safety rules, with no web or database code |
| `backend/data/policy.json` | The 12 policy clauses |
| `backend/app/rules.py` | The rules engine: the amount, the policy checks and the lane |
| `backend/app/main.py` | The assessor's endpoints |
| `backend/app/member.py`, `adviser.py`, `team.py` | The endpoints of the other three people |
| `backend/app/quality.py` | The numbers on the quality page |
| `backend/app/models.py` | The database tables, and the lock on audit rows |
| `backend/app/reader.py` | Reads the documents with AI. Every AI call is in this file |
| `backend/app/prepare.py` | Turns a reading into a claim, and works it out again after a correction |
| `backend/app/scoring.py` | Scores what the AI read against the answer keys |
| `backend/tests/test_review.py` | What must always be true |
| `backend/tests/test_rules.py` | The rules engine against the 50 answer keys |
| `backend/tests/test_scoring.py` | The scorer, tested before it judges any AI |
| `backend/tests/test_people.py` | The member, the adviser and the team lead |
| `backend/tests/test_reader.py` | The AI reader against a pretend server, with no key and no cost |
| `frontend/src/useClaim.ts` | Loads the claim and sends the assessor's actions |

## If you know TypeScript

| In this project | Works like |
|---|---|
| Pydantic `BaseModel` | A TypeScript type that is also checked while the program runs, like Zod |
| `str \| None` | `string \| null` |
| `Literal["approve", "reject"]` | `"approve" \| "reject"` |
| `Depends(get_session)` | A value the framework passes in, like React context |
| `with Session(engine) as session` | `try` and `finally` that always closes the connection |
| `@pytest.fixture` | Shared test setup, like `beforeEach` |

The TypeScript types come from the Python classes. After you change `schemas.py`, keep the service running and run this in `frontend`:

```bash
npm run types
npm run check
```

If the screen no longer matches the API, the second command shows you where.

## Make it yours

Do these before week 3, so you can explain every part in an interview:

1. In `guards.py`, delete the check for open doubts and run the tests. See which ones fail, then put the check back.
2. Let the assessor correct any field, not only the one in doubt. The endpoint already allows it; the screen does not.
3. Add an undo for approvals. Add a new audit row and never remove the old one.
4. In `data/policy.json`, change the Care Silver co-payment to 6% and run the tests. The engine is now wrong for 16 claims, and `test_the_answer_key_script_and_the_policy_agree` says why. Put it back.

## Not built yet

- Running the AI reader on a real model (week 3).
- Policy checks with AI (week 4).
- The test page with the AI's score (week 5).
- Login. The server names the four people itself.
- Payments. The member page says when money is expected, but nothing is paid.
