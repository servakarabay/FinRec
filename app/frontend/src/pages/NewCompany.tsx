import { ArrowRight, FlaskConical } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useApi, type Json } from "../api";
import { Fold, Level, Loading, Meter, Notice, PageHead, Segmented, Select } from "../components/ui";
import { ind, money, num, parseAmount, prose } from "../format";
import { useStore } from "../subject";
import { DIMENSION } from "../theme";
import { ITEM_LABEL } from "./Profile";

const CORE: [string, string[]][] = [["Balance sheet", ["short_term_liabilities", "long_term_liabilities", "equity", "total_assets"]], ["Income statement", ["revenue", "net_profit"]]];
const RATIOS = ["debt_to_equity", "net_profit_margin", "roa"];
const ADVANCED: { title: string; unlocks: string; fields: string[] }[] = [
  { title: "Liquidity", unlocks: "Unlocks the liquidity assessment", fields: ["current_assets", "cash", "operating_cash_flow"] },
  { title: "Working capital", unlocks: "Unlocks receivables, inventory and cash cycle strategies", fields: ["trade_receivables", "inventories", "trade_payables", "cost_of_sales"] },
  { title: "Borrowings and financing", unlocks: "Unlocks refinancing and financing cost strategies", fields: ["short_term_borrowings", "long_term_borrowings", "operating_profit", "finance_expense", "interest_expense"] },
];
const PREV = [...CORE.flatMap((x) => x[1]), "trade_receivables", "inventories", "trade_payables", "cost_of_sales"];
const HINT: Record<string, string> = {
  short_term_liabilities: "Due within a year", long_term_liabilities: "Due after a year", equity: "Negative if losses exceed capital", net_profit: "Negative for a loss",
  short_term_borrowings: "Include the current part of long-term loans", finance_expense: "Interest, exchange losses and charges", interest_expense: "Only the interest part, if you know it",
  operating_cash_flow: "Negative if cash was used", cost_of_sales: "As a positive number", debt_to_equity: "Total liabilities / equity, for example 1.8", net_profit_margin: "Percent of revenue", roa: "Net profit / total assets, percent",
};
const LABEL: Record<string, string> = { ...ITEM_LABEL, interest_expense: "Interest expense", net_profit_margin: "Net profit margin, %", roa: "Return on assets, %" };
const ENTITY: Record<string, string> = { corporate: "Non-financial company", bank: "Bank", finance: "Finance company", insurance: "Insurer", spv: "Sukuk vehicle" };
interface Draft { name: string; sector: string; type: string; year: string; currency: string; unit: string; mode: string; now: Record<string, string>; prev: Record<string, string> }
const EMPTY: Draft = { name: "", sector: "", type: "corporate", year: "2025", currency: "TRY", unit: "1000", mode: "amounts", now: {}, prev: {} };
/** Invented figures, balanced on purpose. Labelled as an example everywhere they appear. */
const EXAMPLE: Draft = {
  ...EMPTY, name: "Example Retail Company", sector: "Wholesale and retail trade",
  now: { short_term_liabilities: "420,000", long_term_liabilities: "180,000", equity: "250,000", total_assets: "850,000", revenue: "700,000", net_profit: "-35,000", current_assets: "380,000", cash: "30,000", operating_cash_flow: "-20,000",
    trade_receivables: "190,000", inventories: "150,000", trade_payables: "120,000", cost_of_sales: "560,000", short_term_borrowings: "240,000", long_term_borrowings: "140,000", operating_profit: "45,000", finance_expense: "90,000", interest_expense: "70,000" },
  prev: { short_term_liabilities: "300,000", long_term_liabilities: "170,000", equity: "290,000", total_assets: "760,000", revenue: "690,000", net_profit: "12,000", trade_receivables: "150,000", inventories: "140,000", trade_payables: "125,000", cost_of_sales: "545,000" },
};

function Field({ k, v, set, d, group }: { k: string; v: string; set: (v: string) => void; d: Draft; group: string }) {
  const x = parseAmount(v), bad = v.trim() !== "" && x === null, ratio = RATIOS.includes(k), id = `${group}-${k}`;
  return (
    <div className={`field ${bad ? "bad" : ""}`}>
      <label htmlFor={id}>{LABEL[k]}</label>
      <input id={id} inputMode="decimal" autoComplete="off" value={v} aria-invalid={bad} aria-describedby={`${id}-h`} onChange={(e) => set(e.target.value)}
        onBlur={() => x !== null && !ratio && set(num(x, x % 1 ? 2 : 0).replace("\u2212", "-"))} />
      <small id={`${id}-h`}>{bad ? "Enter a number, for example 1,250,000" : x !== null && !ratio ? `= ${money(x, { currency: d.currency, unit: Number(d.unit) })}` : HINT[k] ?? "\u00a0"}</small>
    </div>
  );
}

