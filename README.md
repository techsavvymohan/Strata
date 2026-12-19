<div align="center">

# 🔺 STRATA
### **Zero-Cost B2B Lead Engine · Revenue-Gap Auditor · Open-Source Email Finder**

*Stop paying $99/mo for recycled lead lists.*  
**Hunt real businesses, spot real money gaps, and auto-validate work emails — on 100% free open data. 💸✨**

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-0b6ef3?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![API Cost $0](https://img.shields.io/badge/API%20Cost-%240%20%2F%20%E2%82%B90%20Forever-0c9467?style=for-the-badge)](https://github.com/techsavvymohan/Strata)
[![Open Sources](https://img.shields.io/badge/Open%20Sources-13%20Adapters-0ea5a4?style=for-the-badge)](#-13-free-sources--zero-api-keys)
[![Markets](https://img.shields.io/badge/Markets-31%20Countries%20%2B%20GLOBAL-6366f1?style=for-the-badge)](#-31-markets--all-countries-mode)
[![Tests](https://img.shields.io/badge/Tests-47%20Passing-10b981?style=for-the-badge&logo=pytest&logoColor=white)](#-testing--verification)
[![License: MIT](https://img.shields.io/badge/License-MIT-f59e0b?style=for-the-badge)](#-license)

<br/>

[🚀 Quick Start](#-60-second-setup) · [💰 Money-Finder](#-money-finder-revenue-gap-engine) · [📧 Email Finder & Validator](#-open-source-email-finder--validator) · [🔌 API](#-rest-api-cheat-sheet) · [🛡️ Security](#%EF%B8%8F-security--honesty-first)

</div>

---

## ⚡ Why Strata Hits Different

Most lead tools either **charge crazy monthly credits** or **dump messy, unverified spreadsheets**.  
**Strata** flips the script with a clean **Frosted Ceramic** UI + a 7-stage open-data engine:

- 🌍 **31 Countries + All Countries (`GLOBAL`)** — Target *Berlin Dentists* or go worldwide for *Forex Traders* & *SEO Agencies*.
- 💰 **Money-Finder Gap Scorer** — Auto-audits real websites for **No Website**, **Missing SSL**, **No Mobile Viewport**, **No Ad Pixels**, **No Online Booking**, and **Hiring Signals** — then writes your outreach pitch + WhatsApp link.
- 📧 **5-Layer Open-Source Email Finder + Mail Validator** — Parses LinkedIn URL slugs **locally (zero LinkedIn scraping)**, crawls company pages, checks **DNS MX + SPF + DMARC + Catch-All + SMTP `RCPT TO`**, and **auto-hides invalid/disposable/dead-MX emails**.
- 🛡️ **Anti-Throttling Armour** — L1 memory + L2 SQLite WAL cache, 5-mirror Overpass failover pool, per-host rate pacing, and stale-if-error fallback.
- 📄 **1-Click Exports** — Formula-safe **CSV**, **Copy Emails**, and executive **ReportLab PDF** briefings ready for live client calls.

---

## 💰 Money-Finder Revenue-Gap Engine

Strata doesn't just list companies — it tells you **who actually needs your service and why**:

| Signal Detected | What It Means for You | Action in Cockpit |
| :--- | :--- | :--- |
| 🚫 **No Website Listed** | Business has no verified site in open records | Verify & pitch web design / local SEO |
| 📱 **Missing Viewport / SSL** | Broken mobile experience or insecure site | Pitch site redesign / HTTPS fix |
| 🎯 **Missing Ad Pixels** | No Meta / Google tracking pixels detected | Pitch paid ads & conversion setup |
| 📅 **No Online Booking** | Visitors can't book directly on the site | Pitch booking widget / automation |
| 📈 **Active Hiring** | Team is expanding & investing in growth | High-intent B2B outreach target |
| 🔥 **Hot Money / High Value** | Highest combined gap + reachability score | Ready-to-send subject, body & `wa.me` link |

---

## 📧 Open-Source Email Finder & Validator

Zero LinkedIn login scraping. Zero fake `"Verified"` badges. Pure open signals + strict honesty:

```text
Name / LinkedIn Slug + Domain
   ├─► 1. Local Slug Parser      (zero requests to LinkedIn)
   ├─► 2. Public Site Crawl      (/contact, /about, /team, /impressum)
   ├─► 3. Pattern Inference      (learns format from real @domain emails)
   ├─► 4. Auto-Validation        (Syntax + Disposable + DNS MX + SPF + DMARC + SMTP)
   └─► 5. Honest Verdict Badge   (Published · SMTP Verified · MX Valid · Catch-All)
```

| Badge | What It Actually Means |
| :--- | :--- |
| 🟢 **`Published (99%)`** | Literally found on the company's public website |
| 🟢 **`SMTP Verified (92%)`** | Non-catch-all mail server replied `250 OK` to `RCPT TO` |
| 🟡 **`MX Valid (SPF+DMARC)`** | Valid MX + DNS auth confirmed (port 25 blocked/greylisted on ISP) |
| 🟠 **`Catch-All`** | Mail server accepts every address — tagged honestly, never faked |
| 🚫 **`Invalid / Disposable / 550`** | Automatically stripped so you only see quality data |

> **Pro Tip:** On residential Wi-Fi, ISPs & Spamhaus PBL block outbound port 25. Deploy Strata on a clean VPS with port 25 + rDNS to unlock full `SMTP Verified (250 OK)` checks.

---

## 🏛️ 13 Free Sources · Zero API Keys

| Category | Adapters Included |
| :--- | :--- |
| 🗺️ **OpenStreetMap Stack** | Overpass QL (5-mirror failover), Photon Geocoder, Nominatim |
| 🇺🇸 **US Federal Open Data** | SEC EDGAR Submissions + EFTS Full-Text `10-K` Search |
| 🇬🇧 **UK Registry** | Companies House Public Search (OGL) |
| 🇫🇷 **France Registry** | DINUM / INSEE `recherche-entreprises` API |
| 🇲🇽 **Mexico Registry** | INEGI DENUE Open Data API |
| 🇫🇮 **Finland Registry** | PRH YTJ Open Data API |
| 🇯🇵 **Japan Registry** | National Tax Agency Corporate Registry |
| 🔎 **Web & Directories** | MegaScraper (Bing + Cylex + Hotfrog + Europages + NZBN), WebDiscovery, PublicDirectory |
| 💻 **Tech & Trading Profiles** | GitHub Public Users & Commit Channel |

---

## 🌍 31 Markets + All Countries Mode

Pick **`🌍 All Countries (Worldwide)` (`GLOBAL`)** or target any of **31 built-in markets**:

`US` · `UK` · `DE` · `NL` · `FR` · `CH` · `AT` · `BE` · `IE` · `DK` · `SE` · `NO` · `FI` · `IT` · `ES` · `PT` · `PL` · `CA` · `AU` · `NZ` · `SG` · `AE` · `JP` · `MX` · `IN` · `ZA` · `BR` · `HK` · `MY` · `PH` · `GLOBAL`

---

## 🚀 60-Second Setup

```bash
# 1. Clone & enter repo
git clone https://github.com/techsavvymohan/Strata.git
cd Strata

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch Strata
python run_dashboard.py --port 8080
```

Open in your browser:
- 🏠 **Landing Page**: `http://localhost:8080/`
- ⚡ **Workspace**: `http://localhost:8080/dashboard.html`
- 📧 **Email Finder & Mail Validator**: `http://localhost:8080/dashboard.html#email-finder`

### ⚙️ Optional Env Vars (All Optional — Works Out of the Box)
| Variable | Purpose |
| :--- | :--- |
| `GITHUB_TOKEN` | Raises GitHub API limit (`60/hr` → `5,000/hr`) |
| `COMPANIES_HOUSE_API_KEY` | Free UK Companies House JSON API key |
| `INEGI_DENUE_TOKEN` | Custom Mexico INEGI DENUE token |
| `PORT` / `HOST` | Custom server port / bind host |

---

## 🔌 REST API Cheat Sheet

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/smart-niche-search` | Multi-stage lead discovery (31 countries + `GLOBAL`, up to 600 leads, auto-validates emails, scores revenue gaps) |
| `POST` | `/api/find-email` | 5-layer Open-Source Email Finder (single or `rows` bulk up to 50) with auto-validation |
| `POST` | `/api/validate-email` | Syntax + Disposable + MX + SPF + DMARC + Catch-All + SMTP validator (auto-filters invalid mails) |
| `POST` | `/api/bulk-scrape` | Concurrent SSRF-hardened crawler for up to 25 custom URLs |
| `POST` | `/api/export-pdf` | Generates branded executive ReportLab PDF reports |
| `GET` | `/api/sources/health` | Real-time adapter status, latency, and error diagnostics |
| `GET` | `/api/stats` | Live session searches, delivered leads, cache hits, and mirror failovers |

---

## 🛡️ Security & Honesty First

- 🔒 **Strict Static Whitelist** — Only `/`, `/index.html`, `/landing.html`, and `/dashboard.html` are served; `.py`, `.git`, `.env`, and `.sqlite` return `404`.
- 🧱 **SSRF Hardened** — Blocks `localhost`, `127.0.0.1`, private subnets (`10.x`, `172.16.x`, `192.168.x`), link-local `169.254.x`, and non-HTTP schemes.
- 🧼 **XSS & CSV-Formula Safe** — Escapes all rendered HTML/attributes and neutralizes `= + - @` CSV formula cells.
- 🧪 **Zero Invented Contacts** — Image filenames (`@359w.webp`), hex hashes, placeholders, bogus phone regex hits, and media portals are stripped strictly.

---

## 📁 Project Map

```text
Strata/
├── landing.html                # Frosted Ceramic light landing page (/)
├── dashboard.html              # Production workspace (/dashboard.html)
├── run_dashboard.py            # Hardened HTTP server & REST API
├── scraper_engine.py           # Backward-compatible engine entrypoint
├── engine/
│   ├── orchestrator.py         # 7-stage discovery, validation & scoring pipeline
│   ├── email_finder.py         # 5-layer Email Finder & Mail Validator
│   ├── http_client.py          # Pooled HTTP, SQLite WAL cache & 5-mirror Overpass failover
│   ├── website_crawler.py      # Obscura, Agent-Reach & Jina Reader site auditor
│   ├── quality_scorer.py       # Money-Finder gap scorer & pitch generator
│   ├── normalization.py        # E.164 phones, RFC emails, blocklists
│   ├── deduplication.py        # Multi-signal fingerprinting & record merging
│   ├── country_intelligence.py # 31-country + GLOBAL metadata & localized synonyms
│   ├── country_validator.py    # Multi-factor country isolation
│   ├── query_planner.py        # Query expansion & city rotation
│   ├── freshness_manager.py    # Non-repeating lead rotation
│   └── source_adapters/        # 13 free open-data source adapters
└── tests/                      # 47 unit, integration & security tests
```

---

## 🧪 Testing & Verification

```bash
python -m pytest -v
```

**47 tests passing** covering adapter health, zero-paid guarantees, strict country isolation, normalization, deduplication, SQLite cache + stale fallback, Overpass failover, Email Finder & Mail Validator, static whitelist, SSRF protection, and PDF export.

---

## 📋 License

MIT License — build, fork, demo, and ship freely. 🔺
