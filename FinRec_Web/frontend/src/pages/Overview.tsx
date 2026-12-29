import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useApi, type Json } from "../api";
import { Chart, tipHead, tipRow } from "../components/Chart";
import { CompanySearch } from "../components/CompanySearch";
import { Level, Loading, Notice, PageHead, Panel, Segmented } from "../components/ui";
import { int, num, pct, shortName } from "../format";
import { DIMENSION, LEVEL_COLOR, LEVELS, STRATEGY, T } from "../theme";

const ITEMS: Record<string, string> = {
  current_assets: "Current assets", cash: "Cash", trade_receivables: "Receivables", inventories: "Inventories", trade_payables: "Payables",
  short_term_borrowings: "Short-term borrowings", long_term_borrowings: "Long-term borrowings", cost_of_sales: "Cost of sales",
  operating_profit: "Operating profit", finance_expense: "Finance expense", interest_expense: "Interest expense", operating_cash_flow: "Operating cash flow",
};
const HORIZONTAL = { grid: { left: 4, right: 12, top: 30, bottom: 4, containLabel: true }, legend: { top: 0, left: 0 } };
const gap = { itemStyle: { borderColor: T.card, borderWidth: 1 } };

export function Overview() {
  const [year, setYear] = useState<number | null>(null);
  const [allSectors, setAll] = useState(false);
  const [dim, setDim] = useState("composite");
  const { data: o, error, loading } = useApi(`/api/overview${year ? `?year=${year}` : ""}`);
  const cov = useApi("/api/engine/coverage");
  const go = useNavigate();

  const byYear = useMemo(() => o && ({
    ...HORIZONTAL, xAxis: { type: "category", data: o.vulnerability_by_year.map((r: Json) => r.fiscal_year) },
    yAxis: { type: "value", max: 100, axisLabel: { formatter: "{value}%" } },
    tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: (p: Json) => tipHead(`Fiscal year ${p[0].axisValue}`) + p.map((x: Json) => tipRow(x.color, x.seriesName, `${int(x.data.n)}  (${num(x.data.value)}%)`)).join("") },
    series: LEVELS.map((l) => ({ name: l, type: "bar", stack: "a", barMaxWidth: 24, ...gap, color: LEVEL_COLOR[l],
      data: o.vulnerability_by_year.map((r: Json) => ({ n: r[l], value: (100 * r[l]) / LEVELS.reduce((s, k) => s + r[k], 0) })) })),
  }), [o]);
  const histogram = useMemo(() => o && ({
    grid: { left: 4, right: 12, top: 8, bottom: 4, containLabel: true },
    xAxis: { type: "category", data: o.score_histogram.map((_: number, i: number) => i * 5), axisLabel: { interval: 1 } }, yAxis: { type: "value", splitNumber: 3 },
    tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: (p: Json) => tipHead(`Score ${p[0].axisValue} to ${Number(p[0].axisValue) + 5}`) + tipRow(p[0].color, "Companies", int(p[0].value)) },
    series: [{ type: "bar", barCategoryGap: "12%", itemStyle: { borderRadius: [3, 3, 0, 0], color: "#8B939C" }, data: o.score_histogram }],
  }), [o]);
  const subs = useMemo(() => {
    if (!o) return null;
    const list = [...o.sub_strategies].sort((a: Json, b: Json) => (a.status.Recommended ?? 0) - (b.status.Recommended ?? 0));
    return {
      ...HORIZONTAL, xAxis: { type: "value" }, yAxis: { type: "category", data: list.map((x: Json) => x.name), axisLabel: { color: T.text, fontSize: 12 } },
      tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: (p: Json) => tipHead(p[0].name, `Under ${STRATEGY[list[p[0].dataIndex].parent]}`) + p.map((x: Json) => tipRow(x.color, x.seriesName, int(x.value))).join("") },
      series: [["Recommended", T.lime], ["Conditional", "#7E9A4B"], ["Consider", T.none]].map(([n, color]) =>
        ({ name: n, type: "bar", stack: "a", barMaxWidth: 14, color, ...gap, data: list.map((x: Json) => x.status[n] ?? 0) })),
    };
  }, [o]);

  if (error && !o) return <Notice tone="error">{error.message}</Notice>;
  if (!o) return <Loading />;
  const lv = o.vulnerability[dim], total = LEVELS.reduce((s, l) => s + lv[l], 0);
  const firstTotal = Object.values<Json>(o.first_ranked).reduce((s, r) => s + r.High + r.Medium + r.Low, 0);
  const firstMax = Math.max(...Object.values<Json>(o.first_ranked).map((r) => r.High + r.Medium + r.Low));
  const special = (x: Json) => (x.entity_types.includes("corporate") ? 0 : 1);
  const sectors = [...o.sectors].sort((a: Json, b: Json) => special(a) - special(b) || b.levels.High / b.companies - a.levels.High / a.companies);
  const corp = cov.data?.non_financial_companies ?? [];

  return (
    <div className={loading ? "stale" : ""}>
      <PageHead title="Overview" action={<Segmented label="Fiscal year" value={o.fiscal_year} onChange={setYear} options={o.years.map((y: number) => ({ v: y, label: String(y) }))} />}>
        Financial condition of Turkish companies from their KAP statements.
      </PageHead>

      <div className="lead">
        <div className="lead-search">
          <h2>Analyze a company</h2>
          <CompanySearch section="health" />
          <div className="quick">
            {o.largest.slice(0, 6).map((c: Json) => <Link key={c.company_id} to={`/company/${c.company_id}/health?year=${o.fiscal_year}`} title={c.company_name}>{c.ticker?.split(",")[0] ?? shortName(c.company_name)}</Link>)}
            <Link className="alt" to="/new">Enter a new company</Link>
          </div>
        </div>
        <dl className="facts">
          <div><dt>Companies</dt><dd>{int(o.totals.companies)}</dd><small>{int(o.year.companies)} with FY{o.fiscal_year} data</small></div>
          <div><dt>Company-years</dt><dd>{int(o.totals.company_years)}</dd><small>{o.years[0]}–{o.years.at(-1)}</small></div>
          <div><dt>Sectors</dt><dd>{o.totals.sectors}</dd><small>{o.year.sector_unknown ? `${o.year.sector_unknown} companies unclassified` : "all companies classified"}</small></div>
          <div><dt>Detailed statements</dt><dd>{int(o.totals.statement_line_years)}</dd><small>company-years with line items</small></div>
        </dl>
      </div>

      <div className="grid two">
        <Panel title="Financial vulnerability" note={`${int(total)} companies, fiscal year ${o.fiscal_year}`}>
          <div className="row"><Segmented label="Dimension" value={dim} onChange={setDim} options={[{ v: "composite", label: "Overall" }, ...Object.entries(DIMENSION).map(([v, d]) => ({ v, label: d.label }))]} /></div>
          <div className="split" role="img" aria-label={LEVELS.map((l) => `${l} ${lv[l]}`).join(", ")}>{LEVELS.filter((l) => lv[l]).map((l) => <i key={l} style={{ flexGrow: lv[l], background: LEVEL_COLOR[l] }} />)}</div>
          <div className="split-key">
            {LEVELS.filter((l) => lv[l]).map((l) => (
              <Link key={l} to={`/companies?year=${o.fiscal_year}&dim=${dim}&level=${encodeURIComponent(l)}`}><Level level={l} /><b>{int(lv[l])}</b><small>{pct(lv[l] / total)}</small></Link>
            ))}
          </div>
          <h3 className="sub">Distribution of the overall score, {o.fiscal_year}</h3>
          <Chart height={170} option={histogram} label="Number of companies per overall score interval of five points" />
          <h3 className="sub">Overall level by fiscal year</h3>
          <Chart height={210} option={byYear} label="Share of companies per overall vulnerability level, 2020 to 2025" />
          <p className="foot">Statements from 2023 on are restated for inflation (IAS 29), so levels before and after that year are not directly comparable. No data: neither earnings indicator could be read.</p>
        </Panel>

        <Panel title="Most frequently recommended strategies" note={`First-ranked main strategy of ${int(firstTotal)} companies`}>
          <div className="ranks">
            {Object.entries<Json>(o.first_ranked).sort((a, b) => (b[1].High + b[1].Medium + b[1].Low) - (a[1].High + a[1].Medium + a[1].Low)).map(([k, r]) => {
              const n = r.High + r.Medium + r.Low;
              return (
                <div key={k}>
                  <span>{STRATEGY[k]}</span><b>{int(n)}</b>
                  <div className="first-bar" style={{ width: `${(100 * n) / firstMax}%` }}>
                    {[["High", T.lime], ["Medium", "#7E9A4B"], ["Low", T.none]].map(([p, c]) => <i key={p} style={{ flexGrow: r[p], background: c }} title={`${p} priority: ${r[p]}`} />)}
                  </div>
                  <small>{r.High} high, {r.Medium} medium, {r.Low} low priority</small>
                </div>
              );
            })}
          </div>
          <h3 className="sub">Technical sub-strategies, {int(o.year.non_financial)} non-financial companies</h3>
          {o.year.with_statement_lines < o.year.non_financial * 0.5 && <p className="foot">Statement line items were collected for {o.year.with_statement_lines} of these companies in {o.fiscal_year}, so most rules that need them could not run.</p>}
          <Chart height={330} option={subs} label="Number of companies per technical sub-strategy and status" />
        </Panel>
      </div>

      <Panel title="Sector coverage" note="Sorted by the share of companies with a High overall level, financial groups last. Select a sector to list its companies." className="flush">
        <div className="table-wrap"><table className="data">
          <thead><tr><th>Sector</th><th className="r">Companies</th><th style={{ width: "26%" }}>Overall vulnerability</th><th className="r">High</th><th className="r">Median D/E</th><th className="r">Median net margin</th><th className="r">Median ROA</th><th>Most often ranked first</th></tr></thead>
          <tbody>
            {(allSectors ? sectors : sectors.slice(0, 10)).map((x: Json) => {
              const top = Object.entries<number>(x.top_strategies).sort((a, b) => b[1] - a[1])[0];
              const link = `/companies?year=${o.fiscal_year}&sector=${encodeURIComponent(x.sector)}`;
              return (
                <tr key={x.sector} className="click" onClick={() => go(link)}>
                  <td><Link to={link} onClick={(e) => e.stopPropagation()}>{x.sector}</Link></td><td className="r">{x.companies}</td>
                  <td><div className="split thin" title={LEVELS.map((l) => `${l}: ${x.levels[l]}`).join("\n")}>{LEVELS.filter((l) => x.levels[l]).map((l) => <i key={l} style={{ flexGrow: x.levels[l], background: LEVEL_COLOR[l] }} />)}</div></td>
                  <td className="r">{pct(x.levels.High / x.companies, 0)}</td><td className="r">{num(x.median.debt_to_equity, 2)}</td><td className="r">{pct(x.median.net_profit_margin)}</td><td className="r">{pct(x.median.roa)}</td>
                  <td>{top ? STRATEGY[top[0]] : "n/a"}</td>
                </tr>
              );
            })}
          </tbody>
        </table></div>
        {sectors.length > 10 && <button className="more" onClick={() => setAll(!allSectors)}>{allSectors ? "Show fewer sectors" : `Show all ${sectors.length} sectors`}</button>}
      </Panel>

      <div className="grid wide-left">
        <Panel title="Data coverage" note="Share of non-financial companies with each statement line" className="flush">
          {cov.error && <Notice tone="error">{cov.error.message}</Notice>}
          <div className="table-wrap"><table className="data coverage">
            <thead><tr><th>Statement line</th>{corp.map((r: Json) => <th key={r.fiscal_year} className="r">{r.fiscal_year}</th>)}</tr></thead>
            <tbody>
              {Object.entries(ITEMS).map(([k, label]) => (
                <tr key={k}><td>{label}</td>{corp.map((r: Json) => {
                  const v = r.by_item[k] / r.companies;
                  return <td key={r.fiscal_year} className="r" title={`${r.by_item[k]} of ${r.companies} companies`}><span className="cell" style={{ background: v ? `rgba(198,243,107,${0.06 + 0.3 * v})` : undefined }}>{v ? pct(v, v > 0.995 ? 0 : 1) : "–"}</span></td>;
                })}</tr>
              ))}
            </tbody>
          </table></div>
          <p className="foot pad">Balance sheet and income totals cover all six years. Line items were read from the 2024 and 2025 filings; missing items are unknown and never counted as zero.</p>
        </Panel>
        <Panel title="Reliability and sources" note={`Fiscal year ${o.fiscal_year}`}>
          <dl className="pairs">
            {["High", "Medium", "Low"].map((k) => <div key={k}><dt>{k} data reliability</dt><dd>{int(o.year.reliability[k] ?? 0)}</dd></div>)}
          </dl>
          <h3 className="sub">Company types</h3>
          <dl className="pairs">
            {[["corporate", "Non-financial companies"], ["finance", "Finance companies"], ["bank", "Banks and asset managers"], ["spv", "Sukuk vehicles"], ["insurance", "Insurers"]].map(([k, l]) => <div key={k}><dt>{l}</dt><dd>{int(o.year.entity_types[k] ?? 0)}</dd></div>)}
          </dl>
          <p className="foot">Technical sub-strategies, the simulator and optimization cover non-financial companies only. Banks, insurers and finance companies receive the main analysis.</p>
        </Panel>
      </div>
    </div>
  );
}
