import { type FormEvent, useState } from "react";
import type { Claim } from "../api/client";
import { rupiah } from "../format";
import { Icon } from "./Icon";

type Item = Claim["items"][number];
type Props = { items: Item[]; canEdit: boolean; startOpen: boolean; onCorrect: (number: number, amount: number) => Promise<void> };

/** The billed items, and what the policy covers of each. An amount that was read wrong can be corrected. */
export function BillItems({ items, canEdit, startOpen, onCorrect }: Props) {
  const [open, setOpen] = useState(startOpen);
  const [editing, setEditing] = useState<number>();
  const [last, setLast] = useState<number>(); // so the keyboard returns to the row that was corrected

  function close(number: number) {
    setEditing(undefined);
    setLast(number);
  }

  return (
    <details className="bill" open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>
        {items.length} billed items
        <span className="turn">
          <Icon name="chevron" size={14} />
        </span>
      </summary>
      <ul>
        {items.map((item, number) => (
          <li key={number}>
            <span>{item.label}</span>
            {editing === number && canEdit ? (
              <AmountForm
                item={item}
                onCancel={() => close(number)}
                onSave={async (amount) => {
                  await onCorrect(number, amount);
                  close(number);
                }}
              />
            ) : (
              <>
                <span>{item.amount.toLocaleString("en-US")}</span>
                <span className="bill-notes">
                  {item.covered < item.amount && (
                    <small className={`result-${item.result}`}>
                      {item.result === "unclear" ? "No clause fits" : item.covered ? `Covered up to ${rupiah(item.covered)}` : "Not covered"}
                    </small>
                  )}
                  {canEdit && (
                    <button
                      type="button"
                      className="link"
                      autoFocus={last === number}
                      onFocus={() => setLast(undefined)}
                      aria-label={`Correct the amount of ${item.label}`}
                      onClick={() => setEditing(number)}
                    >
                      Correct
                    </button>
                  )}
                </span>
              </>
            )}
          </li>
        ))}
      </ul>
    </details>
  );
}

function AmountForm({ item, onSave, onCancel }: { item: Item; onSave: (amount: number) => Promise<void>; onCancel: () => void }) {
  const [text, setText] = useState(String(item.amount));
  const [busy, setBusy] = useState(false);
  // People type amounts as on the invoice, so 295.000 and 295,000 both mean 295000.
  const digits = text.trim().replace(/^Rp\s*/i, "");
  const plain = /^\d+$|^\d{1,3}([.,]\d{3})+$/.test(digits) ? Number(digits.replace(/[.,]/g, "")) : 0;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    await onSave(plain);
  }

  return (
    <form className="bill-form" onSubmit={submit}>
      <input
        aria-label={`Amount of ${item.label}, in rupiah`}
        inputMode="numeric"
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => event.key === "Escape" && onCancel()}
        autoFocus
      />
      <button type="submit" className="primary" disabled={busy || plain <= 0}>
        {plain > 0 ? `Save ${rupiah(plain)}` : "Save"}
      </button>
      <button type="button" onClick={onCancel}>
        Cancel
      </button>
    </form>
  );
}
