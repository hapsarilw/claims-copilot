import { type FormEvent, useState } from "react";
import type { Field, Page } from "../api/client";
import { PAGE_TITLES, fieldValue } from "../format";
import { Icon } from "./Icon";

type Props = {
  fields: Field[];
  readBy: string;
  canEdit: boolean;
  onConfirm: (name: string, value: string) => void;
  onPage: (page: Page) => void;
};

export function FieldsPanel({ fields, readBy, canEdit, onConfirm, onPage }: Props) {
  const [showAll, setShowAll] = useState(false);
  // A field in doubt is always visible, even when the list is short.
  const shown = fields.filter((field) => showAll || field.critical || field.is_open_doubt);

  return (
    <section className="card rise">
      <div className="card-head">
        <h2>
          <Icon name="sparkle" />
          What the copilot read
        </h2>
        <span className="count">
          {shown.length}/{fields.length}
        </span>
      </div>

      <p className="read-by">{readBy}</p>

      <dl className="fields">
        {shown.map((field, index) => (
          <div
            key={field.name}
            className={field.is_open_doubt ? "field in-doubt" : "field"}
            style={{ animationDelay: `${Math.min(index, 10) * 30}ms` }}
          >
            <dt>
              {field.label}
              {field.critical && <span className="tag">Key</span>}
            </dt>
            <dd>
              {field.is_open_doubt ? (
                <DoubtForm field={field} canEdit={canEdit} onConfirm={onConfirm} />
              ) : (
                <span className="value">
                  {fieldValue(field)}
                  {field.confirmed_by && (
                    <span className="confirmed">
                      <Icon name="check" size={13} />
                      Confirmed by {field.confirmed_by}
                    </span>
                  )}
                </span>
              )}
              <button type="button" className="quote" onClick={() => onPage(field.page)}>
                <Icon name="quote" size={13} />
                <span>
                  “{field.quote}” <em>· {PAGE_TITLES[field.page].toLowerCase()}</em>
                </span>
              </button>
            </dd>
          </div>
        ))}
      </dl>

      <button type="button" className="link" onClick={() => setShowAll(!showAll)} aria-expanded={showAll}>
        {showAll ? "Show key fields only" : `Show all ${fields.length} fields`}
        <span className={showAll ? "turn up" : "turn"}>
          <Icon name="chevron" size={14} />
        </span>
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
      <label htmlFor={field.name}>
        <Icon name="alert" size={16} />
        {field.doubt}
      </label>
      <input
        id={field.name}
        type={field.kind === "date" ? "date" : "text"}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        required
      />
      <button type="submit" className="primary" disabled={!canEdit}>
        <Icon name="check" size={16} />
        Confirm {field.kind === "date" ? "date" : "value"}
      </button>
    </form>
  );
}
