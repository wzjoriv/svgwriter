"""
Constants for the export package's shared helpers: flattening, text, HTML and SVG.
"""

from __future__ import annotations

import re
from typing import Final

from ...model.units.lengths import Unit

__all__ = [
    "PHYSICAL_UNITS",
    "MODEL_ATTRIBUTE",
    "MODEL_HOOK",
    "MODEL_SCRIPT",
    "MODEL_SLOT",
    "QUOTE_RE",
    "BODY_SIZE",
    "BULLET",
    "BULLET_RE",
    "GZIP_MAGIC",
    "HEADING_RE",
    "HEADING_SIZES",
    "INDENT_PER_LEVEL",
    "INLINE_SPAN_RE",
    "INLINE_RE",
    "LINE_HEIGHT",
    "MARGIN",
    "NODE_TOLERANCE",
    "NUMBERED_RE",
    "PAGE",
    "SANS",
    "SCRIPT",
    "SPRITE_ID",
    "SPRITE_ID_RE",
    "SPRITE_PARTS",
    "ID_ATTRIBUTE_RE",
    "SERIALIZE_OPTIONS",
    "SVG_READ_OPTIONS",
    "GEO_MODULE",
    "CNC_MODULE",
    "CNC_READ_MODULE",
    "DXF_READ_MODULE",
    "DXF_WRITE_MODULE",
    "FCM_MODULE",
    "FCM_READ_MODULE",
    "SPACES_PER_LEVEL",
    "SVG_RE",
    "XML_TAG_RE",
]

SERIALIZE_OPTIONS: Final = ("options", "vecscript.formats.io.options:SerializeOptions")
"""The write options of the SVG formats: a ready ``SerializeOptions`` or its fields."""
SVG_READ_OPTIONS: Final = ("strictness", "plain", "theme")
"""The read options of SVG, as :meth:`Document.from_string <vecscript.Document.from_string>` takes them."""
NODE_TOLERANCE: Final = 1e-3
"""Largest gap, in page units, between an outline's points and the rectangle, ellipse or diamond it is taken for."""
GEO_MODULE: Final = "vecscript.library.geo"
CNC_MODULE: Final = "vecscript.formats.export._plotter._cnc"
CNC_READ_MODULE: Final = "vecscript.formats.export._plotter._cnc_read"
DXF_READ_MODULE: Final = "vecscript.formats.export._plotter._dxf_read"
DXF_WRITE_MODULE: Final = "vecscript.formats.export._plotter._dxf_write"
FCM_MODULE: Final = "vecscript.formats.export._plotter._fcm"
FCM_READ_MODULE: Final = "vecscript.formats.export._plotter._fcm_read"

SVG_RE: Final = re.compile(r"<(/?)svg(?=[\s>/])[^>]*?(/?)>", re.I)
"""An ``<svg>`` start tag, end tag (group 1 ``/``) or empty tag (group 2 ``/``), for finding a whole inline SVG."""
PAGE: Final = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ margin: 0; background: {background}; display: flex; justify-content: center; align-items: center;
  min-height: 100vh; }}
