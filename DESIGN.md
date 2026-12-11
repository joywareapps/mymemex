---
name: MyMemex
description: Your AI Document Memory, drawn as a signage system for personal paperwork.
colors:
  program-blue: "#14213d"
  program-blue-active: "#26396a"
  program-blue-rule: "#2a3a5e"
  rail-ink: "#eef1f6"
  rail-muted: "#a9b4c6"
  ground: "#f3f5f4"
  surface: "#ffffff"
  sunken: "#e3e8ec"
  ink: "#14213d"
  ink-2: "#33415a"
  muted: "#56636f"
  rule: "#d7dde1"
  rule-strong: "#14213d"
  link: "#22609e"
  mark: "#ffe0b8"
  danger: "#b3261e"
  focus: "#3d8fd6"
  cat-insurance: "#2f7fc7"
  cat-invoice: "#c8640f"
  cat-tax: "#14213d"
  cat-health: "#2f8a57"
  cat-contract: "#6b7780"
  cat-home: "#7357ad"
  cat-bank: "#217079"
  cat-vehicle: "#86650c"
  cat-work: "#4c5a78"
  ground-dark: "#0c1220"
  surface-dark: "#131b2c"
  sunken-dark: "#1b2538"
  ink-dark: "#e7ebf2"
  ink-2-dark: "#c4ccd8"
  muted-dark: "#9aa6b8"
  rule-dark: "#253049"
  rule-strong-dark: "#c9d2e0"
  link-dark: "#8cbcec"
  mark-dark: "rgba(239, 138, 43, .34)"
  danger-dark: "#f07a70"
  focus-dark: "#6aaef0"
  program-blue-rule-dark: "#24345a"
  cat-tax-dark: "#42588f"
typography:
  section-head:
    fontFamily: "Barlow Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.14em"
  wordmark:
    fontFamily: "Barlow Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.02em"
  headline:
    fontFamily: "Barlow Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "30px"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "0.01em"
  query:
    fontFamily: "Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "22px"
    fontWeight: 500
    fontFeature: "\"tnum\" 1"
  date-figure:
    fontFamily: "Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "22px"
    fontWeight: 600
    lineHeight: 1.2
    fontFeature: "\"tnum\" 1"
  title:
    fontFamily: "Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.25
  body:
    fontFamily: "Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"tnum\" 1"
  body-small:
    fontFamily: "Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"tnum\" 1"
  meta:
    fontFamily: "Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  stamp:
    fontFamily: "Barlow Condensed, Barlow, ui-sans-serif, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "0.12em"
rounded:
  none: "0px"
  dot: "50%"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  xxl: "48px"
  rail: "232px"
  filters: "248px"
components:
  searchbar:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.query}"
    rounded: "{rounded.none}"
    height: "64px"
    padding: "0 20px"
  searchbar-button:
    backgroundColor: "{colors.rule-strong}"
    textColor: "{colors.surface}"
    rounded: "{rounded.none}"
    padding: "0 30px"
  pictogram-tile:
    backgroundColor: "{colors.cat-insurance}"
    textColor: "{colors.surface}"
    rounded: "{rounded.none}"
    size: "28px"
  pictogram-tile-lg:
    backgroundColor: "{colors.cat-insurance}"
    textColor: "{colors.surface}"
    rounded: "{rounded.none}"
    size: "48px"
  result-row:
    textColor: "{colors.ink}"
    typography: "{typography.title}"
    padding: "18px 0"
  stamp:
    textColor: "{colors.danger}"
    typography: "{typography.stamp}"
    rounded: "{rounded.none}"
    padding: "2px 8px"
  stamp-wait:
    textColor: "{colors.muted}"
    typography: "{typography.stamp}"
    rounded: "{rounded.none}"
    padding: "2px 8px"
  rail:
    backgroundColor: "{colors.program-blue}"
    textColor: "{colors.rail-muted}"
    width: "{spacing.rail}"
  rail-link:
    textColor: "{colors.rail-muted}"
    padding: "9px 24px"
  rail-link-active:
    backgroundColor: "{colors.program-blue-active}"
    textColor: "{colors.surface}"
    padding: "9px 24px"
  pager-link:
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "6px 16px"
  syntax-chip:
    backgroundColor: "{colors.sunken}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "1px 6px"
  toast:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.ground}"
    rounded: "{rounded.none}"
    padding: "12px 16px"
  toast-error:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.surface}"
    rounded: "{rounded.none}"
    padding: "12px 16px"
---

# Design System: MyMemex

<!-- Recorded from the shipped build (src/mymemex/web/static/css/signage.css, templates/base.html, templates/search.html, templates/_pictograms.html, services/categories.py, web/formatting.py). The build wins over the direction contract where they differ. -->

