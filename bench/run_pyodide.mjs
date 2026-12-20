// Runs the same benchmark code (bench/core.py) inside Pyodide, hosted by Node, to see what the browser build of Python costs.
// usage: node run_pyodide.mjs <folder with pyodide.mjs> <repo folder> <output json>
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [, , pyodideDir, repoDir, outFile] = process.argv;
const { loadPyodide } = await import(pathToFileURL(path.resolve(pyodideDir, "pyodide.mjs")).href);
const py = await loadPyodide({ indexURL: path.resolve(pyodideDir) + "/", stdout: () => {}, stderr: (s) => console.error(s) });
py.FS.mkdir("/repo");
py.FS.mount(py.FS.filesystems.NODEFS, { root: path.resolve(repoDir) }, "/repo");
py.runPython("import sys; sys.path.insert(0, '/repo'); sys.path.insert(0, '/repo/bench')");
const t0 = Date.now();
const out = py.runPython(`
import json, core
result = {
  "machine": core.machine(),
  "structures_20000": core.structures(20000, samples=5000, repeats=5),
  "hash_scaling": core.hash_scaling([1000, 5000, 20000], samples=5000, repeats=5),
}
json.dumps(result)
`);
const data = JSON.parse(out);
data.node = process.version;
data.v8 = process.versions.v8;
data.seconds = (Date.now() - t0) / 1000;
fs.writeFileSync(outFile, JSON.stringify(data, null, 1));
console.log("pyodide benchmark done in", data.seconds, "s ->", outFile);
