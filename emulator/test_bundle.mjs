// Runs the demo bundle inside the same Pyodide runtime that the site ships, the way worker.js and emulator.js drive it.
// usage: node test_bundle.mjs <folder with pyodide.mjs> <portal-bundle.zip>
import fs from "node:fs";
import path from "node:path";

const [, , pyodideDir, bundlePath] = process.argv;
const { loadPyodide } = await import(path.resolve(pyodideDir, "pyodide.mjs"));
const t0 = performance.now();
const py = await loadPyodide({ indexURL: path.resolve(pyodideDir) + "/", stdout: () => {}, stderr: (s) => console.error("[py]", s) });
console.log("runtime ready in", Math.round(performance.now() - t0), "ms");
const raw = fs.readFileSync(bundlePath);
py.unpackArchive(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), "zip", { extractDir: "/app" });   // the worker passes an ArrayBuffer too
py.runPython("import sys; sys.path.insert(0, '/app'); import boot");
const boot = py.pyimport("boot");
let t = performance.now();
boot.setup("https://example.test/demos/mental-health-portal/static/", "https://example.test/assets/images/mental-health-portal/", "https://example.test/old-worker-extra/");
console.log("setup (import flask, copy db, build app) in", Math.round(performance.now() - t), "ms");

let failures = 0;
const check = (cond, msg) => { if (!cond) { failures++; console.log("FAIL:", msg); } else console.log("ok  :", msg); };
const req = (m, p, fields = []) => { const t1 = performance.now(); const r = JSON.parse(boot.request(m, p, JSON.stringify(fields))); r.ms = Math.round(performance.now() - t1); return r; };
const token = (html) => /name="_csrf" value="([^"]+)"/.exec(html)[1];

