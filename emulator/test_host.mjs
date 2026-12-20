// Loads the host page (index.html + assets) in jsdom, swaps the browser Web Worker for one that runs the real
// Pyodide and the real bundle in Node, and then uses the page like a visitor: persona buttons, tour steps, links, reset.
// usage: node test_host.mjs <demo folder with index.html> <pyodide folder> <portal-bundle.zip> <jsdom module path>
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [, , demoDir, pyodideDir, bundlePath, jsdomPath] = process.argv;
const { JSDOM } = await import(pathToFileURL(path.resolve(jsdomPath)).href);
const { loadPyodide } = await import(pathToFileURL(path.resolve(pyodideDir, "pyodide.mjs")).href);

const html = fs.readFileSync(path.join(demoDir, "index.html"), "utf8");
const dom = new JSDOM(html, { url: "http://localhost/demos/mental-health-portal/", runScripts: "outside-only", pretendToBeVisual: true });
const { window } = dom;
const read = (p) => fs.readFileSync(path.join(demoDir, p), "utf8");

// the browser pieces that jsdom does not have
window.WebAssembly = window.WebAssembly || {};
window.fetch = async (url) => {     // the page itself fetches nothing now; a stray request reads from the demo folder
  const rel = new URL(url).pathname.replace("/demos/mental-health-portal/", "");
  const file = path.join(demoDir, rel);
  if (!fs.existsSync(file)) return { ok: false, status: 404 };
  const body = fs.readFileSync(file, "utf8");
  return { ok: true, status: 200, json: async () => JSON.parse(body), text: async () => body };
};
window.matchMedia = () => ({ matches: false });
window.confirm = () => true;
let bootedWith = null;
class FakeWorker {
  constructor(url) { this.url = url; this.py = null; this.boot = null; }
  postMessage(m) { queueMicrotask(() => this.handle(m)); }
  say(text) { this.onmessage({ data: { type: "progress", text } }); }
  async handle(m) {
    try {
      if (m.type === "boot") {
        bootedWith = m;
        this.say("Loading the Python runtime");
        this.py = await loadPyodide({ indexURL: path.resolve(pyodideDir) + "/", stdout: () => {}, stderr: () => {} });
        const raw = fs.readFileSync(bundlePath);
        this.py.unpackArchive(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), "zip", { extractDir: "/app" });
        this.py.runPython("import sys; sys.path.insert(0, '/app'); import boot");
        this.boot = this.py.pyimport("boot");
        this.boot.setup(m.staticUrl, m.mediaUrl);
        this.say("Ready");
        this.onmessage({ data: { type: "ready" } });
      } else if (m.type === "call") {
        const out = this.boot[m.fn](...(m.args || []));
        this.onmessage({ data: { type: "result", id: m.id, result: out } });
      }
    } catch (err) {
      this.onmessage({ data: { type: "error", id: m.id, error: String(err && err.message || err) } });
    }
  }
}
window.Worker = FakeWorker;

window.eval(read("assets/config.js"));
window.eval(read("assets/emulator.js"));
window.eval(read("assets/hostbar.js"));

