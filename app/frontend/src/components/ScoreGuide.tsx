import { X } from "lucide-react";
import { useEffect } from "react";
import { useApi } from "../api";

const ROWS = [["Vulnerability score", "vulnerability_score", "How weak is the ratio?"], ["Suitability rating", "suitability_rating", "Does the strategy address that weakness?"],
  ["Priority score", "priority_score", "What should be looked at first?"], ["Bankruptcy probability", "bankruptcy_probability", "Not produced by FinRec"]];

export function ScoreGuide({ onClose }: { onClose: () => void }) {
  const { data } = useApi("/api/engine/metadata");
  useEffect(() => {
    const f = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    addEventListener("keydown", f);
    return () => removeEventListener("keydown", f);
  }, [onClose]);
  return (
    <div className="overlay right" onClick={onClose}>
      <aside className="drawer" role="dialog" aria-modal="true" aria-label="How to read the scores" onClick={(e) => e.stopPropagation()}>
        <header><h2>How to read the scores</h2><button className="icon" autoFocus onClick={onClose} aria-label="Close"><X size={18} /></button></header>
        {ROWS.map(([name, key, q]) => <div className="def" key={key}><h3>{name}</h3><b>{q}</b><p>{data?.definitions[key]}</p></div>)}
        <div className="def"><h3>Levels</h3><p>Leverage, profitability and asset efficiency are Moderate from 50 and High from 80. The overall score is Moderate from 50 and High from 70. It also becomes High
          with negative equity, or when leverage and an earnings indicator are both High; a single High keeps it at Moderate or above.</p></div>
        <div className="def"><h3>Overall score</h3><p>Leverage counts 50%, net profit margin 25% and return on assets 25%. Liquidity is assessed separately and never changes the overall score or the ranking.</p></div>
        <div className="def"><h3>Technical sub-strategies</h3><p>They follow documented rules on statement lines, sector peers and the previous year. Their accuracy has not been measured, because no labelled outcomes exist.</p></div>
        <div className="def"><h3>Hypothetical results</h3><p>What-if and optimization results are one-year arithmetic on the statements. They are not forecasts and no financial benefit has been validated.</p></div>
      </aside>
    </div>
  );
}
