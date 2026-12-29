import { Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useApi, type Json } from "../api";

/** Search by name, ticker or company number. Results come from the engine's company directory. */
export function CompanySearch({ section = "profile", autoFocus, onDone, onPick, placeholder = "Search by company name or ticker" }:
  { section?: string; autoFocus?: boolean; onDone?: () => void; onPick?: (c: Json) => void; placeholder?: string }) {
  const [q, setQ] = useState("");
  const [at, setAt] = useState(0);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const go = useNavigate();
  const text = q.trim();
  const { data, error, loading } = useApi(text ? `/api/engine/companies?limit=12&q=${encodeURIComponent(text)}` : null, undefined, 120);
  const rows: Json[] = text && data ? data : [];
  useEffect(() => setAt(0), [data]);
  const choose = (c: Json) => { setQ(""); setOpen(false); onDone?.(); if (onPick) onPick(c); else go(`/company/${c.company_id}/${section}?year=${c.years.at(-1)}`); };
  return (
    <div className="search" ref={box} onBlur={(e) => { if (!box.current?.contains(e.relatedTarget)) setOpen(false); }}>
      <Search size={16} aria-hidden="true" />
      <input value={q} autoFocus={autoFocus} placeholder={placeholder} aria-label={placeholder} role="combobox" aria-expanded={open && !!text} aria-controls="company-results"
        onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setAt((i) => Math.min(i + 1, rows.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setAt((i) => Math.max(i - 1, 0)); }
          else if (e.key === "Enter" && rows[at] && !loading) choose(rows[at]);
          else if (e.key === "Escape") { setOpen(false); onDone?.(); }
        }} />
      {open && text && (
        <ul id="company-results" role="listbox">
          {error && <li className="none">{error.message}</li>}
          {!error && !loading && !rows.length && <li className="none">No company matches “{text}”. You can enter its figures under New Company Analysis.</li>}
          {rows.map((c, i) => (
            <li key={c.company_id} role="option" aria-selected={i === at}>
              <button type="button" onMouseEnter={() => setAt(i)} onClick={() => choose(c)}>
                <b>{c.ticker ?? "\u2013"}</b><span>{c.company_name}</span><em>{c.sector_group ?? "Sector unknown"}</em>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
