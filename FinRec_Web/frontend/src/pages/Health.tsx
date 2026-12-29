import { Check, CircleHelp, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { useApi, type Json } from "../api";
import { Fold, Hypo, Level, Loading, Meter, Notice, Panel, Priority, Status } from "../components/ui";
import { ScenarioTable } from "../components/ScenarioTable";
import { ind, money, missing, num, pct, prose, type Money } from "../format";
import type { Subject } from "../subject";
import { DIMENSION, STRATEGY } from "../theme";
import { ITEM_LABEL, LINE_SOURCE } from "./Profile";

/** Signals mix ratios, days, scores and amounts; the description says which one it is. */
export function signalValue(d: string, v: number | null, m: Money) {
  if (missing(v)) return "n/a";
  if (/High band/.test(d)) return `${num(v)} pts`;
  if (/weakest third/.test(d)) return `${num(v, 0)}th pct`;
  if (/net loss|operating result|cash flow is/i.test(d)) return money(v, m);
  if (/cycle|period/i.test(d)) return `${num(v, 0)} d`;
  if (/% of|share|margin|\/ assets|below 1% of assets/i.test(d)) return pct(v);
  return num(v, 2);
}
const Met = ({ v }: { v: boolean | null }) => v === null
  ? <span className="met unknown"><CircleHelp size={14} />Unknown</span>
  : v ? <span className="met yes"><Check size={14} />Met</span> : <span className="met no"><X size={14} />Not met</span>;

function Strategy({ r, s }: { r: Json; s: Subject }) {
  const m = s.money;
  return (
    <article className={`strategy ${r.rank === 1 ? "first" : ""}`}>
      <div className="rank">{r.rank ?? "–"}</div>
      <div className="strategy-main">
        <header><h3>{r.strategy_name}</h3><Priority level={r.priority_level} />{!["Not assessed"].includes(r.urgency) && <span className="urgency">{r.urgency}</span>}</header>
        <ul className="reasons">{r.reasoning.map((x: string) => <li key={x}>{prose(x, m)}</li>)}</ul>
        {r.gap_to_next_band && <p className="gap"><b>{r.gap_to_next_band.target.endsWith("band") ? `To reach the ${r.gap_to_next_band.target}` : `To bring ${r.gap_to_next_band.target}`}</b>{prose(r.gap_to_next_band.message, m)}</p>}
        {r.actions.length > 0 && <Fold title={`Suggested actions (${r.actions.length})`} open={r.rank === 1}><dl className="actions">{r.actions.map((x: Json) => <div key={x.action_id}><dt>{x.title}</dt><dd>{prose(x.detail, m)}</dd></div>)}</dl></Fold>}
      </div>
      <dl className="scores">
        <div><dt>Vulnerability</dt><dd>{num(r.vulnerability_score)}<small>/100</small></dd><Level level={r.vulnerability_level} /></div>
        <div><dt>Suitability</dt><dd>{num(r.suitability_rating, 2)}<small>/5</small></dd><em>{r.suitability_basis === "rule_v2" ? "from the ratio" : r.suitability_basis === "model_estimate" ? "estimated from similar companies" : "not available"}</em></div>
        <div><dt>Priority</dt><dd>{num(r.priority_score)}<small>/110</small></dd>
          <em>{r.priority_adjustments.length ? r.priority_adjustments.map((x: Json) => `${x.points > 0 ? "+" : "\u2212"}${Math.abs(x.points)} ${x.reason}`).join("; ") : "no adjustment"}</em></div>
      </dl>
    </article>
  );
}

function SubStrategies({ s }: { s: Subject }) {
  const sub = s.a.sub_strategies, items: Json[] = sub.items;
  const [id, setId] = useState<string>(sub.top[0] ?? items[0]?.sub_strategy_id);
  if (!items.length) return <Panel title="Technical sub-strategies"><Notice>{sub.note}</Notice></Panel>;
  const x = items.find((i) => i.sub_strategy_id === id) ?? items[0], m = s.money;
  return (
    <Panel title="Technical sub-strategies" note="Eleven rule-based options under the three main strategies. Select one to see its evidence." className="flush">
      <div className="master">
        <div className="master-list">
          {Object.entries(STRATEGY).map(([k, name]) => (
            <div key={k}>
              <h4>{name}</h4>
              {items.filter((i) => i.parent_strategy === k).map((i) => (
                <button key={i.sub_strategy_id} aria-pressed={i === x} onClick={() => setId(i.sub_strategy_id)}><span>{i.name}</span><Status s={i.status} /></button>
              ))}
            </div>
          ))}
        </div>
        <div className="detail">
          <header><div><h3>{x.name}</h3><p>{x.rationale}</p></div><Status s={x.status} /></header>
          <div className="detail-stats">
            <span>Relevance <b>{x.relevance === null ? "n/a" : `${num(x.relevance, 0)} / 100`}</b></span>
            <span>Signals met <b>{x.signals_met} of {x.signals_observed}</b></span>
            <span>Evidence <b>{x.evidence_confidence}</b></span>
          </div>
          {x.not_applicable_reason && <Notice>{x.not_applicable_reason}</Notice>}
          {x.quantified_gap && <p className="gap"><b>Quantified gap</b>{prose(x.quantified_gap, m)}</p>}
          {x.signals.length > 0 && (
            <table className="data compact"><thead><tr><th>Supporting indicator</th><th className="r">Company</th><th className="r">Benchmark</th><th>Signal</th></tr></thead>
              <tbody>{x.signals.map((g: Json) => <tr key={g.description}><td>{g.description}</td><td className="r">{signalValue(g.description, g.company, m)}</td><td className="r soft">{signalValue(g.description, g.benchmark, m)}</td><td><Met v={g.met} /></td></tr>)}</tbody></table>
          )}
          <div className="detail-cols">
            <div><h4>Feasibility conditions</h4>{x.feasibility_conditions.length ? <ul className="checks">{x.feasibility_conditions.map((c: Json) => <li key={c.condition}><Met v={c.met} />{c.condition}</li>)}</ul> : <p>No statement-based condition.</p>}</div>
            <div><h4>Needed from outside KAP</h4><ul>{x.needs_outside_kap.map((c: string) => <li key={c}>{c[0].toUpperCase() + c.slice(1)}</li>)}</ul></div>
            <div><h4>Missing data</h4>{x.missing_fields.length ? <ul>{x.missing_fields.map((c: string) => <li key={c}>{ITEM_LABEL[c] ?? c.replaceAll("_", " ")}</li>)}</ul> : <p>None. All required lines are available.</p>}</div>
            <div><h4>Alternatives</h4>{x.alternatives.length ? <ul>{x.alternatives.map((c: Json) => <li key={c.sub_strategy_id}><button className="link" onClick={() => setId(c.sub_strategy_id)}>{c.name}</button> <span className="soft">{c.status}</span></li>)}</ul> : <p>None with supporting signals.</p>}</div>
          </div>
          <p className="foot">Rule: {x.rule}. Accuracy of these rules has not been measured.</p>
        </div>
      </div>
    </Panel>
  );
}

export function Health({ s }: { s: Subject }) {
  const { a, money: m } = s, v = a.vulnerability, liq = a.liquidity, rel = a.data_reliability;
  const scen = useApi(a.peer_class === "corporate" ? "/api/engine/scenarios" : null, s.target);
  const ref = (k: string) => a.recommendations.find((r: Json) => r.strategy_id === DIMENSION[k].strategy)?.reasoning[0]?.match(/reference median of (-?[\d.,]+%?)/)?.[1]?.replace("-", "\u2212");
  const trend = (k: string) => a.trends.dimensions?.[k];
  return (
    <>
      <div className="health-top">
        <div className={`composite c-${v.composite.level.split(" ")[0].toLowerCase()}`}>
          <h2>Overall financial vulnerability</h2>
          <div className="composite-score"><b>{num(v.composite.score)}</b><span>/ 100</span><Level level={v.composite.level} big /></div>
          <Meter score={v.composite.score} level={v.composite.level} cuts={[50, 70]} />
          <p>Relative to companies in 2020–2023. Higher is weaker. This is not a probability of bankruptcy, which FinRec does not estimate.</p>
        </div>
        <div className="dims">
          {Object.entries(DIMENSION).map(([k, d]) => {
            const neg = k === "leverage" && a.financial_profile.negative_equity, t = trend(k);
            return (
              <div key={k}>
                <header><h3>{d.label}</h3><Level level={v[k].level} /></header>
                <div className="dim-value"><b>{neg ? "Negative equity" : ind(d.key, a.financial_profile[d.key])}</b><span>{d.ratio}{ref(k) && `, reference median ${ref(k)}`}</span></div>
                <Meter score={v[k].score} level={v[k].level} />
                <footer><span>Score {num(v[k].score)}</span>{t?.change_points !== undefined && <span title={`${t.from_year} to ${t.to_year}`}>{t.direction[0].toUpperCase() + t.direction.slice(1)} since {t.from_year}</span>}</footer>
              </div>
            );
          })}
          <div>
            <header><h3>Liquidity</h3><Level level={liq.level} /></header>
            <div className="dim-value"><b>{num(liq.ratios.current_ratio, 2)}</b><span>Current ratio{!missing(liq.ratios.quick_ratio) && `, quick ratio ${num(liq.ratios.quick_ratio, 2)}`}</span></div>
            <p className="liq">{liq.message}</p>
            <footer><span>Separate from the overall score</span></footer>
          </div>
        </div>
      </div>

      <Panel title="Ranked strategies" note="Ordered by priority. Vulnerability says how weak the ratio is, suitability how directly the strategy addresses it, and priority what to look at first." className="flush">
        {a.recommendations.map((r: Json) => <Strategy key={r.strategy_id} r={r} s={s} />)}
      </Panel>

      <SubStrategies s={s} />

      {a.peer_class === "corporate" && (
        <Panel title={<>Quantified scenarios <Hypo /></>} note="Six ready scenarios, recalculated on this company's statements" className="flush"
          action={<Link className="button" to={{ pathname: `/company/${s.id}/simulator`, search: s.isNew ? "" : `?year=${s.year}` }}>Build your own scenario</Link>}>
          {scen.error ? <div className="pad"><Notice>{scen.error.message}</Notice></div> : !scen.data ? <Loading what="Calculating scenarios" /> : <ScenarioTable before={scen.data.before} rows={scen.data.scenarios} />}
        </Panel>
      )}

      <Panel title="Data reliability" note={LINE_SOURCE[a.statement_lines.source] ? `Statement line items: ${LINE_SOURCE[a.statement_lines.source].toLowerCase()}` : "No statement line items for this year"}
        action={<span className={`reliability r-${rel.level.toLowerCase()}`}>{rel.level}</span>}>
        <div className="detail-cols three">
          <div><h4>Issues</h4>{rel.issues.length ? <ul>{rel.issues.map((x: string) => <li key={x}>{x[0].toUpperCase() + x.slice(1)}</li>)}</ul> : <p>No issue lowers the reliability.</p>}</div>
          <div><h4>Notes and warnings</h4>{rel.notes.length + a.data_quality_warnings.length ? <ul>{[...rel.notes, ...a.data_quality_warnings].map((x: string) => <li key={x}>{prose(x[0].toUpperCase() + x.slice(1), m)}</li>)}</ul> : <p>None.</p>}</div>
          <div><h4>Missing statement lines</h4>{a.statement_lines.missing.length ? <ul>{a.statement_lines.missing.map((x: string) => <li key={x}>{ITEM_LABEL[x].replace("of which i", "I")}</li>)}</ul> : <p>None.</p>}</div>
        </div>
        <p className="foot">Amounts without a currency are in {s.isNew ? "the unit you entered" : "thousand TRY"}.</p>
      </Panel>
    </>
  );
}
