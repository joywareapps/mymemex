---
version: 1
slug: "website-src-pages-index-astro"
primary_target: "website/src/pages/index.astro"
related_targets: ["website/src/pages","website/src/layouts"]
---

# Surface brief: MyMemex marketing site (mymemex.app)

**Scope:** the Astro site in website/: landing, Features (absorbs the old Architecture page, which redirects), Roadmap. Same Signage world as the app (DESIGN.md), Persuade mode, larger display scale.

**Mode:** Persuade.

**Audience and job:** a technical person evaluating self-hosted document tools. They should believe it finds any paper in seconds and keeps everything on their own machine, then try it.

**Primary action:** search the live read-only demo (a working search box that submits to mymemex.app/ui/search). Second: install with Docker. The email signup and Turnstile are removed.

**Proof:** live-coded app pieces with synthetic German paperwork (labelled sample), the 13 MCP tools, local OCR and LLMs, the demo itself. No testimonials, metrics or press (PRODUCT.md Evidence).

**Constraints:** self-hosted Barlow; no Tailwind; no gradients or second brand hue; keep the Memex / Vannevar Bush story; light and dark follow the system; German compounds wrap; works on a phone.

## Direction contract

**THESIS:** The site shows MyMemex doing its one job: a paper letter goes in and comes out as an answer. It refuses the dark neon AI landing page and the centred headline over three feature cards.

**OWN-WORLD:** Program-blue #14213d top bar and closing band on the cool white #f3f5f4 ground. Barlow text, Barlow Condensed for display and caps section heads, tabular figures. Square pictogram tiles in category colours, hairline rules, 2px structural rules, stamps for states. No cards, shadows or rounded corners.

**STORY:** The visitor sees one health-insurance letter read, sorted and filed, then found by a search with its amount and date. They try the same search on the demo, see the ten kinds and the answer to an aggregate question, learn it runs locally, and install it.

**FIRST VIEWPORT:** Top bar with wordmark, Features, Roadmap, GitHub and "Try the demo". A 64–72px condensed headline over a two-line lede. Below, a full-width band between 2px rules: the scan on the left, READ / SORTED / FILED stamps in the middle, the result row on the right. Under the band, the demo search box (primary action) and "or install it with Docker".

**FORM:** list position 3 of 7 grounded structures (the document's journey from pile to answer). seed:bfcd88613853fa4e

**FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
