import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type Simulation } from "d3-force";
import { Building2, Expand, Gauge, Layers, Maximize, Minus, Plus, RotateCcw, Shapes, Target, TriangleAlert, Wrench } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, useApi, type Json } from "../api";
import { CompanySearch } from "../components/CompanySearch";
import { Level, Loading, Notice, PageHead, Priority, Select, Status } from "../components/ui";
import { ind, int, num, prose, TL, type Money } from "../format";
import { addAnalysis, addMembers, addMethod, companyId, emptyGraph, membersLeft, membersOf, wrap, type GLink, type GNode, type Graph, type Kind } from "../graph";
import { useStore } from "../subject";
import { DIMENSION, LEVELS } from "../theme";
import { signalValue } from "./Health";

const KIND: Record<Kind, { label: string; color: string; icon: typeof Target }> = {
  company: { label: "Company", color: "#3D86E8", icon: Building2 }, sector: { label: "Sector", color: "#E79BE6", icon: Shapes },
  ratio: { label: "Ratio", color: "#8250C8", icon: Gauge }, strategy: { label: "Strategy", color: "#2F9E74", icon: Target },
  sub: { label: "Sub-strategy", color: "#6CC5E0", icon: Wrench }, signal: { label: "Warning signal", color: "#E0605F", icon: TriangleAlert },
};
const KINDS = Object.keys(KIND) as Kind[];
const R = 17, STEP = 8, EXAMPLE = { id: "C0063", year: "2024" };
interface View { k: number; x: number; y: number }

export function GraphPage() {
  const [q, setQ] = useSearchParams();
  const { own, last } = useStore();
  const usable = last && (last.id !== "new" || own) ? last : null;
  const method = q.get("view") === "strategies";
  const asked = q.get("c") ?? usable?.id ?? EXAMPLE.id;
  const id = asked === "new" && !own ? EXAMPLE.id : asked;
  const year = q.get("year") ?? (id === usable?.id && usable.year ? String(usable.year) : id === EXAMPLE.id ? EXAMPLE.year : null);
  const isNew = id === "new" && !method;

  const main = useApi(method ? "/api/engine/metadata" : isNew ? "/api/engine/analysis" : `/api/engine/companies/${encodeURIComponent(id)}/analysis${year ? `?fiscal_year=${year}` : ""}`, isNew ? own?.input : undefined);
  const a = main.data;
  const ready = a && !main.loading && !main.error && (method ? a.strategies : isNew ? a.mode === "new_company" : a.company_id === id && a.mode !== "history_only_outlook");
  // Other companies are read from the dataset year; an entered company is compared with the latest one the engine used.
  const dataYear = !ready ? null : method ? year ?? "2025" : String(isNew ? a.peer_comparison.indicators[0]?.fiscal_year ?? 2025 : a.fiscal_year);
  const list = useApi(dataYear ? `/api/explorer?year=${dataYear}` : null);
  const meta = useApi("/api/engine/metadata");
  const start = (o: Record<string, string>) => setQ(o);
  const years: number[] = list.data?.years ?? [2020, 2021, 2022, 2023, 2024, 2025];

  return (
    <div className="graph-page">
      <PageHead title="Knowledge Graph" action={
        <div className="graph-start">
          <div className="search-wrap"><CompanySearch placeholder="Start from a company" onPick={(c) => start({ c: c.company_id, year: String(c.years.at(-1)) })} /></div>
          {own && <button className="button" aria-pressed={isNew} onClick={() => start({ c: "new" })}>My company</button>}
          <button className="button" aria-pressed={method} onClick={() => start({ view: "strategies" })}>Strategy map</button>
          {!isNew && <Select label="Year" value={year ?? dataYear ?? "2025"} onChange={(y) => start(method ? { view: "strategies", year: y } : { c: id, year: y })} options={years.map((y) => ({ v: String(y), label: String(y) }))} />}
        </div>}>
        How companies, ratios, warning signals and strategies connect in the engine’s results.
      </PageHead>
      {main.error ? <Notice tone="error">{main.error.message}</Notice>
        : a?.mode === "history_only_outlook" ? <Notice tone="error">There is no statement for fiscal year {a.fiscal_year}. Choose another year.</Notice>
        : list.error ? <Notice tone="error">{list.error.message}</Notice>
        : !ready || !meta.data || String(list.data?.fiscal_year) !== dataYear ? <Loading what="Building the graph" />
        : <Canvas key={`${method ? "map" : id}:${dataYear}:${isNew ? a.company_name : ""}`} a={method ? null : a} id={id} meta={meta.data} companies={list.data.companies} year={dataYear!} />}
    </div>
  );
}

