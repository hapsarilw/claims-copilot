import type { Claim } from "../api/client";
import { rupiah } from "../format";

export function AmountPanel({ amount }: { amount: Claim["amount"] }) {
  return (
    <section>
      <h2>Amount payable</h2>
      <table className="amount">
        <tbody>
          <tr>
            <th scope="row">Billed</th>
            <td>{amount.billed.toLocaleString("en-US")}</td>
          </tr>
          <tr>
            <th scope="row">Not covered</th>
            <td>-{amount.not_covered.toLocaleString("en-US")}</td>
          </tr>
          <tr>
            <th scope="row">Co-payment, {amount.copay_percent}%</th>
            <td>-{amount.copay.toLocaleString("en-US")}</td>
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <th scope="row">Pay member</th>
            <td>{rupiah(amount.payable)}</td>
          </tr>
        </tfoot>
      </table>
      <p className="muted small">Worked out by hand for this sample. The rules engine takes over in week 2.</p>
    </section>
  );
}
