import type { Claim } from "../api/client";
import { rupiah } from "../format";

export function AmountPanel({ amount }: { amount: Claim["amount"] }) {
  // Held items and the visit limit only take a line when they change the sum.
  const lines = [
    { label: "Not covered", value: amount.not_covered, always: true },
    { label: "Held, no clause fits", value: amount.unclear },
    { label: `Co-payment, ${amount.copay_percent}%`, value: amount.copay, always: true },
    { label: "Above the visit limit", value: amount.over_limit },
  ].filter((line) => line.always || line.value > 0);

  return (
    <section className="amount">
      <h2>Amount payable</h2>
      <table>
        <tbody>
          <tr>
            <th scope="row">Billed</th>
            <td>{amount.billed.toLocaleString("en-US")}</td>
          </tr>
          {lines.map((line) => (
            <tr key={line.label}>
              <th scope="row">{line.label}</th>
              <td>
                {line.value > 0 && "−"}
                {line.value.toLocaleString("en-US")}
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">Pay member</th>
            <td>{rupiah(amount.payable)}</td>
          </tr>
        </tfoot>
      </table>
      <p className="small muted">Calculated by the rules engine, not by AI.</p>
    </section>
  );
}
