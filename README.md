# Claims copilot

A review screen for health insurance claims. The copilot prepares the claim, and a person makes every decision.

This is week 1 of 5: the screen, the service and the safety rules work for one sample claim. There is no AI yet. The insurer, the people and the documents are all invented.

**Week 1 finish line:** the server refuses an approval while the visit date is in doubt.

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

1. Look at the receipt. The date is smudged, so it could be 14 or 19 December.
2. Open **Medical summary** to see the date there.
3. Select **Confirm date**, then **Approve and pay**.
4. Read the **Record** at the bottom. It shows who did what, and when.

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

## Run the tests

```bash
cd backend
.venv/bin/python -m pytest
```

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
| `backend/app/main.py` | The four endpoints |
| `backend/app/models.py` | The database tables, and the lock on audit rows |
| `backend/tests/test_review.py` | What must always be true |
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

Do these before week 2, so you can explain every part in an interview:

1. In `guards.py`, delete the check for open doubts and run the tests. See which ones fail, then put the check back.
2. Let the assessor correct any field, not only the one in doubt. The endpoint already allows it; the screen does not.
3. Add an undo for approvals. Add a new audit row and never remove the old one.

## Not built yet

- Uploading documents, and the rules engine (week 2). The amounts are worked out by hand for now.
- Reading documents with AI (week 3).
- Policy checks with AI, and choosing the lane (week 4).
- Login. The server always uses the name Bima Prakoso.
