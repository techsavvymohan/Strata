<div align="center">

<img src="assets/strata-cover.jpg" alt="Strata — Open-Source B2B Lead Discovery & Email Intelligence" width="100%" />

<br /><br />

# Strata

### Open-Source B2B Lead Discovery, Revenue-Gap Auditor & Email Intelligence

Self-hosted, zero-cost lead intelligence powered by **13 free open-data sources**, an optional **Blood Browser v0.1.8** JS engine, honest email validation, and actionable outreach scoring — with **zero API keys required**.

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-0b6ef3?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![API Cost $0](https://img.shields.io/badge/API%20Cost-%240%20Forever-0c9467?style=flat-square)](https://github.com/techsavvymohan/Strata)
[![Open Sources](https://img.shields.io/badge/Sources-13%20Open%20Adapters-0ea5a4?style=flat-square)](#open-data-sources)
[![Markets](https://img.shields.io/badge/Markets-31%20Countries%20%2B%20GLOBAL-4f46e5?style=flat-square)](#supported-markets)
[![Tests](https://img.shields.io/badge/Tests-60%20Passing-10b981?style=flat-square&logo=pytest&logoColor=white)](#testing)
[![Blood Browser](https://img.shields.io/badge/JS%20Engine-Blood%20Browser%20v0.1.8-ef4444?style=flat-square)](#blood-browser-js-engine)
[![License: MIT](https://img.shields.io/badge/License-MIT-f59e0b?style=flat-square)](#license)

<br />

[✨ Overview](#-overview) · [🧩 What I Built](#-what-i-built-vs-existing-tools) · [⚡ Features](#-features) · [🏗️ Architecture](#%EF%B8%8F-architecture) · [🚀 Quick Start](#-quick-start) · [🔌 API Reference](#-api-reference) · [🛡️ Security](#%EF%B8%8F-security--honest-limits) · [🙏 Credits](#-acknowledgments--submodules)

</div>

---

## ✨ Overview

Most B2B lead platforms charge **$49–$299/month** to resell public records — often returning stale lists, unverified catch-all guesses marked `"Verified"`, and raw company names with no sales context.

**Strata** is a lightweight, self-hosted workspace built on four strict engineering rules:

1. **Zero Paid APIs** — Pulls live data from 13 free open registries, OpenStreetMap, public directories, GitHub profiles, and direct website audits.
2. **Never Fabricate Contacts** — Invalid syntax, disposable domains, dead MX records, image filenames, placeholder emails, and bogus phone numbers are stripped automatically.
3. **Reachable Leads Only** — Rows with neither a valid email nor a phone number are dropped before rendering. Results rank **both email + phone** first, and return an honest empty state when no reachable lead exists.
4. **Actionable Signals, Not Just Names** — Audits real company websites for missing websites, SSL, mobile viewports, ad pixels, online booking, live chat, and hiring signals, generating ready-to-send Email and WhatsApp pitches.

---

## 🧩 What I Built vs. Existing Tools

Transparency matters in open source. **Strata** combines a custom end-to-end product, orchestration engine, scoring system, email validator, and UI with proven open-source foundations:

| Layer | Built in Strata (Original) | Existing Open-Source Tool / Submodule |
| :--- | :--- | :--- |
| **🎯 Discovery & Backfill** | 7-stage orchestrator, 13 adapter integrations, niche-filtered Overpass, DuckDuckGo HTML fallback, multi-query GitHub discovery, reachable-lead backfill, strict contact-only filter | Public APIs & Open Data (OSM, SEC EDGAR, Companies House, DINUM, DENUE, YTJ, NTA, GitHub) |
| **💰 Money-Finder & Pitching** | Website revenue-gap detector, Opportunity Score (`0–100`), Money Tier ranking, tailored Email/WhatsApp pitch generator | — |
| **📧 Email Finder & Validator** | Local LinkedIn slug parser (zero scraping), multi-word surname ranking, DNS MX/SPF/DMARC/catch-all/SMTP validator, RBL detection, auto-strip invalid addresses | `dnspython` |
| **⚡ Resilience & Caching** | L1 memory + L2 SQLite WAL cache, 5-mirror Overpass failover pool, per-host rate pacer, circuit breakers, stale-if-error fallback | Python `sqlite3`, `requests` |
| **🌐 JS Rendering & Previews** | Dual-mode bridge, 1-shot DOM runtime signal extraction, 24h-cached screenshot preview endpoint, SSRF hardening | [context-dot-dev/blood-browser](https://github.com/context-dot-dev/blood-browser) *(optional binary)* |
| **📄 Web Reading & HTTP** | Crawler budget manager, JSON-LD / Cloudflare `data-cfemail` decoder, honest `blocked_by_waf` (`Protected`) status | [Panniantong/agent-reach](https://github.com/Panniantong/agent-reach) (`web_reading/`) · [h4ckf0r0day/obscura](https://github.com/h4ckf0r0day/obscura) (`https_fetcher/`) |
| **🎨 UI, Security & Exports** | Frosted Ceramic landing page & workspace, custom `S` logo, strict static whitelist, XSS/CSV-formula guards, Strata-branded `720pt` PDF reports, **60 pytest tests** | `beautifulsoup4`, `lxml`, `phonenumbers`, `reportlab`, `pytest` |

---

## ⚡ Features

- **Frosted Ceramic UI (`/` & `/dashboard.html`)** — Light-first glassmorphic landing page and tactile production workspace (with optional dark mode), custom folded-ribbon `S` mark, and zero frontend build step.
- **31 Countries + `GLOBAL` Mode** — Prospect locally (e.g., `DE · Berlin · Dentist`) or search worldwide (`GLOBAL · forex traders`, `GLOBAL · ecommerce`).
- **Blood Browser v0.1.8 Integration** — Optional single-binary headless browser (zero Chromium) that renders SPA/JS-heavy websites, extracts live runtime signals (`fbq`, `gtag`, `Shopify`, `Calendly`, `HubSpot`, `Intercom`, `Crisp`, `Tawk_API`, `Hotjar`, hiring links), provides local-first Markdown reads before `r.jina.ai`, and captures 24h-cached **Preview site** screenshots.
- **Honest WAF / Anti-Bot Handling (`Protected`)** — Never attempts to bypass Cloudflare or bot challenges. When a site returns `403`/`429`/`503` or a challenge page, Strata stops retrying that host, checks passive **DNS MX** instead, and labels the lead **`Protected`** with a 1-click **Open site** link.
- **5-Layer Email Finder & Auto Mail Validator (`#email-finder`)** — Parses pasted LinkedIn URL slugs **100% locally** (never scrapes LinkedIn), crawls public company pages, detects domain email patterns, checks **DNS MX + SPF + DMARC + Catch-All + optional SMTP `RCPT TO`**, detects mail hosts & Spamhaus RBL blocks, and hides invalid/dead-MX/disposable addresses automatically.
- **Reachable-Lead Backfill & Multi-Query Discovery** — Automatically backfills across rotated cities and query variants for any requested limit (`10–500`), runs niche-matched Overpass queries (preventing off-niche results), uses DuckDuckGo HTML alongside Bing, and supports multi-query/multi-page GitHub discovery.
- **Resilient Networking & Caching** — Pooled HTTP, L1 memory + L2 SQLite WAL cache (`.cache/api_cache.sqlite`), 5-mirror Overpass failover pool, per-host rate pacing, circuit breakers, and 7-day stale-if-error fallback.
- **Executive Exports** — Formula-safe **CSV** (`= + - @` neutralized), 1-click email copy, and **Strata**-branded landscape **ReportLab PDF** reports (`720pt` aligned layout).

---

## 🏗️ Architecture

```text
[ Niche + Country (or GLOBAL) + City + Limit (10–500) ]
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 1 · Query Planner & Localization                                     │
│ • Expands keywords into local synonyms & rotates cities when blank   │
└──────────────────────────┬───────────────────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 2 · Concurrent Multi-Adapter Discovery                               │
│ • 13 free open-data sources + 5-mirror Overpass failover pool        │
│ • Multi-query/multi-page GitHub + Bing + DuckDuckGo HTML             │
│ • Niche-filtered Overpass + per-host pacing & SQLite WAL cache       │
└──────────────────────────┬───────────────────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 3 & 4 · Normalization, Deduplication & Country Validation            │
│ • E.164 phone parsing (phonenumbers.is_valid_number)                 │
│ • Domain/phone/email dedup pool + social handle merging              │
│ • Multi-factor country confidence scoring                            │
└──────────────────────────┬───────────────────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 4.5 · Reachable-Lead Backfill                                        │
│ • Runs for ANY limit when reachable leads (email or phone) < quota   │
│ • Rotates cities & query variants within bounded time budgets        │
└──────────────────────────┬───────────────────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 5 · Targeted Website Crawler & Gap Auditor                           │
│ • Static fetch with honest WAF detection (crawl_status + DNS MX)     │
│ • Blood Browser v0.1.8 JS render on SPAs, thin shells, or zero hits  │
│ • Local-first Markdown reader before external r.jina.ai fallback     │
│ • Maps live JS runtime signals cleanly to Money-Finder scorer keys   │
└──────────────────────────┬───────────────────────────────────────────┘
                           ▼
┌──────────────────────────────────────────────────────────────────────┐
│ 6 & 7 · Validation, Strict Contact Filter & Scoring                  │
│ • Concurrent email validation (Syntax, Disposable, MX, SPF, DMARC)   │
│ • Drops rows with neither email nor phone (ranks both-first)         │
│ • Computes Money Tier, Opportunity Score, and outreach pitches       │
│ • Freshness rotation → live dashboard, CSV & ReportLab PDF export    │
└──────────────────────────────────────────────────────────────────────┘
```

---

## 🧬 Blood Browser JS Engine

Strata supports [context-dot-dev/blood-browser](https://github.com/context-dot-dev/blood-browser) via [engine/blood_browser_bridge.py](engine/blood_browser_bridge.py) in two modes:

| Mode | Activation | Notes |
| :--- | :--- | :--- |
| **Native CLI** | Auto-detects `.tools/blood-browser.exe`, `.tools/blood-browser`, or `blood-browser` in `PATH` | Zero Chromium; concurrency capped with `BoundedSemaphore(2)` |
| **HTTP Server** | When `BLOOD_BROWSER_URL` is configured (Linux / WSL / Docker) | Optional Bearer auth via `BLOOD_BROWSER_TOKEN` |

If Blood Browser is not installed, Strata runs cleanly using static HTML fetching and `r.jina.ai` fallback.

---

## 🌍 Open-Data Sources

| Channel | Adapter ID | Data Provided |
| :--- | :--- | :--- |
| OpenStreetMap Overpass | `osm_overpass` | 5-mirror failover pool for local business pins, phones, emails & websites |
| Local Commercial Index | `local_commercial_index` | Cached Photon + Nominatim place lookups |
| US SEC EDGAR | `sec_edgar` | Official US corporate filings & EFTS full-text search |
| UK Companies House | `uk_companies_house` | Active UK registered firms & addresses |
| France DINUM / INSEE | `france_entreprises` | Official French enterprise registry |
| Mexico INEGI DENUE | `inegi_denue` | Official Mexican business directory |
| Finland PRH YTJ | `finland_ytj` | Official Finnish business registry (CC BY 4.0) |
| Japan NTA Corporate | `japan_nta` | Japanese National Tax Agency corporate registry |
| MegaScraper | `mega_scraper` | Bing, DuckDuckGo HTML, niche-filtered Overpass, Cylex, Hotfrog, Europages, NZBN |
| Web Discovery | `web_discovery` | Organic web candidate discovery |
| Public Directory | `public_directory` | Public B2B directory indexing |
| Agent-Reach | `agent_reach` | Web & markdown channel discovery |
| GitHub Tech Channel | `tech_github` | Multi-query/multi-page public developer, founder & org profiles + commit emails |

---

## 🗺️ Supported Markets

`GLOBAL` · `US` · `UK` · `DE` · `NL` · `FR` · `CH` · `AT` · `BE` · `IE` · `DK` · `SE` · `NO` · `FI` · `IT` · `ES` · `PT` · `PL` · `CA` · `AU` · `NZ` · `SG` · `AE` · `JP` · `MX` · `IN` · `ZA` · `BR` · `HK` · `MY` · `PH`

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+**

### Install & Run
```bash
git clone --recurse-submodules https://github.com/techsavvymohan/Strata.git
cd Strata
pip install -r requirements.txt
python run_dashboard.py --port 8080
```

Open:
- **Landing Page**: `http://localhost:8080/`
- **Workspace**: `http://localhost:8080/dashboard.html`
- **Email Finder**: `http://localhost:8080/dashboard.html#email-finder`

### Optional: Higher GitHub Rate Limits
Strata works with zero keys. For higher yield on digital/tech niches (`Ecommerce`, `SaaS`, `SEO`, `Forex`), set a free read-only **GitHub Personal Access Token** (no scopes required) — raising the limit from `60/hr` to `5,000/hr`:

```powershell
# Windows PowerShell
$env:GITHUB_TOKEN = "ghp_your_token_here"
python -u run_dashboard.py
```

```bash
# macOS / Linux
export GITHUB_TOKEN="ghp_your_token_here"
python -u run_dashboard.py
```

### Optional: Blood Browser Binary
Download the latest release binary from [context-dot-dev/blood-browser/releases](https://github.com/context-dot-dev/blood-browser/releases) and place it at `.tools/blood-browser.exe` (Windows x64) or `.tools/blood-browser` (Linux/macOS), or install it on `PATH`.

### Environment Variables

| Variable | Purpose |
| :--- | :--- |
| `GITHUB_TOKEN` | Raises GitHub public API limit from `60/hr` to `5,000/hr` |
| `COMPANIES_HOUSE_API_KEY` | Optional free UK Companies House API key |
| `INEGI_DENUE_TOKEN` | Optional custom Mexico INEGI DENUE token |
| `BLOOD_BROWSER_BIN` | Custom path to `blood-browser` binary |
| `BLOOD_BROWSER_URL` | HTTP server URL for Blood Browser (Linux / WSL / Docker) |
| `BLOOD_BROWSER_TOKEN` | Optional Bearer token for Blood Browser HTTP mode |
| `PORT` / `HOST` | Custom server port (`8080`) and bind host |

---

## 🔌 API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` · `/landing.html` | Serves the landing page |
| `GET` | `/dashboard.html` | Serves the main workspace |
| `POST` | `/api/smart-niche-search` | Discovers, enriches, validates, and returns reachable leads (`dropped_no_contact` included) |
| `POST` | `/api/find-email` | Single or bulk (up to 50) public email lookup with local LinkedIn slug parsing |
| `POST` | `/api/validate-email` | Single or bulk (up to 50) syntax, disposable, MX, SPF, DMARC & optional SMTP validation |
| `POST` | `/api/bulk-scrape` | Batch crawl up to 25 SSRF-checked URLs |
| `POST` | `/api/export-pdf` | Generates and streams a Strata-branded landscape PDF report |
| `GET` | `/api/blood-browser/status` | Blood Browser mode, version, renders, cache hits & average latency |
| `POST` | `/api/blood-browser/render` | SSRF-hardened JS render returning `html`, `markdown`, and extracted DOM `data` |
| `POST` | `/api/blood-browser/screenshot` | SSRF-hardened 24h-cached JPEG preview (`data:image/jpeg;base64,...`) |
| `GET` | `/api/sources/health` | Real-time status, latency, and diagnostics for all 13 adapters |
| `GET` | `/api/stats` | Live search metrics, cache telemetry & Blood Browser stats |

---

## 🛡️ Security & Honest Limits

### Built-In Protections
- **Strict Static Whitelist (`GET` & `HEAD`)** — Only serves `/`, `/index.html`, `/landing.html`, and `/dashboard.html`. Blocks `.py`, `.git`, `.env`, `.sqlite`, and test files (`404`).
- **SSRF Hardening** — Blocks `localhost`, `127.0.0.1`, `0.0.0.0`, `::1`, private/link-local CIDRs, and non-HTTP(S) schemes on all crawl/render/screenshot/validator endpoints.
- **XSS & CSV Injection Guards** — Escapes dynamic DOM content and neutralizes leading `=`, `+`, `-`, `@`, `\t`, `\r` in CSV exports.

### Honest Limitations
- Does not replace paid enterprise databases for private founder mobile numbers.
- Direct SMTP `250 OK` verification requires a clean VPS IP with outbound TCP port 25 (residential ISPs and default cloud VMs typically block it; Strata labels those honestly as `MX Valid` rather than faking `Verified`).
- Sites with strict WAF/bot protection are never bypassed and are clearly marked **`Protected`** for manual review.
- On Windows x64, Blood Browser runs sequentially via CLI; persistent HTTP server, worker pool, and MCP require Linux / WSL / Docker.

---

## 📁 Project Structure

```text
Strata/
├── landing.html                 # Frosted Ceramic landing page (/)
├── dashboard.html               # Production workspace (/dashboard.html)
├── run_dashboard.py             # Hardened ThreadingHTTPServer & REST API
├── scraper_engine.py            # Backward-compatible engine facade
├── requirements.txt             # Python dependencies
├── pytest.ini                   # Pytest configuration
├── engine/
│   ├── orchestrator.py          # 7-stage discovery, backfill, validation & scoring
│   ├── email_finder.py          # 5-layer Email Finder & Mail Validator
│   ├── http_client.py           # Pooled HTTP, SQLite WAL cache, pacer & mirror pool
│   ├── blood_browser_bridge.py  # Dual-mode Blood Browser v0.1.8 bridge
│   ├── obscura_bridge.py        # HTTP fetch engine with honest WAF status reporting
│   ├── website_crawler.py       # Static + JS website crawler & gap auditor
│   ├── quality_scorer.py        # Money-Finder scorer & pitch generator
│   ├── normalization.py         # E.164 phones, RFC emails & junk blocklists
│   ├── deduplication.py         # Multi-signal deduplication & merging
│   ├── country_intelligence.py  # 31-country + GLOBAL metadata & localized synonyms
│   ├── country_validator.py     # Multi-factor country isolation
│   ├── query_planner.py         # Query expansion & city rotation
│   ├── freshness_manager.py     # Non-repeating lead rotation
│   ├── pdf_exporter.py          # ReportLab executive PDF exporter
│   └── source_adapters/         # 13 free open-data source adapters
└── tests/                       # 60 automated unit, integration & security tests
```

---

## 🧪 Testing

```bash
python -m pytest -v
```

Includes **60 passing automated tests** across:
- `test_adapters.py` — 13-adapter health & zero-paid-API guarantees
- `test_blood_browser.py` — CLI envelope parsing, SPA detection, SSRF blocking & telemetry
- `test_crawl_status.py` — WAF `403`/challenge detection, no subpage retry storms, short-HTML guard, no homepage double-fetch & runtime signal key mapping
- `test_email_finder.py` — Local LinkedIn slug parsing, multi-word surnames, catch-all honesty, `550` filtering & Mail Validator
- `test_money_finder.py` — Opportunity scoring, SQLite WAL cache + stale fallback, Overpass failover & `GLOBAL` mode
- `test_normalization.py` · `test_country_validator.py` · `test_deduplication.py`
- `test_pipeline_integration.py` · `test_security_and_export.py`

---

## 🙏 Acknowledgments & Submodules

Strata openly credits the upstream open-source projects it integrates and builds upon:

| Project | Submodule / Mode | Role in Strata |
| :--- | :--- | :--- |
| [Panniantong/agent-reach](https://github.com/Panniantong/agent-reach) | `web_reading/` *(Git submodule)* | Public web & markdown channel reading patterns |
| [h4ckf0r0day/obscura](https://github.com/h4ckf0r0day/obscura) | `https_fetcher/` *(Git submodule)* | HTTP header emulation & anti-bot challenge detection patterns |
| [context-dot-dev/blood-browser](https://github.com/context-dot-dev/blood-browser) | `.tools/blood-browser[.exe]` *(optional binary)* | Lightweight single-binary JS headless browser |

Core Python ecosystem: `requests`, `beautifulsoup4`, `lxml`, `dnspython`, `phonenumbers`, `reportlab`, `httpx`, `pytest`.

---

## 🤝 Contributing

Contributions, bug reports, and new free open-data adapters are welcome. Please open an issue or pull request, and keep `python -m pytest -v` passing.

## 📄 License

Released under the **MIT License**. Third-party open-source projects retain their respective licenses.
