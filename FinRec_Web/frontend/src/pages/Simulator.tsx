import { BookmarkPlus, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, useApi, type Json } from "../api";
import { Chart, threshold, thresholdStyle, tipHead, tipRow } from "../components/Chart";
import { Fold, Hypo, Level, Loading, Meter, Notice, Panel, Priority, Select } from "../components/ui";
import { compact, delta, IND, ind, missing, money, num, parseAmount, prose } from "../format";
import { useStore, type Subject } from "../subject";
import { DIM_SERIES, DIMENSION, STRATEGY, T } from "../theme";

type Levers = Record<string, number | boolean>;
interface Def { k: string; label: string; hint: string; max: number; min?: number; kind: "amount" | "pct" | "dec" | "days"; base?: number; baseName?: string; off?: string; optional?: boolean }
const NEUTRAL: Record<string, number> = { tax_rate: 0.25 };
const ROWS = ["debt_to_equity", "net_profit_margin", "roa", "asset_turnover", "equity_ratio", "current_ratio", "quick_ratio", "operating_margin", "borrowings_to_assets", "short_term_share",
  "cash_conversion_cycle", "total_liabilities", "equity", "total_assets", "net_income"];
const nice = (x: number) => { if (!(x > 0)) return 0; const p = 10 ** (Math.floor(Math.log10(x)) - 1); return Math.floor(x / p) * p; };

function useDefs(s: Subject): { title: string; note: string; items: Def[] }[] {
  return useMemo(() => {
    const p = s.a.financial_profile, it = s.a.statement_lines.items, d = s.a.sub_strategies.working_capital_days ?? {};
    const TL = p.total_liabilities ?? 0, TA = p.total_assets ?? 0, R = p.revenue ?? 0;
    const st = s.timeline?.years.find((y: Json) => y.fiscal_year === s.year)?.short_term_liabilities ?? s.target.company?.short_term_liabilities ?? null;
    const rev = R > 0 ? undefined : "Needs positive revenue", bor = "short_term_borrowings" in it && "long_term_borrowings" in it;
    return [
      { title: "Debt repayment", note: "Each source of funds repays liabilities, borrowings first", items: [
        { k: "equity_injection", label: "Equity injection", hint: "New equity paid in cash and used for repayment", max: nice(TL * 0.5), kind: "amount", base: TL, baseName: "liabilities" },
        { k: "asset_sale_repayment", label: "Asset sale", hint: "Sale proceeds, all used for repayment", max: nice(Math.min(TL, TA * 0.4)), kind: "amount", base: TA, baseName: "assets" },
        { k: "asset_sale_gain_pct", label: "Sale price against book value", hint: "0% sells at book value", min: -50, max: 100, kind: "pct" },
        { k: "debt_to_equity_conversion", label: "Debt-to-equity conversion", hint: "Liabilities turned into equity, no cash", max: nice(TL * 0.5), kind: "amount", base: TL, baseName: "liabilities" },
      ] },
      { title: "Profit and revenue", note: "Before tax, for one year", items: [
        { k: "cost_reduction", label: "Margin improvement through costs", hint: "Lower operating costs; a negative value is a cost increase", min: -nice(R * 0.1), max: nice(R * 0.15), kind: "amount", base: R, baseName: "revenue", off: rev },
        { k: "revenue_growth_pct", label: "Revenue change", hint: "Extra sales earn the margin below", min: -50, max: 100, kind: "pct", off: rev },
        { k: "incremental_margin", label: "Net margin on extra revenue", hint: "Empty: current net margin, not below zero", min: -0.5, max: 0.5, kind: "dec", optional: true, off: rev },
      ] },
      { title: "Financing cost", note: "Finance expense also holds exchange losses and charges", items: [
        { k: "interest_rate", label: "Interest rate of repaid borrowings", hint: "Your own loan rate. Empty: no interest saving is counted", max: 1, kind: "dec", optional: true, off: bor ? undefined : "Borrowings are unknown for this company" },
        { k: "finance_cost_reduction", label: "Finance expense reduction", hint: "For example from refinancing", max: it.finance_expense ?? 0, kind: "amount", base: it.finance_expense, baseName: "finance expense", off: it.finance_expense > 0 ? undefined : "Finance expense is unknown for this company" },
        { k: "tax_rate", label: "Tax on extra profit", hint: "Standard rate 25%", max: 0.5, kind: "dec" },
      ] },
      { title: "Maturity and working capital", note: "Released cash repays liabilities", items: [
        { k: "maturity_extension", label: "Maturity extension", hint: "Short-term liabilities moved to long term", max: st ?? 0, kind: "amount", base: st ?? undefined, baseName: "short-term liabilities", off: st > 0 ? undefined : "The short-term split is unknown" },
        { k: "receivable_days_reduction", label: "Faster collection", hint: d.dso ? `Current collection period ${num(d.dso, 0)} days` : "", max: Math.floor(d.dso ?? 0), kind: "days", off: d.dso >= 1 ? undefined : "Receivables or revenue are unknown" },
        { k: "inventory_days_reduction", label: "Shorter inventory period", hint: d.dio ? `Current inventory period ${num(d.dio, 0)} days` : "", max: Math.floor(d.dio ?? 0), kind: "days", off: d.dio >= 1 ? undefined : "Inventories or cost of sales are unknown" },
      ] },
    ] as { title: string; note: string; items: Def[] }[];
  }, [s]);
}

