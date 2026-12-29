import type { SimulationLinkDatum, SimulationNodeDatum } from "d3-force";
import type { Json } from "./api";
import { shortName } from "./format";
import { DIMENSION, STRATEGY } from "./theme";

/** Every node and arrow below copies one field of an engine result. Nothing is inferred here. */
export type Kind = "company" | "sector" | "strategy" | "sub" | "ratio" | "signal";
export interface GNode extends SimulationNodeDatum { id: string; kind: Kind; ref: string; label: string; a?: Json; met?: { id: string; name: string; v: Json }[] }
export interface GLink extends SimulationLinkDatum<GNode> { id: string; source: GNode; target: GNode; rel: string; strong: boolean }
export interface Graph { nodes: Map<string, GNode>; links: Map<string, GLink> }

export const emptyGraph = (): Graph => ({ nodes: new Map(), links: new Map() });
export const companyId = (id: string) => `company:${id}`;
const SHOWN = ["Recommended", "Conditional", "Consider"];

/** New nodes start on a small ring around the node they were opened from. */
function node(g: Graph, kind: Kind, ref: string, label: string, from?: GNode): GNode {
  const id = `${kind}:${ref}`;
  let n = g.nodes.get(id);
  if (!n) {
    const t = g.nodes.size * 2.4;
    n = { id, kind, ref, label, x: (from?.x ?? 0) + 60 * Math.cos(t), y: (from?.y ?? 0) + 60 * Math.sin(t) };
    g.nodes.set(id, n);
  }
  return n;
}
function link(g: Graph, source: GNode, rel: string, target: GNode, strong = false) {
  const id = `${source.id}>${rel}>${target.id}`;
  if (!g.links.has(id)) g.links.set(id, { id, source, target, rel, strong });
}

const strategy = (g: Graph, k: string, from?: GNode) => {
  const s = node(g, "strategy", k, STRATEGY[k], from);
  const d = Object.values(DIMENSION).find((x) => x.strategy === k)!;
  link(g, s, "TARGETS", node(g, "ratio", d.key, d.ratio, s));
  return s;
};
const sub = (g: Graph, k: string, name: string, parent: string, from?: GNode) => {
  const n = node(g, "sub", k, name, from);
  link(g, n, "PART_OF", strategy(g, parent, n));
  return n;
};

/** One analysed company: sector, similar companies, weak ratios, ranked strategies, sub-strategies and their signals. */
export function addAnalysis(g: Graph, id: string, a: Json): GNode {
  const c = node(g, "company", id, shortName(a.company_name));
  c.a = a;
  const sector = a.peer_comparison.sector_group;
  const sec = sector ? node(g, "sector", sector, sector, c) : null;
  if (sec) link(g, c, "OPERATES_IN", sec);
  for (const p of a.closest_sector_peers) {
    const n = node(g, "company", p.company_id, shortName(p.company_name), sec ?? c);
    link(g, c, "SIMILAR_TO", n);
    if (sec) link(g, n, "OPERATES_IN", sec);
  }
  for (const r of a.recommendations) if (r.rank) link(g, c, `PRIORITY_${r.rank}`, strategy(g, r.strategy_id, c), r.rank === 1);
  for (const [k, d] of Object.entries(DIMENSION)) {
    const level = a.vulnerability[k].level;
    if (level === "High" || level === "Moderate") link(g, c, "WEAK_IN", node(g, "ratio", d.key, d.ratio, c), level === "High");
  }
  for (const x of a.sub_strategies.items ?? []) {
    if (!SHOWN.includes(x.status)) continue;
    const s = sub(g, x.sub_strategy_id, x.name, x.parent_strategy, c);
    link(g, c, x.status.toUpperCase(), s, x.status === "Recommended");
    if (x.status === "Consider") continue;
    for (const v of x.signals) if (v.met) {
      // One node per signal; it remembers which companies meet it and with which values.
      const n = node(g, "signal", v.description, v.description.split(", so ")[0], s);
      n.met ??= [];
      if (!n.met.some((m) => m.id === id)) n.met.push({ id, name: c.label, v });
      link(g, n, "SUPPORTS", s);
    }
  }
  return c;
}

/** The method without any company: strategies, their ratios and all sub-strategies. */
export function addMethod(g: Graph, meta: Json) {
  for (const k of Object.keys(STRATEGY)) strategy(g, k);
  for (const [k, v] of Object.entries<Json>(meta.sub_strategies)) sub(g, k, v.name, v.parent, g.nodes.get(`strategy:${v.parent}`));
}

/** Companies that belong to a sector, rank a strategy first, are High in a ratio, or get a sub-strategy recommended. */
export function membersOf(n: GNode, companies: Json[], recommended?: string[]): Json[] {
  const by = (k: string) => (a: Json, b: Json) => (b[k] ?? -Infinity) - (a[k] ?? -Infinity);
  if (n.kind === "sector") return companies.filter((c) => c.sector_group === n.ref).sort(by("revenue"));
  if (n.kind === "strategy") return companies.filter((c) => c.top_strategy === n.ref).sort(by("top_priority_score"));
  if (n.kind === "ratio") {
    const d = Object.entries(DIMENSION).find(([, x]) => x.key === n.ref)![0];
    return companies.filter((c) => c[`${d}_level`] === "High").sort(by(`${d}_score`));
  }
  if (n.kind === "sub" && recommended) {
    const at = new Map(companies.map((c) => [c.company_id, c]));
    return recommended.map((id) => at.get(id)).filter(Boolean);
  }
  return [];
}
const MEMBER_REL: Partial<Record<Kind, string>> = { sector: "OPERATES_IN", strategy: "PRIORITY_1", ratio: "WEAK_IN", sub: "RECOMMENDED" };
export function addMembers(g: Graph, n: GNode, members: Json[], count: number) {
  const rel = MEMBER_REL[n.kind]!;
  for (const m of members.filter((x) => !g.links.has(`${companyId(x.company_id)}>${rel}>${n.id}`)).slice(0, count))
    link(g, node(g, "company", m.company_id, shortName(m.company_name), n), rel, n, n.kind !== "sector");
}
export const membersLeft = (g: Graph, n: GNode, members: Json[]) => members.filter((x) => !g.links.has(`${companyId(x.company_id)}>${MEMBER_REL[n.kind]}>${n.id}`)).length;

/** Words of a label on at most four lines. */
export function wrap(s: string, width = 19): string[] {
  const out: string[] = [];
  for (const w of s.split(" ")) {
    const last = out.at(-1);
    if (last !== undefined && `${last} ${w}`.length <= width) out[out.length - 1] = `${last} ${w}`;
    else out.push(w);
  }
  return out.length > 4 ? [...out.slice(0, 3), `${out[3]}…`] : out;
}
