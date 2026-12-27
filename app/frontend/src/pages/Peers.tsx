import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useApi, type Json } from "../api";
import { Chart, threshold, thresholdStyle, tipHead, tipRow } from "../components/Chart";
import { Notice, Panel, Select } from "../components/ui";
import { delta, IND, ind, missing, num, pct, shortName } from "../format";
import type { Subject } from "../subject";
import { T } from "../theme";
import { RatioHistory } from "./Profile";

const HIST = ["debt_to_equity", "net_profit_margin", "roa", "asset_turnover", "equity_ratio", "short_term_share", "current_ratio", "operating_margin", "borrowings_to_assets", "cash_conversion_cycle"];
const ordinal = (n: number) => { const r = Math.round(n), t = r % 100; return r + (t > 10 && t < 14 ? "th" : ["th", "st", "nd", "rd"][r % 10] ?? "th"); };

export function Peers({ s }: { s: Subject }) {
  const { a, timeline: tl } = s, pc = a.peer_comparison, rows: Json[] = pc.indicators;
  const [k, setK] = useState("debt_to_equity");
  const go = useNavigate();
  const peerYear = rows[0]?.fiscal_year ?? s.year;
  const all = useApi(pc.sector_group ? `/api/explorer?year=${peerYear}` : null);
  const members: Json[] = useMemo(() => (all.data?.companies ?? []).filter((c: Json) => c.sector_group === pc.sector_group && c.entity_type === a.peer_class), [all.data, pc.sector_group, a.peer_class]);
  const nearIds = useMemo(() => new Set(a.closest_sector_peers.map((c: Json) => c.company_id)), [a]);

  const map = useMemo(() => {
    const pt = (c: Json) => ({ value: [c.leverage_score, c.asset_return_score], c });
    const ok = members.filter((c) => c.company_id !== s.id && c.leverage_score !== null && c.asset_return_score !== null);
    const v = a.vulnerability;
    const dot = (name: string, color: string, size: number, data: Json[], extra = {}) => ({ name, type: "scatter", color, symbolSize: size, data, itemStyle: { borderColor: T.card, borderWidth: 1.5 }, ...extra });
    return {
      grid: { left: 24, right: 84, top: 34, bottom: 26, containLabel: true }, legend: { top: 0, left: 0 },
      xAxis: { type: "value", min: 0, max: 100, name: "Leverage score (higher is weaker)", nameLocation: "middle", nameGap: 26 },
      yAxis: { type: "value", min: 0, max: 100, name: "Asset efficiency score", nameLocation: "middle", nameGap: 34 },
      tooltip: { formatter: (p: Json) => tipHead(p.data.c.company_name, p.seriesName) + tipRow(p.color, "Debt-to-Equity", ind("debt_to_equity", p.data.c.debt_to_equity)) + tipRow(p.color, "Return on assets", ind("roa", p.data.c.roa)) + tipRow(p.color, "Net margin", ind("net_profit_margin", p.data.c.net_profit_margin)) },
      series: [
        dot("Sector members", "#8B939C", 9, ok.filter((c) => !nearIds.has(c.company_id)).map(pt)),
        dot("Closest in the sector", T.blue, 11, ok.filter((c) => nearIds.has(c.company_id)).map(pt), { symbol: "diamond" }),
        dot("This company", T.lime, 15, v.leverage.score === null || v.asset_return.score === null ? [] : [{ value: [v.leverage.score, v.asset_return.score], c: { ...a.financial_profile, company_name: a.company_name } }],
          { z: 5, markLine: { ...thresholdStyle, lineStyle: { ...thresholdStyle.lineStyle, opacity: 0.6 }, data: [threshold(80, "High from"), { xAxis: 80, label: { show: false } }] } }),
      ],
    };
  }, [members, nearIds, a, s.id]);

  const strip = useMemo(() => {
    const r = [...rows].reverse();
    return {
      grid: { left: 4, right: 20, top: 8, bottom: 22, containLabel: true },
      xAxis: { type: "value", min: 0, max: 100, interval: 25, axisLabel: { formatter: (v: number) => (v === 0 ? "Stronger" : v === 50 ? "Median" : v === 100 ? "Weaker" : "") } },
      yAxis: { type: "category", data: r.map((x) => IND[x.indicator].label), axisLabel: { color: T.text, fontSize: 12 } },
      tooltip: { trigger: "axis", axisPointer: { type: "none" }, formatter: (p: Json) => {
        const x = r[p[0].dataIndex];
        return tipHead(IND[x.indicator].label, `Weaker than about ${num(x.adverse_percentile, 0)}% of ${x.n_peers} peers`) + tipRow(T.lime, "Company", ind(x.indicator, x.company)) + tipRow(T.silver, "Median", ind(x.indicator, x.peer_median)) + tipRow("#4A525B", "Middle half", `${ind(x.indicator, x.peer_q1)} to ${ind(x.indicator, x.peer_q3)}`);
      } },
      series: [
        { type: "bar", stack: "x", data: r.map(() => 25), color: "transparent", barWidth: 10, silent: true },
        { type: "bar", stack: "x", data: r.map(() => 50), color: "#3B434B", barWidth: 10, silent: true, itemStyle: { borderRadius: 3 } },
        { type: "scatter", data: r.map((x) => ({ value: [x.adverse_percentile, IND[x.indicator].label], itemStyle: { color: x.position === "weaker" ? T.red : x.position === "stronger" ? T.lime : T.text, borderColor: T.card, borderWidth: 2 } })), symbolSize: 13, z: 4 },
      ],
    };
  }, [rows]);

  if (!rows.length) return <Notice>No peer comparison is possible: too few comparable companies or missing ratios.</Notice>;
  const sector = rows.some((r) => r.scope === "sector");
  return (
    <>
      <div className="concepts">
        <div><h3>Sector membership</h3><p>Medians and gaps use {pc.sector_group ? <>companies KAP lists under <b>{pc.sector_group}</b></> : "all non-financial companies, because the sector is unknown"}, whatever their financial condition.</p></div>
        <div><h3>Similarity within the sector</h3><p>Members of the same sector whose three vulnerability scores are closest to this company.</p></div>
        <div><h3>Financial feature similarity</h3><p>Companies from any sector whose ratios looked alike in 2020–2023. They may do a completely different business.</p></div>
      </div>
      {!sector && pc.sector_group && <Notice>Fewer than eight comparable companies exist in this sector and year, so the comparison uses {rows[0].peer_group} companies.</Notice>}

      <div className="grid two">
        <Panel title="Position among sector peers" note={`${rows[0].peer_group.replace(/^all/, "All")}, fiscal year ${peerYear}. The gray bar is the middle half of the peers.`}>
          <Chart height={Math.max(150, rows.length * 27 + 34)} option={strip} label="Percentile position of each indicator among sector peers" />
          <div className="key-line"><i className="k-lime" />Strongest quarter<i className="k-white" />Middle half<i className="k-red" />Weakest quarter</div>
        </Panel>
        <Panel title="Sector map" note={pc.sector_group ? `Every ${pc.sector_group} company with both scores. Select a point to open it.` : "Needs a sector"}>
          {pc.sector_group ? <Chart height={Math.max(300, rows.length * 27 + 60)} option={map} label="Leverage score against asset efficiency score for sector members" onPick={(p) => p.data?.c?.company_id && go(`/company/${p.data.c.company_id}/peers?year=${peerYear}`)} /> : <Notice>Choose a sector for the company to see this map.</Notice>}
        </Panel>
      </div>

      <Panel title="Ratio gaps to the sector median" note="Context only. These percentiles use companies of the same fiscal year and do not change the ranking." className="flush">
        <div className="table-wrap"><table className="data">
          <thead><tr><th>Indicator</th><th className="r">Company</th><th className="r">Median</th><th className="r">Gap</th><th className="r">Middle half</th><th className="r">Adverse percentile</th><th>Position</th><th>Compared with</th></tr></thead>
          <tbody>{rows.map((r) => {
            const g = r.company - r.peer_median, good = g === 0 ? "" : g > 0 === IND[r.indicator].up ? "good" : "bad";
            return (
              <tr key={r.indicator}><td>{IND[r.indicator].label}</td><td className="r strong">{ind(r.indicator, r.company)}</td><td className="r">{ind(r.indicator, r.peer_median)}</td><td className={`r ${good}`}>{delta(r.indicator, g)}</td>
                <td className="r soft">{ind(r.indicator, r.peer_q1)} to {ind(r.indicator, r.peer_q3)}</td><td className="r">{ordinal(r.adverse_percentile)}</td>
                <td><span className={`position p-${r.position}`}>{r.position[0].toUpperCase() + r.position.slice(1)}</span></td><td className="soft">{r.peer_group}, {r.n_peers}</td></tr>
            );
          })}</tbody>
        </table></div>
      </Panel>

      {tl && <Panel title="Historical comparison" note="Company against the median and middle half of its sector in each year" action={<Select label="Indicator" value={k} onChange={setK} options={HIST.map((v) => ({ v, label: IND[v].label }))} />}>
        <RatioHistory timeline={tl} indicator={k} height={280} />
        <div className="table-wrap"><table className="data compact">
          <thead><tr><th>{IND[k].label}</th>{tl.years.map((y: Json) => <th key={y.fiscal_year} className="r">{y.fiscal_year}</th>)}</tr></thead>
          <tbody>
            <tr><td>Company</td>{tl.years.map((y: Json) => <td key={y.fiscal_year} className="r strong">{ind(k, y.company[k])}</td>)}</tr>
            <tr><td>Sector median</td>{tl.years.map((y: Json) => <td key={y.fiscal_year} className="r">{ind(k, y.peers[k]?.median)}</td>)}</tr>
            <tr><td>Gap</td>{tl.years.map((y: Json) => <td key={y.fiscal_year} className="r">{missing(y.company[k]) || !y.peers[k] ? "n/a" : delta(k, y.company[k] - y.peers[k].median)}</td>)}</tr>
          </tbody>
        </table></div>
      </Panel>}

      <div className="grid two">
        <Similar title="Closest companies in the same sector" note={`Same sector and fiscal year ${peerYear}, ordered by distance between vulnerability scores`} rows={a.closest_sector_peers} empty="No sector peer has all three scores." />
        <Similar title="Financially similar companies, any sector" note="Reference profiles from 2020–2023 found by the engine's nearest-neighbour model. Sector is not used." rows={a.similar_companies} empty="Too few ratios to find similar companies." sectors />
      </div>
    </>
  );
}

