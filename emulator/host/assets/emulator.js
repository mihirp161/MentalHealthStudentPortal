/* Host page controller (plain page, themed from the host site's tokens in emulator.css).
   - boots Pyodide + the Flask app in a Web Worker (assets/worker.js)
   - renders every Flask response into a sandboxed iframe (srcdoc) and routes its links/forms back to Flask
   - personas (log in as), a guided tour, back/forward/reload, reset
   - figuresUrl is passed to the app, whose Benchmarks page shows the post's figures from there */
(function () {
  "use strict";
  const CFG = Object.assign({ pyodideBase: "../swampservices/assets/pyodide/", staticDir: "static/", bundle: "assets/portal-bundle.zip", figuresUrl: "figures/" }, window.PORTAL_CONFIG || {});
  const $ = (id) => document.getElementById(id);
  const abs = (rel) => new URL(rel, document.baseURI).href;

  const PERSONAS = [
    { u: "", label: "Visitor", sub: "signed out", go: "/" },
    { u: "DD4201", label: "Maya", sub: "new student", go: "/me/" },
    { u: "DD4202", label: "Jordan", sub: "improving", go: "/me/" },
    { u: "DD4203", label: "Sam", sub: "getting worse", go: "/me/" },
    { u: "DD4204", label: "Priya", sub: "AI and vaping", go: "/me/" },
    { u: "E1", label: "Antonio", sub: "counselor", go: "/staff/" },
  ];
  const TOUR = [
    { id: "first", title: "A first check-in", who: "DD4201", go: "/me/checkin/", body: "Maya is new here. She sees her own results first, and some of her answers lead to a few follow-up questions.", notice: "Answer Several days to the last PHQ-9 question, or write they keep pressuring me to sell drugs in the last box." },
    { id: "trend", title: "A trend, and a reminder", who: "DD4202", go: "/me/", body: "Jordan did three check-ins and his scores went down. His newest one is 16 days old, so a reminder is waiting for him.", notice: "Open Notifications." },
    { id: "followups", title: "Follow-up questions instead of points", who: "DD4204", go: (l) => l.priya_more, body: "Priya ticked a few habits, so the portal asks her the four questions of a tested scale for each habit instead of just counting the ticks.", notice: "Answer them and see which habit meets all four criteria." },
    { id: "shared", title: "A check-in that a student shared", who: "DD4203", go: (l) => l.sam_latest, body: "Sam shared his newest check-in, and TAPS-2 puts his drinking at higher risk.", notice: "Press Make it private again, and then share it again." },
    { id: "queue", title: "The staff queue", who: "E1", go: "/staff/", body: "Antonio only sees the check-ins that students shared, and the most urgent ones come first.", notice: "Open the second case and read the codes that came from the student's own words." },
    { id: "take", title: "Taking Sam's case", who: "E1", go: (l) => l.sam_case, body: "Sam asked for a counselor who is a man. When Antonio takes the case, the portal makes a two word call-back code that Sam sees too.", notice: "Press Take the case, and then send Sam a short note." },
    { id: "notified", title: "What Sam sees next", who: "DD4203", go: "/me/notifications/", body: "Now you are Sam again. The notification tells him who took his case and when to expect the call, and it shows the call-back code.", notice: "Compare the code with the one that Antonio saw." },
    { id: "search", title: "Sexual wellness", who: "", go: "/community/?q=the+condom+broke+last+night", body: "A few words with typos are enough to find a possible HIV exposure, and the note says that PEP has to start within 72 hours.", notice: "Try herpes too, or sports beting with the typo." },
    { id: "risk", title: "Pressure to hurt someone", who: "", go: "/community/?q=they+are+grooming+me+to+sell+drugs", body: "Words about being pushed into crime or violence come first, and still nothing is sent anywhere by itself.", notice: "Read the part about what stays confidential." },
    { id: "trends", title: "Trends without names", who: "E1", go: "/staff/trends/", body: "These are counts of the shared check-ins, and a count from 1 to 9 is hidden.", notice: "Find the topics that students marked as not what they meant." },
    { id: "prefs", title: "Counselor preferences", who: "DD4203", go: "/me/profile/", body: "A student can ask for a counselor of a certain gender, or for one who speaks their language.", notice: "Choose a language and save, and then open Sam's case as Antonio again." },
    { id: "math", title: "Why a flag is not a diagnosis", who: "", go: "/math/", body: "A test that catches 88 percent of real cases can still be wrong about almost half of the students it flags.", notice: "Change the first number to 5 and watch the orange dots outnumber the blue ones." },
    { id: "bench", title: "The benchmarks", go: "/benchmarks/", body: "These are saved measurements of the hash table and the B-tree from the course project.", notice: "Pick The same code in the browser from the list." },
  ];

  const view = $("view"), boot = $("boot"), logEl = $("log"), meter = $("meter");
  // ?debug lets tests reach into the frame; normal visitors get the stricter sandbox (no same-origin access).
  if (new URLSearchParams(location.search).has("debug")) view.setAttribute("sandbox", "allow-scripts allow-modals allow-popups allow-forms allow-same-origin");
  const state = { ready: false, who: "", path: "/", stack: [], idx: -1, links: {}, seen: new Set(), busy: false, t0: performance.now() };
  let worker = null, nextId = 1;
  const pending = new Map();

  /* ---------------------------------------------------------------- boot log */
  const STEPS = 7;
  let stepsDone = 0;
  function log(text) {
    const t = ((performance.now() - state.t0) / 1000).toFixed(1).padStart(5, " ");
    logEl.innerHTML += "<em>[" + t + "s]</em> " + (text === "Ready" ? "<b>" + text + "</b>" : text) + "\n";
    stepsDone = Math.min(STEPS, stepsDone + 1);
    meter.style.width = Math.max(4, (100 * stepsDone) / STEPS) + "%";
  }
  function fail(msg) {
    const el = $("bootErr");
    el.hidden = false;
    el.style.whiteSpace = "pre-wrap";
    el.textContent = msg;
    console.error(msg);
  }

  /* ---------------------------------------------------------------- worker RPC */
  function call(fn, args) {
    return new Promise((resolve, reject) => {
      const id = nextId++;
      pending.set(id, { resolve, reject });
      worker.postMessage({ type: "call", id, fn, args: args || [] });
    });
  }
  /* a worker that fails to load only reports "unknown error", so look for the file that is actually missing */
  async function missingFile() {
    const files = ["assets/worker.js", CFG.pyodideBase + "pyodide.mjs", CFG.pyodideBase + "pyodide.asm.wasm", CFG.bundle];
    for (const f of files) {
      try {
        const r = await fetch(abs(f), { method: "HEAD", cache: "no-store" });
        if (!r.ok) return f;
      } catch (err) { return f; }
    }
    return "";
  }
  function startWorker() {
    if (!window.Worker || !window.WebAssembly) return fail("This browser cannot run WebAssembly workers. Try a current Chrome, Firefox, Safari or Edge.");
    worker = new Worker("assets/worker.js", { type: "module" });
    worker.onmessage = (ev) => {
      const m = ev.data;
      if (m.type === "progress") log(m.text);
      else if (m.type === "ready") onReady();
      else if (m.type === "result" && pending.has(m.id)) { pending.get(m.id).resolve(m.result); pending.delete(m.id); }
      else if (m.type === "error") {
        if (pending.has(m.id)) { pending.get(m.id).reject(new Error(m.error)); pending.delete(m.id); }
        else { console.error(m.error); fail("Could not start the demo.\n" + m.error.trim().split("\n").filter(Boolean).slice(-6).join("\n")); }
      }
    };
    worker.onerror = async (e) => {
      const gone = await missingFile();
      fail(gone
        ? "The demo could not start because " + gone + " was not found. Copy the whole demo folder to the site, then reload."
        : "The demo worker crashed (" + (e.message || "unknown error") + ").");
    };
    worker.postMessage({ type: "boot", pyodideBase: abs(CFG.pyodideBase), bundleUrl: abs(CFG.bundle), staticUrl: abs(CFG.staticDir), mediaUrl: abs(CFG.figuresUrl) });
  }

  async function onReady() {
    state.ready = true;
    try { state.links = JSON.parse(await call("links")); } catch (e) { console.warn(e); }
    /* the post links to #benchmarks, which opens the app on its Benchmarks page */
    await navigate("GET", location.hash === "#benchmarks" ? "/benchmarks/" : "/", null, { push: true });
    boot.classList.add("gone");
    window.__demoReady = true;
  }

  /* ---------------------------------------------------------------- rendering Flask responses into the frame */
  function hook(path) {
    return "<script>(function(){var P=" + JSON.stringify(path) + ";" +
      "function U(h){try{return new URL(h,'http://x'+P)}catch(e){return null}}" +
      "document.addEventListener('click',function(e){if(e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey)return;" +
      "var a=e.target.closest&&e.target.closest('a[href]');if(!a)return;var h=a.getAttribute('href');" +
      "if(!h||h.charAt(0)==='#'||/^(mailto:|tel:|javascript:)/i.test(h))return;" +
      "e.preventDefault();if(/^https?:\\/\\//i.test(h)){parent.postMessage({sw:1,type:'external',url:h},'*');return}" +
      "var u=U(h);if(u)parent.postMessage({sw:1,type:'nav',method:'GET',url:u.pathname+u.search},'*')},false);" +
      "document.addEventListener('submit',function(e){if(e.defaultPrevented)return;var f=e.target;e.preventDefault();" +
      "var fd=new FormData(f),fields=[];fd.forEach(function(v,k){if(typeof v==='string')fields.push([k,v])});" +
      "if(e.submitter&&e.submitter.name)fields.push([e.submitter.name,e.submitter.value]);" +
      "var m=(f.getAttribute('method')||'get').toUpperCase(),act=f.getAttribute('action'),u=U(act===null||act===''?P:act);if(!u)return;" +
      "if(m==='GET'){var q=new URLSearchParams();fields.forEach(function(p){q.append(p[0],p[1])});" +
      "parent.postMessage({sw:1,type:'nav',method:'GET',url:u.pathname+(q.toString()?'?'+q.toString():'')},'*')}" +
      "else parent.postMessage({sw:1,type:'nav',method:'POST',url:u.pathname+u.search,fields:fields},'*')},false);" +
      "})();<\/script>";
  }
  function render(html, path) {
    /* the demo makes no third-party requests: drop the template's Google Fonts <link> and use the system font stack */
    html = html.replace(/<link[^>]*fonts\.(?:googleapis|gstatic)\.com[^>]*>/gi, "");
    const h = hook(path);
    /* the hook goes first in <head>, so even a very early click or submit is routed to Flask and never to the host */
    const out = /<head[^>]*>/i.test(html) ? html.replace(/<head[^>]*>/i, (m) => m + h) : h + html;
    view.srcdoc = out;
    state.path = path;
    $("path").textContent = path;
  }
  function download(d, path) {
    const name = (/filename="?([^";]+)"?/i.exec(d.disposition) || [0, "download.csv"])[1];
    const url = URL.createObjectURL(new Blob([d.body], { type: d.type || "text/csv" }));
    const a = document.createElement("a");
    a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  let chain = Promise.resolve();
  function navigate(method, path, fields, opts) {
    opts = opts || {};
    chain = chain.then(() => doNavigate(method, path, fields, opts)).catch((e) => { console.error(e); busy(false); });
    return chain;
  }
  function busy(on) { view.classList.toggle("busy", on); state.busy = on; }
  async function doNavigate(method, path, fields, opts) {
    busy(true);
    const raw = await call("request", [method, path, JSON.stringify(fields || [])]);
    const res = JSON.parse(raw);
    busy(false);
    if (res.download) return download(res.download, res.path);
    render(res.html, res.path);
    if (opts.push !== false) {
      state.stack = state.stack.slice(0, state.idx + 1);
      if (state.stack[state.stack.length - 1] !== res.path) state.stack.push(res.path);
      state.idx = state.stack.length - 1;
    }
    syncNav();
    await syncWho();
  }
  function syncNav() { $("back").disabled = state.idx <= 0; $("fwd").disabled = state.idx >= state.stack.length - 1; }
  async function syncWho() {
    try { state.who = await call("whoami"); } catch (e) { state.who = ""; }
    $("whoami").textContent = state.who || "visitor";
    document.querySelectorAll("#personas button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.u === state.who)));
  }

  window.addEventListener("message", (ev) => {
    const m = ev.data;
    if (!m || m.sw !== 1 || ev.source !== view.contentWindow) return;
    if (m.type === "nav") navigate(m.method, m.url, m.fields, { push: m.method === "GET" || true });
    else if (m.type === "external") window.open(m.url, "_blank", "noopener");
  });

  /* ---------------------------------------------------------------- personas, tour, controls */
  async function loginAs(u) {
    await call("login_as", [u]);
    await syncWho();
  }
  function buildPersonas() {
    const box = $("personas");
    PERSONAS.forEach((p) => {
      const b = document.createElement("button");
      b.className = "btn";
      b.type = "button"; b.dataset.u = p.u; b.setAttribute("aria-pressed", String(p.u === ""));
      b.innerHTML = p.label + " <small>" + p.sub + "</small>";
      b.addEventListener("click", async () => {
        if (!state.ready) return;
        await loginAs(p.u);
        navigate("GET", p.go || "/", null);
      });
      box.appendChild(b);
    });
  }
  function buildTour() {
    const ol = $("tour");
    TOUR.forEach((s, i) => {
      const li = document.createElement("li");
      li.innerHTML = "<h3></h3><p></p><div class=\"notice\"></div><button type=\"button\" class=\"btn\">Open</button>";
      li.querySelector("h3").textContent = s.title;
      li.querySelector("p").textContent = s.body;
      li.querySelector(".notice").textContent = s.notice;
      li.querySelector("button").addEventListener("click", async () => {
        if (!state.ready) return;
        if ("who" in s) await loginAs(s.who);   // a step without "who" keeps the person who is signed in
        if (typeof s.go === "function") { try { state.links = JSON.parse(await call("links")); } catch (e) { console.warn(e); } }
        const target = typeof s.go === "function" ? s.go(state.links) : s.go;
        navigate("GET", target || "/", null);
        mark(s, i);
        if (window.matchMedia("(max-width:1040px)").matches) $("device").scrollIntoView({ behavior: "smooth", block: "start" });
      });
      ol.appendChild(li);
    });
  }
  function mark(s, i) {
    state.seen.add(s.id);
    document.querySelectorAll("#tour li").forEach((x, j) => { x.classList.toggle("on", j === i); if (state.seen.has(TOUR[j].id)) { x.classList.add("done"); x.querySelector("button").textContent = "Open again"; } });
  }

  function bindControls() {
    $("back").addEventListener("click", () => { if (state.idx > 0) { state.idx--; navigate("GET", state.stack[state.idx], null, { push: false }); } });
    $("fwd").addEventListener("click", () => { if (state.idx < state.stack.length - 1) { state.idx++; navigate("GET", state.stack[state.idx], null, { push: false }); } });
    $("reload").addEventListener("click", () => { if (state.ready) navigate("GET", state.path, null, { push: false }); });
    $("reset").addEventListener("click", async () => {
      if (!state.ready || !confirm("Reset the demo? Everything you changed is discarded.")) return;
      state.seen.clear();
      document.querySelectorAll("#tour li").forEach((x) => { x.classList.remove("done", "on"); x.querySelector("button").textContent = "Open"; });
      await call("reset");
      state.links = JSON.parse(await call("links"));
      state.stack = []; state.idx = -1;
      await navigate("GET", "/", null);
    });
    if (CFG.homeUrl) {   // optional "back to the site" bar, filled from config so the same page works standalone
      $("site-link").href = CFG.homeUrl; $("site-link").textContent = CFG.homeName || "Home"; $("topbar").hidden = false;
      if (CFG.homeName) document.title = "Student Portal demo | " + CFG.homeName;
      if (CFG.backUrl) { $("back-link").href = CFG.backUrl; $("back-link").textContent = CFG.backLabel || "Back"; $("back-link").hidden = false; }
    }
    if (CFG.essayUrl) $("essay-link").href = CFG.essayUrl;
    if (CFG.repoUrl && CFG.repoUrl !== "#") $("repo-link").href = CFG.repoUrl; else $("repo-link").hidden = true;
  }

  buildPersonas(); buildTour(); bindControls();
  log("Preparing");
  startWorker();
  window.__demo = { state, navigate, loginAs, call };
})();
