import { type FormEvent, useState } from "react";
import type { Field, Page } from "../api/client";
import { PAGE_TITLES, fieldValue } from "../format";

type Props = {
  fields: Field[];
  canEdit: boolean;
  onConfirm: (name: string, value: string) => void;
  onPage: (page: Page) => void;
};

export function FieldsPanel({ fields, canEdit, onConfirm, onPage }: Props) {
  const [showAll, setShowAll] = useState(false);
  // A field in doubt is always visible, even when the list is short.
  const shown = fields.filter((field) => showAll || field.critical || field.is_open_doubt);

  return (
    <section>
      <h2>What the copilot read</h2>
      <dl className="fields">
        {shown.map((field) => (
          <div key={field.name}>
            <dt>{field.label}</dt>
            <dd>
              {field.is_open_doubt ? (
                <DoubtForm field={field} canEdit={canEdit} onConfirm={onConfirm} />
              ) : (
                <>
                  {fieldValue(field)}
                  {field.confirmed_by && <span className="muted">, confirmed by {field.confirmed_by}</span>}
                </>
              )}
              <button type="button" className="quote" onClick={() => onPage(field.page)}>
                “{field.quote}”, {PAGE_TITLES[field.page].toLowerCase()}
              </button>
            </dd>
          </div>
        ))}
      </dl>
      <button type="button" className="link" onClick={() => setShowAll(!showAll)}>
        {showAll ? "Show key fields only" : `Show all ${fields.length} fields`}
      </button>
    </section>
  );
}

function DoubtForm({ field, canEdit, onConfirm }: { field: Field } & Pick<Props, "canEdit" | "onConfirm">) {
  const [value, setValue] = useState(field.value ?? "");

  function submit(event: FormEvent) {
    event.preventDefault();
    onConfirm(field.name, value);
  }

  return (
    <form className="doubt-form" onSubmit={submit}>
      <label htmlFor={field.name}>{field.doubt}</label>
      <input
        id={field.name}
        type={field.kind === "date" ? "date" : "text"}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        required
      />
      <button type="submit" className="primary" disabled={!canEdit}>
        Confirm {field.kind === "date" ? "date" : "value"}
      </button>
    </form>
  );
}