function Similar({ title, note, rows, empty, sectors }: { title: string; note: string; rows: Json[]; empty: string; sectors?: boolean }) {
  const { data } = useApi(sectors ? "/api/engine/companies?limit=1000" : null);
  const of = useMemo(() => new Map<string, string>((data ?? []).map((c: Json) => [c.company_id, c.sector_group])), [data]);
  return (
    <Panel title={title} note={note} className="flush">
      {rows.length ? <div className="table-wrap"><table className="data">
        <thead><tr><th>Company</th><th className="r">Year</th><th className="r">D/E</th><th className="r">Net margin</th><th className="r">ROA</th><th className="r">Distance</th></tr></thead>
        <tbody>{rows.map((c) => (
          <tr key={c.company_id + c.fiscal_year}><td className="wrap"><Link to={`/company/${c.company_id}/profile?year=${c.fiscal_year}`} title={c.company_name}>{shortName(c.company_name)}</Link>{sectors && <small className="under">{of.get(c.company_id) ?? "Sector unknown"}</small>}</td>
            <td className="r">{c.fiscal_year}</td><td className="r">{num(c.debt_to_equity, 2)}</td><td className="r">{pct(c.net_profit_margin)}</td><td className="r">{pct(c.roa)}</td><td className="r">{num(c.distance, 2)}</td></tr>
        ))}</tbody>
      </table></div> : <p className="foot pad">{empty}</p>}
    </Panel>
  );
}
