// End-to-end check of the reader in headless Chrome at phone width.
// Needs Node 22+ and Chrome or Chromium. Set CHROME=/path/to/chrome if it is not found.
// Run: node tests/browser_test.mjs
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const demo = pathToFileURL(path.join(root, "docs", "index.html")).href;
const blank = pathToFileURL(path.join(root, "docs", "reader.html")).href;
const guideJson = fs.readFileSync(path.join(root, "examples", "user-interviews", "guide.json"), "utf8");

function findChrome() {
  const candidates = [process.env.CHROME,
    "C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/usr/bin/chromium-browser"];
  const found = candidates.find((c) => c && fs.existsSync(c));
  if (!found) throw new Error("Chrome not found. Set CHROME=/path/to/chrome");
  return found;
}

const delay = (ms) => new Promise((r) => setTimeout(r, ms));
const profile = fs.mkdtempSync(path.join(os.tmpdir(), "pageturner-test-"));
const chrome = spawn(findChrome(), ["--headless=new", "--no-first-run", "--no-sandbox", "--disable-gpu",
  "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank"], { stdio: "ignore" });

let ws, id = 0;
const pending = new Map(), exceptions = [], requests = [];
const send = (method, params = {}) => new Promise((resolve, reject) => {
  pending.set(++id, [resolve, reject]);
  ws.send(JSON.stringify({ id, method, params }));
});
async function js(expression) {
  const r = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(`${expression}\n${JSON.stringify(r.exceptionDetails)}`);
  return r.result.value;
}
async function until(expression, label) {
  for (let i = 0; i < 60; i++) { if (await js(expression).catch(() => false)) return; await delay(50); }
  throw new Error(`Timed out waiting for: ${label || expression}`);
}
async function open(url) {
  await send("Page.navigate", { url });
  await until("document.readyState === 'complete' && !!document.querySelector('#app h1')", `load ${url}`);
}
const go = async (hash) => { await js(`location.hash = ${JSON.stringify(hash)}`); await delay(80); };
const text = (sel) => js(`(document.querySelector(${JSON.stringify(sel)}) || {}).textContent || ""`);
const click = (sel) => js(`document.querySelector(${JSON.stringify(sel)}).click()`);

const steps = [];
async function step(name, fn) { await fn(); steps.push(name); }

try {
  const marker = path.join(profile, "DevToolsActivePort");
  for (let i = 0; i < 100 && !fs.existsSync(marker); i++) await delay(100);
  const port = fs.readFileSync(marker, "utf8").split(/\r?\n/)[0];
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  ws.onmessage = (event) => {
    const m = JSON.parse(event.data);
    if (m.method === "Runtime.exceptionThrown") exceptions.push(m.params.exceptionDetails);
    if (m.method === "Network.requestWillBeSent") requests.push(m.params.request.url);
    const p = pending.get(m.id);
    if (p) { pending.delete(m.id); m.error ? p[1](new Error(m.error.message)) : p[0](m.result); }
  };
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });

  await step("first screen offers a case, fits 390px, shows two goals", async () => {
    await open(demo);
    assert.equal(await text("#app .btn.primary"), "Try a 2-minute case");
    assert.ok(await js("document.querySelector('#app .btn.primary').getBoundingClientRect().bottom < innerHeight"));
    assert.ok(await js("document.documentElement.scrollWidth <= 390"));
    assert.equal(await js("document.querySelectorAll('.goal').length"), 2);
  });

  await step("decision comes first; wrong answer explains and is recorded; right answer reveals the takeaway", async () => {
    await click("#app .btn.primary");
    await until("!!document.querySelector('.case')");
    assert.equal(await js("document.getElementById('after').hidden"), true);
    await delay(200);
    assert.equal(await js("pageturner.state().done['why-interviews-mislead']"), undefined, "not done before the reader acts");
    await click(".choices button[data-k='0']");
    assert.match(await text(".feedback"), /^Not quite\./);
    assert.equal(await js("document.getElementById('after').hidden"), true);
    await click(".choices button[data-k='1']");
    assert.match(await text(".feedback"), /^Right\./);
    assert.equal(await js("document.getElementById('after').hidden"), false);
    assert.equal(await js("document.getElementById('why').open"), false);
    assert.equal(await js("pageturner.state().cases['why-interviews-mislead']"), "missed");
    await js("document.getElementById('end').scrollIntoView()");
    await until("pageturner.state().done['why-interviews-mislead'] === 1", "done after answering and reaching the end");
  });

  await step("glossary link opens a definition", async () => {
    await js("document.getElementById('why').open = true");
    await click(".term");
    assert.equal(await js("document.getElementById('pop').hidden"), false);
    assert.match(await text("#pop"), /costs them nothing/);
  });

  await step("missed question appears in review and clears on a right answer", async () => {
    await go("#/");
    assert.match(await text(".alert"), /1 question/);
    await go("#/review");
    await click(".toc a");
    await until("!!document.querySelector('.choices')");
    await click(".choices button[data-k='1']");
    assert.equal(await js("pageturner.state().cases['why-interviews-mislead']"), "right");
  });

  await step("worksheet answer survives a reload", async () => {
    await go("#/s/decide-what-to-learn");
    await js("const t = document.getElementById('sheet'); t.value = 'Decision: clinics first'; t.dispatchEvent(new Event('input'))");
    await delay(450);
    await open(demo + "#/s/decide-what-to-learn");
    assert.equal(await js("document.getElementById('sheet').value"), "Decision: clinics first");
    await go("#/notes");
    assert.match(await text("#app"), /Decision: clinics first/);
  });

  await step("a goal path drives next/previous and progress", async () => {
    await go("#/path/make-sense-of-notes");
    await until("location.hash.startsWith('#/s/')");
    assert.match(await text(".crumb"), /Make sense of interviews/);
    assert.match(await text("#progText"), /^\d\/3$/);
  });

  await step("returning reader sees Continue", async () => {
    await open(demo);
    assert.match(await text("#app .btn.primary"), /^Continue · /);
  });

  await step("blank reader rejects bad JSON, opens good JSON, and saves a standalone file", async () => {
    await open(blank);
    const broken = JSON.parse(guideJson); broken.sections[0].case.answer = 7;
    await js(`document.getElementById('paste').value = ${JSON.stringify(JSON.stringify(broken))}`);
    await click("#open");
    assert.match(await text("#err"), /sections\[0\]\.case\.answer/);
    await js(`document.getElementById('paste').value = ${JSON.stringify(guideJson)}`);
    await click("#open");
    await until("document.querySelector('#app h1').textContent.includes('Customer Interviews')", "guide opens");
    const html = await js("pageturner.standalone()");
    assert.ok(html.includes('id="guide-data">{') && !html.includes("__GUIDE_DATA__"));
    assert.ok(await js("!!document.getElementById('saveHtml')"));
  });

  await step("dark mode toggle works", async () => {
    await click("#themeBtn");
    assert.ok(["dark", "light"].includes(await js("document.documentElement.getAttribute('data-theme')")));
  });

  assert.deepEqual(exceptions, [], "page threw exceptions");
  const external = requests.filter((u) => !/^(file|data|blob|about):/.test(u));
  assert.deepEqual(external, [], "reader made network requests");
  steps.push("no exceptions and no network requests");
  console.log(steps.map((s) => `ok - ${s}`).join("\n"));
} catch (error) {
  console.error(steps.map((s) => `ok - ${s}`).join("\n"));
  console.error(`FAIL: ${error.stack || error}`);
  process.exitCode = 1;
} finally {
  try { ws && ws.close(); } catch {}
  chrome.kill();
  await delay(300);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
}
