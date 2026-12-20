import { createRoot } from "react-dom/client";
import { DsgGrid } from "./DsgGrid";
import { markReady, parseConfig } from "./shared";

const start = performance.now();
const config = parseConfig();

createRoot(document.getElementById("root")!).render(
  <DsgGrid config={config} startTime={start} onReady={() => markReady(start, config.cols * config.rows)} />,
);