function Lever({ d, v, set, s }: { d: Def; v: number | undefined; set: (v: number | undefined) => void; s: Subject }) {
  const scale = d.kind === "dec" ? 100 : 1, unit = d.kind === "amount" ? `${s.money.currency}${s.money.unit > 1 ? ` ${compact(s.money.unit, 0).replace("1", "")}` : ""}` : d.kind === "days" ? "days" : "%";
  const cur = v ?? NEUTRAL[d.k] ?? 0, lo = d.min ?? 0;
  const show = (x: number) => (d.kind === "amount" ? num(x, Math.abs(x) < 100 && x % 1 ? 2 : 0) : String(Number((x * scale).toFixed(2))));
  const [text, setText] = useState<string | null>(null);
  const [bad, setBad] = useState(false);
  const commit = (raw: string) => {
    const x = parseAmount(raw);
    setText(null);
    if (!raw.trim()) { setBad(false); return set(undefined); }
    if (x === null) return setBad(true);
    setBad(false); set(x / scale);
  };
  const step = d.kind === "amount" ? Math.max((d.max - lo) / 200, 1e-9) : d.kind === "dec" ? 0.005 : d.kind === "pct" ? 1 : 1;
  const pos = d.max > lo ? (Math.min(Math.max(cur, lo), d.max) - lo) / (d.max - lo) : 0, zero = d.max > lo ? (0 - lo) / (d.max - lo) : 0;
  const active = v !== undefined && v !== (NEUTRAL[d.k] ?? 0);
  return (
    <div className={`lever ${d.off ? "off" : ""} ${active ? "active" : ""}`}>
      <div className="lever-head">
        <label htmlFor={d.k}>{d.label}</label>
        <span className="lever-input"><input id={d.k} disabled={!!d.off} inputMode="decimal" value={text ?? (v === undefined && d.optional ? "" : show(cur))} placeholder={d.optional ? "not set" : ""} aria-invalid={bad}
          onChange={(e) => setText(e.target.value)} onBlur={(e) => text !== null && commit(e.target.value)} onKeyDown={(e) => e.key === "Enter" && commit(e.currentTarget.value)} /><em>{unit}</em></span>
      </div>
      <input type="range" aria-label={`${d.label} slider`} disabled={!!d.off || d.max <= lo} min={lo} max={d.max} step={step} value={Math.min(Math.max(cur, lo), d.max)}
        style={{ "--a": `${100 * Math.min(pos, zero)}%`, "--b": `${100 * Math.max(pos, zero)}%` } as React.CSSProperties}
        onChange={(e) => { let x = Number(e.target.value); if (Math.abs(x) < step * 0.75) x = 0; else if (d.kind === "amount") x = Number(x.toPrecision(3)); setText(null); setBad(false); set(x); }} />
      <small>{d.off ?? (bad ? "Enter a number" : d.kind === "amount" && active && d.base ? `${money(cur, s.money)}, ${num((100 * cur) / d.base)}% of ${d.baseName}` : d.hint)}</small>
    </div>
  );
}

