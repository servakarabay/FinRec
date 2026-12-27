import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { useApi, type Json } from "./api";
import { TL, type Money } from "./format";

/** The company under analysis: a dataset company-year, or figures the user entered. */
export interface NewCompany { input: Json; currency: string; unit: number; example: boolean; draft: Json }
export interface Scenario { name: string; levers: Record<string, number | boolean> }
interface Last { id: string; year: number | null; name: string }

function useStored<V>(key: string, initial: V): [V, (v: V) => void] {
  const [v, set] = useState<V>(() => {
    try { return JSON.parse(localStorage.getItem(key) ?? "null") ?? initial; } catch { return initial; }
  });
  return [v, (x) => { set(x); try { localStorage.setItem(key, JSON.stringify(x)); } catch { /* private mode: keep it in memory */ } }];
}

interface Store {
  own: NewCompany | null; setOwn: (v: NewCompany | null) => void;
  last: Last | null; setLast: (v: Last | null) => void;
  saved: Record<string, Scenario[]>; setSaved: (v: Record<string, Scenario[]>) => void;
  levers: Record<string, Record<string, number | boolean>>; setLevers: (key: string, v: Record<string, number | boolean>) => void;
}
const Ctx = createContext<Store>(null!);
export const useStore = () => useContext(Ctx);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [own, setOwn] = useStored<NewCompany | null>("finrec.new", null);
  const [last, setLast] = useStored<Last | null>("finrec.last", null);
  const [saved, setSaved] = useStored<Record<string, Scenario[]>>("finrec.scenarios", {});
  const [levers, set] = useState<Store["levers"]>({});
  return <Ctx.Provider value={{ own, setOwn, last, setLast, saved, setSaved, levers, setLevers: (k, v) => set((o) => ({ ...o, [k]: v })) }}>{children}</Ctx.Provider>;
}

export interface Subject {
  id: string; isNew: boolean; year: number; years: number[]; money: Money; example: boolean;
  key: string; target: Json; a: Json; timeline: Json | null; loading: boolean;
}

/** Analysis of the company named in the address. */
export function useSubject(): { subject: Subject | null; error: string | null; missingNew: boolean } {
  const { id = "" } = useParams();
  const [q] = useSearchParams();
  const { own, setLast } = useStore();
  const isNew = id === "new";
  const y = q.get("year");
  const tl = useApi(isNew ? null : `/api/companies/${encodeURIComponent(id)}/timeline`);
  const existing = useApi(isNew ? null : `/api/engine/companies/${encodeURIComponent(id)}/analysis${y ? `?fiscal_year=${y}` : ""}`);
  const fresh = useApi(isNew && own ? "/api/engine/analysis" : null, own?.input);
  const s = isNew ? fresh : existing;
  const a = s.data;
  const right = a && (isNew ? a.mode === "new_company" : a.company_id === id && (!y || a.fiscal_year === Number(y)));
  useEffect(() => {
    if (right) setLast({ id, year: isNew ? null : a.fiscal_year, name: a.company_name });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [right, a]);

  if (isNew && !own) return { subject: null, error: null, missingNew: true };
  if (s.error) return { subject: null, error: s.error.message, missingNew: false };
  if (right && a.mode === "history_only_outlook")
    return { subject: null, error: `There is no statement for fiscal year ${a.fiscal_year}. Choose another year.`, missingNew: false };
  if (!right || (!isNew && tl.data?.company_id !== id)) return { subject: null, error: tl.error?.message ?? null, missingNew: false };
  const target = isNew ? { company: own!.input } : { company_id: id, fiscal_year: a.fiscal_year };
  return {
    error: null, missingNew: false,
    subject: {
      id, isNew, year: a.fiscal_year, years: isNew ? [a.fiscal_year] : tl.data.years.map((x: Json) => x.fiscal_year),
      money: isNew ? { currency: own!.currency, unit: own!.unit } : TL, example: isNew && own!.example,
      key: isNew ? `new:${a.company_name}` : `${id}:${a.fiscal_year}`, target, a, timeline: isNew ? null : tl.data, loading: s.loading,
    },
  };
}