function Canvas({ a, id, meta, companies, year }: { a: Json | null; id: string; meta: Json; companies: Json[]; year: string }) {
  const { own } = useStore();
  const g = useRef<Graph>(null!);
  const sim = useRef<Simulation<GNode, GLink>>(null!);
  const [, redraw] = useState(0);
  const [view, setView] = useState<View>({ k: 1, x: 0, y: 0 });
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [off, setOff] = useState<Set<Kind>>(new Set());
  const root = a ? companyId(id) : "";
  const [sel, setSel] = useState(root || "strategy:S2");
  const [hover, setHover] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const svg = useRef<SVGSVGElement>(null), box = useRef<HTMLDivElement>(null);
  const moved = useRef(false), alive = useRef(true), sizeRef = useRef(size), offRef = useRef(off);
  sizeRef.current = size; offRef.current = off;

  const fit = useCallback(() => {
    const { w, h } = sizeRef.current;
    const n = visible(g.current, offRef.current, root).nodes;
    if (!w || !n.length) return;
    const xs = n.map((d) => d.x!), ys = n.map((d) => d.y!);
    const [x0, x1, y0, y1] = [Math.min(...xs) - 62, Math.max(...xs) + 62, Math.min(...ys) - 28, Math.max(...ys) + 60];
    const top = w < 600 ? 110 : 44, free = h - top - 26; // the legend and the help line lie over the drawing
    const k = Math.min(w / (x1 - x0), free / (y1 - y0), 1.5);
    moved.current = false;
    setView({ k, x: w / 2 - (k * (x0 + x1)) / 2, y: top + free / 2 - (k * (y0 + y1)) / 2 });
  }, [root]);

  /** Hand the current nodes to the layout. settle: compute it at once instead of animating. */
  const layout = useCallback((settle: boolean) => {
    const s = sim.current;
    s.nodes([...g.current.nodes.values()]);
    s.force("link", forceLink<GNode, GLink>([...g.current.links.values()]).distance((l) => (l.rel === "SUPPORTS" ? 92 : l.rel === "OPERATES_IN" ? 112 : 122)).strength((l) => (l.rel === "SUPPORTS" ? 0.9 : 0.22)));
    if (settle || matchMedia("(prefers-reduced-motion: reduce)").matches) { s.stop().alpha(1).tick(420); redraw((n) => n + 1); fit(); }
    else s.alpha(0.7).restart();
  }, [fit]);

  if (!g.current) {
    g.current = emptyGraph();
    if (a) addAnalysis(g.current, id, a); else addMethod(g.current, meta);
  }
  useEffect(() => {
    alive.current = true;
    sim.current = forceSimulation<GNode>().stop()
      .force("charge", forceManyBody().strength(-620).distanceMax(620)).force("collide", forceCollide(47).iterations(2))
      .force("x", forceX(0).strength(0.035)).force("y", forceY(0).strength(0.085))
      .on("tick", () => redraw((n) => n + 1)).on("end", () => { if (!moved.current) fit(); });
    const ro = new ResizeObserver(([e]) => {
      const first = !sizeRef.current.w;
      sizeRef.current = { w: e.contentRect.width, h: e.contentRect.height };
      setSize(sizeRef.current);
      if (first) layout(true); else if (!moved.current) fit();
    });
    ro.observe(svg.current!);
    return () => { alive.current = false; ro.disconnect(); sim.current.stop(); sizeRef.current = { w: 0, h: 0 }; };
  }, [fit, layout]);

  const zoom = useCallback((f: number, cx = sizeRef.current.w / 2, cy = sizeRef.current.h / 2) => {
    moved.current = true;
    setView((v) => { const k = Math.min(Math.max(v.k * f, 0.2), 4), r = k / v.k; return { k, x: cx - (cx - v.x) * r, y: cy - (cy - v.y) * r }; });
  }, []);
  useEffect(() => {
    const el = svg.current!;
    const f = (e: WheelEvent) => { e.preventDefault(); const b = el.getBoundingClientRect(); zoom(Math.exp(-Math.max(-60, Math.min(60, e.deltaY)) * 0.004), e.clientX - b.left, e.clientY - b.top); };
    el.addEventListener("wheel", f, { passive: false });
    return () => el.removeEventListener("wheel", f);
  }, [zoom]);

  /** Drag a node, or the background. A press that does not move is a click. */
  const press = (e: React.PointerEvent, n?: GNode) => {
    if (e.button) return;
    e.stopPropagation();
    const x0 = e.clientX, y0 = e.clientY, v = view, px = n?.x ?? 0, py = n?.y ?? 0;
    let drag = false;
    const move = (m: PointerEvent) => {
      const dx = m.clientX - x0, dy = m.clientY - y0;
      if (!drag && Math.hypot(dx, dy) < 4) return;
      if (!drag) { drag = true; moved.current = true; if (n) sim.current.alphaTarget(0.12).restart(); }
      if (n) { n.fx = px + dx / v.k; n.fy = py + dy / v.k; } else setView({ ...v, x: v.x + dx, y: v.y + dy });
    };
    const up = () => {
      removeEventListener("pointermove", move); removeEventListener("pointerup", up); removeEventListener("pointercancel", up);
      if (drag && n) sim.current.alphaTarget(0); else if (n) setSel(n.id);
    };
    addEventListener("pointermove", move); addEventListener("pointerup", up); addEventListener("pointercancel", up);
  };

  const expand = async (n: GNode) => {
    if (busy || n.kind === "signal") return;
    setBusy(true); setError(null);
    try {
      if (n.kind === "company") {
        if (n.a) return;
        const x = await api(`/api/engine/companies/${n.ref}/analysis?fiscal_year=${year}`);
        if (!alive.current) return;
        addAnalysis(g.current, n.ref, x);
      } else {
        const rec = n.kind === "sub" ? (await api(`/api/sub-strategies/${n.ref}/companies?year=${year}`)).company_ids : undefined;
        if (!alive.current) return;
        addMembers(g.current, n, membersOf(n, companies, rec), STEP);
      }
      moved.current = false;
      layout(false); redraw((x) => x + 1);
    } catch (e) { if (alive.current) setError((e as Error).message); } finally { if (alive.current) setBusy(false); }
  };
  const reset = () => {
    g.current = emptyGraph();
    if (a) addAnalysis(g.current, id, a); else addMethod(g.current, meta);
    setSel(root || "strategy:S2"); setOff(new Set()); offRef.current = new Set(); setError(null);
    layout(true);
  };
  const toggle = (k: Kind) => setOff((o) => { const n = new Set(o); n.has(k) ? n.delete(k) : n.add(k); return n; });

  const { nodes, links } = visible(g.current, off, root);
  const selected = g.current.nodes.get(sel);
  const focus = hover && nodes.some((n) => n.id === hover) ? hover : null;
  const near = useMemo(() => new Set(focus ? links.flatMap((l) => (l.source.id === focus || l.target.id === focus ? [l.source.id, l.target.id] : [])) : []), [focus, links]);
  const count = (k: Kind) => [...g.current.nodes.values()].filter((n) => n.kind === k).length;

  return (
    <div className="graph" ref={box}>
      <div className="graph-main">
        <div className="graph-legend" role="group" aria-label="Show or hide node types">
          {KINDS.filter(count).map((k) => { const K = KIND[k]; return <button key={k} aria-pressed={!off.has(k)} title={off.has(k) ? "Show" : "Hide"} onClick={() => toggle(k)}><i style={{ background: K.color }}><K.icon size={10} /></i>{K.label}<em>{count(k)}</em></button>; })}
        </div>
        <svg ref={svg} role="group" aria-label={`Knowledge graph with ${nodes.length} nodes and ${links.length} relations`} onPointerDown={(e) => press(e)}>
          <defs>
            <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0 10 5 0 10z" fill="#7b858f" /></marker>
            <marker id="arrow-strong" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="13" markerHeight="13" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0 10 5 0 10z" fill="#aab2ba" /></marker>
          </defs>
          <g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>
            {links.map((l) => <Edge key={l.id} l={l} dim={!!focus && l.source.id !== focus && l.target.id !== focus} lit={l.source.id === (focus ?? sel) || l.target.id === (focus ?? sel)} />)}
            {nodes.map((n) => {
              const K = KIND[n.kind], big = n.id === root ? 1.35 : 1;
              return (
                <g key={n.id} className={`gnode ${n.id === sel ? "on" : ""} ${focus && !near.has(n.id) && n.id !== focus ? "dim" : ""}`} data-id={n.id} transform={`translate(${n.x} ${n.y})`} tabIndex={0} role="button"
                  aria-label={`${K.label}: ${n.label}`} aria-pressed={n.id === sel} onPointerDown={(e) => press(e, n)} onDoubleClick={() => expand(n)} onPointerEnter={() => setHover(n.id)} onPointerLeave={() => setHover(null)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); if (e.key === "Enter" && n.id === sel) expand(n); else setSel(n.id); } }}>
                  <circle r={R * big} fill={K.color} />
                  <K.icon x={-8 * big} y={-8 * big} size={16 * big} />
                  {wrap(n.label).map((t, i) => <text key={i} y={R * big + 12 + i * 11.5}>{t}</text>)}
                </g>
              );
            })}
          </g>
        </svg>
        <div className="graph-tools">
          <button className="icon" title="Zoom in" aria-label="Zoom in" onClick={() => zoom(1.25)}><Plus size={16} /></button>
          <button className="icon" title="Zoom out" aria-label="Zoom out" onClick={() => zoom(0.8)}><Minus size={16} /></button>
          <button className="icon" title="Fit to screen" aria-label="Fit to screen" onClick={fit}><Expand size={16} /></button>
          <button className="icon" title="Full screen" aria-label="Full screen" onClick={() => { moved.current = false; void (document.fullscreenElement ? document.exitFullscreen() : box.current?.requestFullscreen()); }}><Maximize size={16} /></button>
          <button className="icon" title="Reset the graph" aria-label="Reset the graph" onClick={reset}><RotateCcw size={16} /></button>
        </div>
        <p className="graph-help">Click a node for details, double-click to expand it. Drag to move, scroll to zoom.</p>
      </div>
      <aside className="graph-side">
        {error && <Notice tone="error">{error}</Notice>}
        {selected && <Detail n={selected} g={g.current} meta={meta} companies={companies} year={year} busy={busy} root={root} own={own ? { currency: own.currency, unit: own.unit } : TL} onExpand={() => expand(selected)} onSelect={setSel} />}
      </aside>
    </div>
  );
}

