"""Make docs/policy-checks-reference.pdf, a printed guide to the policy checks for assessors.

The clauses, limits and usual tests come from data/, and the worked examples come
from the rules engine, so the guide cannot disagree with the app. Run it again
after the policy changes:

    .venv/bin/python -m pip install -r requirements-dev.txt
    .venv/bin/python -m tools.make_policy_reference
"""

import html
from datetime import date
from pathlib import Path

from app import prepare, seed
from app.rules import Assessment, ClaimFacts, Item, assess, load_answer_keys, load_expected_tests, load_policy, rupiah

OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "policy-checks-reference.pdf"

# What the engine does with each clause, in words: how it checks, what each result
# means, and what it cannot see. A test makes sure that no clause is left out.
EXPLAIN: dict[str, tuple[str, str, str]] = {
    "2.1": (
        "Is the visit date between the start and the end of the policy?",
        "<b>Fail:</b> nothing is paid, and the claim goes to Check. <b>Unclear:</b> the visit date has not been read or confirmed.",
        "",
    ),
    "3.1": ("Not shown as a check. The share comes off the covered amount, before the visit limit.", "Lowers the payment.", ""),
    "4.1": ("Adds up all consultation fees on the bill.", "<b>Fail:</b> only the part above the limit is not paid.", ""),
    "4.3": ("Compares what is left after the co-payment with the limit of the plan.", "<b>Fail:</b> only the part above the limit is not paid.", ""),
    "5.1": ("Finds laboratory tests on the bill. Clause 9.1 checks if they fit the diagnosis.", "<b>Pass:</b> covered.", ""),
    "5.2": ("Finds X-rays and scans on the bill. Clause 9.1 checks if they fit the diagnosis.", "<b>Pass:</b> covered.", ""),
    "6.1": ("Finds medicines on the bill.", "<b>Pass:</b> covered.", "The app does not check the prescription. Compare the bill with the medical summary."),
    "7.1": ("Finds cosmetic items on the bill.", "<b>Fail:</b> the item is not paid.", ""),
    "7.2": (
        "Finds vitamins and supplements on the bill. The medical summary must show a deficiency code and prescribe it.",
        "<b>Pass:</b> covered for a deficiency. <b>Fail:</b> the item is not paid.",
        "",
    ),
    "7.3": ("Finds administration fees and registration cards on the bill.", "<b>Fail:</b> the item is not paid.", ""),
    "8.1": (
        "Has this member claimed the same invoice number before?",
        "<b>Fail:</b> nothing is paid, and the claim goes to Check. <b>Unclear:</b> the invoice number has not been read or confirmed.",
        "",
    ),
    "9.1": (
        "Was the same test done in the {days} days before? Is each test on the usual list for the diagnosis?",
        "<b>Unclear:</b> the claim goes to Refer. The amount does not change. This check never fails, because only a medical adviser judges medical need.",
        "",
    ),
}

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm; }
* { box-sizing: border-box; }
body { margin: 0; color: #0f172a; font: 9.5pt/1.45 Helvetica, Arial, sans-serif; }
h1 { margin: 0 0 2mm; font-size: 21pt; line-height: 1.15; }
h2 { margin: 5mm 0 1.8mm; font-size: 13pt; color: #3730a3; break-after: avoid; }
p { margin: 0 0 2.5mm; }
.lead { font-size: 10.5pt; }
.quiet { color: #475569; }
table { width: 100%; border-collapse: collapse; }
th, td { padding: 1.15mm 2.2mm; border-bottom: .3mm solid #dbe2ea; text-align: left; vertical-align: top; }
thead th { background: #eef2ff; color: #3730a3; font-size: 8.5pt; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
.clauses th:nth-child(1) { width: 8%; } .clauses th:nth-child(2) { width: 36%; } .clauses th:nth-child(3) { width: 29%; }
.n { text-align: right; white-space: nowrap; }
.id { font-weight: bold; white-space: nowrap; }
.eye { display: block; margin-top: 1mm; color: #92400e; }
.tag { display: inline-block; padding: .4mm 2.2mm; border-radius: 3mm; font-weight: bold; }
.pass { background: #ecfdf5; color: #047857; } .fail { background: #fff1f2; color: #9f1239; }
.unclear { background: #fffbeb; color: #92400e; } .refer { background: #f5f3ff; color: #5b21b6; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 7mm; break-inside: avoid; }
.total td { border-top: .5mm solid #0f172a; border-bottom: 0; font-weight: bold; }
.keep { break-inside: avoid; }
ol { margin: 0; padding-left: 5mm; } li { margin-bottom: 1.2mm; }
"""


def table(head: list[str], rows: list[list[str]], numbers: tuple[int, ...] = ()) -> str:
    def cells(tag: str, row: list[str]) -> str:
        return "".join(f'<{tag}{" class=n" if i in numbers else ""}>{cell}</{tag}>' for i, cell in enumerate(row))

    return f"<table><thead><tr>{cells('th', head)}</tr></thead><tbody>{''.join(f'<tr>{cells("td", row)}</tr>' for row in rows)}</tbody></table>"


def example(title: str, plan: str, result: Assessment) -> str:
    a = result.amount
    steps = [("Billed", a.billed), ("Not covered", -a.not_covered), (f"Co-payment, {a.copay_percent}%", -a.copay), ("Above the visit limit", -a.over_limit)]
    rows = "".join(f"<tr><td>{name}</td><td class=n>{'−' if amount < 0 else ''}{abs(amount):,}</td></tr>" for name, amount in steps)
    return f"<div><p><b>{title}</b>, {plan}</p><table>{rows}<tr class=total><td>Pay member</td><td class=n>{rupiah(a.payable)}</td></tr></table></div>"


def page(today: date) -> str:
    policy, usual, keys = load_policy(), load_expected_tests(), {key["id"]: key for key in load_answer_keys()}
    names = {key["facts"]["diagnosis_code"]: key["fields"]["diagnosis"] for key in keys.values()} | {"D50.9": "Iron deficiency anaemia"}
    clauses = []
    for clause in policy.clauses:
        how, result, eye = EXPLAIN[clause.id]
        clauses.append(
            [
                f"<span class=id>{clause.id}</span>",
                f"<b>{clause.title}</b><br>{html.escape(clause.text).replace('Rp ', 'Rp&nbsp;')}",
                how.format(days=policy.repeat_test_days) + (f"<span class=eye>{eye}</span>" if eye else ""),
                result,
            ]
        )
    sample = ClaimFacts(
        **seed.RECORD.model_dump(exclude={"city"}),
        visit_date="2026-12-14", diagnosis_code="A90", invoice_number="INV-20418", receipt_total=1_250_000,
        items=[Item(label=label, amount=amount, category=prepare.category(label)) for label, amount in seed.BILL],
    )  # fmt: skip
    capped = ClaimFacts.model_validate(keys["SC-001"]["facts"])

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Policy checks reference</title><style>{CSS}</style></head><body>
<h1>Policy checks reference</h1>
<p class=lead>How Claims copilot checks a claim against the {len(policy.clauses)} policy clauses, what each result means for the payment, and what still needs your eye.</p>
<p class=quiet>For claims assessors. {today.day} {today:%B %Y}. The insurer and the policy are invented for this demo.</p>

<h2>What the results mean</h2>
{table(["Result", "Meaning", "Payment"], [
    ["<span class='tag pass'>Pass</span>", "The claim meets the clause.", "No change."],
    ["<span class='tag fail'>Fail</span>", "The clause limits or excludes something.", "Lower, or nothing for clauses 2.1 and 8.1."],
    ["<span class='tag unclear'>Unclear</span>", "A value is missing, or a medical adviser must look.", "Worked out again when you confirm the value."],
])}
<p style="margin-top:2.5mm">A failed check does not block an approval. It lowers the amount you approve. Two things block an approval: a field in doubt, until you confirm it, and a payment of Rp&nbsp;0. When a claim pays nothing, reject it or ask the member. To reject a claim, you choose one of the checked clauses and write a reason.</p>

<h2>Limits by plan</h2>
{table(["Plan", "Co-payment", "Limit for one visit", "Consultation limit"], [
    [name, f"{plan.copay_percent}%", rupiah(plan.visit_limit), rupiah(policy.consultation_limit)] for name, plan in policy.plans.items()
], (1, 2, 3))}

<h2>How the claim gets its lane</h2>
<p>The app takes the first line that is true.</p>
{table(["Lane", "When"], [
    ["<span class='tag refer'>Refer</span>", f"The same test was done in the {policy.repeat_test_days} days before, or a test is not on the usual list for the diagnosis."],
    ["<span class='tag unclear'>Check</span>", "A field is in doubt, the receipt total does not match the items, the invoice was claimed before, the policy was not active, no clause fits an item, or the team lead asked for a check on every claim from the clinic."],
    ["<span class='tag pass'>Ready</span>", "Every other case. An item that is not covered, such as vitamins, does not change the lane."],
])}

<h2>The {len(policy.clauses)} clauses</h2>
<p>Text in <span style="color:#92400e">brown</span> is something the app cannot check for you.</p>
<div class=clauses>{table(["Clause", "What the policy says", "What the app checks", "Result"], clauses)}</div>
<p style="margin-top:2.5mm"><b>When no clause fits an item,</b> the app holds its amount: it is not paid and not refused. The claim goes to Check. The app finds the kind of item from words on the bill, so an unusual name can also end up here.</p>
<p><b>When clause 2.1 or 8.1 fails,</b> the clauses about items and limits are not checked, because nothing is paid.</p>

<div class=keep><h2>How the amount is worked out</h2>
<ol><li>Add up the items on the invoice. The printed total is only compared with this sum. If an amount was read wrong, correct it to match the invoice. If the invoice itself is wrong, ask the member.</li>
<li>Take off what is not covered, and hold what no clause fits.</li>
<li>Take off the co-payment, rounded down to whole rupiah.</li>
<li>Cut what is left at the limit for one visit.</li></ol>
<div class=two style="margin-top:4mm">{example("CLM-24817", sample.plan, assess(sample))}{example("SC-001", capped.plan, assess(capped))}</div></div>

<div class=keep><h2>Usual tests for each diagnosis</h2>
<p>Clause 9.1 compares the tests in the medical summary with this list. {html.escape(usual.note)}</p>
{table(["Code", "Diagnosis", "Usual tests"], [[code, html.escape(names[code]), ", ".join(tests)] for code, tests in usual.by_diagnosis_code.items()])}</div>
</body></html>"""


def main() -> None:
    from playwright.sync_api import Error, sync_playwright

    OUT.parent.mkdir(exist_ok=True)
    footer = """<div style="width:100%;margin:0 15mm;display:flex;justify-content:space-between;color:#475569;font:7.5pt Helvetica,Arial,sans-serif">
      <span>Policy checks reference, demo policy</span><span><span class="pageNumber"></span> of <span class="totalPages"></span></span></div>"""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome")
        except Error:
            browser = playwright.chromium.launch()
        tab = browser.new_page()
        tab.set_content(page(date.today()))
        tab.pdf(path=OUT, prefer_css_page_size=True, print_background=True, display_header_footer=True, header_template="<span></span>", footer_template=footer, tagged=True, outline=True)
        browser.close()
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
