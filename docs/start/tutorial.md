# Tutorial

The [`tutorial/`](https://github.com/wzjoriv/svgwriter/tree/main/tutorial) folder is a course: nine modules,
from a first drawing to shapes, colour, images, text, layout, animation and export, then a capstone and an
optional advanced module. Each module ends in a small project that uses its skills together, and the
[short path](https://github.com/wzjoriv/svgwriter/tree/main/tutorial#short-path) picks ten lessons for people
in a hurry. Each lesson is a folder with a runnable script, a Jupyter notebook of the same name that shows every
result as a picture, and any sample files it opens. Run a script from its folder, for example
`cd tutorial/01_basics/01_first_drawing && python first_drawing.py`; it saves its pictures there.

Some lessons need an extra: `pip install "pysvgwriter[office]"` for PowerPoint, `[math]` for formulas,
`[widget]` for notebook controls and `[fonts]` for making fonts.

| # | Lesson | You will build |
|--:|---|---|
| **1** | **[Basics](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/01_basics/)** | |
| 1.1 | [Your first drawing](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/01_basics/01_first_drawing/) | A little house under a sunny sky |
| 1.2 | [Transforms](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/01_basics/02_transforms/) | A flower badge from one petal turned, mirrored and moved |
| 1.3 | [Alignment and points](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/01_basics/03_alignment/) | A product card whose tab, price tag and icon snap into place |
| 1.4 | [Project: name badge](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/01_basics/04_project_name_badge/) | A conference name badge |
| **2** | **[Shapes and paths](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/02_shapes_and_paths/)** | |
| 2.1 | [Paths](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/02_shapes_and_paths/01_paths/) | A trail map with an arrow, and a pie chart |
| 2.2 | [Measuring](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/02_shapes_and_paths/02_measuring/) | Kilometre markers along a trail, and campsites tested against a lake |
| 2.3 | [Booleans](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/02_shapes_and_paths/03_booleans/) | A flower sticker with a hole and a cut-out letter |
| 2.4 | [Project: icon set](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/02_shapes_and_paths/04_project_icon_set/) | Four matching map icons on one sheet |
| **3** | **[Colour and style](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/03_colour_and_style/)** | |
| 3.1 | [Paint](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/03_colour_and_style/01_paint/) | A sunset through a round window, with gradients, a pattern, a mask and a clip |
| 3.2 | [Colours](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/03_colour_and_style/02_colours/) | A palette card with tints, OKLCH blends and readable labels |
| 3.3 | [Themes](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/03_colour_and_style/03_themes/) | One diagram in every built-in theme |
| 3.4 | [Custom themes](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/03_colour_and_style/04_custom_themes/) | Your own brand theme, and one kept in a TOML file |
| 3.5 | [Project: themed card](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/03_colour_and_style/05_project_themed_card/) | A recipe card in three themes |
| **4** | **[Images and effects](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/)** | |
| 4.1 | [Pixels](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/01_pixels/) | A plasma picture beside shapes, cut, masked and tinted |
| 4.2 | [Photos](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/02_photos/) | A word filled with a city, a knockout poster, a duotone and a halftone |
| 4.3 | [Photo colours](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/03_photo_colours/) | An astronaut's portrait recoloured in OKLCH, then edited as colours: crops, masks, maths, compositing and a colour map |
| 4.4 | [Filters](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/04_filters/) | A button with a shadow and a glow on a paper texture |
| 4.5 | [Presets](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/05_presets/) | Sheets of ready-made patterns, gradients, filters and markers |
| 4.6 | [Effects](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/06_effects/) | Words that burn, smoke and snow, gooey blobs and an effect of your own |
| 4.7 | [Project: photo poster](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/04_images_and_effects/07_project_photo_poster/) | A travel poster of Mount Fuji |
| **5** | **[Text](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/05_text/)** | |
| 5.1 | [Typography](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/05_text/01_typography/) | A type specimen and lines in five languages |
| 5.2 | [Text blocks](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/05_text/02_text_blocks/) | A magazine page with wrapped columns and a quote |
| 5.3 | [Fonts and variable fonts](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/05_text/03_variable_fonts/) | A specimen of one font from thin to bold |
| 5.4 | [Project: book cover](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/05_text/04_project_book_cover/) | The front cover of a novel |
| **6** | **[Layout](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/06_layout/)** | |
| 6.1 | [Layout](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/06_layout/01_layout/) | A calculator that lays itself out |
| 6.2 | [Components](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/06_layout/02_components/) | A dial class saved and opened again as itself |
| 6.3 | [Shared definitions](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/06_layout/03_shared_definitions/) | A flowchart whose arrows and gradients are written once |
| 6.4 | [Project: dashboard card](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/06_layout/04_project_dashboard/) | A weather station dashboard card |
| **7** | **[Motion](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/07_motion/)** | |
| 7.1 | [Animation](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/07_motion/01_animation/) | An animated title card, as SVG and GIF |
| 7.2 | [Per-frame animations](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/07_motion/02_per_frame/) | Turning gears and a wobbling sign that play in a browser |
| 7.3 | [Scenes and video](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/07_motion/03_scenes/) | An orbiting planet and a growing bar chart, rendered to video |
| 7.4 | [Make a short explainer video](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/07_motion/04_explainer_video/) | A six-second video on the Pythagorean theorem, a cut of it and a thumbnail |
| 7.5 | [Project: animated title](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/07_motion/05_project_animated_title/) | The opening title of a video channel |
| **8** | **[Export and interop](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/)** | |
| 8.1 | [Formats](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/01_formats/) | One picture saved as PNG, PDF, EPS, TikZ, PowerPoint and DXF, and read back |
| 8.2 | [Print sizes and units](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/02_print_sizes/) | An A6 postcard in millimetres, printed at 300 dpi |
| 8.3 | [PowerPoint](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/03_powerpoint/) | A product launch deck with a drawn product shot and an editable equation |
| 8.4 | [Math and diagrams](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/04_math_and_diagrams/) | Formulas, a Mermaid flowchart and an Excalidraw sketch |
| 8.5 | [Charts and graphs](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/05_charts/) | A board with a matplotlib chart and a network graph, and a badge drawn on a plot |
| 8.6 | [Maps](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/06_maps/) | A map of a made-up island from GeoJSON |
| 8.7 | [Project: slide deck](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/08_export_and_interop/07_project_slide_deck/) | A six-slide trip talk with photos, a big number and a quote, as PowerPoint and PDF |
| **9** | **[Capstone](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/09_capstone/)** | |
| 9.1 | [Projects](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/09_capstone/01_projects/) | Social cards for a book club, from svgwriter new to build |
| 9.2 | [Logo](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/09_capstone/02_logo/) | An app logo in three versions, with PNGs, favicon and app icons |
| 9.3 | [Widgets and explore](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/09_capstone/03_widgets/) | A playing card with sliders and buttons, and an animated sweep |
| 9.4 | [Project: brand kit](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/09_capstone/04_project_brand_kit/) | A bakery's logo, palette, business card and banner from one hue |
| **10** | **[Advanced (optional)](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/10_advanced/)** | |
| 10.1 | [Batches](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/10_advanced/01_batches/) | A 20,000-point scatter plot and a field of 1,500 arrows |
| 10.2 | [Making fonts](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/10_advanced/02_making_fonts/) | A handwritten font and an icon font |
| 10.3 | [Path effects](https://github.com/wzjoriv/svgwriter/tree/main/tutorial/10_advanced/03_path_effects/) | A hand-drawn treasure map |
