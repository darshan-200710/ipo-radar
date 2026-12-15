import { chromium } from "playwright-core";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const executablePath = process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
if (!executablePath) throw new Error("Set PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH to an installed Chromium binary");
if (!fs.existsSync(executablePath)) throw new Error(`Chromium executable not found: ${executablePath}`);
const baseUrl = process.env.IPO_GUI_QA_URL || "http://127.0.0.1:8787/";
const screenshotDir = process.env.IPO_GUI_QA_SCREENSHOT_DIR || path.join(os.tmpdir(), "ipo-radar-browser-qa");
fs.mkdirSync(screenshotDir, { recursive: true, mode: 0o700 });
const screenshot = (name) => path.join(screenshotDir, name);
const browser = await chromium.launch({
  executablePath,
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 });
page.setDefaultTimeout(15000);
const errors = [];
page.on("console", (message) => {
  if (message.type() === "error") errors.push(`console: ${message.text()}`);
});
page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));

await page.goto(baseUrl, { waitUntil: "networkidle", timeout: 120000 });
await page.waitForTimeout(1000);
if (await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)) {
  throw new Error("document overflows horizontally at 1600px desktop width");
}
await page.getByRole("group", { name: "Source observation freshness" }).waitFor();
await page.getByRole("group", { name: "Reported source health" }).waitFor();
if (!(await page.locator("#ticker-coverage-note").textContent())?.includes("not complete IPO or category coverage")) {
  throw new Error("source coverage limitation is not visible");
}
if (!(await page.locator(".ticker").innerText()).includes("Feed/cache age above is separate from observation age")) {
  throw new Error("feed age and source observation age are not distinguished");
}
await page.screenshot({ path: screenshot("monitor.png") });
console.log("monitor rows:", await page.locator(".ipo-table tbody tr").count());

await page.keyboard.press("Tab");
const focusState = await page.evaluate(() => ({
  tag: document.activeElement?.tagName,
  outline: getComputedStyle(document.activeElement).outlineStyle,
}));
if (focusState.tag === "BODY" || focusState.outline === "none") throw new Error("keyboard focus is not visible");

const started = Date.now();
const firstIssue = page.locator(".ipo-table tbody tr[tabindex='0']").first();
await firstIssue.focus();
await page.keyboard.press("Enter");
await page.waitForFunction(() => document.querySelectorAll(".ipo-table tbody tr.selected").length === 1);
console.log("row select ms:", Date.now() - started);
console.log("selected company:", (await page.locator(".detail-company").textContent())?.trim());
const qibRow = page.locator(".detail table tbody tr").filter({ hasText: "QIB" }).first();
await qibRow.waitFor();
if (!(await qibRow.innerText()).includes("—")) throw new Error("incomplete QIB observation was not preserved as missing");
if (!(await page.locator(".detail").innerText()).includes("No model view for this issue")) {
  throw new Error("unavailable model reason is not visible in the issue detail");
}
await page.screenshot({ path: screenshot("monitor-selected.png") });

await page.getByRole("tab", { name: /History/ }).click();
await page.waitForTimeout(800);
await page.screenshot({ path: screenshot("history.png") });
const historyRows = page.locator(".history-table tbody tr:not(.expand-row)");
console.log("history rows:", await historyRows.count());
await historyRows.nth(1).click();
await page.waitForTimeout(400);
await page.screenshot({ path: screenshot("history-expanded.png") });

await page.getByRole("tab", { name: /System/ }).click();
let checks = 0;
for (let i = 0; i < 24; i += 1) {
  checks = await page.locator(".check-table tbody tr").count();
  if (checks > 0) break;
  await page.waitForTimeout(500);
}
await page.waitForTimeout(400);
await page.addStyleTag({ content: ".check-detail, .check-fix, .paths { visibility: hidden !important; }" });
await page.screenshot({ path: screenshot("system.png"), fullPage: true });
console.log("system checks:", checks, "hero:", (await page.locator(".system-hero").textContent())?.trim());

await page.getByRole("tab", { name: /Monitor/ }).click();
await page.setViewportSize({ width: 900, height: 1000 });
await page.waitForTimeout(500);
await page.screenshot({ path: screenshot("tablet-900.png") });
console.log(
  "900 overflow:",
  await page.evaluate(() => {
    const wrap = document.querySelector(".monitor-main .table-wrap");
    return `${document.documentElement.scrollWidth}/${document.documentElement.clientWidth} table ${wrap?.clientWidth}/${wrap?.scrollWidth}`;
  }),
);
if (await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)) {
  throw new Error("document overflows horizontally at 900px tablet width");
}
await page.evaluate(() => window.scrollTo(0, 900));
await page.waitForTimeout(300);
await page.screenshot({ path: screenshot("tablet-900-detail.png") });

await page.setViewportSize({ width: 390, height: 844 });
await page.evaluate(() => window.scrollTo(0, 0));
await page.waitForTimeout(500);
if (await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)) {
  throw new Error("ticker causes horizontal overflow at 390px");
}
await page.screenshot({ path: screenshot("mobile-390.png") });
console.log(
  "390 overflow:",
  await page.evaluate(() => {
    const wrap = document.querySelector(".monitor-main .table-wrap");
    return `${document.documentElement.scrollWidth}/${document.documentElement.clientWidth} table ${wrap?.clientWidth}/${wrap?.scrollWidth}`;
  }),
);

// Exercise an explicitly stale, empty synthetic response without touching caches.
const emptyPage = await browser.newPage({ viewport: { width: 390, height: 844 } });
await emptyPage.route("**/api/dashboard*", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({
  contract_version: 2, schema_version: 2, fetched_at: new Date().toISOString(), sources: [],
  model: { message: "No model", version: null },
  model_status: { available: false, status: "missing", version: null, trained_at: null, n_rows: null,
    reason: "prospective qualification pending", message: "Forecast unavailable", unused_stages: {} },
  cache: { stale: true, age_seconds: 900, fetched_at: null }, mode: "stale_fallback",
  freshness: { newest_observation_at: null, age_seconds: null, source_coverage: { available: 0, reported: 0 }, note: "synthetic" },
  history_note: null, ipos: [], alerts: null,
}) }));
await emptyPage.goto(baseUrl, { waitUntil: "networkidle" });
await emptyPage.getByText("No issues match this filter.").waitFor();
if (!(await emptyPage.locator(".ticker").innerText()).includes("Unknown")) throw new Error("unknown source age is not explicit");
await emptyPage.screenshot({ path: screenshot("empty-stale.png") });

const unavailablePage = await browser.newPage({ viewport: { width: 390, height: 844 } });
await unavailablePage.route("**/api/dashboard*", (route) => route.abort());
await unavailablePage.goto(baseUrl, { waitUntil: "domcontentloaded" });
await unavailablePage.getByText("Feed unavailable").waitFor();
await unavailablePage.screenshot({ path: screenshot("unavailable.png") });
await emptyPage.close();
await unavailablePage.close();

console.log("errors:", errors.length ? errors : "none");
if (errors.length) throw new Error("browser console/page errors were reported");
await browser.close();
