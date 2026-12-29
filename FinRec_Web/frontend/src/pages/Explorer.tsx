import { ArrowDown, ArrowUp, Search, X } from "lucide-react";
import { useDeferredValue, useMemo } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useApi, type Json } from "../api";
import { Level, Loading, Notice, PageHead, Priority, Select } from "../components/ui";
import { fold, int, money, num, pct, TL } from "../format";
import { DIMENSION, LEVELS, STRATEGY } from "../theme";

const PAGE = 50;
const COLUMNS: [string, string, boolean][] = [
  ["company_name", "Company", false], ["sector_group", "Sector", false], ["revenue", "Revenue", true], ["debt_to_equity", "D/E", true],
  ["net_profit_margin", "Net margin", true], ["roa", "ROA", true], ["composite_score", "Overall vulnerability", false], ["top_priority_score", "First strategy", false],
];

export function Explorer() {
  const [q, setQ] = useSearchParams();
  const get = (k: string, d = "") => q.get(k) ?? d;
  const patch = (o: Record<string, string>) => setQ((old) => {
    const n = new URLSearchParams(old);
    for (const [k, v] of Object.entries(o)) v ? n.set(k, v) : n.delete(k);
    if (!("page" in o)) n.delete("page");
    return n;
  }, { replace: true });
  const { data, error, loading } = useApi(`/api/explorer${get("year") ? `?year=${get("year")}` : ""}`);
  const go = useNavigate();
  const [text, sector, level, dim, strategy, type] = [get("q"), get("sector"), get("level"), get("dim", "composite"), get("strategy"), get("type")];
  const sort = get("sort", "revenue"), desc = get("dir", "desc") === "desc", page = Number(get("page", "1"));
  const slow = useDeferredValue(text);

  const keyed = useMemo(() => (data?.companies ?? []).map((c: Json) => ({ ...c, _k: fold(`${c.company_name} ${c.ticker ?? ""} ${c.company_id}`) })), [data]);
  const sectors = useMemo(() => [...new Set<string>(keyed.map((c: Json) => c.sector_group).filter(Boolean))].sort(), [keyed]);
  const rows = useMemo(() => {
    const words = fold(slow).split(/\s+/).filter(Boolean);
    return keyed.filter((c: Json) => words.every((w) => c._k.includes(w)) && (!sector || c.sector_group === sector) && (!level || c[`${dim}_level`] === level)
      && (!strategy || c.top_strategy === strategy) && (!type || (type === "corporate") === (c.entity_type === "corporate")))
      .sort((a: Json, b: Json) => {
        const x = a[sort], y = b[sort];
        if (x === null || x === undefined) return y === null || y === undefined ? 0 : 1;
        if (y === null || y === undefined) return -1;
        return (typeof x === "string" ? x.localeCompare(y, "tr") : x - y) * (desc ? -1 : 1);
      });
  }, [keyed, slow, sector, level, dim, strategy, type, sort, desc]);
  if (error && !data) return <Notice tone="error">{error.message}</Notice>;
  if (!data) return <Loading />;
  const pages = Math.max(1, Math.ceil(rows.length / PAGE)), at = Math.min(Math.max(page, 1), pages);
  const filtered = text || sector || level || strategy || type;
  const open = (c: Json) => `/company/${c.company_id}/profile?year=${data.fiscal_year}`;

  return (
    <div className={loading ? "stale" : ""}>
      <PageHead title="Company Explorer">Search the dataset, filter it and open a company's financial profile.</PageHead>
      <div className="filters">
        <div className="search plain"><Search size={16} /><input aria-label="Filter by name or ticker" placeholder="Company name or ticker" value={text} onChange={(e) => patch({ q: e.target.value })} /></div>
        <Select label="Fiscal year" value={String(data.fiscal_year)} onChange={(v) => patch({ year: v })} options={data.years.map((y: number) => ({ v: String(y), label: String(y) })).reverse()} />
        <Select label="Sector" value={sector} onChange={(v) => patch({ sector: v })} options={[{ v: "", label: "All sectors" }, ...sectors.map((s) => ({ v: s, label: s }))]} />
        <Select label="Vulnerability in" value={dim} onChange={(v) => patch({ dim: v === "composite" ? "" : v })} options={[{ v: "composite", label: "Overall" }, ...Object.entries(DIMENSION).map(([v, d]) => ({ v, label: d.label })), { v: "liquidity", label: "Liquidity" }]} />
        <Select label="Level" value={level} onChange={(v) => patch({ level: v })} options={[{ v: "", label: "All levels" }, ...LEVELS.slice(0, 3).map((l) => ({ v: l as string, label: l })), dim === "liquidity" ? { v: "Not assessed", label: "Not assessed" } : { v: LEVELS[3], label: LEVELS[3] }]} />
        <Select label="First strategy" value={strategy} onChange={(v) => patch({ strategy: v })} options={[{ v: "", label: "All strategies" }, ...Object.entries(STRATEGY).map(([v, label]) => ({ v, label }))]} />
        <Select label="Company type" value={type} onChange={(v) => patch({ type: v })} options={[{ v: "", label: "All types" }, { v: "corporate", label: "Non-financial" }, { v: "financial", label: "Financial and sukuk" }]} />
      </div>
      <div className="result-line"><b>{int(rows.length)}</b> of {int(data.companies.length)} companies{filtered && <button className="ghost small" onClick={() => setQ(get("year") ? { year: get("year") } : {}, { replace: true })}><X size={13} />Clear filters</button>}</div>
      <section className="panel flush">
        <div className="table-wrap"><table className="data explorer">
          <thead><tr>{COLUMNS.map(([k, l, r]) => (
            <th key={k} className={r ? "r" : ""} aria-sort={sort === k ? (desc ? "descending" : "ascending") : undefined}>
              <button onClick={() => patch({ sort: k, dir: sort === k ? (desc ? "asc" : "desc") : r ? "desc" : "asc" })}>{l}{sort === k && (desc ? <ArrowDown size={12} /> : <ArrowUp size={12} />)}</button>
            </th>
          ))}</tr></thead>
          <tbody>
            {rows.slice((at - 1) * PAGE, at * PAGE).map((c: Json) => (
              <tr key={c.company_id} className="click" onClick={() => go(open(c))}>
                <td className="name"><Link to={open(c)} onClick={(e) => e.stopPropagation()}>{c.company_name}</Link>{c.ticker && <b className="ticker">{c.ticker}</b>}</td>
                <td className="soft">{c.sector_group ?? "Unknown"}{c.sector_source === "inferred_from_company_name" && <em className="estimated"> estimated</em>}</td>
                <td className="r">{money(c.revenue, TL, 1)}</td>
                <td className="r">{c.negative_equity ? <span className="bad">Negative equity</span> : num(c.debt_to_equity, 2)}</td>
                <td className="r">{pct(c.net_profit_margin)}</td><td className="r">{pct(c.roa)}</td>
                <td><span className="score-cell"><b>{num(c.composite_score)}</b><Level level={c.composite_level} /></span></td>
                <td>{c.top_strategy ? <span className="first-cell">{STRATEGY[c.top_strategy]}<Priority level={c.top_priority} /></span> : "Not assessed"}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
        {!rows.length && <div className="empty">No company matches these filters.</div>}
        {pages > 1 && <div className="pager"><button disabled={at === 1} onClick={() => patch({ page: String(at - 1) })}>Previous</button><span>Page {at} of {pages}</span><button disabled={at === pages} onClick={() => patch({ page: String(at + 1) })}>Next</button></div>}
      </section>
    </div>
  );
}
