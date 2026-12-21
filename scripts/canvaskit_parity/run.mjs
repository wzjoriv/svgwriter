// Runs cases.py in Pyodide under Node with CanvasKit loaded through svgwriter's own loader; prints JSON lines.
// Usage: node run.mjs <node_modules with pyodide and canvaskit-wasm> <svgwriter checkout>
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

const [modules, checkout] = process.argv.slice(2).map((part) => path.resolve(part));
const here = path.dirname(fileURLToPath(import.meta.url));
const MARK = "PARITY-RESULTS ";
const RASTER_MARK = "RASTER-RESULTS ";
const TIMING_MARK = "TIMING-RESULTS ";

// CanvasKit's script takes its Node branch here, which reads files with require and __dirname.
globalThis.require = createRequire(path.join(modules, "package.json"));
globalThis.__dirname = path.join(modules, "canvaskit-wasm", "bin", "full");
const webFetch = globalThis.fetch;
globalThis.fetch = async (address, ...rest) => String(address).startsWith("file:")
    ? new Response(fs.readFileSync(fileURLToPath(String(address))))
    : webFetch(address, ...rest);

const { loadPyodide } = await import(pathToFileURL(path.join(modules, "pyodide", "pyodide.mjs")).href);
const pyodide = await loadPyodide();
for (const [folder, mount] of [[checkout, "/checkout"], [here, "/harness"]]) {
    pyodide.FS.mkdir(mount);
    pyodide.FS.mount(pyodide.FS.filesystems.NODEFS, { root: folder }, mount);
}
await pyodide.loadPackage(["numpy", "micropip"], { messageCallback: () => {} });
const canvaskit = pathToFileURL(path.join(modules, "canvaskit-wasm", "bin", "full")).href + "/";
const results = await pyodide.runPythonAsync(`
import sys
import micropip
await micropip.install(["tomlkit", "click", "python-lcms2"])
sys.path[:0] = ["/checkout", "/harness"]
from svgwriter._internal._backend._canvaskit import load
await load(${JSON.stringify(canvaskit)})
import json
import cases
json.dumps([cases.results(), cases.raster_results(), cases.timings()])
`);
const [geometry, raster, timing] = JSON.parse(results);
console.log(MARK + geometry);
console.log(RASTER_MARK + raster);
console.log(TIMING_MARK + timing);
