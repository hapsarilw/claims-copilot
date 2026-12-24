import { useState } from "react";
import { type Quality, getQuality, watchClinic } from "../api/client";
import { Icon } from "../components/Icon";
import { Problem } from "../components/Problem";
import { Shell } from "../components/Shell";
import { useLoad } from "../useLoad";

const show = (value: number, unit: string) => (unit === "%" ? `${value}%` : unit ? value.toFixed(1) : String(value));

export function QualityPage() {
  const [source, setSource] = useState<Quality["source"]>("sample");
  const { data, error, setError, reload } = useLoad(() => getQuality(source), [source]);
  const [done, setDone] = useState<string>();
  const measured = data?.measures.filter((measure) => measure.met !== null) ?? [];
  const met = measured.filter((measure) => measure.met).length;
  const worst = data?.clinics.find((clinic) => clinic.name === data.attention);

  async function watch(name: string, watched: boolean) {
    try {
      const { claims_changed: changed } = await watchClinic(name, watched);
      const moved = changed === 0 ? "No open claim changed lane." : `${changed} open ${changed === 1 ? "claim" : "claims"} changed lane.`;
      setDone(watched ? `Every claim from ${name} now gets a check. ${moved}` : `${name} is back to normal. ${moved}`);
      await reload();
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : "Something went wrong.");
    }
  }

  return (
    <Shell who="lead" title="Quality">
      <main className="content">
        <div className="page-head">
          <div>
            <h1>
              {!data ? "Quality" : measured.length ? `${met} of ${measured.length} measures are met` : "No claim has been decided yet"}
            </h1>
            <p className="muted">
              {source === "sample"
                ? "Sample pilot, week 3 of 4. Every number is invented to show how this page looks in use."
                : `Real numbers from this demo: ${data?.claims ?? 0} decided claims.`}
            </p>
          </div>
          <div className="filters" role="group" aria-label="Numbers from">
            {(["sample", "demo"] as const).map((name) => (
              <button
                key={name}
                type="button"
                className={source === name ? "primary" : undefined}
                aria-pressed={source === name}
                onClick={() => setSource(name)}
              >
                {name === "sample" ? "Sample pilot" : "This demo"}
              </button>
            ))}
          </div>
        </div>

        {error && <Problem text={error} onRetry={reload} />}
        {done && (
          <p className="banner sent" role="status">
            <Icon name="check" />
            {done}
          </p>
        )}

        {worst && (
          <section className="card attention">
            <p>
              <strong>{worst.name} needs attention.</strong> Critical fields are {worst.critical_right}% correct, against a 98% goal.
              {worst.watched && " Its claims always get a check."}
            </p>
            {!worst.watched && (
              <button type="button" className="primary" onClick={() => watch(worst.name, true)}>
                Send its claims to Check
              </button>
            )}
          </section>
        )}

        {data && data.measures.length > 0 && (
          <>
            <div className="two-columns wide-left">
              <section className="card">
                <h2>Measures</h2>
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">Measure</th>
                      <th scope="col" className="number">
                        {source === "sample" ? "This week" : "Now"}
                      </th>
                      <th scope="col" className="number">
                        Goal
                      </th>
                      <th scope="col">Result</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.measures.map((measure) => (
                      <tr key={measure.name}>
                        <th scope="row">{measure.name}</th>
                        <td className="number">
                          <strong>{measure.value === null ? "–" : show(measure.value, measure.unit)}</strong>
                        </td>
                        <td className="number">{show(measure.goal, measure.unit)}</td>
                        <td>{measure.met === null ? <span className="muted">Not measured</span> : measure.met ? "Met" : <strong className="not-yet">Not yet</strong>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section className="card">
                <h2>Median days to settle</h2>
                <ol className="bars">
                  {data.weeks.map((week, index) => (
                    <li key={week.label}>
                      <strong>{week.days.toFixed(1)}</strong>
                      <span
                        className={index === data.weeks.length - 1 ? "column now" : "column"}
                        style={{ height: `${(week.days / Math.max(0.1, ...data.weeks.map(({ days }) => days))) * 180}px` }}
                        aria-hidden="true"
                      />
                      <span className="muted">{week.label}</span>
                    </li>
                  ))}
                </ol>
              </section>
            </div>

            <section className="card table-card">
              <h2>Quality by clinic, lowest first</h2>
              <table className="table">
                <thead>
                  <tr>
                    <th scope="col">Clinic</th>
                    <th scope="col" className="number">
                      Claims
                    </th>
                    <th scope="col" className="number">
                      Critical fields correct
                    </th>
                    <th scope="col" className="number">
                      Lane changed by assessor
                    </th>
                    <th scope="col">Lane rule</th>
                  </tr>
                </thead>
                <tbody>
                  {data.clinics.map((clinic) => (
                    <tr key={clinic.name}>
                      <th scope="row">{clinic.name}</th>
                      <td className="number">{clinic.claims}</td>
                      <td className="number">{clinic.name === data.attention ? <strong className="not-yet">{clinic.critical_right}%</strong> : `${clinic.critical_right}%`}</td>
                      <td className="number">{clinic.lane_changed === null ? "–" : `${clinic.lane_changed}%`}</td>
                      <td>
                        {clinic.watched ? (
                          <button type="button" className="link" onClick={() => watch(clinic.name, false)}>
                            Always checked. Stop
                          </button>
                        ) : (
                          "Normal"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        )}
      </main>
    </Shell>
  );
}
