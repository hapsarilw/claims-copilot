import { type FormEvent, useEffect, useRef, useState } from "react";
import type { Field, Page } from "../api/client";
import { PAGE_TITLES, day, fieldValue } from "../format";
import { Icon } from "./Icon";

type Props = {
  fields: Field[];
  canEdit: boolean;
  onConfirm: (name: string, value: string) => void;
  onPage: (page: Page) => void;
};

export function FieldsPanel({ fields, canEdit, onConfirm, onPage }: Props) {
  const [showAll, setShowAll] = useState(false);
  // A field that was ever in doubt comes first, and keeps its place once confirmed.
  const first = fields.filter((field) => field.doubt);
  const key = fields.filter((field) => !field.doubt && field.critical);
  const rest = fields.filter((field) => !field.doubt && !field.critical);
  const shown = [...first, ...key, ...(showAll ? rest : [])];

  return (
    <section>
      <h2>What the copilot read</h2>
      <dl className="fields">
        {shown.map((field) => (
          <FieldRow key={field.name} field={field} canEdit={canEdit} onConfirm={onConfirm} onPage={onPage} />
        ))}
      </dl>
      {rest.length > 0 && (
        <button type="button" className="link" onClick={() => setShowAll(!showAll)} aria-expanded={showAll}>
          {showAll ? "Show key fields only" : `Show ${rest.length} more fields`}
        </button>
      )}
    </section>
  );
}

function FieldRow({ field, canEdit, onConfirm, onPage }: { field: Field } & Omit<Props, "fields">) {
  const value = useRef<HTMLSpanElement>(null);
  const wasInDoubt = useRef(field.is_open_doubt);

  // The form disappears once the server accepts the value, so move the keyboard to what replaced it.
  useEffect(() => {
    if (wasInDoubt.current && !field.is_open_doubt) value.current?.focus();
    wasInDoubt.current = field.is_open_doubt;
  }, [field.is_open_doubt]);

  return (
    <div className={field.is_open_doubt ? "field in-doubt" : "field"}>
      <dt>{field.label}</dt>
      <dd>
        {field.is_open_doubt ? (
          <DoubtForm field={field} canEdit={canEdit} onConfirm={onConfirm} />
        ) : (
          <span ref={value} tabIndex={-1} className="value">
            {fieldValue(field)}
            {field.confirmed_by && (
              <span className="confirmed">
                <Icon name="check" size={14} />
                Confirmed by {field.confirmed_by}
              </span>
            )}
          </span>
        )}
        <button type="button" className="source" onClick={() => onPage(field.page)}>
          {PAGE_TITLES[field.page]}: “{field.quote}”
        </button>
      </dd>
    </div>
  );
}

function DoubtForm({ field, canEdit, onConfirm }: { field: Field } & Pick<Props, "canEdit" | "onConfirm">) {
  const [value, setValue] = useState(field.value ?? "");
  const isDate = field.kind === "date";
  // The date box follows the computer's own day and month order, so the button spells the date out.
  const spelled = isDate && value ? day(value) : isDate ? "date" : "value";

  function submit(event: FormEvent) {
    event.preventDefault();
    onConfirm(field.name, value);
  }

  return (
    <form className="doubt-form" onSubmit={submit}>
      <label htmlFor={field.name}>
        <mark>{field.doubt}</mark>
      </label>
      <input
        id={field.name}
        data-doubt
        type={isDate ? "date" : "text"}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        required
      />
      <button type="submit" className="primary" disabled={!canEdit}>
        Confirm {spelled}
      </button>
    </form>
  );
}
