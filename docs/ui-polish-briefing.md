# MyMemex UI/UX Polish Briefing

_Review date: 2026-12-10 · Scope: `src/mymemex/web/` (Jinja templates, Tailwind CDN, Alpine.js, HTMX) · Read-only review_

Four parallel reviews, each using a different Emil Kowalski skill:

| Lens | Skill |
|---|---|
| Interaction polish | `emil:emil-design-eng` |
| Motion: add / remove | `emil:find-animation-opportunities` + `remove-animations` |
| Worst-case data | `emil:break-ui` |
| Mobile + load stability | `emil:mobile-native` + `emil:fix-layout-shift` |

All findings come from reading the code; nothing was rendered or measured on a device. A spot-check confirmed the P0 items marked ✔.

## Verdict

The colours, dark-mode palette and use of motion are mostly right. The app moves very little and leaves the search and list hot paths alone, which is correct for a working dashboard. What's missing is the **behaviour layer**:

- Nothing reacts to a press.
- No control shows a visible keyboard focus state.
- Modals open and close with a hard cut.
- The page flashes and jumps on load.
- Phones have no navigation and tables are clipped.

Several items are outright **bugs** rather than polish.

---

## P0: Broken (fix first)

| # | Issue | Where | Fix |
|---|---|---|---|
| 1 ✔ | **`x-cloak` has no CSS rule**, and most `x-show` overlays don't use it. Every modal, dropdown, toast, "Saving…" label and the login error box flashes visible until Alpine boots. | `static/css/style.css`; `base.html:85,150`; admin modals; `login.html:65,72` | Add `[x-cloak]{display:none!important}` and put `x-cloak` on every `x-show` element that starts hidden |
| 2 ✔ | **Admin menu never closes on an outside click.** `@click.outside` sits on `<body>`. | `base.html:51` | Move it, plus `@keydown.escape.window`, onto the dropdown wrapper (`base.html:77`) |
| 3 ✔ | **The backup toast never shows.** `$dispatch('toast')` has no listener, and the base toast never auto-dismisses. | `admin/backup.html:22`, `base.html:38` | `@toast.window="toast=$event.detail; setTimeout(()=>toast=null,4000)"` |
| 4 ✔ | **Tags containing `'` break the inline JS**, so remove and delete silently fail. | `document.html:135`, `tags.html:46` | Pass the value via `data-tag` / `$el.dataset.tag` or `{{ tag\|tojson }}` |
| 5 ✔ | **Tag URLs aren't encoded.** `Steuer & Finanzen` filters to nothing, and pagination drops the tag. | `tags.html:41`, `index.html:165,170` | `\|urlencode` |
| 6 | **Tables are clipped.** Wrappers are `overflow-hidden`, so Actions and Date can't be reached on narrow screens or with long paths. | `index.html:103` and all 8 admin tables | `overflow-x-auto overscroll-x-contain`; add `whitespace-nowrap` on the Status, Date and Actions cells |
| 7 | **Phones have no navigation.** Links are `hidden sm:flex`, and the fixed `w-64` search pushes Sign out off-screen. | `base.html:70,106` | Add a mobile menu (disclosure or bottom bar); search `w-full sm:w-64 min-w-0` |
| 8 ✔ | **The LM Studio provider can't be selected** in Settings. Commit a063293 added the provider but no option for it. | `admin/settings.html:189-193` | Add `<option value="lmstudio">` |
| 9 | **Filtered zero results show "No documents yet" plus an Upload CTA.** | `index.html:177-189` | Branch on the filters: "No documents match", a "Clear filters" link, and hide the CTA in demo mode |
| 10 | A search error renders **and** "No results found" renders below it. Upload shows `[object Object]` for a 422 and "Unexpected token" for a non-JSON 413. | `search.html:28`, `upload.html:40` | `{% elif query %}`; normalise `detail` arrays; wrap `json()` in try/catch |

## P1: Foundation (one change fixes many rows)