export function NewCompanyPage() {
  const { own, setOwn } = useStore(), go = useNavigate(), meta = useApi("/api/engine/metadata");
  const [d, setD] = useState<Draft>(own?.draft ?? EMPTY), [example, setEx] = useState(own?.example ?? false), [tried, setTried] = useState(false);
  const up = (o: Partial<Draft>) => { setD((x) => ({ ...x, ...o })); if (o.now || o.prev) setEx(false); };
  const now = (k: string) => (v: string) => up({ now: { ...d.now, [k]: v } }), prev = (k: string) => (v: string) => up({ prev: { ...d.prev, [k]: v } });
  const direct = d.mode === "ratios", corporate = d.type === "corporate";

  const { input, invalid, count } = useMemo(() => {
    let invalid = 0;
    const read = (src: Record<string, string>, keys: string[]) => {
      const out: Json = {};
      for (const k of keys) {
        const raw = src[k] ?? "", x = parseAmount(raw);
        if (raw.trim() && x === null) invalid++;
        if (x !== null) out[k] = k === "net_profit_margin" || k === "roa" ? x / 100 : x;
      }
      return out;
    };
    const cur = read(d.now, direct ? RATIOS : [...CORE.flatMap((c) => c[1]), ...(corporate ? ADVANCED.flatMap((c) => c.fields) : [])]);
    const old = read(d.prev, direct ? RATIOS : PREV);
    const year = Number(d.year);
    if (!Number.isInteger(year) || year < 2005 || year > 2100) invalid++;
    const input: Json = { company_name: d.name.trim() || "New company", entity_type: d.type, fiscal_year: year, ...(corporate && d.sector ? { sector_group: d.sector } : {}), ...cur, ...(Object.keys(old).length ? { previous_year: old } : {}) };
    return { input, invalid, count: Object.keys(cur).length };
  }, [d, direct, corporate]);
  const { data: a, error, loading } = useApi(count && !invalid ? "/api/engine/analysis" : null, input, 250);
  const m = { currency: d.currency, unit: Number(d.unit) };
  const g = (k: string) => parseAmount(d.now[k] ?? "");
  const parts = [g("short_term_liabilities"), g("long_term_liabilities"), g("equity")], ta = g("total_assets");
  const diff = !direct && ta !== null && parts.every((x) => x !== null) ? ta - parts.reduce<number>((s, x) => s + x!, 0) : null;
  const ranked = a?.recommendations.filter((r: Json) => r.rank) ?? [];
  const ready = !!a && !error && !invalid && !loading && ranked.length > 0;
  const submit = () => {
    setTried(true);
    if (!ready) return;
    setOwn({ input, currency: d.currency, unit: Number(d.unit), example, draft: d });
    go("/company/new/health");
  };
  const run = a ? a.sub_strategies.items.filter((x: Json) => !["Data needed", "Not assessed"].includes(x.status)).length : 0;

  return (
    <>
      <PageHead title="New Company Analysis" action={<div className="buttons"><button className="ghost" onClick={() => { setD(EXAMPLE); setEx(true); }}><FlaskConical size={14} />Fill in an example</button><button className="ghost" onClick={() => { setD(EMPTY); setEx(false); setTried(false); }}>Clear</button></div>}>
        Enter the figures of any company. It does not have to be in the dataset, and nothing you enter leaves this computer.
      </PageHead>
      {example && <Notice>These figures are invented for demonstration. They do not belong to a real company.</Notice>}
      <div className="entry">
        <form onSubmit={(e) => { e.preventDefault(); submit(); }}>
          <section className="panel">
            <header className="panel-head"><div><h2>Company</h2></div></header>
            <div className="fields three">
              <div className="field span"><label htmlFor="name">Company name</label><input id="name" value={d.name} maxLength={200} placeholder="New company" onChange={(e) => up({ name: e.target.value })} /></div>
              <Select label="Company type" value={d.type} onChange={(v) => up({ type: v })} options={(meta.data?.entity_types ?? ["corporate"]).map((v: string) => ({ v, label: ENTITY[v] ?? v }))} />
              {corporate && <Select label="Sector" value={d.sector} onChange={(v) => up({ sector: v })} options={[{ v: "", label: "Not specified" }, ...(meta.data?.sector_groups ?? []).map((v: string) => ({ v, label: v }))]} />}
              <div className="field"><label htmlFor="year">Reporting year</label><input id="year" value={d.year} inputMode="numeric" onChange={(e) => up({ year: e.target.value })} /></div>
              <Select label="Currency" value={d.currency} onChange={(v) => up({ currency: v })} options={["TRY", "USD", "EUR", "GBP"].map((v) => ({ v, label: v }))} />
              <Select label="Amounts are in" value={d.unit} onChange={(v) => up({ unit: v })} options={[{ v: "1", label: "Single units" }, { v: "1000", label: "Thousands" }, { v: "1000000", label: "Millions" }]} />
            </div>
            <p className="foot">Currency and unit are labels: ratios do not depend on them and nothing is converted. Reference companies report in inflation-adjusted lira.</p>
          </section>

          <section className="panel">
            <header className="panel-head"><div><h2>{direct ? "Financial ratios" : "Financial statements"}</h2><p>{direct ? "Scores and ranking work with ratios. Scenarios and optimization need amounts." : "Six figures are enough for a full ranking."}</p></div>
              <Segmented label="Input" value={d.mode} onChange={(v) => up({ mode: v })} options={[{ v: "amounts", label: "Statement amounts" }, { v: "ratios", label: "Ratios only" }]} /></header>
            {direct ? <div className="fields three">{RATIOS.map((k) => <Field key={k} k={k} group="now" d={d} v={d.now[k] ?? ""} set={now(k)} />)}</div>
              : CORE.map(([t, ks]) => <div key={t}><h3 className="sub">{t}</h3><div className="fields two">{ks.map((k) => <Field key={k} k={k} group="now" d={d} v={d.now[k] ?? ""} set={now(k)} />)}</div></div>)}
            {diff !== null && <p className={`balance ${Math.abs(diff) <= 0.02 * Math.abs(ta!) ? "ok" : "off"}`}>{Math.abs(diff) <= 0.02 * Math.abs(ta!) ? "Assets equal liabilities plus equity." : `Assets and liabilities plus equity differ by ${money(Math.abs(diff), m)}. Check the figures.`}</p>}
          </section>

          <section className="panel">
            <header className="panel-head"><div><h2>More detail</h2><p>Optional. Leave unknown figures empty; they are never read as zero.</p></div></header>
            {!direct && corporate && ADVANCED.map((x) => {
              const n = x.fields.filter((k) => d.now[k]?.trim()).length;
              return <Fold key={x.title} title={x.title} note={n ? `${n} of ${x.fields.length} filled` : x.unlocks}><div className="fields two">{x.fields.map((k) => <Field key={k} k={k} group="now" d={d} v={d.now[k] ?? ""} set={now(k)} />)}</div></Fold>;
            })}
            <Fold title={`Previous year${Number(d.year) ? `, ${Number(d.year) - 1}` : ""}`} note={Object.values(d.prev).some((x) => x.trim()) ? "Filled" : "Adds the one-year trend to the priority"}>
              <div className="fields two">{(direct ? RATIOS : corporate ? PREV : PREV.slice(0, 6)).map((k) => <Field key={k} k={k} group="prev" d={d} v={d.prev[k] ?? ""} set={prev(k)} />)}</div>
            </Fold>
          </section>
        </form>

        <aside className="panel preview">
          <header className="panel-head"><div><h2>Live result</h2><p>Calculated by the engine as you type</p></div></header>
          {invalid > 0 ? <Notice tone="error">Correct the marked fields first.</Notice> : error ? <Notice tone="error">{error.message}</Notice> : !count ? <p className="soft">Ratios appear here once you enter figures.</p> : !a ? <Loading what="Calculating" /> : (
            <div className={loading ? "stale" : ""}>
              <div className="preview-main"><small>Overall vulnerability</small><b>{num(a.vulnerability.composite.score)}</b><Level level={a.vulnerability.composite.level} /></div>
              <Meter score={a.vulnerability.composite.score} level={a.vulnerability.composite.level} cuts={[50, 70]} />
              <dl className="pairs">
                {Object.entries(DIMENSION).map(([k, x]) => <div key={k}><dt>{x.ratio}</dt><dd>{k === "leverage" && a.financial_profile.negative_equity ? "Negative equity" : ind(x.key, a.financial_profile[x.key])}<Level level={a.vulnerability[k].level} /></dd></div>)}
                <div><dt>Current ratio</dt><dd>{num(a.liquidity.ratios.current_ratio, 2)}<Level level={a.liquidity.level} /></dd></div>
              </dl>
              <h4>First strategy</h4><p>{ranked[0] ? `${ranked[0].strategy_name}, ${ranked[0].priority_level.toLowerCase()} priority` : "Not enough data to rank a strategy yet."}</p>
              {corporate && <><h4>Technical sub-strategies</h4><p>{run} of 11 can be evaluated with these figures.</p></>}
              {a.data_quality_warnings.length > 0 && <Fold title={`Data notes (${a.data_quality_warnings.length})`}><ul className="plain">{a.data_quality_warnings.map((x: string) => <li key={x}>{prose(x, m)}</li>)}</ul></Fold>}
            </div>
          )}
          <button className="button primary wide" onClick={submit}>Analyze company<ArrowRight size={15} /></button>
          {tried && !ready && !loading && <p className="hint-bad">Enter enough figures to rank at least one strategy, for example liabilities, equity, revenue, net profit and total assets.</p>}
        </aside>
      </div>
    </>
  );
}