function Sensitivity({ s, levers, defs }: { s: Subject; levers: Levers; defs: Def[] }) {
  const list = defs.filter((d) => !d.off && d.max > (d.min ?? 0) && !["tax_rate", "asset_sale_gain_pct", "maturity_extension", "incremental_margin", "interest_rate"].includes(d.k));
  const [k, setK] = useState("equity_injection");
  const d = list.find((x) => x.k === k) ?? list[0];
  const [out, setOut] = useState<Json[] | null>(null);
  const key = JSON.stringify([s.target, levers, d?.k]);
  useEffect(() => {
    if (!d) return;
    let live = true;
    const t = setTimeout(async () => {
      const lo = d.min ?? 0, xs = Array.from({ length: 11 }, (_, i) => lo + ((d.max - lo) * i) / 10);
      const r = await Promise.all(xs.map((x) => api("/api/engine/simulate", { ...s.target, levers: { ...levers, [d.k]: d.kind === "days" ? Math.round(x) : x } }).then((o) => ({ x, v: o.after.vulnerability }), () => null)));
      if (live) setOut(r.filter(Boolean));
    }, 350);
    return () => { live = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  const option = useMemo(() => {
    if (!out || !d) return null;
    const f = (x: number) => (d.kind === "amount" ? money(x, s.money, 1) : d.kind === "days" ? `${num(x, 0)} days` : `${num(x, 0)}%`);
    return {
      grid: { left: 4, right: 104, top: 34, bottom: 4, containLabel: true }, legend: { top: 0, left: 0 },
      xAxis: { type: "value", min: d.min ?? 0, max: d.max, axisLabel: { formatter: (x: number) => (d.kind === "amount" ? compact(x * s.money.unit, 1) : f(x)), hideOverlap: true }, splitLine: { show: false } }, yAxis: { type: "value", min: 0, max: 100 },
      tooltip: { trigger: "axis", formatter: (p: Json) => tipHead(`${d.label}: ${f(p[0].value[0])}`, "Vulnerability score, higher is weaker") + p.map((x: Json) => tipRow(x.color, x.seriesName, num(x.value[1]))).join("") },
      series: [["Overall", "composite", T.lime, "circle"], ...DIM_SERIES].map(([name, dim, color, symbol], i) => ({
        name, type: "line", color, symbol, symbolSize: i ? 7 : 9, itemStyle: { borderColor: T.card, borderWidth: 1.5 }, lineStyle: { width: i ? 1.5 : 2.5 },
        data: out.map((r) => [r.x, r.v[dim].score]), markLine: i ? undefined : { ...thresholdStyle, data: [threshold(50, "Moderate from"), threshold(70, "High from")] },
      })),
    };
  }, [out, d, s.money]);
  if (!d) return null;
  return (
    <Panel title={<>How far would one measure go? <Hypo /></>} note="The chosen measure runs over its whole range while your other settings stay as they are" action={<Select label="Measure" value={d.k} onChange={setK} options={list.map((x) => ({ v: x.k, label: x.label }))} />}>
      {option ? <Chart height={270} option={option} label={`Vulnerability scores over the range of ${d.label}`} /> : <Loading what="Calculating" />}
      <p className="foot">Thresholds shown are those of the overall score.</p>
    </Panel>
  );
}

/** Engine messages name settings by their field; show the label used on the slider. */
const sentence = (t: string, defs: Def[], m: Subject["money"]) => prose(defs.reduce((x, d) => x.replaceAll(d.k, d.label), t), m);

export function Simulator({ s }: { s: Subject }) {
  const store = useStore(), m = s.money;
  const [levers, setL] = useState<Levers>(() => store.levers[s.key] ?? {});
  const [name, setName] = useState(""), [note, setNote] = useState("");
  const groups = useDefs(s), defs = groups.flatMap((g) => g.items);
  const meta = useApi("/api/engine/metadata");
  const set = (l: Levers) => { setL(l); store.setLevers(s.key, l); setNote(""); };
  const put = (k: string, v: number | boolean | undefined) => { const l = { ...levers }; if (v === undefined || v === false || (v === (NEUTRAL[k] ?? 0) && !["incremental_margin", "interest_rate"].includes(k))) delete l[k]; else l[k] = v; set(l); };
  // A zero change asks the engine for the unchanged statement.
  const sent = Object.keys(levers).length ? levers : { finance_cost_reduction: 0 };
  const { data: r, error, loading } = useApi("/api/engine/simulate", { ...s.target, levers: sent }, 120);
  const saved = store.saved[s.key] ?? [];
  const preset = async (p: string) => { try { set((await api("/api/engine/simulate", { ...s.target, preset: p })).levers); } catch (e) { setNote((e as Error).message); } };
  const save = () => {
    const n = name.trim() || `Scenario ${saved.length + 1}`;
    store.setSaved({ ...store.saved, [s.key]: [...saved.filter((x) => x.name !== n), { name: n, levers }] });
    setName(""); setNote(`Saved as “${n}”.`);
  };

  if (error && !r) return <Notice tone="warn">{prose(error.message, m)}. {s.a.peer_class !== "corporate" ? "The balance sheet of a bank, insurer or finance company does not follow the rules this calculation uses." : "Statement amounts are required for a simulation."}</Notice>;
  if (!r) return <Loading what="Preparing the simulator" />;
  const b = r.before, x = r.after, vb = b.vulnerability, va = x.vulnerability, changed = Object.keys(levers).length > 0, c = r.cash_effects;
  const sources: [string, number][] = [["New equity received", c.new_equity_received], ["Asset sale proceeds", c.asset_sale_proceeds], ["Working capital released", c.working_capital_released], ["Change in after-tax profit", c.after_tax_profit_kept_as_cash]];
  const uses: [string, number | null][] = [["Liabilities repaid", c.liabilities_repaid], ["of which borrowings", c.of_which_borrowings]];
  const bare = (k: string, v: number | null) => (IND[k].kind === "money" && !missing(v) ? compact(v * m.unit) : ind(k, v, m));
  const top = Math.max(1, ...sources.map((z) => Math.abs(z[1])), c.liabilities_repaid);
  return (
    <div className="sim">
      <aside className="panel levers">
        <header className="panel-head"><div><h2>Assumptions</h2><p>Set by you. Amounts in {m.currency}{m.unit > 1 ? ` ${m.unit === 1000 ? "thousand" : "million"}` : ""}.</p></div><button className="ghost small" disabled={!changed} onClick={() => set({})}><RotateCcw size={13} />Reset</button></header>
        <div className="presets"><h4>Start from a ready scenario</h4>{Object.entries<string>(meta.data?.scenario_presets ?? {}).map(([k, l]) => <button key={k} onClick={() => preset(k)}>{l}</button>)}</div>
        {groups.map((g, i) => (
          <Fold key={g.title} title={g.title} note={(() => { const n = g.items.filter((d) => d.k in levers).length; return n ? `${n} set` : undefined; })()} open={i < 2}>
            <p className="group-note">{g.note}</p>
            {g.items.map((d) => <Lever key={d.k} d={d} s={s} v={levers[d.k] as number | undefined} set={(v) => put(d.k, v)} />)}
            {i === 0 && <label className="check"><input type="checkbox" checked={!!levers.keep_as_cash} onChange={(e) => put("keep_as_cash", e.target.checked)} />Keep new equity as cash instead of repaying</label>}
          </Fold>
        ))}
      </aside>

      <div className={`sim-out ${loading ? "stale" : ""}`}>
        {error && <Notice tone="error">{sentence(error.message, defs, m)}. The results below still show the last valid settings.</Notice>}
        {note && <Notice>{note}</Notice>}
        <Panel title={<>Before and after <Hypo>{changed ? "Hypothetical result" : "Reported figures"}</Hypo></>} note={changed ? r.level_changes.map((z: string) => (z[0].toUpperCase() + z.slice(1)).replace("Asset return", "Asset efficiency")).join("; ") : "Move a slider or pick a ready scenario to start"}
          action={<div className="save"><input aria-label="Scenario name" placeholder={`Scenario ${saved.length + 1}`} value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /><button className="button" disabled={!changed || !!error} onClick={save}><BookmarkPlus size={14} />Save</button></div>}>
          <div className="ba">
            {[["Overall", "composite"], ...Object.entries(DIMENSION).map(([k, d]) => [d.label, k])].map(([label, k]) => {
              const d = va[k].score === null || vb[k].score === null ? null : va[k].score - vb[k].score;
              return (
                <div key={k} className={k === "composite" ? "main" : ""}>
                  <h3>{label}</h3>
                  <div className="ba-value"><span>{num(vb[k].score)}</span><i>→</i><b>{num(va[k].score)}</b>{d !== null && Math.abs(d) >= 0.05 && <em className={d < 0 ? "good" : "bad"}>{d > 0 ? "+" : ""}{num(d)}</em>}</div>
                  <Meter score={va[k].score} level={va[k].level} before={vb[k].score} cuts={k === "composite" ? [50, 70] : [50, 80]} />
                  <div className="ba-levels"><Level level={vb[k].level} />{va[k].level !== vb[k].level && <><i>→</i><Level level={va[k].level} /></>}</div>
                </div>
              );
            })}
          </div>
        </Panel>

        <Panel title="Recommendation change" className="flush">
              <table className="data compact"><thead><tr><th>Strategy</th><th>Before</th><th>After</th></tr></thead>
                <tbody>{Object.entries(STRATEGY).sort((p, q) => (x.priorities[p[0]].rank ?? 9) - (x.priorities[q[0]].rank ?? 9)).map(([k, n]) => (
                  <tr key={k}><td>{n}</td>{[b, x].map((z, i) => <td key={i}><span className="prio-cell"><b>{z.priorities[k].rank ? `#${z.priorities[k].rank}` : "–"}</b><Priority level={z.priorities[k].level} /><small>{num(z.priorities[k].score)}</small></span></td>)}</tr>
                ))}
                <tr><td>Liquidity level</td>{[b, x].map((z, i) => <td key={i}><Level level={z.liquidity.level} /></td>)}</tr></tbody></table>
            </Panel>
        <div className="grid ratios">
          <Panel title="Financial ratios" className="flush">
            <table className="data compact"><thead><tr><th>Indicator</th><th className="r">Before</th><th className="r">After</th><th className="r">Change</th></tr></thead>
              <tbody>{ROWS.filter((k) => !missing(b.ratios[k]) || !missing(x.ratios[k])).map((k) => {
                const d = r.ratio_change[k], z = missing(d) || Math.abs(d) < 5e-7;
                return <tr key={k}><td>{IND[k].label}{IND[k].kind === "money" && <span className="soft">, {m.currency}</span>}</td><td className="r soft">{bare(k, b.ratios[k])}</td><td className="r strong">{bare(k, x.ratios[k])}</td><td className={`r ${z || k === "total_assets" ? "" : d > 0 === IND[k].up ? "good" : "bad"}`}>{missing(d) ? "n/a" : z ? "–" : delta(k, d, m)}</td></tr>;
              })}</tbody></table>
          </Panel>
            <Panel title="Cash effects">
              <div className="cash">
                {[["Sources", sources], ["Uses", uses]].map(([t, list]) => <div key={t as string}><h4>{t as string}</h4>{(list as [string, number | null][]).map(([l, v]) => (
                  <div key={l} className={`cash-row ${l.startsWith("of which") ? "child" : ""}`}><span>{l}</span><i><u style={{ width: `${(100 * Math.abs(v ?? 0)) / top}%`, background: v !== null && v < 0 ? T.red : t === "Uses" ? T.silver : T.lime }} /></i><b>{v === null ? "unknown" : v ? money(v, m) : "–"}</b></div>
                ))}</div>)}
              </div>
              <dl className="pairs"><div><dt>Tax on the extra result</dt><dd>{c.tax_on_extra_result ? money(c.tax_on_extra_result, m) : "–"}</dd></div><div><dt>Converted to equity without cash</dt><dd>{c.liabilities_converted_without_cash ? money(c.liabilities_converted_without_cash, m) : "–"}</dd></div></dl>
            </Panel>
        </div>
        <Sensitivity s={s} levers={levers} defs={defs} />
        <Panel title="Assumptions behind this result">
          {changed && r.assumptions.length > 0 && <><h4>In this scenario</h4><ul className="plain">{r.assumptions.map((z: string) => <li key={z}>{sentence(z.replace("give interest_rate", "set the interest rate").replace("interest_rate was not used", "The interest rate was not used"), defs, m)}</li>)}</ul></>}
          <Fold title="Standing assumptions" open={!changed}><dl className="actions">{r.standing_assumptions.map((z: Json) => <div key={z.topic}><dt>{(z.topic[0].toUpperCase() + z.topic.slice(1)).replaceAll("_", " ")}{Object.keys(z.set_by_user).length > 0 && <Hypo>Changed by you</Hypo>}</dt><dd>{z.assumption.replaceAll("asset_sale_gain_pct", "a sale price").replaceAll("interest_rate", "an interest rate").replaceAll("keep_as_cash is true", "it is kept as cash")}</dd></div>)}</dl></Fold>
          <p className="foot">{r.disclaimer} {saved.length > 0 && <Link to={{ pathname: `/company/${s.id}/optimization`, search: s.isNew ? "?view=scenarios" : `?year=${s.year}&view=scenarios` }}>Compare {saved.length} saved scenario{saved.length > 1 ? "s" : ""}</Link>}</p>
        </Panel>
      </div>
    </div>
  );
}