1. **Precompile Tailwind** with the standalone CLI (no Node needed) instead of `cdn.tailwindcss.com`. This removes the flash of unstyled content and full reflow on every page, and it is also the recommended practice for production. While doing it, enable `future.hoverOnlyWhenSupported` so taps don't leave a stuck hover state.
2. **Shared button classes** in `style.css`: `.btn`, `.btn-primary`, `.btn-secondary`, `.btn-danger` and `.btn-ghost`, each with size, `focus-visible` ring, `active:scale-[.97]`, disabled styles and `transition: background-color 150ms ease, transform 150ms var(--ease-out)`. This replaces 60+ hand-copied class strings. Today padding, danger styles (outline, solid or link) and durations all drift from page to page.
3. **Motion tokens and reduced motion:** `--ease-out: cubic-bezier(.23,1,.32,1)`. Add a `prefers-reduced-motion` block that keeps fades and drops transforms. Today nothing handles reduced motion.
4. **One modal pattern** for all 5 modals:
   - backdrop fades in over 200ms, with `opacity-0 scale-95` → `opacity-100 scale-100` and `var(--ease-out)`;
   - exit is faster, about 150ms;
   - the panel stays centred;
   - `@keydown.escape.window`, `@click.self` and `x-trap`;
   - `max-h-[90dvh] overflow-y-auto` so tall forms scroll on phones;
   - use it to replace every native `confirm()`/`alert()`, which ignore dark mode (`index.html:61-78`, `tags.html:46`, `queue.html`, `routing.html`, `users.html`, `watch_folders.html`, `mcp.html`).
5. **Self-host and pin scripts.** Alpine is `@3.x.x` behind a CDN redirect. HTMX loads with no `defer` in `<head>` but **no template uses `hx-*`**: remove it or defer it.

## P2: Interaction polish

| Before | After | Why |
|---|---|---|
| No `focus-visible` anywhere; `focus:outline-none` on the theme toggle and tag × | `focus-visible:ring-2 ring-blue-500 ring-offset-2 dark:ring-offset-gray-900` | Keyboard users can't tell which control is focused |
| Admin menu uses bare `x-transition` (scales from the centre); the Queue Pause menu has none | `.origin.top.left` / `.origin.top-right`, `opacity-0 scale-[.97]` → 1, 150ms `var(--ease-out)`; exit 100ms | Popovers should grow from their trigger |
| Toast runs Alpine `x-transition` **and** the `.toast-enter` keyframe; exit doesn't match; no dark styles | Keep only the transition: `opacity-0 -translate-y-2`, 200–300ms `var(--ease-out)`, leaving the same way; add `dark:` colours | Two enter animations fight, and a transition can be interrupted |
| Collapsible panels: the chevron rotates over 200ms while the content snaps | `x-collapse.duration.250ms`, or drop the chevron rotation | Both parts should move the same way |
| Bulk-action bar `x-show`+`x-transition` pushes the table about 50px | Reserve the slot (`invisible`) or use a fixed bottom bar; no transition | The row moves under the finger and the next tap lands on the wrong row |
| Edit-title pencil `opacity-0 group-hover:opacity-100` | Always visible on `hover:none`; add `focus-visible:opacity-100` | Touch and keyboard users can't reach it |
| Admin status badges use hard-coded light colours | Reuse the `.badge-*` classes (`style.css:46-55`), add `.badge-waiting_llm/_ocr`, and map raw enums to labels ("Waiting for AI") | They glare in dark mode, and users see "Waiting_llm" |
| Admin tables styled differently from the Documents table | Match `index.html:105-116` header styles | It looks like two apps |
| Empty state flashes before the fetch finishes (backup, mcp, users, logs) | A `loading` flag plus skeleton rows at real row height | "Nothing here" flashes, then the content pops in |
| Per-row actions use `confirm` → `fetch` → full reload; queue uses `alert()` | In-button spinner plus disabled state; toast for the result; fade the row out in place (150ms) | It feels faster without being faster |
| "Copy" token gives no feedback | Label → "Copied" for 1.5s with a blur/opacity crossfade | Silent copy invites repeated clicks |
| Rows open via `@click` on each `<td>` | Make the title an `<a>` with a stretched `after:inset-0` overlay | Keyboard and middle-click work |
| Icon buttons are 16–20px (reprocess, delete, tag ×, upload ×, Cancel/Retry) | `p-2` / ≥44px hit area | Easier to hit on touch screens |
| Upload: no per-file progress; `dragleave` flicker | XHR `upload.onprogress` → `scaleX` bar (`origin-left`, 150ms linear); drag counter | Long uploads look frozen |

