# Live preview assets

The files here make the page that `svgwriter show` and `svgwriter project` serve. They are written to be edited by
hand. When loaded (`svgwriter/tools/_assets.py`), comments and layout are removed and each file is read once, so
the served page stays small. Edit freely: indent, add comments, put one rule or statement per line.

| File | What it is | Places filled in |
| --- | --- | --- |
| `page.html` | The page: top bar, drawing, status, error text, controls panel | `{{ title }}`, `{{ style }}`, `{{ script }}`, `{{ layout }}`, `{{ fit }}`, `{{ backdrop }}`, `{{ backdrop_style }}`, `{{ build_hidden }}`, `{{ panel_hidden }}`, `{{ state }}` |
| `page.css` | Colors, layout and the controls' look; put in `{{ style }}` | none |
| `page.js` | Draws the views, shows the controls of the selected tab, sends their values, exports, follows file changes; put in `{{ script }}` | none |

A place is written `{{ name }}` and is replaced by `render_page` in `svgwriter/tools/_live/_page.py` (called from
`tools/show/_server.py` and `tools/project/_server.py`). A name with no value is an error. What each place means is
listed at the top of `page.html`.

Every tab (view) in the page state may carry its own controls (`form`, `readouts`, `error`): `page.js` keeps one
group of controls per tab, shows the selected tab's group and posts a group's values to `/values?view=<tab name>`,
which redraws that tab alone.

`svgwriter preview` serves the page before the project is first drawn: its state then says `loading` and lists no
tab, and `page.js` fetches `/state` once `/version` moves. The canvas carries `aria-busy="true"` while what it shows is
not the latest drawing (loading, or a control moved and its drawing has not come back), so assistive technology and
browser tests can wait for the drawing itself instead of a fixed time.

Two more style sheets live next to other tools and follow the same rules:

| File | Where it is used |
| --- | --- |
| `svgwriter/tools/project/assets/gallery.css` | The picture gallery shown in notebooks (`project/_gallery.py`) |
| `svgwriter/tools/widgets/assets/drawing.css` | A drawing inside the notebook widget (`widgets/_ipywidgets.py`) |

Notes for editing:

- Ids that start with `svgwriter-` link `page.html`, `page.css` and `page.js`; change them in all three.
- In `page.js` end every statement with a semicolon and keep comments on their own lines; only whole-line comments are
  removed.
- In `page.html` keep an attribute followed by a place on the same line (`id='x'{{ build_hidden }}`), since the
  places supply their own leading space.
