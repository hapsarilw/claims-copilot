import type { Claim } from "../api/client";
import { rupiah } from "../format";
import { useCountUp } from "../useCountUp";
import { Icon } from "./Icon";

const minus = (part: number) => (part ? `-${part.toLocaleString("en-US")}` : "0");

export function AmountPanel({ amount, items }: { amount: Claim["amount"]; items: Claim["items"] }) {
  const payable = useCountUp(amount.payable);
  // Each part of the bill as a share of the whole, for the bar.
  const share = (part: number) => `${amount.billed ? (part / amount.billed) * 100 : 0}%`;

  return (
    <section className="card rise payout">
      <div className="card-head">
        <h2>
          <Icon name="wallet" />
          Amount payable
        </h2>
      </div>

      <p className="big-number" aria-label={rupiah(amount.payable)}>
        <small>Rp</small>
        {payable.toLocaleString("en-US")}
      </p>
      <p className="muted small">Pay the member, after exclusions and co-payment</p>

      <div className="bar" aria-hidden="true">
        {(
          [
            ["pay", amount.payable],
            ["copay", amount.copay],
            ["out", amount.not_covered],
            ["unclear", amount.unclear],
            ["limit", amount.over_limit],
          ] as const
        )
          .filter(([, part]) => part > 0)
          .map(([name, part]) => (
            <span key={name} className={`bar-${name}`} style={{ width: share(part) }} />
          ))}
      </div>

      <table className="amount">
        <tbody>
          <tr>
            <th scope="row">Billed</th>
            <td>{amount.billed.toLocaleString("en-US")}</td>
          </tr>
          <tr>
            <th scope="row">
              <span className="dot dot-out" />
              Not covered
            </th>
            <td>{minus(amount.not_covered)}</td>
          </tr>
          {amount.unclear > 0 && (
            <tr>
              <th scope="row">
                <span className="dot dot-unclear" />
                No clause fits, held
              </th>
              <td>{minus(amount.unclear)}</td>
            </tr>
          )}
          <tr>
            <th scope="row">
              <span className="dot dot-copay" />
              Co-payment, {amount.copay_percent}%
            </th>
            <td>{minus(amount.copay)}</td>
          </tr>
          {amount.over_limit > 0 && (
            <tr>
              <th scope="row">
                <span className="dot dot-limit" />
                Above the visit limit
              </th>
              <td>{minus(amount.over_limit)}</td>
            </tr>
          )}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">
              <span className="dot dot-pay" />
              Pay member
            </th>
            <td>{rupiah(amount.payable)}</td>
          </tr>
        </tfoot>
      </table>
      <details className="bill">
        <summary>
          {items.length} billed items
          <span className="turn">
            <Icon name="chevron" size={14} />
          </span>
        </summary>
        <ul>
          {items.map((item, index) => (
            <li key={index}>
              <span>{item.label}</span>
              <span>{item.amount.toLocaleString("en-US")}</span>
              {item.covered < item.amount && (
                <small className={`result-${item.result}`}>
                  {item.result === "unclear" ? "No clause fits" : item.covered ? `Covered up to ${rupiah(item.covered)}` : "Not covered"}
                </small>
              )}
            </li>
          ))}
        </ul>
      </details>
      <p className="engine-note">
        <Icon name="shield" size={14} />
        Worked out by the rules engine from the policy clauses
      </p>
    </section>
  );
}
