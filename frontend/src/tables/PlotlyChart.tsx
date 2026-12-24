import Plotly from "plotly.js-dist-min";
import { useEffect, useRef } from "react";

import type { FigurePayload } from "../api/client";

export default function PlotlyChart({ figure }: { figure: FigurePayload }) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    void Plotly.react(element, figure.data, figure.layout, {
      responsive: true,
      displaylogo: false,
    });
    return () => {
      Plotly.purge(element);
    };
  }, [figure]);

  const height = figure.layout.height;

  return (
    <div
      ref={containerRef}
      className="graph-canvas"
      style={typeof height === "number" ? { height } : undefined}
    />
  );
}
