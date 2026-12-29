import { SlidersHorizontal, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, useApi, type Json } from "../api";
import { Chart, threshold, thresholdStyle, tipHead, tipRow } from "../components/Chart";
import { ScenarioTable } from "../components/ScenarioTable";
import { Hypo, Level, Loading, Notice, Panel, Segmented } from "../components/ui";
import { ind, money, num, parseAmount, pct, prose } from "../format";
import { useStore, type Scenario, type Subject } from "../subject";
import { RAMP, T } from "../theme";

const same = (a: Json, b: Json) => !!a && !!b && ["equity_injection", "asset_sale_repayment", "margin_improvement_points"].every((k) => Math.abs(a[k] - b[k]) < 1e-6);
/** The plan as simulator settings. Its margin is an after-tax target, so tax is set to zero. */
export const planLevers = (p: Json, revenue: number): Scenario["levers"] => ({
  ...(p.equity_injection ? { equity_injection: p.equity_injection } : {}), ...(p.asset_sale_repayment ? { asset_sale_repayment: p.asset_sale_repayment } : {}),
  ...(p.margin_improvement_points ? { cost_reduction: (p.margin_improvement_points / 100) * revenue, tax_rate: 0 } : {}),
});

function Range({ label, hint, value, set, min, max, step, show }: { label: string; hint: string; value: number; set: (v: number) => void; min: number; max: number; step: number; show: string }) {
  return (
    <div className="lever"><div className="lever-head"><label>{label}</label><b>{show}</b></div>
      <input type="range" aria-label={label} min={min} max={max} step={step} value={value} style={{ "--a": "0%", "--b": `${(100 * (value - min)) / (max - min)}%` } as React.CSSProperties} onChange={(e) => set(Number(e.target.value))} /><small>{hint}</small></div>
  );
}

export function Optimization({ s }: { s: Subject }) {
  const [q, setQ] = useSearchParams();
  const view = q.get("view") === "scenarios" ? "scenarios" : "map";
  return (
    <>
      <div className="view-switch"><Segmented label="View" value={view} onChange={(v) => setQ((o) => { const n = new URLSearchParams(o); v === "map" ? n.delete("view") : n.set("view", v); return n; })} options={[{ v: "map", label: "Trade-off map" }, { v: "scenarios", label: "Scenario comparison" }]} />
        <span>{view === "map" ? "Combinations of new equity, asset sales and margin improvement that are not wasteful" : "Ready scenarios next to the ones you saved"}</span><Hypo /></div>
      {view === "map" ? <Map s={s} /> : <Scenarios s={s} />}
    </>
  );
}

