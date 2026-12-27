export const T = {
  bg: "#17191C", card: "#2A3036", inset: "#1F2327", line: "#3A4149", lime: "#C6F36B",
  text: "#F5F6F7", silver: "#A6ADB5", dim: "#7F8790", blue: "#6CA6E8",
  red: "#E5636A", amber: "#DFA23E", green: "#46AE74", none: "#59616A",
};
export const LEVEL_COLOR: Record<string, string> = {
  Low: T.green, Moderate: T.amber, High: T.red, "Insufficient information": T.none, "Not assessed": T.none,
};
export const LEVELS = ["Low", "Moderate", "High", "Insufficient information"] as const;
export const STRATEGY: Record<string, string> = { S2: "Reduce Debt", S3: "Improve Profitability", S4: "Improve Asset Efficiency" };
export const DIMENSION: Record<string, { label: string; ratio: string; key: "debt_to_equity" | "net_profit_margin" | "roa"; strategy: string }> = {
  leverage: { label: "Leverage", ratio: "Debt-to-Equity", key: "debt_to_equity", strategy: "S2" },
  profitability: { label: "Profitability", ratio: "Net profit margin", key: "net_profit_margin", strategy: "S3" },
  asset_return: { label: "Asset efficiency", ratio: "Return on assets", key: "roa", strategy: "S4" },
};
/** Colour and marker of each vulnerability dimension in line charts. */
export const DIM_SERIES: [string, string, string, string][] = [
  ["Leverage", "leverage", "#F5F6F7", "circle"], ["Profitability", "profitability", "#D9759F", "rect"], ["Asset efficiency", "asset_return", "#4E93DB", "diamond"],
];
/** Low effort to high effort: one hue, dark to light. */
export const RAMP = ["#4F6330", "#6B8639", "#88A945", "#A3CB55", "#C6F36B", "#DDF8A6", "#F3FDDF"];
