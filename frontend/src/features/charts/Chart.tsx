import { useEffect, useState } from "react";
import createPlotlyComponent from "react-plotly.js/factory";
import Plotly from "plotly.js-dist-min";
import type { Data, Layout } from "plotly.js";
import type { Result } from "../chat/state";

const Plot = createPlotlyComponent(Plotly);
const allowedTraces = new Set(["bar", "scatter", "histogram", "box", "heatmap", "pie", "violin", "scattergl"]);

type Figure = { data: Data[]; layout: Partial<Layout> };

export default function Chart({ chart }: { chart: Result["charts"][number] }) {
  const [figure, setFigure] = useState<Figure | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setFigure(null);
    setError(null);
    async function load() {
      try {
        const response = await fetch(`/api/v1/artifacts/${encodeURIComponent(chart.figure_json_ref)}`, {
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(30_000)]),
          headers: { Accept: "application/json", "X-Request-ID": crypto.randomUUID() },
        });
        if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
          throw new Error("Không tải được dữ liệu biểu đồ.");
        }
        const value = await response.json();
        if (!Array.isArray(value.data) || !value.data.every((trace: { type?: string }) => trace && allowedTraces.has(trace.type ?? "scatter"))) {
          throw new Error("Dữ liệu biểu đồ chưa thuộc loại được hỗ trợ.");
        }
        const layout = { ...(value.layout ?? {}) };
        // Figure chỉ dùng dữ liệu tại chỗ, không nạp ảnh hoặc bản đồ từ URL ngoài
        for (const key of ["images", "map", "mapbox", "geo", "template", "updatemenus"]) {
          delete layout[key];
        }
        if (!controller.signal.aborted) {
          setFigure({ data: value.data, layout });
        }
      } catch (failure) {
        if (!controller.signal.aborted) {
          setError(failure instanceof Error ? failure.message : "Không tải được biểu đồ.");
        }
      }
    }
    void load();
    return () => controller.abort();
  }, [chart.figure_json_ref, retry]);

  return <>
    {error ? <div className="chat-feedback" role="alert"><p>{error}</p><button className="button button-secondary" onClick={() => setRetry((value) => value + 1)}>Tải lại biểu đồ</button></div>
      : figure ? <Plot data={figure.data} layout={{ ...figure.layout, autosize: true, height: 360,
        margin: { l: 50, r: 25, t: 30, b: 60 }, paper_bgcolor: "transparent", plot_bgcolor: "#fafbfd", font: { family: "Inter, sans-serif", color: "#536178", size: 11 } }}
        config={{ responsive: true, displaylogo: false, modeBarButtonsToRemove: ["sendDataToCloud"], toImageButtonOptions: { format: "png", filename: "analysis-chart" } }}
        useResizeHandler style={{ width: "100%", height: "360px" }} />
        : <p className="muted" role="status">Đang tải dữ liệu biểu đồ…</p>}
  </>;
}
