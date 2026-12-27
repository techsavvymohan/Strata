<div align="center">

# 🔺 STRATA
### **Zero-Cost B2B Lead Syndicate · Revenue-Gap Auditor · Open-Source Email Intelligence**

> *"Never pay a middleman for names you can pull straight from the public record."*  
> **No subscriptions. No credit meters. No recycled lists. Just clean data, sharp signals, and direct lines. 🎩💸**

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-0b6ef3?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![API Cost $0](https://img.shields.io/badge/API%20Cost-%240%20%2F%20%E2%82%B90%20Forever-0c9467?style=for-the-badge)](https://github.com/techsavvymohan/Strata)
[![Open Sources](https://img.shields.io/badge/Syndicate-13%20Open%20Adapters-0ea5a4?style=for-the-badge)](#-the-13-informants-zero-paid-apis)
[![Markets](https://img.shields.io/badge/Territory-31%20Countries%20%2B%20GLOBAL-6366f1?style=for-the-badge)](#-31-territories--global-reach)
[![Tests](https://img.shields.io/badge/Verified-60%20Tests%20Passing-10b981?style=for-the-badge&logo=pytest&logoColor=white)](#-testing--verification)
[![Blood Browser](https://img.shields.io/badge/JS%20Engine-Blood%20Browser%20v0.1.8-ef4444?style=for-the-badge)](#-blood-browser-v018-js-engine)
[![License: MIT](https://img.shields.io/badge/License-MIT-f59e0b?style=for-the-badge)](#-license)

<br/>

[📜 The Code](#-the-code-why-strata-exists) · [🏗️ 7-Stage Pipeline](#%EF%B8%8F-the-7-stage-pipeline-under-the-hood) · [🧬 Blood Browser](#-blood-browser-v018-js-engine) · [💰 Money-Finder](#-money-finder-spot-the-leak-pitch-the-fix) · [📧 Email Finder](#-email-finder--mail-validator) · [🚀 Setup](#-60-second-deployment) · [🔌 API](#-rest-api-dossier)

</div>

---

## 📜 The Code: Why Strata Exists

> *"Every SaaS charges you rent on public information. Strata cuts out the tax collector."*

Traditional B2B lead platforms lock public registries, map pins, and company websites behind \$49–\$299/month paywalls — and still hand you dead numbers, catch-all guesses labeled `"Verified"`, and stale spreadsheets everyone else already spammed.

**Strata** is a self-hosted, local-first intelligence cockpit built on **three non-negotiable rules**:
1. **Zero Paid APIs (`$0/mo`)** — Every record is pulled live from 13 free open-data sources, official government registries, OpenStreetMap, and direct website audits.
2. **Never Invent Contacts** — Image filenames (`@359w.webp`), hex bug-report hashes, placeholder emails, bogus regex phone numbers, and dictionary/directory portals are killed at the gate. If a contact doesn't exist, Strata leaves it blank instead of lying.
3. **Follow the Money Gap** — A raw phone number isn't leverage. Knowing a business has **no website**, **no SSL**, **no booking widget**, **no ad pixels**, or **active hiring** — *with a ready-to-send pitch* — is how deals get closed.
4. **Reachable Leads Only** — No contact, no seat at the table. Strata strictly filters out rows that lack both a valid email and a phone number — ranking **both email + phone** first, and showing a clean empty state instead of filler rows when none exist.

---

## 🎩 What You Get Inside the Cockpit

- 🖥️ **Frosted Ceramic UI (`/` & `/dashboard.html`)** — Light-first glassmorphism + tactile skeuomorphism landing page and structured production workspace (with optional **Midnight Glass** dark mode), custom interlocking folded-ribbon **S** logo, and crisp SVG icons.
- 🌍 **31 Markets + `GLOBAL` All-Countries Mode** — Hunt locally (`DE / Berlin / Dentist`) or pull worldwide across global hubs and registries (`GLOBAL / forex traders`, `GLOBAL / seo`).
- 🧬 **Blood Browser v0.1.8 JS Engine** — Lightweight single-binary headless browser (zero Chromium) that renders SPA/JS-heavy websites, extracts live runtime marketing signals, replaces rate-limited `r.jina.ai` reads locally first, and powers **1-click live site screenshot previews** (24h cached).
- 💰 **Money-Finder Revenue-Gap Engine** — Scores every business `0–100` across real technical & marketing gaps and writes a tailored **Email Subject**, **Pitch Body**, and **1-Click WhatsApp (`wa.me`)** link.
- 🚫 **Strict Contact-Only Output** — Only leads with a validated **email**, a **phone number**, or **both** make it to the dashboard (`dropped_no_contact` reported honestly in API telemetry).
- 🛡️ **Honest WAF / Anti-Bot Handling (`Protected`)** — Respects `403`/`429`/`503` and anti-bot challenge walls without retrying or attempting bypasses. Checks passive DNS MX instead and surfaces a calm **`Protected`** badge with a 1-click **Open site** button.
- 📧 **5-Layer Open-Source Email Finder + Auto-Validator (`#email-finder`)** — Parses pasted LinkedIn URL slugs **locally (never touches LinkedIn)**, crawls company pages, infers domain patterns, checks **DNS MX + SPF + DMARC + Catch-All + optional SMTP `RCPT TO`**, and automatically strips invalid/disposable/dead-MX emails.
- ⚡ **Anti-Throttling Armour** — L1 in-memory + L2 SQLite WAL persistent cache (`.cache/api_cache.sqlite`), 5-mirror Overpass failover pool, per-host rate pacing, circuit breakers, and 7-day stale-if-error fallback.
- 🛰️ **Live Source Health Inspector** — Real-time adapter diagnostics, latency, cache hit counters, mirror failover stats, and Blood Browser telemetry right in the cockpit.
- 📄 **Executive Exports** — Formula-safe **CSV** (`= + - @` neutralized), **1-Click Copy Emails**, and **Strata**-branded multi-page **ReportLab PDF** reports aligned to landscape letter width (`720pt`).

---

## 🏗️ The 7-Stage Pipeline (Under the Hood)

> *"Fast hands, clean books, zero loose ends."*

```text
[ Target: Niche + Country (or GLOBAL) + City + Quantity (10–500) ]
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ STAGE 1 · QUERY PLANNER & LANGUAGE INTELLIGENCE                         │
│ • Expands niche into localized synonyms (e.g. Zahnarzt, Abogado, SEO)   │
│ • Rotates target cities automatically when City is left blank           │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ STAGE 2 · CONCURRENT MULTI-ADAPTER DISCOVERY                            │
│ • Fans out across 13 free adapters + 5-mirror Overpass failover pool    │
│ • Enforces per-host rate pacing, circuit breakers & SQLite WAL cache    │
│ • Never early-exits on phone-only registry dumps when searching web     │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ STAGE 3 & 4 · NORMALIZATION, DEDUP & COUNTRY ISOLATION                  │
│ • E.164 phone parsing (phonenumbers.is_valid_number)                    │
│ • Strips directory/media/dictionary portals from official website field │
│ • DeduplicationPool merges matching domains, phones, and socials        │
│ • Multi-factor country confidence check (calling code, TLD, address)    │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ STAGE 5 · TARGETED WEBSITE CRAWLER & GAP AUDITOR                        │
│ • Fast static fetch via Obscura HTTP with honest WAF block detection    │
│ • Respects 403/challenge walls (crawl_status=blocked_by_waf + DNS MX)   │
│ • Triggers Blood Browser v0.1.8 JS render on SPAs/thin shells/no-hit    │
│ • Discovers live runtime signals (fbq, gtag, Calendly, Shopify, hiring) │
│ • Uses local Blood Browser Markdown before falling back to r.jina.ai    │
│ • No double-fetch on unreachable homepages; clean 5,000-entry cache     │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ STAGE 6 · AUTO-VALIDATION, CONTACT FILTER & MONEY-FINDER SCORING        │
│ • Concurrently validates discovered emails (Syntax + Disposable + MX    │
│   + SPF + DMARC) — strips dead-MX or disposable addresses automatically   │
│ • Drops leads with neither email nor phone (ranks both-contact first)   │
│ • Computes Opportunity Score, Money Tier, and tailored outreach pitch   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ STAGE 7 · FRESHNESS ROTATION & LIVE COCKPIT                             │
│ • Filters out recently served signatures for fresh daily batches        │
│ • Streams sorted reachable leads to table + Preview, WhatsApp, CSV/PDF  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🧬 Blood Browser v0.1.8 JS Engine

> *"No 270 MB Chromium anchor. Just one lean binary that wakes up when JavaScript actually matters."*

Strata integrates [context-dot-dev/blood-browser](https://github.com/context-dot-dev/blood-browser) via [engine/blood_browser_bridge.py](engine/blood_browser_bridge.py) in two modes:

| Mode | When It Activates | Notes |
| :--- | :--- | :--- |
| **Native CLI Mode** | Auto-detects `.tools/blood-browser.exe`, `.tools/blood-browser`, or `blood-browser` in `PATH` | Zero Chromium, capped via `BoundedSemaphore(2)` |
| **HTTP Server Mode** | When `BLOOD_BROWSER_URL` is set (Linux / WSL / Docker) | Supports optional Bearer auth via `BLOOD_BROWSER_TOKEN` |

### What It Unlocks
- **SPA / Thin-Shell Hydration**: When static HTML is sparse (`React`, `Next.js`, `Nuxt`, `Vue`) or yields zero contacts, runs a 1-shot JS render to pull `mailto:`, `tel:`, `wa.me`, socials, JSON-LD, and live `/contact` `/about` `/impressum` `/careers` links.
- **Live Runtime Signal Mapping**: Detects `window.fbq`, `window.gtag`/`dataLayer`, `Shopify`, `Calendly`, `HubSpot`, `Intercom`, `Crisp`, `Tawk_API`, `Hotjar`, and live viewport meta — mapped cleanly to `quality_scorer.py` keys (`has_pixel`, `has_booking`, `has_viewport`) so Strata never pitches false gaps.
- **Local-First Markdown Reader**: `read_url_jina_markdown()` checks local Blood Browser before hitting external `r.jina.ai`, cutting external rate-limit failures.
- **1-Click Live Site Preview**: Inside the Lead Details modal, **Preview site** captures a 24h-cached JPEG screenshot (`.cache/bb_shots/`, SSRF-hardened).
- **Honest Limits**:
  - Sites that block automated requests / Cloudflare challenges are **never bypassed** — Strata marks them **`Protected`** (`crawl_status: "blocked_by_waf"`) with passive DNS MX metadata and a 1-click **Open site** link.
  - On native Windows x64, Blood Browser runs sequentially via CLI; persistent HTTP server, worker pool, and MCP require Linux / WSL / Docker.

---

## 💰 Money-Finder: Spot the Leak, Pitch the Fix

> *"Don't sell services. Point at the broken window and offer the glass."*

Every lead is audited for concrete revenue gaps and ranked into **Money Tiers** (`🔥 Hot Money`, `💰 High Value`, `● Good Fit`, `Needs Contact`):

| Signal Detected | How Strata Detects It | Ready-Made Pitch Angle |
| :--- | :--- | :--- |
| 🚫 **No Website Listed** | No verified official domain or custom business email domain found | *"No website listed — verify & pitch web design / local SEO"* |
| 🔒 **Missing / Broken HTTPS** | Site resolves without valid `https://` | Security trust fix + modern site upgrade |
| 📱 **Missing Mobile Viewport** | `<meta name="viewport">` absent in HTML | Mobile conversion rescue |
| 🎯 **Missing Ad Pixels** | No Meta Pixel (`fbq`), Google Tag (`gtag`/`GTM`), or LinkedIn Insight | Paid traffic & retargeting setup |
| 📅 **No Online Booking** | No Calendly, Acuity, Doctolib, Fresha, or booking CTA detected | Automated appointment capture |
| 📈 **Active Hiring Signal** | `/careers` / `/jobs` / hiring cues detected on site | High-growth team needing scale tools/agency help |
| 👤 **Decision-Maker / Personal Inbox** | Named practitioner or `@gmail.com` / direct non-role inbox | Priority boost for faster founder replies |

---

## 📧 Email Finder & Mail Validator

> *"Guessing is cheap. Knowing the difference between a real key and a master lock is priceless."*

Open **`📧 Email Finder`** (`http://localhost:8080/dashboard.html#email-finder`) for three dedicated tools:

### 1. Single Lookup (Name or LinkedIn URL + Domain)
- **Zero LinkedIn Scraping**: Paste `https://www.linkedin.com/in/first-last-12345/` and Strata parses the name **100% locally** (stripping ID hashes, accents, and `MBA`/`PhD`/`CFA` suffixes).
- **Multi-Word Surname Intelligence**: Handles multi-word/long surnames cleanly (ranking `first@domain` alongside `first.part1@` and `first.part2@`).
- **Auto-Validated Output**: Automatically runs Syntax, Disposable, DNS MX, SPF, and DMARC checks on the selected email — and **never dumps unverified permutation clutter**.

### 2. Bulk CSV / Paste (Up to 50 Rows)
- Paste `first,last,domain` or `linkedin_url,domain` rows and run concurrent 5-layer discovery + validation with CSV export.

### 3. 🛡️ Mail Validator (Single or Bulk)
- Paste 1 or up to 50 email addresses.
- Checks **RFC Syntax**, **Disposable Domain Blocklist**, **DNS MX Records + Provider Fingerprinting** (`Google Workspace`, `Microsoft 365`, `Hostinger`, `Proton Mail`, `Zoho`, `Fastmail`, `GoDaddy`, etc.), **SPF (`v=spf1`)**, **DMARC (`_dmarc`)**, **Catch-All Probe**, and **Spamhaus / RBL IP-block Detection**.
- **Auto-Hides Invalid Mails**: `keep_valid_only=true` filters out `Invalid Syntax`, `Disposable Email`, `No MX Records`, and `550 Rejected` addresses automatically.

| Verdict Badge | Meaning |
| :--- | :--- |
| 🟢 **`Published (99%)`** | Found directly on the company's public website |
| 🟢 **`Deliverable (SMTP Verified · 92–100%)`** | Non-catch-all MX server answered `250 OK` to `RCPT TO` (never sends `DATA`) |
| 🟡 **`MX Valid (SPF+DMARC)`** | Valid MX + SPF/DMARC confirmed; port 25 unreachable or ISP-blocked |
| 🟠 **`Risky (Catch-All Domain)`** | Server accepts *all* addresses — labeled honestly, never faked as verified |
| 🚫 **`Invalid / Disposable / 550`** | Filtered out automatically so your list stays clean |

> **Field Note:** Residential Wi-Fi ISPs and default cloud VMs frequently block outbound TCP port 25 or get flagged by Spamhaus PBL. When that happens, Strata tells you straight up instead of guessing `250 OK`. Host on a clean VPS with open port 25 + rDNS for full direct SMTP verification.

---

## 🏛️ The 13 Informants (Zero Paid APIs)

| Channel | Adapter ID | What It Pulls |
| :--- | :--- | :--- |
| 🗺️ **OpenStreetMap Overpass** | `osm_overpass` | 5-mirror failover pool (`overpass-api.de`, `lz4`, `z`, `kumi.systems`, `private.coffee`), node `around:` queries for phones, emails, websites & addresses |
| 📍 **Local Commercial Index** | `local_commercial_index` | Cached Photon + Nominatim commercial place lookups |
| 🇺🇸 **US SEC EDGAR** | `sec_edgar` | Official US corporate filings + EFTS full-text `10-K` search (phones, SIC industries, addresses) |
| 🇬🇧 **UK Companies House** | `uk_companies_house` | Active registered UK firms, company numbers & registered addresses |
| 🇫🇷 **France DINUM / INSEE** | `france_entreprises` | Official French enterprise registry (`recherche-entreprises.api.gouv.fr`) |
| 🇲🇽 **Mexico INEGI DENUE** | `inegi_denue` | Official Mexican business directory (phones, emails, addresses) |
| 🇫🇮 **Finland PRH YTJ** | `finland_ytj` | Official Finnish business registry (CC BY 4.0) |
| 🇯🇵 **Japan NTA Corporate** | `japan_nta` | Japanese National Tax Agency corporate registry |
| 🌐 **MegaScraper** | `mega_scraper` | Concurrent Bing, Cylex, Hotfrog, Europages, NZBN & geo fallback |
| 🔎 **Web Discovery** | `web_discovery` | Organic web candidate discovery |
| 📚 **Public Directory** | `public_directory` | Public B2B directory indexing |
| 🕸️ **Agent-Reach** | `agent_reach` | Clean web/markdown channel discovery |
| 💻 **GitHub Tech Channel** | `tech_github` | Public developer, fintech & quant/trading profiles + commit emails |

---

## 🌍 31 Territories + Global Reach

Run targeted campaigns in any of **31 built-in markets** or switch to **`🌍 All Countries (Worldwide)` (`GLOBAL`)**:

`GLOBAL` · `US` · `UK` · `DE` · `NL` · `FR` · `CH` · `AT` · `BE` · `IE` · `DK` · `SE` · `NO` · `FI` · `IT` · `ES` · `PT` · `PL` · `CA` · `AU` · `NZ` · `SG` · `AE` · `JP` · `MX` · `IN` · `ZA` · `BR` · `HK` · `MY` · `PH`

---

## 🚀 60-Second Deployment

### Prerequisites
- **Python 3.9+** (`requests`, `beautifulsoup4`, `lxml`, `dnspython`, `phonenumbers`, `reportlab`, `httpx`, `pytest`)

### Install & Launch
```bash
git clone https://github.com/techsavvymohan/Strata.git
cd Strata
pip install -r requirements.txt
python run_dashboard.py --port 8080
```

Startup banner:
```text
============================================================
 [SERVER] Strata Enterprise Server Running
 [SERVER] Landing URL:   http://localhost:8080/
 [SERVER] Workspace URL: http://localhost:8080/dashboard.html
 [SERVER] Health API:    http://localhost:8080/api/sources/health
 [SERVER] Live Telemetry: http://localhost:8080/api/stats
 [SERVER] Security: Static whitelist active (Zero source disclosure)
 [SERVER] Export: ReportLab Enterprise PDF engine active
============================================================
```

### Optional Environment Variables (Works 100% Without Them)
| Variable | Purpose |
| :--- | :--- |
| `GITHUB_TOKEN` | Raises GitHub public API limit from `60/hr` to `5,000/hr` |
| `COMPANIES_HOUSE_API_KEY` | Optional free UK Companies House JSON API key |
| `INEGI_DENUE_TOKEN` | Optional custom Mexico INEGI DENUE token |
| `BLOOD_BROWSER_BIN` | Optional custom path to `blood-browser` / `blood-browser.exe` |
| `BLOOD_BROWSER_URL` | Optional HTTP server URL for Blood Browser (Linux / WSL / Docker) |
| `BLOOD_BROWSER_TOKEN` | Optional Bearer token for Blood Browser HTTP server mode |
| `PORT` / `HOST` | Custom HTTP port (`8080`) and bind host (`""`) |

### Optional: Native Blood Browser Setup
Download the release binary from [context-dot-dev/blood-browser/releases](https://github.com/context-dot-dev/blood-browser/releases) and place it at `.tools/blood-browser.exe` (Windows x64) or `.tools/blood-browser` (Linux/macOS), or install it on `PATH`. Strata auto-detects it at startup — if absent, Strata falls back cleanly to static crawling + `r.jina.ai`.

---

## 🔌 REST API Dossier

| Method | Endpoint | Payload / Notes |
| :--- | :--- | :--- |
| `GET` | `/` · `/landing.html` | Serves the Frosted Ceramic landing page |
| `GET` | `/dashboard.html` | Serves the production workspace (`#email-finder` auto-opens Email Finder) |
| `POST` | `/api/smart-niche-search` | `{"niche": "Dentist", "city": "Berlin", "country": "DE", "limit": 25, "deep_crawl": true}` (strictly returns leads with email, phone, or both; includes `dropped_no_contact`) |
| `POST` | `/api/find-email` | `{"first_name": "Mohan", "last_name": "Singh Dhakarey", "domain": "gocoupon.io", "linkedin_url": "", "smtp_probe": true}` (or `{"rows": [...]}` up to 50) |
| `POST` | `/api/validate-email` | `{"email": "name@company.com"}` or `{"emails": [...], "keep_valid_only": true}` (up to 50) |
| `POST` | `/api/bulk-scrape` | `{"urls": ["https://example.com"], "country_context": "US"}` (up to 25 SSRF-checked URLs) |
| `POST` | `/api/export-pdf` | `{"title": "Report", "leads": [...], "niche": "...", "city": "...", "country": "..."}` → streams `%PDF-` binary |
| `GET` | `/api/blood-browser/status` | Live Blood Browser availability, mode (`cli` / `http`), version, renders, cache hits & avg latency |
| `POST` | `/api/blood-browser/render` | `{"url": "https://example.com", "outputs": ["html", "markdown", "data"]}` (SSRF-hardened) |
| `POST` | `/api/blood-browser/screenshot` | `{"url": "https://example.com", "quality": 72}` → returns 24h-cached base64 JPEG data URL (SSRF-hardened) |
| `GET` | `/api/sources/health` | Real-time status, latency, and error diagnostics for all 13 adapters |
| `GET` | `/api/stats` | Live search counters, delivered leads, cache hits (`mem_hits`, `disk_hits`, `stale_fallbacks`, `mirror_failovers`), and `blood_browser` telemetry |

---

## 🛡️ Security & Armour

- 🔒 **Strict Static Whitelist (`GET` & `HEAD`)** — Only `/`, `/index.html`, `/landing.html`, and `/dashboard.html` are served. Requests to `.py`, `.git`, `.env`, `.sqlite`, or tests return `404`.
- 🧱 **SSRF Hardening** — Rejects `localhost`, `127.0.0.1`, `0.0.0.0`, `::1`, private CIDRs (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local `169.254.0.0/16`, and non-HTTP(S) schemes across `/api/bulk-scrape`, `/api/find-email`, `/api/validate-email`, `/api/blood-browser/render`, and `/api/blood-browser/screenshot`.
- 🧼 **XSS & CSV Formula Injection Protection** — `escHtml()` / `escAttr()` escape every dynamic DOM cell, and `cleanCsvField()` neutralizes leading `=`, `+`, `-`, `@`, `\t`, `\r`.

---

## 📁 Territory Map (Repository Structure)

```text
Strata/
├── landing.html                # Frosted Ceramic light landing page (/)
├── dashboard.html              # Production tactile workspace (/dashboard.html)
├── run_dashboard.py            # Hardened ThreadingHTTPServer & REST API
├── scraper_engine.py           # Backward-compatible engine facade
├── requirements.txt            # Python dependencies
├── pytest.ini                  # Pytest configuration
├── engine/
│   ├── orchestrator.py         # 7-stage discovery, auto-validation & scoring pipeline
│   ├── email_finder.py         # 5-layer Email Finder & Mail Validator (MX/SPF/DMARC/SMTP)
│   ├── http_client.py          # Pooled HTTP, SQLite WAL cache, pacer & 5-mirror Overpass pool
│   ├── blood_browser_bridge.py # Dual-mode Blood Browser v0.1.8 JS render & screenshot engine
│   ├── obscura_bridge.py       # Stealth HTTP fetcher with honest WAF/block status reporting
│   ├── website_crawler.py      # Obscura, Blood Browser, Agent-Reach & Jina Reader site auditor
│   ├── quality_scorer.py       # Money-Finder gap scorer & pitch generator
│   ├── normalization.py        # E.164 phones, RFC emails, junk/portal blocklists
│   ├── deduplication.py        # Multi-signal fingerprinting & record merging
│   ├── country_intelligence.py # 31-country + GLOBAL metadata & localized synonyms
│   ├── country_validator.py    # Multi-factor country isolation
│   ├── query_planner.py        # Query expansion & city rotation
│   ├── freshness_manager.py    # Non-repeating lead rotation
│   ├── pdf_exporter.py         # ReportLab executive PDF generator (Strata-branded)
│   └── source_adapters/        # 13 free open-data source adapters + health manager
├── .tools/                     # Optional gitignored Blood Browser binary
└── tests/                      # 60 automated unit, integration & security tests
```

---

## 🧪 Testing & Verification

```bash
python -m pytest -v
```

**60 tests passing** across:
- `tests/test_adapters.py` — 13-adapter health & zero-paid-API guarantees
- `tests/test_blood_browser.py` — CLI envelope parsing, SPA detection, SSRF blocking, status & telemetry endpoints
- `tests/test_crawl_status.py` — WAF `403`/challenge detection, no subpage retry storms, short-HTML false-WAF guard, no homepage double-fetch, runtime signal key mapping
- `tests/test_email_finder.py` — LinkedIn slug parsing, multi-word surnames, catch-all honesty, `550` filtering, Mail Validator & bulk invalid filtering
- `tests/test_money_finder.py` — Money-Finder gaps, SQLite cache + stale fallback, Overpass mirror failover, junk email/domain rejection, `GLOBAL` mode
- `tests/test_normalization.py` — E.164 phone, email, domain & person-name extraction
- `tests/test_country_validator.py` — Strict country isolation
- `tests/test_deduplication.py` — Domain/phone/email deduplication & social merging
- `tests/test_pipeline_integration.py` — End-to-end multi-country pipeline runs
- `tests/test_security_and_export.py` — Static whitelist (`GET` & `HEAD`), SSRF protection, live telemetry, and ReportLab PDF export

---

## 📋 License

MIT License — fork it, run it, demo it, close deals with it. 🔺🎩
