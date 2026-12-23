// Runs cases.py in Pyodide under Node with CanvasKit loaded through svgwriter's own loader; prints JSON lines.
// Browser APIs Node lacks (WebCodecs, the clipboard) come from browser_fakes.mjs; OUTPUT-RESULTS names them.
// Usage: node [--experimental-wasm-jspi] run.mjs <node_modules with pyodide and canvaskit-wasm> <svgwriter checkout> [font files as JSON]
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import { install } from "./browser_fakes.mjs";

const [modules, checkout] = process.argv.slice(2, 4).map((part) => path.resolve(part));
const fontFiles = JSON.parse(process.argv[4] ?? "[]");
const here = path.dirname(fileURLToPath(import.meta.url));
const MARK = "PARITY-RESULTS ";
const RASTER_MARK = "RASTER-RESULTS ";
const TIMING_MARK = "TIMING-RESULTS ";
const OUTPUT_MARK = "OUTPUT-RESULTS ";

// CanvasKit's script takes its Node branch here, which reads files with require and __dirname.
globalThis.require = createRequire(path.join(modules, "package.json"));
globalThis.__dirname = path.join(modules, "canvaskit-wasm", "bin", "full");
const webFetch = globalThis.fetch;
globalThis.fetch = async (address, ...rest) => String(address).startsWith("file:")
    ? new Response(fs.readFileSync(fileURLToPath(String(address))))
    : webFetch(address, ...rest);

const standIns = install();
const { loadPyodide } = await import(pathToFileURL(path.join(modules, "pyodide", "pyodide.mjs")).href);
const pyodide = await loadPyodide();
const fontFolders = [...new Set(fontFiles.map((file) => path.dirname(file)))];
const fonts = fontFiles.map((file) => `/fonts${fontFolders.indexOf(path.dirname(file))}/${path.basename(file)}`);
const mounts = [[checkout, "/checkout"], [here, "/harness"], ...fontFolders.map((folder, index) => [folder, `/fonts${index}`])];
for (const [folder, mount] of mounts) {
    pyodide.FS.mkdir(mount);
    pyodide.FS.mount(pyodide.FS.filesystems.NODEFS, { root: folder }, mount);
}
await pyodide.loadPackage(["numpy", "micropip"], { messageCallback: () => {} });
const canvaskit = pathToFileURL(path.join(modules, "canvaskit-wasm", "bin", "full")).href + "/";
const results = await pyodide.runPythonAsync(`
import sys
import micropip
await micropip.install(["tomlkit", "click", "python-lcms2", "uharfbuzz", "fonttools"])
sys.path[:0] = ["/checkout", "/harness"]
from svgwriter._internal._backend._canvaskit import load
await load(${JSON.stringify(canvaskit)})
import json
import cases
import outputs
cases.register_fonts(${JSON.stringify(fonts)})
json.dumps([cases.results(), cases.raster_results(), cases.timings(), await outputs.results()])
`);
const [geometry, raster, timing, output] = JSON.parse(results);
console.log(MARK + geometry);
console.log(RASTER_MARK + raster);
console.log(TIMING_MARK + timing);
console.log(OUTPUT_MARK + JSON.stringify({ ...JSON.parse(output), standIns }));