/** Hidden types disappear together with the nodes that only hung on them. The starting company always stays. */
function visible(g: Graph, off: Set<Kind>, root: string) {
  const show = (n: GNode) => n.id === root || !off.has(n.kind);
  const links = [...g.links.values()].filter((l) => show(l.source) && show(l.target));
  const joined = new Set(links.flatMap((l) => [l.source.id, l.target.id]));
  return { links, nodes: [...g.nodes.values()].filter((n) => show(n) && (n.id === root || joined.has(n.id))) };
}

function Edge({ l, dim, lit }: { l: GLink; dim: boolean; lit: boolean }) {
  const { source: s, target: t } = l, dx = t.x! - s.x!, dy = t.y! - s.y!, d = Math.hypot(dx, dy) || 1, ux = dx / d, uy = dy / d;
  const x1 = s.x! + ux * R, y1 = s.y! + uy * R, x2 = t.x! - ux * (R + 3), y2 = t.y! - uy * (R + 3);
  let deg = (Math.atan2(dy, dx) * 180) / Math.PI;
  if (deg > 90 || deg < -90) deg += 180;
  return (
    <g className={`gedge ${l.strong ? "strong" : ""} ${lit ? "lit" : ""} ${dim ? "dim" : ""}`}>
      <line x1={x1} y1={y1} x2={x2} y2={y2} markerEnd={`url(#arrow${l.strong ? "-strong" : ""})`} />
      {d - 2 * R > l.rel.length * 4.9 + 12 && <text transform={`translate(${(x1 + x2) / 2} ${(y1 + y2) / 2}) rotate(${deg})`} dy="2.6">{l.rel}</text>}
    </g>
  );
}