svg {{ max-width: 100vw; max-height: 100vh; height: auto; }}
{css}
</style>
</head>
<body>
{svg}
{script}</body>
</html>
"""
SCRIPT: Final = """<script>
const vecscriptHandlers = {handlers};
for (const [id, events] of Object.entries(vecscriptHandlers)) {{
  const element = document.getElementById(id);
  if (!element) continue;
  element.style.cursor = "pointer";
  for (const [event, code] of Object.entries(events)) {{
    element.addEventListener(event, new Function("event", code));
  }}
}}
</script>
"""
GZIP_MAGIC: Final = b"\x1f\x8b"
BODY_SIZE: Final = 16.0
LINE_HEIGHT: Final = 1.4
MARGIN: Final = 10.0
HEADING_SIZES: Final = {1: 32.0, 2: 26.0, 3: 22.0, 4: 19.0, 5: 17.0, 6: 16.0}
BULLET: Final = "• "
SANS: Final = "sans-serif"
HEADING_RE: Final = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
BULLET_RE: Final = re.compile(r"^(\s*)[-*+]\s+(.*)$")
NUMBERED_RE: Final = re.compile(r"^(\s*)(\d+)[.)]\s+(.*)$")
INLINE_SPAN_RE: Final = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|(?<!!)\[([^\]]*)\]\([^)]*\)")
"""Bold spans (groups 1, 2) and links (group 3: the label) of a Markdown line."""
QUOTE_RE: Final = re.compile(r"^\s*>\s?(.*)$")
INLINE_RE: Final = re.compile(r"`([^`]*)`|\*([^*]+)\*|_([^_]+)_|!?\[([^\]]*)\]\([^)]*\)")
INDENT_PER_LEVEL: Final = 20.0
SPACES_PER_LEVEL: Final = 2

PHYSICAL_UNITS: Final = frozenset({Unit.MM, Unit.CM, Unit.IN, Unit.PT, Unit.PC})
"""Page size units that fix the printed size, so ``units_per_inch`` leaves them alone."""
SPRITE_ID: Final = "symbol-{}"
MODEL_HOOK: Final = "__vecscript_model3d__"
"""The method by which an element says it is written as a 3D model, and gives the model's data."""
MODEL_ATTRIBUTE: Final = "data-vecscript-model3d"
"""Marks, while a page is written, the drawing of each 3D model the page lets the reader turn (its number)."""
MODEL_SLOT: Final = "/*models*/null"
"""Where :data:`MODEL_SCRIPT` takes the models' data (a JSON list)."""
MODEL_SCRIPT: Final = """<script>
(() => {
const models = /*models*/null;
const SVG = "http://www.w3.org/2000/svg", XHTML = "http://www.w3.org/1999/xhtml";
const VERTEX = "attribute vec3 p;attribute vec3 n;attribute vec3 c;uniform mat4 mv;uniform mat4 pr;uniform mat3 nm;" +
  "varying vec3 vn;varying vec3 vc;void main(){gl_Position=pr*mv*vec4(p,1.0);vn=nm*n;vc=c;}";
const FRAGMENT = "precision mediump float;varying vec3 vn;varying vec3 vc;uniform vec3 l;uniform float a;" +
  "uniform float u;uniform float o;void main(){vec3 m=normalize(vn);if(!gl_FrontFacing)m=-m;" +
  "float k=u>0.5?1.0:a+(1.0-a)*clamp(dot(m,l),0.0,1.0);gl_FragColor=vec4(vc*k,o);}";
const srgb = x => x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(x, 1 / 2.4) - 0.055;
const sub = (x, y) => [x[0] - y[0], x[1] - y[1], x[2] - y[2]];
const dot = (x, y) => x[0] * y[0] + x[1] * y[1] + x[2] * y[2];
const cross = (x, y) => [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]];
const unit = x => { const s = Math.hypot(...x) || 1; return [x[0] / s, x[1] / s, x[2] / s]; };
function times(x, y) {
  const out = new Float32Array(16);
  for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
    let s = 0;
    for (let k = 0; k < 4; k++) s += x[k * 4 + j] * y[i * 4 + k];
    out[i * 4 + j] = s;
  }
  return out;
}
function lookAt(eye, target, up) {
  const z = unit(sub(eye, target)), x = unit(cross(up, z)), y = cross(z, x);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0,
    -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]);
}
function projection(view, aspect, distance) {
  const near = view.near, far = view.far;
  if (view.fov === null) {
    const h = view.ortho * distance / view.distance / 2, w = h * aspect;
    return new Float32Array([1 / w, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, -2 / (far - near), 0, 0, 0, -(far + near) / (far - near), 1]);
  }
  const f = 1 / Math.tan(view.fov * Math.PI / 360);
  return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0,
    2 * far * near / (near - far), 0]);
}
function normalMatrix(m) {
  const c0 = [m[0], m[1], m[2]], c1 = [m[4], m[5], m[6]], c2 = [m[8], m[9], m[10]];
  const s = Math.sign(dot(c0, cross(c1, c2))) || 1;
  return new Float32Array([...cross(c1, c2), ...cross(c2, c0), ...cross(c0, c1)].map(v => v * s));
}
const mirrored = m => dot([m[0], m[1], m[2]], cross([m[4], m[5], m[6]], [m[8], m[9], m[10]])) < 0;
function readGlb(bytes) {
  const data = new DataView(bytes.buffer);
  let at = 12, doc = null, bin = null;
  while (at + 8 <= bytes.length) {
    const size = data.getUint32(at, true), kind = data.getUint32(at + 4, true);
    const chunk = bytes.subarray(at + 8, at + 8 + size);
    if (kind === 0x4E4F534A) doc = JSON.parse(new TextDecoder().decode(chunk));
    else if (kind === 0x004E4942) bin = chunk;
    at += 8 + size;
  }
  const values = index => {
    const accessor = doc.accessors[index], view = doc.bufferViews[accessor.bufferView];
    const Kind = {5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array}[accessor.componentType];
    const width = {SCALAR: 1, VEC3: 3, VEC4: 4}[accessor.type];
    const start = bin.byteOffset + (view.byteOffset || 0) + (accessor.byteOffset || 0);
    return new Kind(bin.buffer.slice(start, start + accessor.count * width * Kind.BYTES_PER_ELEMENT));
  };
  const parts = [];
  const visit = (index, parent) => {
    const node = doc.nodes[index];
    const matrix = node.matrix ? times(parent, new Float32Array(node.matrix)) : parent;
    for (const primitive of node.mesh === undefined ? [] : doc.meshes[node.mesh].primitives) {
      const material = doc.materials ? doc.materials[primitive.material] || {} : {};
      const pbr = material.pbrMetallicRoughness || {}, base = pbr.baseColorFactor || [1, 1, 1, 1];
      const saved = ((material.extras || {}).vecscript || {}).state || {};
      const points = values(primitive.attributes.POSITION);
      const normals = primitive.attributes.NORMAL === undefined ? null : values(primitive.attributes.NORMAL);
      const colors = primitive.attributes.COLOR_0 === undefined ? null : values(primitive.attributes.COLOR_0);
      const corners = primitive.indices === undefined ? points.map((_, i) => i).slice(0, points.length / 3) : values(primitive.indices);
      const p = new Float32Array(corners.length * 3), n = new Float32Array(corners.length * 3), c = new Float32Array(corners.length * 3);
      const order = mirrored(matrix) ? [0, 2, 1] : [0, 1, 2], turn = normalMatrix(matrix);
      for (let t = 0; t < corners.length; t += 3) {
        const q = order.map(k => {
          const i = corners[t + k], x = [points[3 * i], points[3 * i + 1], points[3 * i + 2]];
          return [0, 1, 2].map(r => matrix[r] * x[0] + matrix[4 + r] * x[1] + matrix[8 + r] * x[2] + matrix[12 + r]);
        });
        const flat = unit(cross(sub(q[1], q[0]), sub(q[2], q[0])));
        for (let k = 0; k < 3; k++) {
          const i = corners[t + order[k]], at = 3 * (t + k);
          let m = flat;
          if (normals) {
            const v = [normals[3 * i], normals[3 * i + 1], normals[3 * i + 2]];
            m = unit([0, 1, 2].map(r => turn[r] * v[0] + turn[3 + r] * v[1] + turn[6 + r] * v[2]));
          }
          for (let r = 0; r < 3; r++) {
            p[at + r] = q[k][r];
            n[at + r] = m[r];
            c[at + r] = srgb(base[r] * (colors ? colors[3 * i + r] : 1));
          }
        }
      }
      parts.push({p, n, c, opacity: base[3], unlit: !!(material.extensions || {}).KHR_materials_unlit,
        ambient: saved.ambient === undefined ? 1 : saved.ambient, twoSided: !!material.doubleSided});
    }
    for (const child of node.children || []) visit(child, matrix);
  };
  const identity = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  for (const root of doc.scenes[doc.scene || 0].nodes) visit(root, identity);
  return parts;
}
function show(drawing, model) {
  const room = document.createElementNS(SVG, "foreignObject");
  room.setAttribute("width", model.size[0]);
  room.setAttribute("height", model.size[1]);
  const canvas = document.createElementNS(XHTML, "canvas");
  canvas.setAttribute("style", "width:100%;height:100%;display:block;touch-action:none;cursor:grab");
  canvas.setAttribute("aria-label", "3D model; drag to turn it, scroll to zoom");
  room.appendChild(canvas);
  const gl = canvas.getContext("webgl", {alpha: true, antialias: true, premultipliedAlpha: false});
  if (!gl) return;
  const parts = readGlb(Uint8Array.from(atob(model.glb), ch => ch.charCodeAt(0)));
  const shader = (kind, text) => { const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s); return s; };
  const program = gl.createProgram();
  gl.attachShader(program, shader(gl.VERTEX_SHADER, VERTEX));
  gl.attachShader(program, shader(gl.FRAGMENT_SHADER, FRAGMENT));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
  gl.useProgram(program);
  const slot = name => gl.getUniformLocation(program, name);
  const buffers = parts.map(part => ["p", "n", "c"].map(key => {
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, part[key], gl.STATIC_DRAW);
    return buffer;
  }));
  const target = model.target, up = unit(model.up), start = sub(model.eye, target);
  const view = {...model, distance: Math.hypot(...start)};
  const away = unit(sub(start, up.map(v => v * dot(start, up))));
  const side = cross(up, away);
  let turn = 0, rise = Math.asin(Math.max(-1, Math.min(1, dot(unit(start), up)))), distance = view.distance;
  const draw = () => {
    const scale = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.round(canvas.clientWidth * scale));
    canvas.height = Math.max(1, Math.round(canvas.clientHeight * scale));
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    const around = away.map((v, i) => Math.cos(turn) * v + Math.sin(turn) * side[i]);
    const eye = target.map((v, i) => v + distance * (Math.cos(rise) * around[i] + Math.sin(rise) * up[i]));
    const camera = lookAt(eye, target, up);
    const light = model.light ? unit([0, 1, 2].map(r => camera[r] * model.light[0] + camera[4 + r] * model.light[1] + camera[8 + r] * model.light[2])) : unit(model.key);
    gl.uniformMatrix4fv(slot("mv"), false, camera);
    gl.uniformMatrix4fv(slot("pr"), false, projection(view, canvas.width / canvas.height, distance));
    gl.uniformMatrix3fv(slot("nm"), false, normalMatrix(camera));
    gl.uniform3fv(slot("l"), light);
    gl.enable(gl.DEPTH_TEST);
    for (const pass of [false, true]) {
      parts.forEach((part, index) => {
        if ((part.opacity < 1) !== pass) return;
        if (part.twoSided) gl.disable(gl.CULL_FACE); else gl.enable(gl.CULL_FACE);
        if (pass) { gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false); }
        else { gl.disable(gl.BLEND); gl.depthMask(true); }
        ["p", "n", "c"].forEach((name, k) => {
          const where = gl.getAttribLocation(program, name);
          gl.bindBuffer(gl.ARRAY_BUFFER, buffers[index][k]);
          gl.enableVertexAttribArray(where);
          gl.vertexAttribPointer(where, 3, gl.FLOAT, false, 0, 0);
        });
        gl.uniform1f(slot("a"), part.ambient);
        gl.uniform1f(slot("u"), part.unlit ? 1 : 0);
        gl.uniform1f(slot("o"), part.opacity);
        gl.drawArrays(gl.TRIANGLES, 0, part.p.length / 3);
      });
    }
    gl.depthMask(true);
  };
  let held = null;
  canvas.addEventListener("pointerdown", event => { held = [event.clientX, event.clientY]; canvas.setPointerCapture(event.pointerId); canvas.style.cursor = "grabbing"; });
  canvas.addEventListener("pointerup", () => { held = null; canvas.style.cursor = "grab"; });
  canvas.addEventListener("pointermove", event => {
    if (!held) return;
    turn -= (event.clientX - held[0]) * 0.01;
    rise = Math.max(-1.55, Math.min(1.55, rise + (event.clientY - held[1]) * 0.01));
    held = [event.clientX, event.clientY];
    requestAnimationFrame(draw);
  });
  canvas.addEventListener("wheel", event => {
    event.preventDefault();
    distance = Math.max(view.near * 2, Math.min(view.far / 2, distance * Math.exp(event.deltaY * 0.001)));
    requestAnimationFrame(draw);
  }, {passive: false});
  const shown = [...drawing.children].filter(child => !(child.tagName === "rect" && child === drawing.firstElementChild && model.backed));
  drawing.appendChild(room);
  draw();
  for (const child of shown) child.setAttribute("visibility", "hidden");
}
for (const drawing of document.querySelectorAll("[data-vecscript-model3d]")) {
  try { show(drawing, models[Number(drawing.getAttribute("data-vecscript-model3d"))]); } catch (error) { console.warn(error); }
}
})();
</script>
"""
SPRITE_ID_RE: Final = re.compile(r"symbol-\d+")
"""The symbol names a sprite makes up for documents without a root ``id``."""
XML_TAG_RE: Final = re.compile(
    r"""<!--.*?-->|<!\[CDATA\[.*?\]\]>|<[?!][^>]*>|<(/?)([\w:.-]+)(?:[^>"']|"[^"]*"|'[^']*')*?(/?)>""",
    re.DOTALL)
"""A comment, CDATA section, prolog item or tag: group 1 ``/`` closes, 2 the name, 3 ``/`` self-closes."""
SPRITE_PARTS: Final = frozenset({"symbol", "style", "defs", "title", "desc", "metadata"})
"""What an icon sprite's root holds: its symbols and what they share."""
ID_ATTRIBUTE_RE: Final = re.compile(r"\sid\s*=")
"""An ``id`` attribute in a tag's text."""
