export const DASH = "n/a";

/** Kind of every indicator the engine returns, and whether a higher value is favourable. */
export const IND: Record<string, { label: string; kind: "pct" | "x" | "days" | "money"; up: boolean }> = {
  debt_to_equity: { label: "Debt-to-Equity", kind: "x", up: false },
  net_profit_margin: { label: "Net profit margin", kind: "pct", up: true },
  roa: { label: "Return on assets", kind: "pct", up: true },
  asset_turnover: { label: "Asset turnover", kind: "x", up: true },
  equity_ratio: { label: "Equity / assets", kind: "pct", up: true },
  short_term_share: { label: "Short-term share of liabilities", kind: "pct", up: false },
  short_term_liabilities_to_assets: { label: "Short-term liabilities / assets", kind: "pct", up: false },
  current_ratio: { label: "Current ratio", kind: "x", up: true },
  quick_ratio: { label: "Quick ratio", kind: "x", up: true },
  operating_margin: { label: "Operating margin", kind: "pct", up: true },
  borrowings_to_assets: { label: "Borrowings / assets", kind: "pct", up: false },
  dso: { label: "Collection period", kind: "days", up: false },
  dio: { label: "Inventory period", kind: "days", up: false },
  cash_conversion_cycle: { label: "Cash conversion cycle", kind: "days", up: false },
  operating_cash_flow_to_assets: { label: "Operating cash flow / assets", kind: "pct", up: true },
  total_assets: { label: "Total assets", kind: "money", up: true },
  total_liabilities: { label: "Total liabilities", kind: "money", up: false },
  equity: { label: "Equity", kind: "money", up: true },
  net_income: { label: "Net income", kind: "money", up: true },
};

const nf = (d: number) => new Intl.NumberFormat("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const MINUS = "\u2212";
const sign = (s: string) => s.replace("-", MINUS);
export const missing = (v: unknown): v is null | undefined => v === null || v === undefined || Number.isNaN(v);

export const num = (v: number | null | undefined, d = 1) => (missing(v) ? DASH : sign(nf(d).format(Object.is(v, -0) ? 0 : v)));
export const int = (v: number | null | undefined) => num(v, 0);
export const pct = (v: number | null | undefined, d = 1) => (missing(v) ? DASH : `${num(v * 100, Math.abs(v) >= 10 ? 0 : d)}%`);

export interface Money { currency: string; unit: number }
export const TL: Money = { currency: "TRY", unit: 1000 };

export function compact(x: number, d = 2) {
  const a = Math.abs(x);
  for (const [n, s] of [[1e12, "T"], [1e9, "B"], [1e6, "M"], [1e3, "K"]] as const)
    if (a >= n * 0.9995) return `${num(x / n, a / n >= 100 ? 0 : a / n >= 10 ? 1 : d)}${s}`;
  return num(x, 0);
}
export const money = (v: number | null | undefined, m: Money, d = 2) => (missing(v) ? DASH : `${m.currency} ${compact(v * m.unit, d)}`);

export function ind(key: string, v: number | null | undefined, m: Money = TL) {
  if (missing(v)) return DASH;
  const k = IND[key]?.kind;
  return k === "pct" ? pct(v) : k === "money" ? money(v, m) : k === "days" ? `${num(v, 0)} d` : num(v, 2);
}
export function delta(key: string, v: number | null | undefined, m: Money = TL) {
  if (missing(v)) return DASH;
  const k = IND[key]?.kind, plus = v > 0 ? "+" : "";
  return plus + (k === "pct" ? `${num(v * 100, 1)} pp` : k === "money" ? compact(v * m.unit) : k === "days" ? `${num(v, 0)} d` : num(v, 2));
}

/** Engine sentences print plain amounts in the statement unit. Show the large ones with their currency. */
export const prose = (s: string, m: Money) =>
  s.replace(/(?<![\d.,])-?\d{1,3}(,\d{3})+(?![\d,])/g, (x) => money(Number(x.replaceAll(",", "")), m)).replace(/(?<![\w])-(?=\d)/g, MINUS)
    .replace(/\b[a-z]+(_[a-z]+)+\b/g, (x) => IND[x]?.label ?? x.replaceAll("_", " "));

/** Case-insensitive search that treats Turkish and plain letters alike, as the engine does. */
const TR: Record<string, string> = { ı: "i", İ: "i", ş: "s", Ş: "s", ğ: "g", Ğ: "g", ü: "u", Ü: "u", ö: "o", Ö: "o", ç: "c", Ç: "c" };
export const fold = (s: string) => s.replace(/[ıİşŞğĞüÜöÖçÇ]/g, (c) => TR[c]).toLowerCase();

const LEGAL = /\s+(SANAY[İI]\b.*|T[İI]CARET\b.*|A\.\s?Ş\.?.*|A\.O\.?.*|T\.A\.\s?Ş\.?.*|ANON[İI]M\b.*)$/;
/** Shorter form for tight chart labels; the full name stays in the tooltip or title. */
export const shortName = (s: string) => {
  const x = s.replace(LEGAL, "").replace(LEGAL, "").replace(/\s+VE$/, "");
  return x.length > 34 ? x.slice(0, 32).trimEnd() + "…" : x;
};

/** "1,234.5", "1234.5" and pasted "1.234.567" or "1.234,5" all parse; null when it is not a number. */
export function parseAmount(raw: string): number | null {
  let s = raw.replace(/[\s\u00a0]/g, "").replace(MINUS, "-");
  if (/^\(.*\)$/.test(s)) s = "-" + s.slice(1, -1);
  if (!s) return null;
  const dots = (s.match(/\./g) ?? []).length, comma = s.lastIndexOf(","), dot = s.lastIndexOf(".");
  if (dots > 1 || (comma > dot && dots === 1)) s = s.replaceAll(".", "").replace(",", ".");
  else s = s.replaceAll(",", "");
  return /^-?\d*\.?\d+$|^-?\d+\.$/.test(s) ? Number(s) : null;
}
