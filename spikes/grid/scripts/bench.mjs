import { spawn } from "node:child_process";
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright-core";

const BASE = "http://127.0.0.1:4173";
const CHROME = process.env.CHROME_PATH || "/usr/bin/google-chrome";

async function clickFirstCell(page, lib) {
  const box = await page.locator('[data-testid="grid"]').boundingBox();
  if (!box) throw new Error("grid not visible");
  // Click an unselected cell (column 2) so Glide focuses the canvas instead of
  // opening the inline editor for an already-selected cell, then move to (0, 0).
  await page.mouse.click(box.x + 165, box.y + (lib === "glide" ? 74 : 46));
  await page.keyboard.press("ArrowLeft");
  await page.waitForTimeout(100);
}

async function waitForServer(url, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(url);
      if (res.ok) return;
    } catch {
      // retry
    }
    await sleep(150);
  }
  throw new Error(`Server did not start at ${url}`);
}

async function state(page, fn) {
  return page.evaluate(fn);
}

async function runInteraction(browser, lib) {
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    permissions: ["clipboard-read", "clipboard-write"],
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(String(err)));

  await page.goto(`${BASE}/${lib}.html?cols=12&rows=20`);
  await page.waitForFunction(() => window.__spikeReady === true);
  const info = await state(page, () => ({
    lib: window.__spikeState.lib,
    version: window.__spikeState.version,
    license: window.__spikeState.license,
    groupedHeaders: window.__spikeState.groupedHeaders,
    groups: window.__spikeState.getGroups(),
    initial00: window.__spikeState.getCell(0, 0),
  }));

  // Click the first cell so the grid owns keyboard focus and selection.
  await clickFirstCell(page, lib);
  const activeAfterClick = await state(page, () => window.__spikeState.getActiveCell());

  // Keyboard navigation.
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(50);
  const afterRight = await state(page, () => window.__spikeState.getActiveCell());
  await page.keyboard.press("ArrowDown");
  await page.waitForTimeout(50);
  const afterDown = await state(page, () => window.__spikeState.getActiveCell());

  // Move back to origin, then paste a 2x2 TSV block from the clipboard.
  await page.keyboard.press("ArrowLeft");
  await page.keyboard.press("ArrowUp");
  await page.waitForTimeout(50);
  await state(page, () => navigator.clipboard.writeText("1\t2\n3\t4"));
  await page.keyboard.press("Control+V");
  await page.waitForTimeout(150);
  const pasteResult = await state(page, () => ({
    active: window.__spikeState.getActiveCell(),
    a: window.__spikeState.getCell(0, 0),
    b: window.__spikeState.getCell(1, 0),
    c: window.__spikeState.getCell(0, 1),
    d: window.__spikeState.getCell(1, 1),
    canUndo: window.__spikeState.canUndo(),
  }));

  // Undo / redo via buttons.
  await page.locator('[data-testid="undo-button"]').click();
  await page.waitForTimeout(50);
  const afterUndo = await state(page, () => window.__spikeState.getCell(0, 0));
  await page.locator('[data-testid="redo-button"]').click();
  await page.waitForTimeout(50);
  const afterRedo = await state(page, () => window.__spikeState.getCell(0, 0));

  // Undo / redo via keyboard shortcut (grid focused first).
  await clickFirstCell(page, lib);
  await page.keyboard.press("Control+Z");
  await page.waitForTimeout(50);
  const afterKeyUndo = await state(page, () => window.__spikeState.getCell(0, 0));
  await page.keyboard.press("Control+Shift+Z");
  await page.waitForTimeout(50);
  const afterKeyRedo = await state(page, () => window.__spikeState.getCell(0, 0));

  // Editable headers (toolbar input bound to the active column).
  await page.locator('[data-testid="header-input"]').fill("Renamed header");
  await page.waitForTimeout(50);
  const header = await state(page, () => window.__spikeState.getHeader(0));

  // Grouped header state.
  const grouped = await state(page, () => ({
    groupedHeaders: window.__spikeState.groupedHeaders,
    groups: window.__spikeState.getGroups(),
  }));

  await context.close();
  return {
    info,
    activeAfterClick,
    afterRight,
    afterDown,
    pasteResult,
    afterUndo,
    afterRedo,
    afterKeyUndo,
    afterKeyRedo,
    header,
    grouped,
    errors,
  };
}

async function runBenchmark(browser, lib) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (err) => errors.push(String(err)));

  await page.goto(`${BASE}/${lib}.html?cols=2000&rows=1000&sparse=1&groups=0`);
  await page.waitForFunction(() => window.__spikeReady === true, null, { timeout: 60000 });

  const client = await context.newCDPSession(page);
  await client.send("Performance.enable");
  const metricsBefore = await client.send("Performance.getMetrics");
  const heap = metricsBefore.metrics.find((m) => m.name === "JSHeapUsedSize")?.value ?? 0;
  const ready = await state(page, () => window.__spikeMetrics);
  const domCells = await page.locator(".dsg-cell").count();

  const scrollMs = await page.evaluate(async () => {
    const t = performance.now();
    window.__spikeScrollTo(1999);
    await new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(() => resolve(null))),
    );
    return performance.now() - t;
  });
  await page.waitForTimeout(100);
  const afterScroll = await state(page, () => ({
    metrics: window.__spikeMetrics,
    active: window.__spikeState.getActiveCell(),
  }));

  // Also check a cell near the far end can be read without hanging.
  const farCell = await state(page, () => window.__spikeState.getCell(1999, 999));

  await context.close();
  return {
    readyMs: Math.round((ready.readyMs ?? 0) * 10) / 10,
    heapMB: Math.round((heap / 1024 / 1024) * 10) / 10,
    scrollMs: Math.round(scrollMs * 10) / 10,
    visibleCells: afterScroll.metrics?.visibleCells ?? null,
    dsgDomCells: lib === "dsg" ? domCells : null,
    farCell,
    errors,
  };
}

const server = spawn(
  process.execPath,
  ["./node_modules/vite/bin/vite.js", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
  { cwd: new URL("..", import.meta.url).pathname, stdio: "ignore" },
);

let browser;
try {
  await waitForServer(BASE);
  browser = await chromium.launch({
    executablePath: CHROME,
    headless: true,
    args: ["--no-sandbox", "--disable-dev-shm-usage"],
  });
  const results = {};
  for (const lib of ["glide", "dsg"]) {
    results[lib] = {
      interaction: await runInteraction(browser, lib),
      benchmark: await runBenchmark(browser, lib),
    };
  }
  console.log(JSON.stringify(results, null, 2));
} finally {
  if (browser) await browser.close();
  server.kill("SIGTERM");
}