function Map({ s }: { s: Subject }) {
  const m = s.money, p = s.a.financial_profile, store = useStore(), go = useNavigate();
  const [equity, setEquity] = useState(""), [assets, setAssets] = useState(0.1), [auto, setAuto] = useState(true), [points, setPoints] = useState(5), [weight, setWeight] = useState(0.5);
  const [onlyBorrow, setOnly] = useState(false), [target, setTarget] = useState("any");
  const [sel, setSel] = useState<Json | null>(null), [note, setNote] = useState(""), [all, setAll] = useState(false);
  const cap = equity.trim() ? parseAmount(equity) : null, badCap = !!equity.trim() && (cap === null || cap < 0);
  const body = { ...s.target, release_weight: weight, max_asset_share: assets, ...(cap !== null && !badCap ? { max_equity: cap } : {}), ...(auto ? {} : { max_margin_points: points }) };
  const { data: o, error, loading } = useApi("/api/engine/optimize", body, 150);
  const front: Json[] = useMemo(() => (o?.pareto_front ?? []).filter((x: Json) => (!onlyBorrow || x.repayment_exceeds_borrowings === false) && (target === "any" || x.composite_level === "Low" || (target === "Moderate" && x.composite_level === "Moderate"))), [o, onlyBorrow, target]);
  const marks: [string, string, Json][] = o ? ([["Balanced plan", "Closest to the best value on all three goals", o.balanced_plan], ["Least effort to Moderate", o.target_levels.moderate, o.least_effort_to_moderate], ["Least effort to Low", o.target_levels.low, o.least_effort_to_low]]) : [];
  useEffect(() => { setSel(o?.balanced_plan ?? null); }, [o]);

  const option = useMemo(() => {
    if (!o) return null;
    const steps = [...new Set<number>(o.pareto_front.map((x: Json) => Number(x.margin_improvement_points.toFixed(4))))].sort((a, b) => a - b);
    const color = (v: number) => RAMP[Math.round((steps.indexOf(Number(v.toFixed(4))) * (RAMP.length - 1)) / Math.max(steps.length - 1, 1))];
    const tip = (x: Json, name: string) => tipHead(name, `Overall vulnerability ${num(x.composite_score)}, ${x.composite_level}`) + tipRow(T.silver, "New equity", money(x.equity_injection, m)) + tipRow(T.silver, "Asset sales", money(x.asset_sale_repayment, m)) + tipRow(color(x.margin_improvement_points), "Margin improvement", `${num(x.margin_improvement_points)} pp`) + tipRow(T.silver, "Debt-to-Equity after", ind("debt_to_equity", x.debt_to_equity));
    const pt = (x: Json) => ({ value: [100 * x.capital_effort, x.composite_score], x });
    const big = (name: string, x: Json | null, symbol: string, fill: string) => x && { name, type: "scatter", symbol, symbolSize: 17, z: 6, data: [pt(x)], color: fill, itemStyle: { borderColor: T.bg, borderWidth: 2 }, tooltip: { formatter: (e: Json) => tip(e.data.x, name) } };
    return {
      grid: { left: 24, right: 100, top: 40, bottom: 28, containLabel: true }, legend: { top: 0, left: 0, data: ["Reported position", "Selected plan"], icon: undefined },
      xAxis: { type: "value", min: 0, name: "Capital effort, % of total assets", nameLocation: "middle", nameGap: 28, axisLabel: { formatter: "{value}%" } },
      yAxis: { type: "value", min: (v: Json) => Math.max(0, Math.floor(Math.min(v.min, 48) / 10) * 10), max: (v: Json) => Math.min(100, Math.ceil((v.max + 2) / 10) * 10), name: "Overall vulnerability after the plan", nameLocation: "middle", nameGap: 36 },
      tooltip: { trigger: "item" },
      series: [
        ...steps.map((v, i) => ({
          name: `+${num(v)} pp`, type: "line", color: color(v), symbol: "circle", symbolSize: 8, lineStyle: { width: 1, opacity: 0.45 }, itemStyle: { borderColor: T.card, borderWidth: 1 }, triggerLineEvent: false,
          data: front.filter((x) => Math.abs(x.margin_improvement_points - v) < 1e-3).sort((a, b) => a.capital_effort - b.capital_effort).map(pt), tooltip: { formatter: (e: Json) => tip(e.data.x, "Efficient plan") },
          markLine: i ? undefined : { ...thresholdStyle, data: [threshold(50, "Moderate from"), threshold(70, "High from")] },
        })),
        big("Reported position", o.baseline, "rect", T.text), big("Selected plan", sel, "diamond", T.blue),
      ].filter(Boolean),
      _steps: steps.map((v) => ({ v, c: color(v) })),
    };
  }, [o, front, sel, m]);

  if (error && !o) return <Notice tone="warn">{error.message}.</Notice>;
  if (!o || !option) return <Loading what="Searching plans" />;
  const simulate = (x: Json) => { store.setLevers(s.key, planLevers(x, p.revenue)); go({ pathname: `/company/${s.id}/simulator`, search: s.isNew ? "" : `?year=${s.year}` }); };
  const save = (x: Json, name: string) => {
    const list = store.saved[s.key] ?? [];
    store.setSaved({ ...store.saved, [s.key]: [...list.filter((y) => y.name !== name), { name, levers: planLevers(x, p.revenue) }] });
    setNote(`“${name}” was added to the scenario comparison.`);
  };
  const planName = (x: Json) => marks.find(([, , y]) => same(x, y))?.[0] ?? `Plan: ${num((100 * x.equity_injection) / p.total_liabilities)}% equity, ${num((100 * x.asset_sale_repayment) / p.total_assets)}% assets, +${num(x.margin_improvement_points)} pp`;
  const table = [...front].sort((a, b) => a.composite_score - b.composite_score);
  const { _steps, ...chart } = option;
  return (
    <div className="opt">
      <aside className="panel levers">
        <header className="panel-head"><div><h2>Your constraints</h2><p>The search runs again after each change.</p></div></header>
        <div className="lever"><div className="lever-head"><label htmlFor="cap">New equity, at most</label><span className="lever-input"><input id="cap" value={equity} placeholder="no limit" inputMode="decimal" aria-invalid={badCap} onChange={(e) => setEquity(e.target.value)} /><em>{m.currency}{m.unit === 1000 ? " K" : m.unit === 1e6 ? " M" : ""}</em></span></div>
          <small>{badCap ? "Enter a positive number" : cap !== null ? `${money(cap, m)}, ${pct(cap / p.total_liabilities)} of liabilities` : "The search itself stops at 40% of liabilities"}</small></div>
        <Range label="Asset sales, at most" hint="Share of total assets, tested at 0, 2.5, 5 and 10%" value={assets} set={setAssets} min={0} max={0.1} step={0.025} show={pct(assets)} />
        <label className="check"><input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} />Limit margin to the best quarter of peers</label>
        {auto ? <p className="group-note">Up to {num(o.limits.margin_improvement_points)} percentage points for this company</p> : <Range label="Margin improvement, at most" hint="Percentage points, after tax" value={points} set={setPoints} min={0} max={10} step={0.5} show={`${num(points)} pp`} />}
        <Range label="Weight of asset sales" hint="How much selling assets counts as effort compared with new equity" value={weight} set={setWeight} min={0} max={1} step={0.1} show={num(weight)} />
        <h4>Show only plans that</h4>
        <Segmented label="Target level" value={target} onChange={setTarget} options={[{ v: "any", label: "Any level" }, { v: "Moderate", label: "Moderate" }, { v: "Low", label: "Low" }]} />
        <label className="check"><input type="checkbox" checked={onlyBorrow} onChange={(e) => setOnly(e.target.checked)} disabled={o.baseline.repayment_exceeds_borrowings === null} />Repay no more than borrowings</label>
        {o.baseline.repayment_exceeds_borrowings === null && <p className="group-note">Borrowings are unknown for this company.</p>}
        <p className="foot">{o.plans_evaluated} plans tested, {o.pareto_front.length} efficient, {front.length} shown</p>
      </aside>

      <div className={loading ? "stale" : ""}>
        {error && <Notice tone="error">{error.message}. The last valid result is shown.</Notice>}
        {note && <Notice>{note}</Notice>}
        <div className="plans">
          {marks.map(([name, sub, x]) => x ? (
            <button key={name} className="plan" aria-pressed={same(x, sel)} onClick={() => setSel(x)}>
              <h3>{name}</h3><div className="plan-score"><span>{num(o.baseline.composite_score)}</span><i>→</i><b>{num(x.composite_score)}</b><Level level={x.composite_level} /></div>
              <dl><div><dt>New equity</dt><dd>{x.equity_injection ? money(x.equity_injection, m) : "None"}</dd></div><div><dt>Asset sales</dt><dd>{x.asset_sale_repayment ? money(x.asset_sale_repayment, m) : "None"}</dd></div><div><dt>Net margin</dt><dd>{x.margin_improvement_points ? `+${num(x.margin_improvement_points)} pp` : "No change"}</dd></div></dl>
            </button>
          ) : <div key={name} className="plan none"><h3>{name}</h3><p>{sub[0].toUpperCase() + sub.slice(1)}.</p></div>)}
        </div>
        <div className="grid plan-grid">
          <Panel title="Pareto frontier" note="No plan shown can be improved on one goal without giving up another. Select a point.">
            <Chart height={400} option={chart} label="Overall vulnerability against capital effort for efficient plans" onPick={(e) => e.data?.x && setSel(e.data.x)} />
            <div className="ramp"><span>Margin improvement needed</span>{_steps.map((x: Json) => <i key={x.v} style={{ background: x.c }} title={`+${num(x.v)} pp`} />)}<span>{num(_steps[0].v)} to {num(_steps[_steps.length - 1]!.v)} pp</span></div>
          </Panel>
          <Panel title={sel ? planName(sel) : "Selected plan"} note="Compared with the reported figures">
            {sel && <>
              <table className="data compact"><tbody>
                {([["Overall vulnerability", num(o.baseline.composite_score), num(sel.composite_score)], ["Debt-to-Equity", ind("debt_to_equity", o.baseline.debt_to_equity), ind("debt_to_equity", sel.debt_to_equity)], ["Net profit margin", pct(o.baseline.net_profit_margin), pct(sel.net_profit_margin)], ["Return on assets", pct(o.baseline.roa), pct(sel.roa)]]).map(([l, a, b]) => <tr key={l}><td>{l}</td><td className="r soft">{a}</td><td className="r strong">{b}</td></tr>)}
                {[["Leverage", "leverage_level"], ["Profitability", "profitability_level"], ["Asset efficiency", "asset_return_level"]].map(([l, k]) => <tr key={k}><td>{l}</td><td className="r"><Level level={o.baseline[k]} /></td><td className="r"><Level level={sel[k]} /></td></tr>)}
              </tbody></table>
              <h4 className="gap-top">What it takes</h4>
              <dl className="pairs"><div><dt>New equity</dt><dd>{money(sel.equity_injection, m)}</dd></div><div><dt>Asset sales</dt><dd>{money(sel.asset_sale_repayment, m)}</dd></div><div><dt>Net margin improvement</dt><dd>{num(sel.margin_improvement_points)} pp</dd></div><div><dt>Capital effort</dt><dd>{pct(sel.capital_effort)} of assets</dd></div></dl>
              {sel.repayment_exceeds_borrowings && <Notice tone="warn">This plan repays more than the company's borrowings, so it would also pay off suppliers and other liabilities.</Notice>}
              <div className="buttons"><button className="button primary" onClick={() => simulate(sel)} disabled={same(sel, o.baseline)}><SlidersHorizontal size={14} />Open in simulator</button><button className="button" disabled={same(sel, o.baseline)} onClick={() => save(sel, planName(sel))}>Add to comparison</button></div>
            </>}
          </Panel>
        </div>
        <Panel title="Efficient plans" note="Lowest vulnerability first. Repayment is compared with the company's borrowings." className="flush">
          <div className="table-wrap"><table className="data tight">
            <thead><tr><th>Overall vulnerability</th><th className="r">New equity</th><th className="r">Asset sales</th><th className="r">Margin</th><th className="r">Capital effort</th><th className="r">D/E</th><th className="r">Net margin</th><th className="r">ROA</th><th>Repayment</th></tr></thead>
            <tbody>{table.slice(0, all ? undefined : 12).map((x, i) => (
              <tr key={i} className={`click ${same(x, sel) ? "current" : ""}`} onClick={() => setSel(x)}><td><span className="score-cell"><b>{num(x.composite_score)}</b><Level level={x.composite_level} /></span></td><td className="r">{money(x.equity_injection, m)}</td><td className="r">{money(x.asset_sale_repayment, m)}</td><td className="r">+{num(x.margin_improvement_points)} pp</td>
                <td className="r">{pct(x.capital_effort)}</td><td className="r">{ind("debt_to_equity", x.debt_to_equity)}</td><td className="r">{pct(x.net_profit_margin)}</td><td className="r">{pct(x.roa)}</td><td className="soft">{x.repayment_exceeds_borrowings === null ? "Unknown" : x.repayment_exceeds_borrowings ? "Exceeds" : "Within"}</td></tr>
            ))}</tbody>
          </table></div>
          {!table.length && <div className="empty">No efficient plan meets these filters.</div>}
          {table.length > 12 && <button className="more" onClick={() => setAll(!all)}>{all ? "Show fewer plans" : `Show all ${table.length} plans`}</button>}
        </Panel>
        <Panel title="Assumptions"><ul className="plain">{o.assumptions.map((x: string) => <li key={x}>{prose(x.replace("repayment_exceeds_borrowings marks plans", "“Exceeds” marks plans"), m)}</li>)}</ul></Panel>
      </div>
    </div>
  );
}

