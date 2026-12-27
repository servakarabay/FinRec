import type { ReactNode } from "react";
import type { Json } from "../api";
import { ind, num } from "../format";
import { STRATEGY } from "../theme";
import { Level, Priority } from "./ui";

/** Scenarios side by side. Rows come from the engine's /scenarios answer or have the same shape. */
export function ScenarioTable({ before, rows, action }: { before: Json; rows: Json[]; action?: (r: Json, i: number) => ReactNode }) {
  const b = before.vulnerability.composite;
  const first = (p: Json) => Object.entries<Json>(p).find(([, x]) => x.rank === 1);
  const cell = (label: ReactNode, r: Json, change: ReactNode, extra?: ReactNode) => {
    const f = first(r.priorities);
    return (
      <><td className="wrap">{label}</td><td><span className="score-cell"><b>{num(r.composite.score)}</b><Level level={r.composite.level} /></span></td><td className="r">{change}</td>
        <td className="r">{ind("debt_to_equity", r.debt_to_equity)}</td><td className="r">{ind("net_profit_margin", r.net_profit_margin)}</td><td className="r">{ind("roa", r.roa)}</td>
        <td>{f ? <span className="first-cell">{STRATEGY[f[0]]}<Priority level={f[1].level} /></span> : "n/a"}</td>{action && <td className="r">{extra}</td>}</>
    );
  };
  return (
    <div className="table-wrap"><table className="data">
      <thead><tr><th>Scenario</th><th>Overall vulnerability</th><th className="r">Change</th><th className="r">D/E</th><th className="r">Net margin</th><th className="r">ROA</th><th>First strategy after</th>{action && <th />}</tr></thead>
      <tbody>
        <tr className="current">{cell("Reported figures", { composite: b, ...before.ratios, priorities: before.priorities }, "–")}</tr>
        {rows.map((r, i) => r.error ? <tr key={i}><td className="wrap">{r.label}</td><td colSpan={6} className="soft wrap">{r.error}</td>{action && <td className="r">{action(r, i)}</td>}</tr> : (
          <tr key={i}>{cell(r.label, r, r.composite.score === null || b.score === null ? "n/a" : (() => {
            const d = r.composite.score - b.score;
            return <span className={Math.abs(d) < 0.05 ? "" : d < 0 ? "good" : "bad"}>{d > 0 ? "+" : ""}{num(d)}</span>;
          })(), action?.(r, i))}</tr>
        ))}
      </tbody>
    </table></div>
  );
}