## P3: Robustness with real data

- **Long titles and filenames** (German compounds, `_`-joined names):
  - list: `line-clamp-2` + `title`;
  - detail h1: `min-w-0 break-words hyphens-auto` with `lang="{{ doc.language }}"`, because `<html lang="en">` is hard-coded and hyphenation needs the right language;
  - button groups: `shrink-0`;
  - paths: middle-truncate, or end-truncate with `title` as the cheap fallback.
  - Where: `index.html:127,129`, `document.html:9,34,56`, `search.html:42,66`, `tags.html:39`, `upload.html:74,96`, `logs.html:90,149`, `watch_folders.html:143`, `routing.html:149`, `backup.html:76`.
- **Error text:** add `break-words whitespace-pre-wrap max-h-48 overflow-auto` (`document.html:252`, `search.html:28`).
- **Numbers:** use `"{:,}".format` / `toLocaleString`, add `tabular-nums` on counters, pluralise "1 entries", show the total on single-page lists, and use a byte-unit formatter instead of "0.0 MB".
- **Dates:** use one formatter (the server returns sliced UTC dates while admin uses local time), and guard against "Invalid Date".
- **Thousands of chunks** render unpaginated (`document.html:233`): collapse them behind "Show all N chunks".

## P4: Mobile-native finish

- Make inputs 16px under `pointer:coarse` to stop iOS zooming in. Almost every field is `text-sm`.
- Add `theme-color` meta per colour scheme plus `color-scheme: light dark`, and add `dark:bg-gray-900` on `<html>`. This fixes the light status bar, scrollbars and rubber-band area in dark mode.
- Add an inline critical `<style>` for the html background before any script, and remove the `body` `transition-colors`. This stops the light→dark fade on every navigation.
- Add `-webkit-tap-highlight-color: transparent` and `touch-action: manipulation`.
- Add `scrollbar-gutter: stable`.
- Make toolbars wrap or scroll: queue header `flex-wrap`, settings tabs `overflow-x-auto`.
- Server-render the title in `document.html:35` (`x-text` leaves it empty at first, so the page jumps about 32px) and the settings tab bar.
- Give page images a fixed box so the Prev/Next buttons don't move.
- PDF iframe: use `80svh` and add an "Open PDF" link on touch devices, because iOS renders only the first page in an iframe.
- Login: `autocapitalize="none" autocorrect="off" enterkeyhint="go"`.

## Deliberately **not** animating

- Search results and the document list: no entrance fade or stagger, because they're read constantly.
- The header search box and inline title edit: keyboard-driven, so they stay instant.
- Queue and log rows and status badges: functional data, so no pulses or flashes.
- Settings and log tab switches: instant.
- Blanket `transition-colors duration-200` on big containers (`body`, cards, `tbody`): remove it, because it makes the theme toggle crossfade unevenly. Keep it on links and buttons.

---

## Suggested rollout

1. **PR 1 – Bugs (P0 1–5, 8–10):** small and safe, about an hour.
2. **PR 2 – Foundation:** precompiled Tailwind, `.btn` classes, motion tokens, reduced motion, `x-cloak` everywhere, pinned scripts.
3. **PR 3 – Mobile:** nav menu, table overflow, 16px inputs, modal max-height, touch targets, theme-color.
4. **PR 4 – Modal/feedback system:** a shared modal that replaces `confirm`/`alert`, toasts, in-button spinners, loading skeletons.
5. **PR 5 – Data robustness (P3)** and the remaining polish rows.

After PRs 2 and 3, check the result in a real browser and on a phone. Timing and feel can't be judged from code.
