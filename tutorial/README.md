# vecscript course

Draw pictures, diagrams, animations, slides and fonts with plain Python, one small lesson at a time.

```console
$ pip install vecscript
```

The course has twelve modules, from a first drawing to 3D, interactivity, export and data graphics, and ends
with a capstone. Most modules end with a small project that puts their skills together. Some lessons need an extra: `pip install "vecscript[office]"` for
PowerPoint, `[math]` for formulas, `[3d]` for 3D, `[widget]` for notebook controls and `[fonts]` for making fonts.

**Start here: [1.1 Your first drawing](01_basics/01_first_drawing/).** Each lesson folder holds a script, a
notebook of the same name that shows every step as a picture, and an `assets/` folder for the photos and
sample files it opens. Run a script from its folder, for example
`cd tutorial/01_basics/01_first_drawing && python first_drawing.py`; it saves its pictures there.

## Short path

In a hurry? These ten lessons cover the essentials in about an hour:

1. [1.1 Your first drawing](01_basics/01_first_drawing/)
2. [1.4 Alignment and points](01_basics/04_alignment/)
3. [2.1 Paths](02_shapes_and_paths/01_paths/)
4. [3.1 Paint](03_color_and_style/01_paint/)
5. [3.4 Themes](03_color_and_style/04_themes/)
6. [4.5 Filters](04_images_and_effects/05_filters/)
7. [5.1 Typography](05_text/01_typography/)
8. [6.1 Layout](06_layout/01_layout/)
9. [7.1 Animation](07_motion/01_animation/)
10. [10.1 Formats](10_export_and_interop/01_formats/)

## All lessons

