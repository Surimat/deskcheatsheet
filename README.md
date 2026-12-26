# DeskCheatSheet

Autonomous English-language static website providing structured, copy-ready cheat sheets for **Excel Formulas**, **Windows 11 Fixes**, **Work AI Prompts**, and **Interactive Mini-Calculators**.

> **Secrets Inventory & Renewal Guide:** All 16 project secrets (GitHub Actions Secrets and Cloudflare Pages production), expiry dates, automated Telegram reminders, and the 2-minute renewal protocol for owners and AI agents are documented in [SECRETS_GUIDE.md](SECRETS_GUIDE.md) and [secrets_manifest.json](secrets_manifest.json). Never store real token values in the repository.

## Features

- **Zero-dependency Python static site generator (`build.py`)**: Uses only the Python 3.9+ standard library (no Hugo, Jekyll, or Node build pipeline required).
- **Markdown content (`content/`) + HTML templates (`templates/`) -> `dist/`**: Automatic TOC generation, responsive table wrappers, copy-to-clipboard code blocks, Schema.org `TechArticle` / `FAQPage` JSON-LD, `sitemap.xml`, `robots.txt`, and `search-index.json`.
- **Configurable Ad Slots (`ad_config.json`)**: `templates/base.html` includes `{{AD_SLOT_TOP}}` (under the page title) and `{{AD_SLOT_MIDDLE}}` (in the middle of each article), automatically populated from `ad_config.json`.
- **15 Structured Cheat Sheets**:
  - 5 Excel Formulas guides (`XLOOKUP`, `INDEX MATCH`, `SUMIFS/COUNTIFS`, `IF/IFS/AND/OR`, `Text Cleaning`)
  - 5 Windows 11 Troubleshooting guides (`Frozen Taskbar`, `Stuck Updates 0x8007000d`, `High RAM/CPU/Disk`, `Wi-Fi No Internet`, `No Sound`)
  - 5 Work AI Prompts guides (`Professional Emails`, `Meeting Notes`, `Excel & Data Analysis`, `SOPs & Project Plans`, `Research & PDF Summaries`)
- **2 Client-Side Interactive JS Calculators**:
  - **PC Power Consumption & Electricity Cost Calculator** (`/calculators/pc-power-calculator/`)
  - **Multi-Mode Percentage Calculator** (`/calculators/percentage-calculator/`)
- **AI Content & Pinterest Pin Pipeline (`generate_post.py`)**: Uses the Google Gemini Interactions API (`google-genai`, `gemini-helium`) to author new Markdown articles, rebuild `dist/`, and render 1000×1500 px PNG cheat-sheet pins via Pillow into `pins/`.

## Project Structure

```text
deskcheatsheet/
├── ad_config.json       # Top & middle ad slot HTML configuration
├── SECRETS_GUIDE.md     # Secrets inventory & AI renewal protocol (no secret values)
├── secrets_manifest.json # Machine-readable registry of secret expiry dates & metadata
├── build.py             # Pure Python static site generator
├── generate_post.py     # Gemini API article + 1000x1500 Pinterest PNG generator
├── requirements.txt     # Dependencies for generate_post.py
├── content/             # Markdown source articles by category
│   ├── excel/
│   ├── windows-11/
│   └── ai-prompts/
├── templates/           # Reusable HTML templates (base.html, calculators, pages)
├── static/              # CSS, JS, and SVG favicon (copied to dist/assets/)
├── pins/                # Generated 1000x1500 PNG Pinterest cheat-sheet cards
└── dist/                # Ready-to-deploy static site output
```

## Quick Start

### 1. Build the Static Site

```bash
python build.py
```

Preview locally:

```bash
python -m http.server 8080 --directory dist
```

### 2. Configure Ads

Edit `ad_config.json` and paste your AdSense / Ezoic / affiliate HTML snippet into `slots.AD_SLOT_TOP` and `slots.AD_SLOT_MIDDLE`, then run `python build.py`. Set `"enabled": false` to hide ad placeholders completely.

### 3. Generate a New Article + Pinterest Pin via Gemini API

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-gemini-api-key"

python generate_post.py \
  --category excel \
  --topic "Excel FILTER and SORTBY Dynamic Array Formulas"
```

Generate a 1000×1500 PNG Pinterest pin for any existing article without calling the API:

```bash
python generate_post.py --pin-only content/excel/excel-xlookup-cheat-sheet.md
```

## Deployment (Cloudflare Pages)

Deploy the `dist/` directory directly to Cloudflare Pages, or connect this GitHub repository with:
- **Build command:** `python3 build.py` (or leave empty to serve prebuilt `dist/`)
- **Build output directory:** `dist`
