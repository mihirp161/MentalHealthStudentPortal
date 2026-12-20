/* Module Web Worker (new Worker(url, {type:"module"})): boots Pyodide (Python in WebAssembly), unpacks the Student Portal bundle and answers requests.
   Messages in : {type:"boot", pyodideBase, bundleUrl, staticUrl, mediaUrl} | {type:"call", id, fn, args}
   Messages out: {type:"progress", text} | {type:"ready"} | {type:"result", id, result} | {type:"error", id, error} */
let pyodide = null;
let boot = null;
const say = (text) => self.postMessage({ type: "progress", text });

async function start(m) {
  say("Loading the Python runtime (WebAssembly)");
  const { loadPyodide } = await import(m.pyodideBase + "pyodide.mjs");      // Pyodide 314+ needs an ES-module worker
  pyodide = await loadPyodide({ indexURL: m.pyodideBase, stdout: (s) => console.log("[py]", s), stderr: (s) => console.warn("[py]", s) });
  say("Downloading the app and Flask");
  const res = await fetch(m.bundleUrl);
  if (!res.ok) throw new Error("bundle download failed: " + res.status);
  const buf = await res.arrayBuffer();
  say("Unpacking " + (buf.byteLength / 1048576).toFixed(1) + " MB");
  pyodide.unpackArchive(buf, "zip", { extractDir: "/app" });
  say("Starting Flask and opening the student database");
  pyodide.runPython("import sys; sys.path.insert(0, '/app'); import boot");
  boot = pyodide.pyimport("boot");
  boot.setup(m.staticUrl, m.mediaUrl);
  say("Ready");
  self.postMessage({ type: "ready" });
}

self.onmessage = async (ev) => {
  const m = ev.data;
  try {
    if (m.type === "boot") {
      await start(m);
    } else if (m.type === "call") {
      const out = boot[m.fn](...(m.args || []));
      self.postMessage({ type: "result", id: m.id, result: out });
    }
  } catch (err) {
    self.postMessage({ type: "error", id: m.id, error: (err && err.message) || String(err), stack: (err && err.stack) || "" });
  }
};
