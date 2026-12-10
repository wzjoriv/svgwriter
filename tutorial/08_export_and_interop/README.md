# Module 8: Export and interop

After this module you can:

- save to PNG, PDF, PowerPoint and other formats, at print sizes
- add formulas, diagrams, charts and maps
- build a slide deck

| # | Lesson | You will build |
|--:|---|---|
| 8.1 | [Formats](01_formats/) | One picture saved as PNG, PDF, EPS, TikZ, PowerPoint and DXF, and read back |
| 8.2 | [Print sizes and units](02_print_sizes/) | An A6 postcard in millimetres, printed at 300 dpi |
| 8.3 | [PowerPoint](03_powerpoint/) | A quarterly review deck with an editable equation |
| 8.4 | [Math and diagrams](04_math_and_diagrams/) | Formulas, a Mermaid flowchart and an Excalidraw sketch |
| 8.5 | [Charts and graphs](05_charts/) | A dashboard of native charts with a title and legend, a network graph, and a matplotlib figure |
| 8.6 | [Maps](06_maps/) | A map of a made-up island from GeoJSON |
| 8.7 | [Project: slide deck](07_project_slide_deck/) | A four-slide field trip talk as PowerPoint and PDF |

**Needs:** `pip install "pysvgwriter[office]"` for PowerPoint and `[math]` for formulas; matplotlib and networkx for the charts lesson. Lessons skip what is missing. Builds on the modules before it.

Next module: [9 Capstone](../09_capstone/).

Each lesson folder holds a script, a notebook of the same name and its sample files. Run a script from its folder, for example `python formats.py`.
