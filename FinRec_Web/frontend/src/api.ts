import { useEffect, useState } from "react";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type Json = any;

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function call(path: string, body?: unknown, signal?: AbortSignal): Promise<Json> {
  let r: Response;
  try {
    r = await fetch(path, { signal, ...(body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }) });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new ApiError("The FinRec server does not respond. Check that run.py is still running.", 0);
  }
  if (r.ok) return r.json();
  const d = await r.json().catch(() => null);
  const text = Array.isArray(d?.detail) ? d.detail.map((x: Json) => `${x.loc?.at(-1)}: ${x.msg}`).join("; ") : d?.detail;
  throw new ApiError(text ?? `Request failed (${r.status})`, r.status);
}

const cache = new Map<string, Promise<Json>>();
/** The engine is deterministic, so equal requests are answered once per page load. */
export function api(path: string, body?: unknown): Promise<Json> {
  const key = path + (body === undefined ? "" : JSON.stringify(body));
  let p = cache.get(key);
  if (!p) {
    p = call(path, body);
    p.catch(() => cache.delete(key));
    cache.set(key, p);
    if (cache.size > 400) cache.delete(cache.keys().next().value!);
  }
  return p;
}

export interface Loaded { data: Json | null; error: ApiError | null; loading: boolean }

/** Load data for a request. While a new request runs, the previous answer stays visible. path = null: idle. */
export function useApi(path: string | null, body?: unknown, wait = 0): Loaded {
  const key = path === null ? null : path + "|" + (body === undefined ? "" : JSON.stringify(body));
  const [s, set] = useState<Loaded & { key: string | null }>({ data: null, error: null, loading: path !== null, key: null });
  useEffect(() => {
    if (path === null) return set({ data: null, error: null, loading: false, key: null });
    let live = true;
    set((o) => ({ ...o, loading: true }));
    const t = setTimeout(() => {
      api(path, body).then(
        (data) => live && set({ data, error: null, loading: false, key }),
        (error) => live && set((o) => ({ data: o.data, error, loading: false, key })),
      );
    }, wait);
    return () => { live = false; clearTimeout(t); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return s;
}
