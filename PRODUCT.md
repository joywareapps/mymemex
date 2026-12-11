# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
The main user is **one technical person who self-hosts MyMemex** on their own server, NAS or desktop for a personal or family archive: bills, tax forms, payslips, contracts, insurance letters and medical paperwork. Their jobs:
- get paper and PDFs into the archive with as little effort as possible (watch folders, upload);
- find a specific document or fact later ("what did the insurer charge in 2024?");
- keep the archive organised (tags, routing rules);
- keep the system healthy (queue, logs, backup, LLM/OCR settings).

They often look things up on a phone, away from the server.

The **marketing site** (mymemex.app) serves people evaluating self-hosted document tools. It also links to a read-only live demo of the app.

## Product Purpose
MyMemex turns a personal document archive (PDFs, scans, images) into a searchable AI memory. It ingests files from watched folders, runs OCR, extracts text and structured data, tags and files documents automatically, and answers natural-language questions with citations. It does this in the web UI and through MCP for AI assistants. Success means the user trusts it as the one place their paperwork lives and finds anything in seconds.

## Positioning
Privacy-first and fully local: it can run air-gapped with local OCR (Tesseract) and local LLMs (Ollama, LM Studio), so documents never leave the user's machine. Cloud LLMs (OpenAI, Anthropic) are optional. It has first-class MCP integration, so assistants such as Claude Desktop can work with the archive directly. The name comes from Vannevar Bush's 1945 Memex vision.

## Operating Context
- The app is self-hosted via Docker or from source and served at `/ui/`.
- It ingests from watched inbox folders and can move or rename files into an archive by tag-based routing rules.
- Optional multi-user JWT login. Admin pages: settings, watch folders, routing rules, queue, logs, backup, MCP tokens, users.
- Demo mode (`DEMO_MODE=true`) runs a public, read-only instance.

## Capabilities and Constraints
- **App UI stack:** FastAPI with server-rendered Jinja templates, Tailwind (currently the runtime CDN), Alpine.js, and a small custom stylesheet (`src/mymemex/web/static/css/style.css`). There is no JS build step today.
- **Marketing site stack:** Astro, in `website/`.
- **Language:** the UI is in English and German is the dominant document language. Titles, filenames, tags and extracted text contain long German compound words and umlauts, and the UI must handle them without overflow.
- **Translation:** UI translation (German first) is planned. New UI copy should be easy to extract later; avoid baking strings into layout logic.
- **Mobile:** phone use is a primary scenario, not an afterthought.
- **Light and dark themes:** both exist today, with a manual toggle and a system default.
- **Licence:** AGPL v3, with a commercial licence available.

## Brand Commitments
- The name is "MyMemex" (camel case).
- The tagline in the README is "Your AI Document Memory" and the Memex / Vannevar Bush heritage is part of the story.
- The voice is plain and privacy-respecting, with no hype about cloud AI.
- Favicons are in `website/public/`.

## Evidence on Hand
- A live read-only demo at https://mymemex.app/ui/.
- Feature, architecture and roadmap pages in `website/src/pages/`.
- Test count and status in README.md and PROJECT_STATUS.md.
- There are no customer testimonials, usage metrics or press. Don't invent them.

## Product Principles
1. **Local and private by default.** Never imply data leaves the machine unless the user configured a cloud provider.
2. **Finding beats filing.** Search and retrieval are the core loop and must stay fast and calm.
3. **Built for real paperwork.** Long German names, messy scans, missing dates and thousands of documents are normal input.
4. **Operator clarity.** System state (queue, errors, settings) is explicit and recoverable, never hidden.
5. **Works on a phone.** Every core task can be done on a small screen.

## Accessibility & Inclusion
No formal standard has been set yet. Support keyboard use and dark mode, make the layout survive long German text, and plan for UI localisation.
