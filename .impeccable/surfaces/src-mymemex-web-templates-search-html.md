---
version: 1
slug: "src-mymemex-web-templates-search-html"
primary_target: "src/mymemex/web/templates/search.html"
related_targets: ["src/mymemex/web/templates","website/src/pages/index.astro"]
---

# Surface brief: MyMemex unified redesign (first surface: app search and home)

**Scope:** full redesign of the app UI (src/mymemex/web) and the marketing site (website/) in one shared visual world. The first surface is the app's search-first home (search plus results). The document detail page, documents list, admin pages and marketing site follow in the same world.

**Mode:** Operate for the app; Persuade for the marketing site, which uses the same world with larger display scale.

**Audience and job:** a self-hosting individual whose most frequent job is finding a specific document or fact (PRODUCT.md Users).

**Priority from the critique:** find and understand documents first (A28, A13, A25). Demo first impression, reliability and phone fixes follow.

**Constraints:**
- Keep light and dark themes.
- Keep the Memex origin story on the marketing site.
- The current logo mark and gradients are not kept.
- A CSS build step is allowed; the app stays Jinja + Alpine.
- German content (long compounds) must wrap.
- Phone use is primary.
- UI strings stay extractable for translation.

**Open decisions:**
- The final pictogram set and its category mapping, which must match the extractor's categories.
- Whether to self-host the Barlow font files (needed for air-gapped installs).
- Whether to replace the logo mark with an archive-box pictogram.

## Direction contract

**THESIS:** MyMemex is a signage system for your paperwork. Every document category is a pictogram drawn on one strict construction grid in one program colour, so you can find documents by recognising them, the way you find a gate at an airport. It refuses the category default of a grey admin table with one blue accent, and the dark neon AI-landing look.

**OWN-WORLD:**
- **Shell:** program-blue #14213d rail on a cool white #f3f5f4 ground. In dark mode the ground becomes a deep ink and the rail stays blue.
- **Category colours:** sky #3d8fd6, green #3f9e68, orange #ef8a2b, silver #9aa5ab, violet #7a5fb0, and ink for tax. Red is reserved for errors and stamps.
- **Type:** Barlow for text and Barlow Condensed in caps for section heads. Both descend from DIN 1451 signage lettering. Tabular figures throughout.
- **Components:** square pictogram tiles, hairline rules, and no cards or shadows in lists. Hierarchy comes from type scale and weight only (raise from variable-font-specimen).
- **Destructive actions:** set apart with clear space, outlined until focused (raise from digital-design-canon-dark-first-developer-console).
- **States:** shown as stamps. Nothing silently disappears (raise from vernacular-ephemera-jet-age-ticket-wallet).

**STORY:** The visitor sees their archive as recognisable kinds of paperwork, types what they remember, and reads the answer in the result row itself: sender, document date, amount, due date. They open the document only to verify. Each row carries the same fixed details: pictogram, title, sender, document date, and one line of extracted facts (raise from pop-culture-shelf-character-goods-catalog).

**FIRST VIEWPORT:**
- **Rail:** a 232px program-blue rail on the left with standard navigation (Search, Tags, Upload; Admin group; the documents list is the search page browsing with no query) and system status at the foot (local model, document count, queue).
- **Search box:** a 64px search box with a 2px ink border spans the main area. Below it, one line of syntax help, and `/` focuses search.
- **Filter column (248px):** category filters as pictogram plus count, each with a bar drawn to scale (raise from rw-manual-acetate-tab-board). Under them, a document-date strip that places each document as a dot at its true date in its category colour, with one click target per year and the selected year as a band (raise from notation-diagram-systems-labanotation).
- **Results:** rows ordered by document date. The primary action is the search button and each result title is a link.
- **Phone layout:** the rail becomes a top bar with a menu, the filters fold into a closed-by-default disclosure above the results (adaptation chosen over a modal sheet: Operate mode avoids modals, and the summary line names the active filter), and results become single-column rows.
- **Signature move:** the category pictogram system, used in results, filters, the detail header, and large on the marketing site.

**FORM:** list position 5 of 7 grounded directions (Otl Aicher / Ulm identity programs with DIN 1451 signage). seed:bca62ca36cd126ce

**FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
