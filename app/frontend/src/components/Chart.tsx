import { BarChart, CustomChart, HeatmapChart, LineChart, ScatterChart } from "echarts/charts";
import { AriaComponent, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import type { Json } from "../api";
import { T } from "../theme";

echarts.use([BarChart, LineChart, ScatterChart, HeatmapChart, CustomChart, GridComponent, TooltipComponent, LegendComponent,
  MarkLineComponent, MarkAreaComponent, VisualMapComponent, AriaComponent, SVGRenderer]);

const FONT = "'Inter Variable', Inter, system-ui, sans-serif";
const axis = {
  axisLine: { lineStyle: { color: T.line } }, axisTick: { show: false }, axisLabel: { color: T.silver, fontSize: 11 },
  splitLine: { lineStyle: { color: "#363D45", width: 1 } }, nameTextStyle: { color: T.silver, fontSize: 11 },
};
echarts.registerTheme("finrec", {
  textStyle: { fontFamily: FONT, color: T.silver }, color: [T.lime, T.silver, T.blue],
  categoryAxis: { ...axis, splitLine: { show: false } }, valueAxis: { ...axis, axisLine: { show: false } },
  legend: { textStyle: { color: T.silver, fontSize: 11.5 }, itemWidth: 12, itemHeight: 8, itemGap: 16, icon: "roundRect", inactiveColor: "#59616A" },
  tooltip: {
    backgroundColor: "#14161A", borderColor: T.line, borderWidth: 1, padding: [8, 11],
    textStyle: { color: T.text, fontSize: 12, fontFamily: FONT }, extraCssText: "border-radius:6px;box-shadow:0 8px 24px rgba(0,0,0,.4);max-width:340px;white-space:normal;font-variant-numeric:tabular-nums",
  },
});

export const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
/** One tooltip row: swatch, name, value. */
export const tipRow = (color: string, name: string, value: string) =>
  `<div style="display:flex;gap:14px;justify-content:space-between;margin-top:3px"><span style="color:${T.silver}"><i style="display:inline-block;width:8px;height:8px;border-radius:2px;background:${color};margin-right:7px"></i>${esc(name)}</span><b style="font-weight:600">${esc(value)}</b></div>`;
export const tipHead = (s: string, sub = "") => `<div style="font-weight:600">${esc(s)}</div>${sub ? `<div style="color:${T.silver};font-size:11px">${esc(sub)}</div>` : ""}`;
export const threshold = (v: number, name: string) => ({ yAxis: v, name, label: { formatter: `${name} ${v}`, color: T.silver, fontSize: 10.5, position: "end" as const, distance: 6 } });
export const thresholdStyle = { silent: true, symbol: "none", lineStyle: { color: T.dim, type: [6, 4] as Json, width: 1.5 } };

export function Chart({ option, height, label, onPick }: { option: Json; height: number; label: string; onPick?: (p: Json) => void }) {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  useEffect(() => {
    const c = (chart.current = echarts.init(el.current!, "finrec", { renderer: "svg" }));
    c.on("click", (p) => pick.current?.(p));
    const ro = new ResizeObserver(() => c.resize());
    ro.observe(el.current!);
    return () => { ro.disconnect(); c.dispose(); };
  }, []);
  useEffect(() => {
    chart.current?.setOption({ animationDuration: 300, animationDurationUpdate: 250, ...option }, { notMerge: true });
  }, [option]);
  return <div ref={el} role="img" aria-label={label} style={{ height, width: "100%" }} />;
}