let r = req("GET", "/");
check(r.status === 200 && r.html.includes("Mental Health Student Portal"), `home page renders (${r.ms} ms)`);
check(r.html.includes("https://example.test/demos/mental-health-portal/static/portal.css"), "stylesheet points at the host's static folder");
check(!/https?:\/\/(?!example\.test)/.test(r.html.replace(/https?:\/\/(www\.)?(w3\.org)[^"']*/g, "")), "no other absolute URLs in the page");

r = req("POST", "/login/", [["_csrf", token(r.html)], ["role", "student"], ["id", "DD4202"], ["password", "demo"]]);
check(r.path === "/me/" && r.html.includes("Hello, Jordan"), `real password login with the pure Python PBKDF2 works (${r.ms} ms)`);
check(r.html.includes("<svg"), "the trend chart is drawn");

check(boot.login_as("DD4201") === "DD4201" && boot.whoami() === "DD4201", "login_as and whoami agree");
r = req("GET", "/me/checkin/");
const tok = token(r.html);
const fields = [["_csrf", tok]];
for (let i = 0; i < 9; i++) fields.push(["phq" + i, i === 8 ? "1" : "0"]);
for (let i = 0; i < 7; i++) fields.push(["gad" + i, "0"]);
fields.push(["ai", "4"], ["taps_tobacco", "4"], ["taps_alcohol", "0"], ["taps_drugs", "-1"], ["taps_prescription", "0"], ["add", "gaming"], ["add", "social_media"], ["add_other", "gamblng"]);
r = req("POST", "/me/checkin/", fields);
check(r.redirected && /\/me\/checkin\/\d+\/more\//.test(r.path) && r.html.includes('class="crisis"') && r.html.includes("988"), `a check-in with the last PHQ-9 answer goes to the C-SSRS questions with the crisis contacts on top (${r.ms} ms)`);
check(r.html.includes("Have you actually had any thoughts of killing yourself?") && r.html.includes("I have had difficulties controlling my gaming activity.") && r.html.includes("Did you smoke a cigarette containing tobacco?"), "the follow-up page has the C-SSRS, the gaming test and TAPS-2");
const more = r.path;
const answers = [["_csrf", token(r.html)], ["cssrs_q1", "1"], ["cssrs_q2", "1"], ["cssrs_q3", "1"], ["cssrs_q4", "1"], ["cssrs_q5", "0"], ["cssrs_q6", "0"], ["taps2_tobacco_0", "0"]];
for (let i = 0; i < 4; i++) answers.push(["test_gaming_" + i, "5"], ["test_social_media_" + i, "2"], ["test_ai_" + i, "4"]);
r = req("POST", more, answers);
check(r.path === more.replace("more/", "") && r.html.includes("important to talk to someone today") && r.html.includes("All four"), `the answers are scored: C-SSRS advice and a positive gaming test (${r.ms} ms)`);
const shareTok = token(r.html);
r = req("POST", r.path.replace(/\/$/, "/share/"), [["_csrf", shareTok], ["share", "1"]]);
check(r.html.includes("The counseling staff can see it") && r.html.includes("<strong>today</strong>") && r.html.includes("How to tell that it is really us"), "sharing works, with the reach-out promise and the scam notice");
check(r.html.includes("Screen Balance group") && r.html.includes("Gamblers Anonymous"), "groups follow the ticked boxes and the typo in the free text");
const mayaCase = /\/me\/checkin\/(\d+)\//.exec(r.path)[1];

boot.login_as("E1");
r = req("GET", "/staff/");
check(r.html.includes("Maya Ortiz") && r.html.indexOf("Maya Ortiz") < r.html.indexOf("Urgent</span>") && r.html.includes("C-SSRS: high"), "the shared check-in is at the top of the queue with its C-SSRS level");
r = req("GET", "/staff/case/" + mayaCase + "/");
r = req("POST", "/staff/case/" + mayaCase + "/", [["_csrf", token(r.html)], ["action", "claim"]]);
const code = /call-back code \u201c([a-z]+ [a-z]+)\u201d/.exec(r.html);
check(code && r.html.includes("Take the case") === false, `a counselor takes the case and gets the call-back code (${code && code[1]})`);
r = req("POST", "/staff/case/" + mayaCase + "/", [["_csrf", token(r.html)], ["action", "message"], ["body", "I will call you at 3 pm."]]);
check(r.html.includes("Your note was sent to Maya"), "the counselor sends a note");
boot.login_as("DD4201");
r = req("GET", "/me/notifications/");
check(code && r.html.includes(code[1]) && r.html.includes("Antonio Saiz took your check-in") && r.html.includes("I will call you at 3 pm."), "the student sees the counselor, the code and the note");
r = req("GET", "/community/?q=the+condom+broke+last+night");
check(r.html.includes("Possible HIV exposure (PEP)") && r.html.includes("https://locator.hiv.gov/") && !/dotmate|pmdd/i.test(r.html), `sexual wellness words lead to the PEP note and the HIV.gov locator (${r.ms} ms)`);
r = req("GET", "/community/?q=they+are+grooming+me+to+sell+drugs");
check(r.html.includes("What stays confidential") && r.html.includes("1-888-373-7888"), "risk words show the draft confidentiality text and the trafficking hotline");

boot.login_as("DD4201");
r = req("GET", "/me/checkin/");
const f2 = [["_csrf", token(r.html)]];
for (let i = 0; i < 9; i++) f2.push(["phq" + i, "0"]);
for (let i = 0; i < 7; i++) f2.push(["gad" + i, "0"]);
f2.push(["ai", "0"], ["taps_tobacco", "0"], ["taps_alcohol", "0"], ["taps_drugs", "0"], ["taps_prescription", "0"], ["note", "they keep pressuring me to sell drugs for them"]);
r = req("POST", "/me/checkin/", f2);
check(r.html.includes("Yes, and I want a counselor to contact me today") && r.html.includes("Nothing has been sent to anyone"), `text about pressure to sell drugs asks first (${r.ms} ms)`);
const cid2 = /\/me\/checkin\/(\d+)\//.exec(r.path)[1];
r = req("POST", "/me/checkin/" + cid2 + "/codes/", [["_csrf", token(r.html)], ["topic", "pressure_to_harm"], ["answer", "today"]]);
check(r.html.includes("asked to be contacted today") && r.html.includes("The counseling staff can see it"), "one tap shares the check-in and asks for contact today");

boot.login_as("E1");
r = req("GET", "/staff/students/DD4203/");
check(r.status === 200 && r.html.includes("a counselor who is a man") && !r.html.includes("How the ID was found"), `record page without the data structure report (${r.ms} ms)`);
r = req("GET", "/staff/trends/"); check(r.status === 200 && r.html.includes("fewer than 10") && r.html.includes("CLICC"), `trends page (${r.ms} ms)`);
r = req("GET", "/math/"); check(r.html.includes("260 students are flagged"), `screening math (${r.ms} ms)`);
r = req("GET", "/lab/"); check(r.status === 404, "the old lab pages are gone");
r = req("GET", "/benchmarks/?r=wasm");
check(r.status === 200 && (r.html.match(/<option /g) || []).length === 7 && r.html.includes('<option value="wasm" selected>'), `benchmarks page with its dropdown (${r.ms} ms)`);
check(r.html.includes('<img src="https://example.test/assets/images/mental-health-portal/fig7_wasm.png"'), "its figure comes from the folder the page passed in");

console.log("links:", boot.links());
boot.reset();
r = req("GET", "/me/");
check(r.status === 200 && !r.html.includes("Hello,"), "reset logs everybody out");
console.log(failures ? failures + " FAILURES" : "all checks passed");
process.exit(failures ? 1 : 0);
