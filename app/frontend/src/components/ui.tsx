import { AlertTriangle, ChevronDown, Loader2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { num } from "../format";
import { LEVEL_COLOR } from "../theme";

export function Panel({ title, note, action, children, className = "" }: { title?: ReactNode; note?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`panel ${className}`}>
      {(title || action) && (
        <header className="panel-head">
          <div>{title && <h2>{title}</h2>}{note && <p>{note}</p>}</div>
          {action && <div className="panel-action">{action}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

const SHORT: Record<string, string> = { "Insufficient information": "No data" };
/** Vulnerability level: filled dot and tinted text. */
export function Level({ level, big }: { level: string; big?: boolean }) {
  return <span className={`level l-${level.split(" ")[0].toLowerCase()} ${big ? "big" : ""}`} title={level}><i />{SHORT[level] ?? level}</span>;
}

/** Priority: signal bars, so it cannot be mistaken for a vulnerability level. */
export function Priority({ level }: { level: string }) {
  const n = { High: 3, Medium: 2, Low: 1 }[level.split(" ")[0]] ?? 0;
  return (
    <span className="priority" title={`Priority: ${level}`}>
      <svg width="13" height="12" aria-hidden="true">{[0, 1, 2].map((i) => <rect key={i} x={i * 5} y={8 - i * 4} width="3" height={4 + i * 4} rx="1" className={i < n ? "on" : ""} />)}</svg>
      {level === "Not assessed" ? "Not assessed" : `${level} priority`}
    </span>
  );
}

const STATUS_CLASS: Record<string, string> = { Recommended: "s-rec", Conditional: "s-cond", Consider: "s-cons", "Data needed": "s-data" };
export const Status = ({ s }: { s: string }) => <span className={`status ${STATUS_CLASS[s] ?? "s-off"}`}>{s}</span>;

/** 0-100 score on the band scale with its two cut-offs. */
export function Meter({ score, level, cuts = [50, 80], before }: { score: number | null; level: string; cuts?: number[]; before?: number | null }) {
  return (
    <div className="meter" role="img" aria-label={score === null ? "No score" : `${num(score)} of 100, ${level}`}>
      <div className="meter-track">
        {score !== null && <div className="meter-fill" style={{ width: `${Math.min(score, 100)}%`, background: LEVEL_COLOR[level] }} />}
        {cuts.map((c) => <i key={c} style={{ left: `${c}%` }} />)}
        {before != null && <b style={{ left: `${Math.min(before, 100)}%` }} title={`Before: ${num(before)}`} />}
      </div>
    </div>
  );
}

export const Hypo = ({ children = "Hypothetical" }: { children?: ReactNode }) => <span className="hypo">{children}</span>;

export function Notice({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warn" | "error" }) {
  return <div className={`notice ${tone}`} role={tone === "error" ? "alert" : undefined}>{tone !== "info" && <AlertTriangle size={15} />}<div>{children}</div></div>;
}
export const Loading = ({ what = "Loading" }: { what?: string }) => <div className="loading"><Loader2 size={16} className="spin" />{what}</div>;

export function Fold({ title, children, open = false, note }: { title: ReactNode; children: ReactNode; open?: boolean; note?: ReactNode }) {
  const [o, set] = useState(open);
  return (
    <div className={`fold ${o ? "open" : ""}`}>
      <button type="button" className="fold-head" aria-expanded={o} onClick={() => set(!o)}><ChevronDown size={15} /><span>{title}</span>{note && <em>{note}</em>}</button>
      {o && <div className="fold-body">{children}</div>}
    </div>
  );
}

export function Segmented<V extends string | number>({ value, onChange, options, label }: { value: V; onChange: (v: V) => void; options: { v: V; label: string }[]; label: string }) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((o) => <button type="button" key={o.v} aria-pressed={o.v === value} onClick={() => onChange(o.v)}>{o.label}</button>)}
    </div>
  );
}

export function Select({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: { v: string; label: string }[]; label: string }) {
  return (
    <label className="select"><span>{label}</span>
      <select value={value} onChange={(e) => onChange(e.target.value)}>{options.map((o) => <option key={o.v} value={o.v}>{o.label}</option>)}</select>
      <ChevronDown size={14} aria-hidden="true" />
    </label>
  );
}
export const PageHead = ({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) => (
  <div className="page-head"><div><h1>{title}</h1>{children && <p>{children}</p>}</div>{action}</div>
);
