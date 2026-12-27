import { ExternalLink } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { Json } from "../api";
import { Chart, threshold, thresholdStyle, tipHead, tipRow } from "../components/Chart";
import { Notice, Panel, Select } from "../components/ui";
import { compact, IND, ind, money, num } from "../format";
import type { Subject } from "../subject";
import { DIM_SERIES, T } from "../theme";

export const ITEM_LABEL: Record<string, string> = {
  current_assets: "Current assets", cash: "Cash and equivalents", trade_receivables: "Trade receivables", inventories: "Inventories", trade_payables: "Trade payables",
  short_term_borrowings: "Short-term borrowings", long_term_borrowings: "Long-term borrowings", cost_of_sales: "Cost of sales", gross_profit: "Gross profit",
  operating_profit: "Operating profit", finance_expense: "Finance expense", interest_expense: "of which interest expense", operating_cash_flow: "Operating cash flow",
  short_term_liabilities: "Short-term liabilities", long_term_liabilities: "Long-term liabilities", equity: "Equity", revenue: "Revenue", net_income: "Net income", net_profit: "Net profit", total_assets: "Total assets",
  interest_bearing_debt: "Interest-bearing debt", debt_to_equity: "Debt-to-Equity", net_profit_margin: "Net profit margin", roa: "Return on assets",
};
export const LINE_SOURCE: Record<string, string> = {
  kap_filing_collected: "This year's filing", kap_next_filing_comparatives: "Prior-year column of the next filing", kap_filing_hand_verified: "This year's filing, read by hand", user_input: "Entered by you",
};
const REV_SOURCE: Record<string, string> = { original: "as in the dataset", kap_filing: "corrected from the filing" };
const TREND = ["debt_to_equity", "net_profit_margin", "roa", "asset_turnover", "equity_ratio", "short_term_share", "current_ratio", "operating_margin", "borrowings_to_assets", "cash_conversion_cycle"];

/** Vertical line where inflation accounting starts. */
export const iasLine = (years: number[]) => (years.includes(2023) && years.includes(2022) ? {
  silent: true, symbol: "none", lineStyle: { color: T.dim, type: [3, 3], width: 1 }, label: { formatter: "IAS 29 from 2023", color: T.silver, fontSize: 10.5, position: "insideEndTop", rotate: 0, align: "left", distance: [6, 4] }, data: [{ xAxis: "2023" }],
} : undefined);

/** Company ratio against the sector median and middle half, year by year. */
export function RatioHistory({ timeline, indicator, height = 260 }: { timeline: Json; indicator: string; height?: number }) {
  const option = useMemo(() => {
    const rows = timeline.years, yrs = rows.map((r: Json) => String(r.fiscal_year)), f = (v: number | null) => ind(indicator, v);
    const p = (k: string) => rows.map((r: Json) => r.peers[indicator]?.[k] ?? null);
    const q1 = p("q1"), q3 = p("q3");
    return {
      grid: { left: 4, right: 16, top: 34, bottom: 4, containLabel: true }, legend: { top: 0, left: 0, data: ["Company", "Sector median", "Middle half of the sector"] },
      xAxis: { type: "category", data: yrs, boundaryGap: false }, yAxis: { type: "value", scale: true, axisLabel: { formatter: (v: number) => ind(indicator, v) } },
      tooltip: { trigger: "axis", formatter: (x: Json) => {
        const r = rows[x[0].dataIndex], b = r.peers[indicator];
        return tipHead(`Fiscal year ${r.fiscal_year}`, b ? `${b.scope === "sector" ? b.group : `All ${b.group.replace("all ", "")} companies`}, ${b.n} companies` : "No peer data") + tipRow(T.lime, "Company", f(r.company[indicator]))
          + (b ? tipRow(T.silver, "Median", f(b.median)) + tipRow("#4A525B", "Middle half", `${f(b.q1)} to ${f(b.q3)}`) : "");
      } },
      series: [
        { type: "line", stack: "band", data: q1, symbol: "none", lineStyle: { opacity: 0 }, silent: true, tooltip: { show: false }, stackStrategy: "all" },
        { name: "Middle half of the sector", type: "line", stack: "band", data: q3.map((v: number | null, i: number) => (v === null || q1[i] === null ? null : v - q1[i])), symbol: "none", lineStyle: { opacity: 0 }, areaStyle: { color: T.silver, opacity: 0.13 }, color: "#5B646D", silent: true, stackStrategy: "all" },
        { name: "Sector median", type: "line", data: p("median"), color: T.silver, lineStyle: { width: 1.5, type: [6, 4] }, symbol: "none" },
        { name: "Company", type: "line", data: rows.map((r: Json) => r.company[indicator]), color: T.lime, lineStyle: { width: 2 }, symbol: "circle", symbolSize: 8, itemStyle: { borderColor: T.card, borderWidth: 2 }, markLine: iasLine(rows.map((r: Json) => r.fiscal_year)) },
      ],
    };
  }, [timeline, indicator]);
  return <Chart height={height} option={option} label={`${IND[indicator].label} of the company and its sector by year`} />;
}

