import { createRoot } from "react-dom/client";
import { GlideGrid } from "./GlideGrid";
import { markReady, parseConfig } from "./shared";

const start = performance.now();
const config = parseConfig();

createRoot(document.getElementById("root")!).render(
  <GlideGrid config={config} startTime={start} onReady={() => markReady(start, config.cols * config.rows)} />,
);
