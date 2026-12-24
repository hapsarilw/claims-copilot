"""Draw the three documents of each sample claim, from its answer key.

Each claim gets a receipt, an invoice and a medical summary, in Indonesian, in
one of three clinic layouts. Some pictures are damaged on purpose, with a tilt,
a shadow or a soft focus. In a "hard to read" claim, the date or the total is
smudged beyond reading, so the right answer there is "unreadable", not a guess.

The pages are HTML, and Playwright saves each one as a PNG. It uses the Chrome
already on this computer; without one, run `.venv/bin/python -m playwright install chromium`.

    .venv/bin/python -m pip install -r requirements-dev.txt
    .venv/bin/python -m tools.make_documents
"""

import html
import json
from datetime import date
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

BACKEND = Path(__file__).resolve().parent.parent
KEYS = BACKEND / "data" / "answer_keys"
OUT = BACKEND / "documents"
WIDTH = 1100  # with the page's own height near 1,550, as the build plan assumed for token costs
MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

CSS = """
* { box-sizing: border-box; margin: 0; }
body { width: %(width)spx; padding: 48px; background: #fff; }
.page { position: relative; min-height: 1450px; padding: 72px 80px; background: #fff; color: #222; }
.row { display: flex; justify-content: space-between; padding: 10px 0; font-size: 26px; }
.row span:first-child { color: #555; }
.total { display: flex; justify-content: space-between; margin-top: 18px; padding-top: 20px; font-size: 32px; font-weight: 700; }
.foot { margin-top: 64px; color: #666; font-size: 19px; }
.sign { margin-top: 40px; }
.sign svg { display: block; width: 220px; height: 80px; }
.smudge { position: relative; display: inline-block; filter: blur(7px); }
.smudge::after { content: ""; position: absolute; inset: -14px -24px; border-radius: 50%%;
  background: radial-gradient(closest-side, rgba(60,60,70,.55), rgba(60,60,70,0)); }

/* Layout a: plain and modern, like Klinik Melati */
.a { font-family: Helvetica, Arial, sans-serif; }
.a h1 { font-size: 46px; } .a .addr { margin-top: 8px; color: #555; font-size: 22px; }
.a hr { margin: 36px 0; border: 0; border-top: 3px solid #222; }
.a .thin { margin: 20px 0; border-top: 1px solid #bbb; }
.a h2 { margin-bottom: 24px; font-size: 32px; } .a .total { border-top: 3px solid #222; }

/* Layout b: a coloured letterhead and a table with lines */
.b { font-family: Georgia, "Times New Roman", serif; padding: 0 0 72px; }
.b header { padding: 48px 80px; background: #0f5e6e; color: #fff; }
.b h1 { font-size: 44px; letter-spacing: .02em; } .b .addr { margin-top: 6px; opacity: .85; font-size: 21px; }
.b main { padding: 48px 80px 0; } .b h2 { margin-bottom: 26px; color: #0f5e6e; font-size: 34px; text-transform: uppercase; letter-spacing: .08em; }
.b .row { padding: 14px 16px; border: 1px solid #c9d6d9; border-top: 0; } .b .rows { border-top: 1px solid #c9d6d9; }
.b .gap { height: 30px; } .b .total { padding: 18px 16px; background: #e6f0f2; border-top: 0; }
.b .foot { padding: 0 80px; }

/* Layout c: a till receipt from a thermal printer */
.c { width: 760px; margin: 0 auto; min-height: 1450px; font-family: "Courier New", Courier, monospace; padding: 64px 56px; background: #fbfaf6; }
.c h1 { text-align: center; font-size: 38px; text-transform: uppercase; } .c .addr { text-align: center; margin-top: 6px; font-size: 21px; }
.c hr { margin: 28px 0; border: 0; border-top: 3px dashed #444; } .c h2 { text-align: center; margin-bottom: 18px; font-size: 30px; }
.c .row { font-size: 24px; padding: 7px 0; } .c .total { border-top: 3px dashed #444; font-size: 30px; }
.c .foot { text-align: center; } .c .thin { margin: 18px 0; border-top: 3px dashed #444; }

/* Damage that a camera adds */
.desk { background: #8d929a; }
.tilt { transform: rotate(var(--tilt)); transform-origin: 50%% 40%%; }
.shadow::before { content: ""; position: absolute; inset: 0; z-index: 2; pointer-events: none;
  background: linear-gradient(115deg, rgba(0,0,0,0) 45%%, rgba(0,0,0,.22) 100%%); }
.soft { filter: blur(.7px); }
"""