function Scenarios({ s }: { s: Subject }) {
  const store = useStore(), go = useNavigate(), saved = store.saved[s.key] ?? [];
  const { data, error } = useApi("/api/engine/scenarios", s.target);
  const [own, setOwn] = useState<Json[]>([]);
  const key = JSON.stringify([s.target, saved]);
  useEffect(() => {
    let live = true;
    Promise.all(saved.map((x) => api("/api/engine/simulate", { ...s.target, levers: x.levers }).then(
      (r) => ({ label: x.name, composite: r.after.vulnerability.composite, ...r.after.ratios, priorities: r.after.priorities }), (e) => ({ label: x.name, error: e.message }))))
      .then((r) => live && setOwn(r));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const option = useMemo(() => {
    if (!data) return null;
    const rows = [{ label: "Reported figures", composite: data.before.vulnerability.composite }, ...data.scenarios, ...own].filter((r: Json) => !r.error && r.composite.score !== null).reverse();
    return {
      grid: { left: 4, right: 44, top: 6, bottom: 4, containLabel: true }, xAxis: { type: "value", min: 0, max: 100 }, yAxis: { type: "category", data: rows.map((r: Json) => r.label), axisLabel: { color: T.text, width: 370, overflow: "truncate" } },
      tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: (p: Json) => tipHead(p[0].name) + tipRow(p[0].color, "Overall vulnerability", `${num(p[0].value)}, ${rows[p[0].dataIndex].composite.level}`) },
      series: [{ type: "bar", barMaxWidth: 14, data: rows.map((r: Json) => ({ value: r.composite.score, itemStyle: { color: r.label === "Reported figures" ? T.text : own.includes(r) ? T.lime : "#7F8790", borderRadius: [0, 3, 3, 0] } })), label: { show: true, position: "right", color: T.text, formatter: (p: Json) => num(p.value) },
        markLine: { ...thresholdStyle, label: { show: false }, data: [{ xAxis: 50 }, { xAxis: 70 }] } }],
      _n: rows.length,
    };
  }, [data, own]);
  if (error) return <Notice tone="warn">{error.message}.</Notice>;
  if (!data || !option) return <Loading what="Calculating scenarios" />;
  const { _n, ...chart } = option;
  const drop = (n: string) => store.setSaved({ ...store.saved, [s.key]: saved.filter((x) => x.name !== n) });
  return (
    <>
      <Panel title="Overall vulnerability after each scenario" note="Dashed lines mark Moderate from 50 and High from 70. Your saved scenarios are lime."><Chart height={_n * 30 + 34} option={chart} label="Overall vulnerability by scenario" /></Panel>
      <Panel title="Ready scenarios" className="flush"><ScenarioTable before={data.before} rows={data.scenarios} /></Panel>
      <Panel title="Your scenarios" note={saved.length ? undefined : "Save a scenario in the simulator, or add a plan from the trade-off map"} className="flush">
        {saved.length > 0 && <ScenarioTable before={data.before} rows={own} action={(r) => <span className="row-actions"><button className="link" onClick={() => { store.setLevers(s.key, saved.find((x) => x.name === r.label)!.levers); go({ pathname: `/company/${s.id}/simulator`, search: s.isNew ? "" : `?year=${s.year}` }); }}>Open</button><button className="icon" aria-label={`Remove ${r.label}`} onClick={() => drop(r.label)}><Trash2 size={14} /></button></span>} />}
      </Panel>
    </>
  );
}