| # | Lesson | You will build |
|--:|---|---|
| **1** | **[Basics](01_basics/)** | |
| 1.1 | [Your first drawing](01_basics/01_first_drawing/) | A little house under a sunny sky |
| 1.2 | [Units](01_basics/02_units/) | A 10 cm ruler drawn in millimeters and a compass turned in fractions of a turn |
| 1.3 | [Transforms](01_basics/03_transforms/) | A potted flower from one petal turned, one leaf mirrored and a pot moved, and cards tilted in 3D |
| 1.4 | [Alignment and points](01_basics/04_alignment/) | A product card whose tab, price tag and icon snap into place |
| 1.5 | [Project: name badge](01_basics/05_project_name_badge/) | A conference name badge |
| **2** | **[Shapes and paths](02_shapes_and_paths/)** | |
| 2.1 | [Paths](02_shapes_and_paths/01_paths/) | A trail map with an arrow, and a pie chart |
| 2.2 | [Reuse](02_shapes_and_paths/02_reuse/) | Sparkles drawn once and copied, and a deep-space picture of nebulae, stars and galaxies |
| 2.3 | [Measuring](02_shapes_and_paths/03_measuring/) | Kilometer markers along a trail, and campsites tested against a lake |
| 2.4 | [Booleans](02_shapes_and_paths/04_booleans/) | A flower sticker with a hole and a cut-out letter |
| 2.5 | [Path effects](02_shapes_and_paths/05_path_effects/) | A hand-drawn treasure map |
| 2.6 | [Project: icon set](02_shapes_and_paths/06_project_icon_set/) | Four matching map icons on one sheet |
| **3** | **[Color and style](03_color_and_style/)** | |
| 3.1 | [Paint](03_color_and_style/01_paint/) | A sunset through a round window, with gradients, a pattern, a mask and a clip |
| 3.2 | [Colors](03_color_and_style/02_colors/) | A palette card with tints, OKLCH blends and readable labels |
| 3.3 | [Color spaces and profiles](03_color_and_style/03_color_spaces/) | A gamut card: a wide-gamut green brought into sRGB, screen colors beside press ink, and a color space of your own |
| 3.4 | [Themes](03_color_and_style/04_themes/) | One diagram in every built-in theme |
| 3.5 | [Custom themes](03_color_and_style/05_custom_themes/) | Your own brand theme with nested roles, and one kept in a TOML file |
| 3.6 | [Project: themed card](03_color_and_style/06_project_themed_card/) | A recipe card in three themes |
| **4** | **[Images and effects](04_images_and_effects/)** | |
| 4.1 | [Pixels](04_images_and_effects/01_pixels/) | A plasma picture beside shapes, cut, masked and tinted |
| 4.2 | [Photos](04_images_and_effects/02_photos/) | A word filled with a city, a knockout poster, a duotone and a halftone |
| 4.3 | [Photo colors](04_images_and_effects/03_photo_colors/) | An astronaut's portrait recolored in OKLCH: gray, bolder, softer, hue-turned and one color kept |
| 4.4 | [Photo editing](04_images_and_effects/04_photo_editing/) | The same portrait edited as an array of colors: a crop and mask, a wash and a color map |
| 4.5 | [Filters](04_images_and_effects/05_filters/) | A button with a shadow and a glow on a paper texture |
| 4.6 | [Presets](04_images_and_effects/06_presets/) | Sheets of ready-made patterns, gradients, filters and markers |
| 4.7 | [Effects](04_images_and_effects/07_effects/) | Words that burn, smoke and snow, gooey blobs and an effect of your own |
| 4.8 | [Project: photo poster](04_images_and_effects/08_project_photo_poster/) | A travel poster of Mount Fuji |
| **5** | **[Text](05_text/)** | |
| 5.1 | [Typography](05_text/01_typography/) | A type specimen and lines in five languages |
| 5.2 | [Text blocks](05_text/02_text_blocks/) | A magazine page with wrapped columns and a quote |
| 5.3 | [Fonts and variable fonts](05_text/03_variable_fonts/) | A specimen of one font from thin to bold |
| 5.4 | [Making fonts](05_text/04_making_fonts/) | A handwritten font and an icon font |
| 5.5 | [Math](05_text/05_math/) | A card of famous formulas and a formula sheet whose equations stay text |
| 5.6 | [Project: book cover](05_text/06_project_book_cover/) | The front cover of a novel |
| **6** | **[Layout](06_layout/)** | |
| 6.1 | [Layout](06_layout/01_layout/) | A calculator that lays itself out |
| 6.2 | [Components](06_layout/02_components/) | A dial class saved and opened again as itself |
| 6.3 | [Shared definitions](06_layout/03_shared_definitions/) | A flowchart whose arrows and gradients are written once |
| 6.4 | [Connectors](06_layout/04_connectors/) | A process flowchart whose arrows follow its boxes |
| 6.5 | [Project: dashboard card](06_layout/05_project_dashboard/) | A weather station dashboard card |
| **7** | **[Motion](07_motion/)** | |
| 7.1 | [Animation](07_motion/01_animation/) | An animated title card, as SVG and GIF |
| 7.2 | [Per-frame animations](07_motion/02_per_frame/) | Turning gears and a wobbling sign that play in a browser |
| 7.3 | [Scenes and video](07_motion/03_scenes/) | An orbiting planet and a growing bar chart, rendered to video |
| 7.4 | [Make a short explainer video](07_motion/04_explainer_video/) | A 30-second video on where sine waves come from, a cut of it and a thumbnail |
| 7.5 | [Project: animated title](07_motion/05_project_animated_title/) | The opening title of a video channel |
| **8** | **[3D](08_3d/)** | |
| 8.1 | [Your first 3D scene](08_3d/01_first_scene/) | A still life of a table with a ball and a block, framed on a card |
| 8.2 | [Cameras, materials and labels](08_3d/02_cameras_and_labels/) | A tiny town through three cameras, and an isometric map with labels on its houses |
| 8.3 | [Layout in 3D](08_3d/03_layout_3d/) | A pile and a shelf of books, a 3D bar chart of a month of running and a hand of cards |
| 8.4 | [Project: podium](08_3d/04_project_podium/) | A science fair podium with medals and names, circled by the camera |
| **9** | **[Interactivity](09_interactivity/)** | |
| 9.1 | [Live preview](09_interactivity/01_live_preview/) | A badge shown step by step, side by side, mid-animation and tuned with sliders |
| 9.2 | [Events](09_interactivity/02_events/) | A control panel whose buttons switch a lamp on and off |
| 9.3 | [Widgets and explore](09_interactivity/03_widgets/) | A playing card with sliders and buttons, and an animated sweep |
| **10** | **[Export and interop](10_export_and_interop/)** | |
| 10.1 | [Formats](10_export_and_interop/01_formats/) | One picture saved as PNG, PDF, EPS, TikZ, PowerPoint and DXF, and read back |
| 10.2 | [Print sizes and units](10_export_and_interop/02_print_sizes/) | An A6 postcard in millimeters, printed at 300 dpi |
| 10.3 | [PowerPoint](10_export_and_interop/03_powerpoint/) | A quarterly review deck with an editable equation |
| 10.4 | [Import](10_export_and_interop/04_import/) | A café sign made in Inkscape, edited by its names, with a pasted icon, printed to PDF and read back |
| 10.5 | [Batches](10_export_and_interop/05_batches/) | A 20,000-point scatter plot and a field of 1,500 arrows |
| 10.6 | [Project: slide deck](10_export_and_interop/06_project_slide_deck/) | A six-slide trip talk with photos, a big number and a quote, as PowerPoint and PDF |
| **11** | **[Data graphics](11_data_graphics/)** | |
| 11.1 | [Diagrams and graphs](11_data_graphics/01_diagrams/) | A Mermaid flowchart, an Excalidraw sketch and a network graph |
| 11.2 | [Charts](11_data_graphics/02_charts/) | A dashboard of native charts with a title and legend, and a matplotlib figure |
| 11.3 | [Maps](11_data_graphics/03_maps/) | A map of a made-up island from GeoJSON |
| **12** | **[Capstone](12_capstone/)** | |
| 12.1 | [Project files](12_capstone/01_project_files/) | Social cards for a book club, from vecscript new to build |
| 12.2 | [Logo](12_capstone/02_logo/) | An app logo in three versions, with PNGs, favicon and app icons |
| 12.3 | [A brand from one hue](12_capstone/03_one_hue/) | A bakery's theme worked out from one hue, with its logo, business card and banner |
| 12.4 | [Project: launch kit](12_capstone/04_project_launch_kit/) | An app's whole launch from one hue: logo, icons, store screenshots, landing page, 3D hero, beta charts, promo video, pitch deck and press sheet, in one build |