export function Profile({ s }: { s: Subject }) {
  const { a, timeline: tl, money: m } = s;
  const [k, setK] = useState("debt_to_equity");
  const [amounts, setAmounts] = useState("result");
  const p = a.financial_profile, it = a.statement_lines.items;
  const row = tl?.years.find((y: Json) => y.fiscal_year === s.year);

  const scores = useMemo(() => tl && {
    grid: { left: 4, right: 100, top: 34, bottom: 4, containLabel: true }, legend: { top: 0, left: 0 },
    xAxis: { type: "category", data: tl.years.map((r: Json) => String(r.fiscal_year)), boundaryGap: false }, yAxis: { type: "value", min: 0, max: 100 },
    tooltip: { trigger: "axis", formatter: (x: Json) => tipHead(`Fiscal year ${x[0].axisValue}`, "Vulnerability score, higher is weaker") + x.map((q: Json) => tipRow(q.color, q.seriesName, num(q.value))).join("") },
    series: DIM_SERIES.map(([name, key, color, symbol], i) => ({
      name, type: "line", color, data: tl.years.map((r: Json) => r.company[`${key}_score`]), symbol, symbolSize: 9, lineStyle: { width: 2 }, itemStyle: { borderColor: T.card, borderWidth: 1.5 },
      markLine: i ? undefined : { ...thresholdStyle, data: [threshold(50, "Moderate from"), threshold(80, "High from")] },
    })),
  }, [tl]);
  const amountOption = useMemo(() => {
    if (!tl) return null;
    const set = amounts === "result" ? [["Revenue", "revenue", T.silver], ["Net income", "net_income", T.lime]] : [["Total liabilities", "total_liabilities", T.silver], ["Equity", "equity", T.lime]];
    return {
      grid: { left: 4, right: 8, top: 34, bottom: 4, containLabel: true }, legend: { top: 0, left: 0 }, xAxis: { type: "category", data: tl.years.map((r: Json) => String(r.fiscal_year)) },
      yAxis: { type: "value", axisLabel: { formatter: (v: number) => compact(v * 1000, 1) } },
      tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: (x: Json) => tipHead(`Fiscal year ${x[0].axisValue}`, tl.years[x[0].dataIndex].company.accounting_basis) + x.map((q: Json) => tipRow(q.color, q.seriesName, money(q.value, m))).join("") },
      series: set.map(([name, key, color]) => ({ name, type: "bar", color, barMaxWidth: 22, barGap: "10%", itemStyle: { borderRadius: 2 }, data: tl.years.map((r: Json) => r[key]) })),
    };
  }, [tl, amounts, m]);

  const lines: [string, [string, number | null][]][] = [
    ["Balance sheet", [["Total assets", p.total_assets], ...["current_assets", "cash", "trade_receivables", "inventories"].map((x): [string, number | null] => [ITEM_LABEL[x], it[x] ?? null]),
      ["Total liabilities", p.total_liabilities], ["Equity", p.equity], ...["short_term_borrowings", "long_term_borrowings", "trade_payables"].map((x): [string, number | null] => [ITEM_LABEL[x], it[x] ?? null])]],
    ["Income and cash flow", [["Revenue", p.revenue], ...["cost_of_sales", "gross_profit", "operating_profit", "finance_expense", "interest_expense"].map((x): [string, number | null] => [ITEM_LABEL[x], it[x] ?? null]),
      ["Net income", p.net_income], [ITEM_LABEL.operating_cash_flow, it.operating_cash_flow ?? null]]],
  ];
  const f = a.financing;
  return (
    <>
      <dl className="facts wide">
        {([["Total assets", p.total_assets], ["Revenue", p.revenue], ["Net income", p.net_income], ["Equity", p.equity]] as const).map(([l, v]) => <div key={l}><dt>{l}</dt><dd className={v !== null && v < 0 ? "neg" : ""}>{money(v, m)}</dd></div>)}
        <div><dt>Debt-to-Equity</dt><dd className={p.negative_equity ? "neg" : ""}>{p.negative_equity ? "Negative equity" : num(p.debt_to_equity, 2)}</dd></div>
        <div><dt>Net profit margin</dt><dd>{ind("net_profit_margin", p.net_profit_margin)}</dd></div>
        <div><dt>Return on assets</dt><dd>{ind("roa", p.roa)}</dd></div>
      </dl>

      {tl ? (
        <div className="grid two">
          <Panel title="Indicator history" note="Company against same-year sector peers" action={<Select label="Indicator" value={k} onChange={setK} options={TREND.map((v) => ({ v, label: IND[v].label }))} />}>
            <RatioHistory timeline={tl} indicator={k} />
            {tl.years.every((r: Json) => r.company[k] === null) && <p className="foot">This indicator needs statement line items, which are not available for this company.</p>}
          </Panel>
          <Panel title="Vulnerability history" note="0 to 100 against the 2020–2023 reference, higher is weaker"><Chart height={260} option={scores} label="Vulnerability scores by year" /></Panel>
          <Panel title="Reported amounts" note="As filed each year, not adjusted to one price level" action={<Select label="Show" value={amounts} onChange={setAmounts} options={[{ v: "result", label: "Revenue and net income" }, { v: "balance", label: "Liabilities and equity" }]} />}>
            <Chart height={240} option={amountOption} label="Reported amounts by year" />
            <p className="foot">High inflation and the change to IAS 29 in 2023 make growth between years unreliable. Compare ratios instead.{amounts === "result" && tl.years.some((r: Json) => r.revenue === null) && " Years without bars have no usable revenue in the source file."}</p>
          </Panel>
          <Panel title="KAP sources" note="Public Disclosure Platform notifications behind each year" className="flush">
            <div className="table-wrap"><table className="data tight">
              <thead><tr><th>Year</th><th>Statement totals</th><th>Statement line items</th><th>Scope</th><th>Revenue</th></tr></thead>
              <tbody>{[...tl.years].reverse().map((y: Json) => (
                <tr key={y.fiscal_year} className={y.fiscal_year === s.year ? "current" : ""}>
                  <td>{y.fiscal_year}</td>
                  <td>{y.statement.url ? <a href={y.statement.url} target="_blank" rel="noreferrer">{y.statement.kap_notification_id}<ExternalLink size={12} /></a> : "Not recorded"}</td>
                  <td className="wrap">{y.statement_lines.source ? <a href={y.statement_lines.url} target="_blank" rel="noreferrer">{LINE_SOURCE[y.statement_lines.source]}<ExternalLink size={12} /></a> : <span className="soft">Not collected</span>}</td>
                  <td className="soft">{y.consolidated === null ? "Unknown" : y.consolidated ? "Consolidated" : "Standalone"}</td>
                  <td className="soft wrap">{REV_SOURCE[y.statement.revenue_source] ?? "not usable"}</td>
                </tr>
              ))}</tbody>
            </table></div>
            {a.other_names.map((o: Json) => <p className="foot pad" key={o.company_id}>Same KAP member under another name: <Link to={`/company/${o.company_id}/profile`}>{o.company_name}</Link>, {o.first_year}–{o.last_year}.</p>)}
          </Panel>
        </div>
      ) : <Notice>History and KAP references exist for dataset companies only. Previous-year figures that you entered are used in the recommendations.</Notice>}

      <div className="grid two">
        {lines.map(([title, rows]) => (
          <Panel key={title} title={title} note={`Fiscal year ${s.year}`} className="flush">
            <table className="data statement"><tbody>{rows.map(([l, v]) => (
              <tr key={l} className={["Total assets", "Total liabilities", "Equity", "Revenue", "Net income"].includes(l) ? "total" : ""}><td>{l}</td><td className={`r ${v !== null && v < 0 ? "bad" : ""}`}>{v === null ? <span className="soft">Not available</span> : money(v, m)}</td></tr>
            ))}</tbody></table>
          </Panel>
        ))}
      </div>
      <Panel title="Borrowings and financing cost">
        <dl className="facts inner">
          <div><dt>Borrowings</dt><dd>{money(f.borrowings, m)}</dd></div>
          <div><dt>Operating profit / finance expense</dt><dd>{num(f.operating_profit_to_finance_expense, 2)}</dd></div>
          <div><dt>Operating profit / interest expense</dt><dd>{num(f.operating_profit_to_interest_expense, 2)}</dd></div>
          <div><dt>Interest / year-end borrowings</dt><dd>{ind("roa", f.interest_to_year_end_borrowings)}</dd></div>
        </dl>
        <p className="foot">{f.note} {a.statement_lines.note}</p>
        {row && a.statement_lines.filing_flags.length > 0 && <p className="foot">Filing checks: {a.statement_lines.filing_flags.join("; ").replaceAll("_", " ")}</p>}
      </Panel>
    </>
  );
}