## Overview

**Creative North Star: "The Signage Program for Paperwork"**

MyMemex treats a personal archive the way an Ulm-school identity program treats an airport: every kind of document is a pictogram on one strict 24-unit grid, filled in one program colour, so a person finds a document by recognising its kind before they read a word. A program-blue rail (#14213d) frames a cool white ground; inside it, hierarchy is carried by type size and weight in Barlow and Barlow Condensed (DIN 1451 lineage), separated by hairline rules. Nothing floats, nothing is rounded, nothing is boxed for decoration.

The answer lives in the row. Each result carries the same fixed details in the same places (pictogram, title, sender, one line of extracted facts, document date), and figures are printed the way the paper prints them (1.284,00 €, 12.02.2025) so the screen can be checked against the letter at a glance. System state is never implicit: processing, waiting and failure appear as stamps on the row, and a date that is not the document's own is shown weak and named for what it is.

The system rejects the grey admin table with one blue accent, and the dark neon AI-landing look. Dark mode turns the ground to deep ink while the rail stays program blue.

**Key Characteristics:**
- One program colour for the shell; colour elsewhere belongs to document categories, links, focus, highlight and errors.
- Square pictogram tiles on a 24-unit grid, white glyphs on category fills.
- Hairline rules between rows; no cards and no shadows in lists.
- Hierarchy from type scale and weight only; tabular figures throughout.
- States as stamps; German number and date formats.
- Phone-first adaptation: the rail becomes a 56px top bar, filters fold into a closed disclosure.

**Migration status (not part of the system).** The shell (base.html), the search page and the document detail page are migrated. The old documents list is folded into the search page: /ui/ redirects there, and browsing adds State and tag filters, date/added/title order and a Select mode for bulk Read again and Remove. The upload and tags pages, every admin page, the first-run setup and sign-in are migrated, and Tailwind's runtime CDN, the legacy style.css and the unused htmx script are gone: the app is on signage.css alone. The marketing site (website/, Astro) is migrated too, in Persuade mode: landing, Features and Roadmap on website/src/styles/site.css, which repeats these tokens (light, and dark by system preference) and self-hosts the same Barlow files. It adds a Persuade scale (display 44–72px, section heads 34–52px), a program-blue top bar and closing band, and the hero "journey" band (a sample scan, Read / Sorted / Filed stamps pressed once on load, the found result row). Its primary action is a real search box that submits to the live demo. Sample documents on the site use fictional senders and are labelled as samples.

**Settled decisions (2026-12-11).** The pictogram set is ten kinds: Insurance, Invoices & receipts, Tax, Health, Contracts, Home & utilities, Bank, Vehicle, Work, plus outlined Other; services/categories.py is the mapping of record, and the classifier/extractor prompts name `vehicle_document` / `vehicle`. Barlow and Barlow Condensed are self-hosted from static/fonts (css/fonts.css, SIL OFL 1.1 in static/fonts/OFL.txt); no font is fetched from a third party. The logo is the archive-box glyph `ui-docs` in a square tile (white on the rail, ink on light grounds; static/favicon.svg).

## Colors

A single deep program blue, a cool near-white ground, and a fixed category palette where each hue means one kind of document.

### Primary
- **Program Blue** (#14213d): the rail in both themes, the browser theme colour, the search button and 2px structural borders in light mode, and the ink colour of text. It is also the Tax category, because tax paperwork is the archive's own house colour.
- **Program Blue Active** (#26396a): the current rail item.
- **Rail Muted** (#a9b4c6, 7.3:1 on the rail): idle rail links and rail footer status.

### Category Program
White glyphs sit on each fill at 3:1 or better.
- **Insurance Sky** (#2f7fc7): shield.
- **Invoice Orange** (#c8640f): receipt.
- **Tax Ink** (#14213d, dark #42588f): civic building.
- **Health Green** (#2f8a57): cross.
- **Contract Slate** (#6b7780): page with folded corner.
- **Home Violet** (#7357ad): house.
- **Bank Teal** (#217079): card.
- **Vehicle Mustard** (#86650c): car, front view.
- **Work Slate Blue** (#4c5a78): briefcase.
- **Other** (transparent, outlined in muted): plain page; unclassified is not a category yet.

### Neutral
- **Cool Ground** (#f3f5f4; dark #0c1220): page background.
- **Surface** (#ffffff; dark #131b2c): the search field.
- **Sunken** (#e3e8ec; dark #1b2538): facet bar tracks and syntax chips.
- **Ink** (#14213d; dark #e7ebf2), **Ink 2** (#33415a; dark #c4ccd8), **Muted** (#56636f, 5.5:1 on ground; dark #9aa6b8): primary text, snippets, metadata.
- **Rule** (#d7dde1; dark #253049): 1px hairlines. **Rule Strong** (#14213d; dark #c9d2e0): 2px structural lines (search box, timeline baseline, pager links).

### Signals
- **Link** (#22609e, 5.9:1 on surface; dark #8cbcec): inline links that are not result titles.
- **Highlighter** (#ffe0b8; dark rgba(239, 138, 43, .34)): search-match marks, text selection, the demo strip.
- **Focus** (#3d8fd6; dark #6aaef0): focus outlines, caret, the selected-year band.
- **Stamp Red** (#b3261e; dark #f07a70): errors and failure stamps only.

### Named Rules
**The One Program Colour Rule.** The shell is program blue and nothing else; there are no gradients, and no second brand hue competes with it.

**The Category Is The Colour Rule.** A category hue appears only where it identifies that category: its pictogram tile, its facet bar, its timeline dot. Red is reserved for errors and stamps and is never a category.

**The Outlined Unclassified Rule.** A document without a known category gets the plain-page glyph in an outlined tile (2px muted inset), never a filled one.

## Typography

**Text Font:** Barlow (fallback ui-sans-serif, system-ui, sans-serif), weights 400 to 700. Plain, legible, and close to DIN 1451 road-sign lettering.
**Head Font:** Barlow Condensed (fallback Barlow), weights 600 and 700, used in caps for section heads, stamps and the wordmark.

**Data Font:** `--font-mono` (the platform monospace: ui-monospace, SF Mono, Menlo, Consolas) only for literal data the reader may type or compare character by character: file paths, cron expressions, server addresses, language codes, token prefixes. Never as a "technical" costume for labels or prose.

Tabular figures are on for the whole body (`font-variant-numeric: tabular-nums`), so amounts and dates align in rows. Amounts render as 1.284,00 € and dates as dd.mm.yyyy (web/formatting.py), matching German paper.

### Hierarchy
- **Headline** (Barlow Condensed 600, 30px, 1.15, 0.01em): empty-state headings.
- **Query** (Barlow 500, 22px; 18px on phones): the text typed in the search box.
- **Date Figure** (Barlow 600, 22px, 1.2): the document date at the right of each row; 500 in muted when the date is weak.
- **Title** (Barlow 600, 20px, 1.25; 18px on phones): result titles, hyphenated and wrapping for long German compounds.
- **Body** (Barlow 400, 16px, 1.5): rail links (500) and running text.
- **Body Small** (Barlow 400, 15px): sender line, facts line (amounts in 600), snippets, facets.
- **Meta** (Barlow 400, 14px): hints, sort control, counts, stamp notes.
- **Section Head** (Barlow Condensed 600, 13px, 0.14em, uppercase, muted): headings of real sections such as "Kind of document" and the result count; the rail's Admin group label uses the same voice at 12px.
- **Stamp** (Barlow Condensed 700, 12px, 0.12em, uppercase): state stamps.

### Named Rules
**The Weight Not Box Rule.** Rank is shown by size and weight; a heavier figure or a larger title does the work a box or a tint would do elsewhere.

**The Paper Format Rule.** Every amount and date is printed in the format on the document (1.284,00 €, 12.02.2025) with tabular figures.

## Layout

- **Shell:** a two-column grid, a 232px sticky full-height rail and a fluid main column (`minmax(0, 1fr)`). Main padding 32px 48px 64px; content capped at 1320px.
- **Search page:** a 248px filter column and a fluid results column with a 48px gutter; the search box and hint line span both.
- **Rhythm:** 4, 8, 16, 24, 32 and 48px carry most spacing; rows pad 18px vertically, facets 6px, section blocks are 32px apart.
- **Breakpoint:** at 899px and below the rail becomes a 56px sticky top bar with a 44px menu toggle whose body opens below it, page padding drops to 20px 16px 48px, the search box drops to 56px with an icon-only button, filters fold into a closed `<details>` disclosure whose summary names the active filter, and result rows become a 40px pictogram plus one text column with the date moved above the title.
- **Text safety:** titles, senders and snippets use `overflow-wrap: break-word` and `hyphens: auto`; labels and notes use `overflow-wrap: anywhere`.

## Elevation & Depth

Flat. There are no shadows in the system; depth comes from the dark rail against the light ground and from 1px and 2px rules. The only `box-shadow` uses are inset strokes that draw outlines (the unclassified pictogram, the hollow timeline dot, the selected-year band edges).

**Shadow Vocabulary:** none. Inset strokes only: `inset 0 0 0 2px var(--muted)` (unclassified tile), `inset 2px 0 0 var(--focus), inset -2px 0 0 var(--focus)` (selected-year band).

### Named Rules
**The Hairline Not Card Rule.** Lists are rows separated by a 1px rule; no row is a card, and nothing in a list casts a shadow.

## Shapes

Square corners everywhere (0px radius): tiles, search box, buttons, chips, stamps, pager links, toast. Circles exist only as data marks: the 7px timeline dots and the 8px status dot. Strokes come in two weights: 1px hairlines for separation, 2px for structure and state (search box, timeline baseline, pager links, stamps, error box). Pictograms are solid fills on a 24-unit viewBox, drawn to sit in a square tile.

### Named Rules
**The Square Corner Rule.** If it has corners, they are square; round shapes are reserved for dots that mark data or status.

## Components

### Search Box
The centrepiece: a 64px band with a 2px Rule Strong border on Surface. The input is Query type with 20px side padding; a mode select (Words, Words + meaning) sits behind a 1px rule; the submit button is a solid Rule Strong block (white text in light, ground-coloured text in dark), 600 18px, 0 30px. Focus draws a 2px focus outline 2px outside the whole box. Press scales the button to .97 over 120ms. On phones the box is 56px and the button shows the search glyph only. A muted 14px hint line under it shows syntax as Sunken chips (600 13px, 1px 6px). `/` focuses the field from anywhere, or opens search from other pages.

### Pictogram Tile
The signature: a square tile filled with the category colour and a white solid glyph. Sizes 28px (20px glyph) in facets, 48px (30px glyph) in result rows, 40px on phones, 64px (40px glyph) in empty states. Unclassified tiles are outlined. Glyph ids follow services/categories.py (`pg-shield`, `pg-bill`, `pg-tax`, `pg-health`, `pg-contract`, `pg-home`, `pg-bank`, `pg-work`, `pg-car`, `pg-doc`); UI glyphs (`ui-search`, `ui-docs`, `ui-tag`, `ui-upload`, `ui-x`) are drawn on the same grid. The archive tile (Rule Strong fill) appears only alone, in empty states and the drop zone, never repeated down a list, where it would read as Tax.

### Result Row
A three-column grid: 48px pictogram, fluid text, right-aligned date, 20px column gap, 18px vertical padding, a 1px rule below. Text column: Title link (the whole row is its hit area through a stretched `::after`), sender line with page info, a facts line of amounts and a reference separated by muted middots, and a two-line clamped snippet with Highlighter marks. The date column shows the Date Figure; when the date is not the document's own it turns weak (muted, 500) and names its source ("File date · no document date"). Hover underlines the title; keyboard focus outlines the entire row 4px out.

### Select Mode And Bulk Bar
Off by default; a "Select" text button beside the sort control turns it on. Each row gains a 20px checkbox (24px on phones) and the whole row becomes its tap target; only the title text still opens the document. A picked row takes focus at 8%. A sticky bar under the results head (below the 56px top bar on phones) holds "All on this page", the live count (which turns into progress, "Removing 3 of 12…", while a run is going), Read again, Remove… set apart by 24px, and Done. Remove… opens an inline confirm that names the count, says files on disk stay, turns solid red only on the confirming button and puts focus on Keep; Escape or Keep returns focus to Remove…. Results arrive as a toast after reload.

### State Facet
Shown under the categories only when something is not ready or a state is selected: Ready, Not ready yet (pending, processing, waiting for OCR or AI model) and Failed, each with a 14px mark echoing the stamp border (filled muted, outlined muted, outlined red) and a facet bar to scale.

### Stamp
A state label set like a rubber stamp: 2px border and text in Stamp Red, Stamp type, 2px 8px padding. The waiting variant ("Reading document…", "Waiting for AI model") uses muted. A failure stamp may carry a 14px muted note with the last error.

### Category Facet
A grid of tile, label and count, with a 4px bar under label and count drawn to scale in the category colour on a Sunken track. The current facet is weight 700 with an ink count; hover underlines the label.

### Document-Date Strip
A 64px plot above a 2px Rule Strong baseline: one 7px dot per document at its true date, in its category colour (hollow for unclassified), stacked in 8px rows. Each year with documents is one invisible click target; the selected year is a band of focus at 16% with 2px focus edges. Year labels are 12px muted, abbreviated to ’20 style when there are more than six years.

### Rail Navigation
Program-blue rail. The brand is a 36px white square holding the program-blue glyph plus the wordmark. Links are 16px 500 Rail Muted with 18px glyphs and 9px 24px padding; hover lifts to white on 6% white; the current page is Program Blue Active, white, 600. An "Admin" group label in condensed caps separates admin links. The foot shows status (green, amber or red 8px dot, document count, queue state, connected model) above a rule with the user and theme toggle (36px icon buttons).

### Page Head
Pages without a search bar open with an h1 in Barlow Condensed 600, 34px (30px on phones), 0.01em, optionally followed by a 15px muted meta line. Content pages sit in an 880px column.

### Drop Zone
A 2px dashed Rule Strong frame on Surface with the 64px archive tile holding the upload glyph, a 24px 600 title, a note naming the accepted types and a primary "Choose files" button. The whole window accepts drops: while a file is dragged the frame turns solid focus on a 10% focus tint and a fixed focus band at the foot says "Drop to add". Touch screens get a title without the word drop.

### Upload Row
40px outlined unclassified tile, file name (600) and size, and a state stamp: Waiting and Sending… in muted, Added in ink (the ok variant: Rule Strong border, ink text), Not added in red with the reason as a red note and Try again where it can help. Files upload as soon as they are added; leaving the page while some are still sending asks first.

### Tag Row
Hairline-separated rows under a 2px Rule Strong rule: the tag name (18px 600, a link to the library filtered to it), the document count over a 4px ink bar to scale (the facet device, in ink because tags are not categories), and a quiet 40px × button (44px on phones, red on hover) that opens the inline confirm ("Untag 3 documents? They stay in the archive." / Remove / Keep), focus on Keep and back to × on Escape.

### Admin Patterns
Admin pages sit in a 1100px column with a page head (actions on the right) and a one-paragraph lede that says what the page is for. **Tabs** are 16px words over a hairline with the current tab underlined 3px in Rule Strong, real tablists with arrow, Home and End keys; Settings tabs follow the URL hash so links can open a section. **Fields** are a 15px 600 label over a 44px input with a 2px Rule Strong border, square, with 14px muted help below; checkboxes are 20px ink boxes whose label carries a muted second line. Fields that cannot apply are disabled as a group with a note saying why. **Inline editors replace modal dialogs**: adding or changing an item opens a 2px framed form above the list, focuses its first field, and Escape or Cancel closes it. **Data tables** have condensed 12px caps headers over a 2px Rule Strong rule, hairline rows and middle-aligned cells; states are stamps (ok ink, waiting muted, failed red), raw values get plain words ("Move it into the archive folder", not move_to_archive), and on phones wide tables stack. **Removals** go through a quiet × that opens an inline confirm in the row, naming every consequence (a watch folder takes its routing rules with it), with focus on Keep and back on × afterwards. **Notices** are a framed strip with a stamp and a sentence (processing paused, no OCR language packs, a one-time token to copy). Results arrive as toasts, which screen readers hear: info politely, errors at once. Browser alert() and confirm() are not used.

### Pager, Toast, Error Box, Empty State
Pager links are 2px Rule Strong outlined blocks, 600 ink, 6px 16px, pressing to .97. The toast is a square Ink block bottom-right, 15px 500, 12px 16px; the error variant is Stamp Red with white text; it clears after 4 seconds or on click. The error box is a 2px Stamp Red frame (16px 20px) leading with a stamp. Empty states are a 60ch column with a 64px tile, a condensed 30px headline and linked next steps.

## Do's and Don'ts

### Do:
- **Do** give every document a pictogram tile from services/categories.py, filled with its `--cat-*` colour, and add new categories there and in _pictograms.html together.
- **Do** separate list rows with a 1px Rule (#d7dde1; dark #253049) and draw structural edges at 2px.
- **Do** print amounts as 1.284,00 € and dates as dd.mm.yyyy with tabular figures.
- **Do** show document states as stamps (2px border, Barlow Condensed 700 12px caps), red for failure and muted for waiting.
- **Do** mark a fallback date as weak and name where it came from.
- **Do** let long German compounds wrap with `hyphens: auto` and `overflow-wrap`.
- **Do** keep every press at `scale(.97)` over 120ms and colour changes at 150ms on `cubic-bezier(.23, 1, .32, 1)`, collapsing to 1ms under reduced motion.

### Don't:
- **Don't** round corners on tiles, fields, buttons, chips or stamps; circles are only for data and status dots.
- **Don't** put rows or lists in cards, and don't add shadows.
- **Don't** use a category colour for anything that is not that category, and don't use red for anything but errors and stamps.
- **Don't** fill the unclassified tile; it stays outlined.
- **Don't** add gradients or a second brand hue next to program blue.
- **Don't** use Barlow Condensed caps as a decorative label above headings; it names a real section, a stamp or the wordmark.