const MORE: Partial<Record<Kind, string>> = { sector: "companies in this sector", strategy: "companies rank this first", ratio: "companies weakest in this ratio", sub: "companies with this recommendation" };
function Detail({ n, g, meta, companies, year, root, own, busy, onExpand, onSelect }:
  { root: string; n: GNode; g: Graph; meta: Json; companies: Json[]; year: string; own: Money; busy: boolean; onExpand: () => void; onSelect: (id: string) => void }) {
  const K = KIND[n.kind];
  const rec = useApi(n.kind === "sub" ? `/api/sub-strategies/${n.ref}/companies?year=${year}` : null);
  const members = useMemo(() => membersOf(n, companies, rec.data?.sub_strategy_id === n.ref ? rec.data.company_ids : undefined), [n, companies, rec.data]);
  const left = n.kind in MORE ? membersLeft(g, n, members) : 0;
  const ties = [...g.links.values()].filter((l) => l.source === n || l.target === n).map((l) => ({ l, other: l.source === n ? l.target : l.source, out: l.source === n }));
  const title = n.kind === "company" ? n.a?.company_name ?? companies.find((c) => c.company_id === n.ref)?.company_name ?? n.label : n.label;
  return (
    <>
      <span className="graph-kind"><i style={{ background: K.color }}><K.icon size={10} /></i>{K.label}</span>
      <h2>{title}</h2>
      <Facts n={n} g={g} meta={meta} companies={companies} members={members} year={year} own={own} />
      <div className="buttons">
        {n.kind === "company" && !n.a && <button className="button primary" disabled={busy} onClick={onExpand}><Layers size={14} />Expand</button>}
        {left > 0 && <button className="button primary" disabled={busy} onClick={onExpand}><Layers size={14} />Show {Math.min(STEP, left)} {left < members.length ? "more" : ""} companies</button>}
        {n.kind === "company" && <Link className="button" to={`/company/${n.ref}/health${n.ref === "new" ? "" : `?year=${year}`}`}>Open analysis</Link>}
        {n.kind === "company" && n.ref !== "new" && n.id !== root && <Link className="button" to={`/graph?c=${n.ref}&year=${year}`}>Start from here</Link>}
      </div>
      {left > 0 && <p className="foot">{int(members.length)} {MORE[n.kind]} in {year}.</p>}
      <h4>Connections ({ties.length})</h4>
      <ul className="graph-ties">{ties.map(({ l, other, out }) => <li key={l.id}><button onClick={() => onSelect(other.id)}><i style={{ background: KIND[other.kind].color }} /><span>{other.label}<small>{out ? l.rel : `${l.rel} (incoming)`}</small></span></button></li>)}</ul>
    </>
  );
}