let failures = 0;
const check = (cond, msg) => { if (!cond) { failures++; console.log("FAIL:", msg); } else console.log("ok  :", msg); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const doc = window.document;
const $ = (id) => doc.getElementById(id);
async function until(fn, what, ms = 60000) {
  const t = Date.now();
  while (Date.now() - t < ms) { if (await fn()) return true; await sleep(50); }
  failures++; console.log("FAIL: timed out waiting for", what); return false;
}
const frame = () => $("view").getAttribute("srcdoc") || "";

await until(() => window.__demoReady === true, "the demo to boot");
check(bootedWith.staticUrl === "http://localhost/demos/mental-health-portal/static/", "the worker gets the absolute static folder: " + bootedWith.staticUrl);
check(bootedWith.pyodideBase === "http://localhost/demos/swampservices/assets/pyodide/", "the shared Pyodide folder is used: " + bootedWith.pyodideBase);
check(bootedWith.bundleUrl === "http://localhost/demos/mental-health-portal/assets/portal-bundle.zip", "bundle url: " + bootedWith.bundleUrl);
check(!("dotmateUrl" in bootedWith), "the worker gets no dotMate address");
check(bootedWith.mediaUrl === "http://localhost/assets/images/mental-health-portal/", "the app gets the folder of the post's figures: " + bootedWith.mediaUrl);
check(doc.querySelectorAll("#personas button").length === 6, "six persona buttons");
check(doc.querySelectorAll("#tour li").length === 13, "thirteen tour steps");
check(!doc.querySelector(".tabs, #bench-tab, #bench-pick"), "the demo page has no Benchmarks tab of its own");
check(frame().includes("Mental Health Student Portal") && frame().includes("<script>(function(){var P="), "the first page is in the frame, with the link and form hook added");
check($("whoami").textContent === "visitor", "the bar starts as visitor");
check($("boot").classList.contains("gone"), "the boot screen is hidden");

const persona = (u) => [...doc.querySelectorAll("#personas button")].find((b) => b.dataset.u === u);
persona("DD4202").click();
await until(() => frame().includes("Hello, Jordan"), "Jordan's dashboard");
check($("whoami").textContent === "DD4202" && $("path").textContent === "/me/", "Jordan is signed in and the path shows /me/");
check(persona("DD4202").getAttribute("aria-pressed") === "true", "the Jordan chip is marked as pressed");

// tour steps 3 and 4 need the dynamic addresses from links()
const step = (i) => doc.querySelectorAll("#tour li")[i].querySelector("button");
step(2).click();
await until(() => $("whoami").textContent === "DD4204" && frame().includes("I have had difficulties controlling my gaming activity."), "Priya's follow-up questions");
check(/\/more\/$/.test($("path").textContent), "tour step 3 opened Priya's follow-up questions at " + $("path").textContent);
step(3).click();
await until(() => $("whoami").textContent === "DD4203" && /\/me\/checkin\/\d+\//.test($("path").textContent) && frame().includes("The counseling staff can see it"), "Sam's shared check-in");
check(true, "tour step 4 opened Sam's shared check-in at " + $("path").textContent);
check(doc.querySelectorAll("#tour li.done").length === 2, "the visited steps are marked done");

// the iframe reports a link click and a form post
const view = $("view");
const send = (data) => window.dispatchEvent(new window.MessageEvent("message", { data: Object.assign({ sw: 1 }, data), source: view.contentWindow }));
send({ type: "nav", method: "GET", url: "/math/?prev=5&sens=88&spec=85" });
await until(() => frame().includes("142 do not"), "the math page with 5 percent");
check(true, "a link click inside the frame is routed to Flask (" + $("path").textContent + ")");

step(4).click();   // staff queue as Antonio
await until(() => $("whoami").textContent === "E1" && frame().includes("Take it"), "the staff queue");
const token = /name="_csrf" value="([^"]+)"/.exec(frame())[1];
const caseId = /action="\/staff\/case\/(\d+)\/"/.exec(frame())[1];
send({ type: "nav", method: "POST", url: "/staff/case/" + caseId + "/", fields: [["_csrf", token], ["action", "resolve"], ["back", "/staff/"]] });
await until(() => !frame().includes('action="/staff/case/' + caseId + '/"'), "the closed case to leave the queue");
check(true, "a form post from the frame closes case " + caseId + " and the queue reloads");

step(5).click();   // Antonio takes Sam's case
await until(() => /\/staff\/case\/\d+\//.test($("path").textContent) && frame().includes("Take the case"), "Sam's case page");
const ct = /name="_csrf" value="([^"]+)"/.exec(frame())[1];
send({ type: "nav", method: "POST", url: $("path").textContent, fields: [["_csrf", ct], ["action", "claim"]] });
await until(() => /call-back code \u201c/.test(frame()), "the case to be taken");
const samCode = /call-back code \u201c([a-z]+ [a-z]+)\u201d/.exec(frame())[1];
step(6).click();   // and Sam sees it
await until(() => $("whoami").textContent === "DD4203" && frame().includes(samCode), "Sam's notification with the code");
check(true, "Sam sees the call-back code " + samCode);

step(12).click();   // the Benchmarks page inside the app; Sam stays signed in
await until(() => $("path").textContent === "/benchmarks/" && frame().includes('<select id="r" name="r"'), "the Benchmarks page of the app");
check($("whoami").textContent === "DD4203", "the step keeps the person who is signed in");
check((frame().match(/<option /g) || []).length === 7, "the dropdown lists the 7 saved results");
check(/<nav>[\s\S]*>Screening math<\/a><a href="\/benchmarks\/">Benchmarks<\/a><a href="\/about\/">About</.test(frame()), "the app's top bar has Benchmarks next to Screening math");
check(frame().includes('<img src="http://localhost/assets/images/mental-health-portal/fig2_hash_clusters.png"'), "the first result shows its figure from the post");
send({ type: "nav", method: "GET", url: "/benchmarks/?r=wasm" });
await until(() => frame().includes('<option value="wasm" selected>'), "the WebAssembly result");
check(frame().includes("fig7_wasm.png") && (frame().split("<tbody>")[1].match(/<tr>/g) || []).length === 9, "picking another result shows its figure and table");
send({ type: "nav", method: "GET", url: "/benchmarks/?r=deletes" });
await until(() => frame().includes('<option value="deletes" selected>'), "the deletes result");
check(!frame().split('<section class="bench">')[1].includes("<img") && frame().includes("AttributeError"), "a result without a figure shows only its table");

$("reset").click();
await until(() => $("whoami").textContent === "visitor" && doc.querySelectorAll("#tour li.done").length === 0, "the reset");
check(true, "reset signs everybody out and clears the tour marks");

console.log(failures ? failures + " FAILURES" : "all host page checks passed");
process.exit(failures ? 1 : 0);