SIGNATURE = (
    '<svg viewBox="0 0 220 80"><path d="M10 55c20-40 35-45 40-20s-10 30 5 10 25-35 30-15-5 25 10 10 20-25 35-20'
    ' 10 20 25 15 30-10 55-15" fill="none" stroke="#1d3a8a" stroke-width="3" stroke-linecap="round"/></svg>'
)


def rupiah(amount: int) -> str:
    return f"{amount:,}".replace(",", ".")


def tanggal(iso: str) -> str:
    day = date.fromisoformat(iso)
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def row(label: str, value: str, smudged: bool = False) -> str:
    value = html.escape(value)
    if smudged:
        value = f'<span class="smudge">{value}</span>'
    return f'<div class="row"><span>{html.escape(label)}</span><span>{value}</span></div>'


def page(key: dict, kind: str) -> str:
    doc, facts, fields = key["documents"], key["facts"], key["fields"]
    layout, number = doc["layout"], int(key["id"][3:])
    unreadable = set(facts["unreadable"])
    clinic, address = doc["clinic"], f"Jl. Contoh No. {number + 3}, {doc['city']}"
    items = "".join(row(item["label"], rupiah(item["amount"])) for item in facts["items"])
    billed = sum(item["amount"] for item in facts["items"])

    if kind == "receipt":
        title, footer = "Kwitansi", "Lunas. Dokumen contoh, bukan kwitansi asli."
        head = row("Kwitansi", fields["receipt_number"])
        head += row("Tanggal", tanggal(facts["visit_date"]), smudged="visit_date" in unreadable)
        head += row("Diterima dari", fields["member_name"])
        total_value, total_smudged = facts["receipt_total"], "total_billed" in unreadable
    elif kind == "invoice":
        title, footer = "Faktur", "Dokumen contoh, bukan faktur asli."
        head = row("No. faktur", fields["invoice_number"]) + row("Nama pasien", fields["member_name"])
        head += row("No. polis", fields["policy_number"])
        total_value, total_smudged = billed, False
    else:
        title, footer = "Resume medis", "Dokumen contoh, bukan resume medis asli."
        head = row("Nama pasien", fields["member_name"]) + row("Tanggal periksa", tanggal(facts["visit_date"]))
        body = row("Diagnosis", doc["diagnosis_id"]) + row("Kode ICD-10", fields["diagnosis_code"])
        body += row("Pemeriksaan", fields["tests_and_treatment"]) + row("Terapi", ", ".join(doc["medicines"]))
        body += row("Dokter", fields["doctor"])
        body += f'<div class="sign">{SIGNATURE}<div class="row"><span>Tanda tangan dokter</span></div></div>'

    if kind != "summary":
        total = html.escape(f"Rp {rupiah(total_value)}")
        if total_smudged:
            total = f'<span class="smudge">{total}</span>'
        body = items + f'<div class="total"><span>Total</span><span>{total}</span></div>'

    if layout == "b":
        inner = (
            f'<header><h1>{html.escape(clinic)}</h1><p class="addr">{html.escape(address)}</p></header>'
            f'<main><h2>{title}</h2><div class="rows">{head}</div><div class="gap"></div><div class="rows">{body}</div></main>'
        )
    else:
        inner = (
            f'<h1>{html.escape(clinic)}</h1><p class="addr">{html.escape(address)}</p><hr>'
            f'<h2>{title}</h2>{head}<div class="thin"></div>{body}'
        )

    # Every third claim looks like a phone photo: tilted, with a shadow, a little soft.
    damage = ""
    if number % 3 == 0:
        tilt = [-1.6, 1.2, -0.8, 1.8][number % 4]
        damage = f' tilt shadow{" soft" if number % 2 else ""}" style="--tilt: {tilt}deg'
    return (
        f'<!doctype html><html lang="id"><head><meta charset="utf-8"><style>{CSS % {"width": WIDTH}}</style></head>'
        f'<body class="{"desk" if damage else ""}"><div class="page {layout}{damage}">{inner}<p class="foot">{footer}</p></div></body></html>'
    )


def main() -> None:
    keys = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(KEYS.glob("*.json"))]
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome")
        except Error:
            browser = playwright.chromium.launch()
        tab = browser.new_page(viewport={"width": WIDTH, "height": 1600})
        for key in keys:
            folder = OUT / key["id"]
            folder.mkdir(parents=True, exist_ok=True)
            for kind in ("receipt", "invoice", "summary"):
                tab.set_content(page(key, kind))
                tab.screenshot(path=folder / f"{kind}.png", full_page=True)
        browser.close()
    print(f"Drew {len(keys) * 3} documents for {len(keys)} claims in {OUT.relative_to(BACKEND)}/.")


if __name__ == "__main__":
    main()