function Facts({ n, g, meta, companies, members, year, own }: { n: GNode; g: Graph; meta: Json; companies: Json[]; members: Json[]; year: string; own: Money }) {
  const rows = (x: [string, React.ReactNode][]) => <dl className="graph-facts">{x.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
  const analysed = [...g.nodes.values()].filter((x) => x.a);
  if (n.kind === "company") {
    const c = companies.find((x) => x.company_id === n.ref), v = n.a?.vulnerability;
    const p = n.a?.financial_profile ?? c, score = v ? v.composite.score : c?.composite_score, level = v ? v.composite.level : c?.composite_level;
    if (!p) return <p className="soft">No figures for {year}.</p>;
    return <>{rows([
      ["Overall vulnerability", <>{score == null ? "n/a" : `${num(score)} / 100`} <Level level={level} /></>],
      ...Object.entries(DIMENSION).map(([k, d]): [string, React.ReactNode] => [d.ratio, <>{ind(d.key, p[d.key])} <Level level={v ? v[k].level : c[`${k}_level`]} /></>]),
    ])}<p className="foot">Relative position among reference companies, not a bankruptcy probability.</p></>;
  }
  if (n.kind === "sector") {
    const s = companies.filter((c) => c.sector_group === n.ref);
    return rows([["Companies in " + year, int(s.length)], ...LEVELS.map((l): [string, React.ReactNode] => [`Overall ${l}`, int(s.filter((c) => c.composite_level === l).length)])]);
  }
  if (n.kind === "strategy") {
    const s = meta.strategies[n.ref];
    return <><p>{s.primary_indicator}</p>{analysed.map((x) => { const r = x.a.recommendations.find((y: Json) => y.strategy_id === n.ref); return r?.rank ? <div className="graph-case" key={x.id}><b>{x.label}</b><Priority level={r.priority_level} /><p>{prose(r.reasoning[0] ?? "", x.ref === "new" ? own : TL)}</p></div> : null; })}</>;
  }
  if (n.kind === "ratio") {
    const [k, d] = Object.entries(DIMENSION).find(([, x]) => x.key === n.ref)!;
    return <><p>{meta.strategies[d.strategy].primary_indicator}. {int(members.length)} companies are High in {year}.</p>{analysed.map((x) => { const i = x.a.peer_comparison.indicators.find((y: Json) => y.indicator === n.ref); return <div className="graph-case" key={x.id}><b>{x.label}</b><Level level={x.a.vulnerability[k].level} /><p>{ind(d.key, x.a.financial_profile[d.key])}{i ? `, peer median ${ind(d.key, i.peer_median)}` : ""}</p></div>; })}</>;
  }
  if (n.kind === "sub") {
    const s = meta.sub_strategies[n.ref];
    return <><p>{s.rationale}</p>{analysed.map((x) => { const r = x.a.sub_strategies.items?.find((y: Json) => y.sub_strategy_id === n.ref); return r ? <div className="graph-case" key={x.id}><b>{x.label}</b><Status s={r.status} />{r.quantified_gap && <p>{prose(r.quantified_gap, x.ref === "new" ? own : TL)}</p>}{r.blocked_by.length > 0 && <p>Not met: {r.blocked_by.join("; ")}</p>}</div> : null; })}<p className="foot">Rule: {s.rule}. Accuracy of these rules has not been measured.</p></>;
  }
  return <><p>{n.ref}.</p>{n.met!.map((m) => { const u = m.id === "new" ? own : TL; return <div className="graph-case" key={m.id}><b>{m.name}</b><p>{signalValue(m.v.description, m.v.company, u)}, benchmark {signalValue(m.v.description, m.v.benchmark, u)}</p></div>; })}</>;
}
