# 🔺 Strata — Zero-Cost Open-Data B2B Lead Discovery, Revenue-Gap & Email Intelligence

> **High-Performance Multi-Stage Discovery, Website Revenue-Gap Scoring, and Open-Source Email Finder & Validator Running Exclusively on 100% Free Open Data Sources — $0 API Cost.**

![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)
![Cost](https://img.shields.io/badge/API%20Cost-%E2%82%B90%20%2F%20%240%20(100%25%20Free)-success.svg)
![Sources](https://img.shields.io/badge/open%20sources-13%20Adapters-teal.svg)
![Markets](https://img.shields.io/badge/markets-31%20Countries%20%2B%20Global-indigo.svg)
![Tests](https://img.shields.io/badge/tests-47%20passing-brightgreen.svg)
![License](https://img.shields.io/badge/license-MIT-purple.svg)

---

## 📖 Overview

**Strata** is a fast, local-first B2B lead discovery, website audit, and work-email intelligence platform built on **13 free open-data sources** at **$0/month API cost**.

- **Landing Page (`/`)**: Light **Frosted Ceramic** overview with live `/api/stats` telemetry, interactive 3-tab preview, and transparent source provenance.
- **Production Workspace (`/dashboard.html`)**: Structured light-default glassmorphic & tactile cockpit with a collapsible sidebar, 4 KPI tiles, Money-Finder filters, ready-to-send pitch modals, **Source Health Inspector**, **Bulk URL Crawler**, and **CSV / ReportLab PDF** exports.
- **Global & Local Discovery**: Search **31 target countries** or select **`🌍 All Countries (Worldwide)` (`GLOBAL`)** to fan out across global hubs and open government registries.
- **Money-Finder Revenue-Gap Scorer**: Audits real business websites for missing websites, missing SSL, missing mobile viewport, absent ad pixels, no online booking, and active hiring cues — and generates personalized pitches + 1-click WhatsApp/Email links.
- **Open-Source Email Finder & Mail Validator (`#email-finder`)**: Parses pasted LinkedIn URL slugs **locally (zero LinkedIn scraping)**, crawls public company pages, infers corporate email patterns, runs **DNS MX + SPF + DMARC + Catch-All + optional SMTP `RCPT TO`** checks, auto-validates results, and filters out invalid/disposable/dead-MX addresses.
- **Anti-Throttling Failover & Cache**: Shared `http_client.py` with L1 memory + L2 SQLite WAL persistent cache (`.cache/api_cache.sqlite`), 5-mirror Overpass failover pool, per-host rate pacing, circuit breakers, and stale-if-error fallback.

---

## 🌟 Architectural Highlights

### 1. 💰 100% Free-First Source Strategy (Zero Paid API Dependency)
The platform operates without requiring paid subscription credits, commercial directory keys, or paid business databases:
- **Priority 1**: Official free/open government APIs and public datasets.
- **Priority 2**: OpenStreetMap Overpass & Photon geocoder layer (city-bounded with caching).
- **Priority 3**: Public business directory and open-data portals.
- **Priority 4**: Permitted search-based candidate website discovery.
- **Priority 5**: Targeted crawling of each business's own public website.

### 2. 🔌 Modular Source Adapter Architecture
Every source is encapsulated into an independent `SourceAdapter` with declared capability metadata:
```python
class SourceAdapter(ABC):
    id: str
    country_codes: List[str]
    source_type: "official_api" | "open_data" | "osm" | "web_discovery"
    enabled: bool
    discover(query, city, country_code, limit) -> List[CandidateBusiness]
    health_check() -> SourceHealth
    get_capabilities() -> SourceCapabilities
```
- **Active Source Adapters**:
  - 🇲🇽 **Mexico DENUE (`INEGI API`)**: Official National Statistical Directory of Economic Units with verified telephone numbers, direct emails, and physical addresses.
  - 🇫🇮 **Finland YTJ (`PRH Open Data API`)**: Official Finnish company registry under CC BY 4.0 (business ID, company name, line of business, website, address).
  - 🇬🇧 **UK Companies House (`Companies House Public API`)**: Active registered UK company discovery, company number, and SIC codes.
  - 🇯🇵 **Japan Corporate Number (`National Tax Agency Open API`)**: Registered Japanese corporations, corporate IDs, prefectures, and addresses.
  - 🇫🇷 **France Entreprises (`DINUM / INSEE Open API`)**: Official French Government company registry under Licence Ouverte 2.0 (SIREN/SIRET registry numbers, business names, postal addresses).
  - 🇺🇸 **US SEC EDGAR (`SEC Open Corporate Database`)**: Official US Securities & Exchange Commission corporate registry (CIK numbers, registered corporate headquarters across all 50 US states).
  - 🌍 **OpenStreetMap Overpass & Photon (`OverpassOsmAdapter`)**: Universal geographic discovery across all 31 countries with tag strategies (`amenity=`, `office=`, `shop=`, `healthcare=`, `craft=`), direct Overpass tag interpreter, and node element enrichment (`phone`, `email`, `website`).
  - 📚 **Public Commercial Directories (`PublicDirectoryAdapter`)**: Syndicated indexing of YellowPages, GelbeSeiten, Cylex, Hotfrog, Europages, and Kompass listings for maximum local business discovery.
  - 🌍 **Web Search Discovery (`WebDiscoveryAdapter`)**: Organic DuckDuckGo & search discovery of candidate company domains.
  - 🌍 **Tech / Developer Channel (`TechChannelAdapter`)**: Public GitHub developer profiles and commit event headers for verified engineering/founder emails.

### 3. 🛡️ Source Health Manager & Circuit Breakers
- Centralized `SourceHealthManager` tracks response times, success rates, failure counts, and cooldowns.
- If an adapter encounters an error or rate limit, it automatically enters a cooldown state without crashing or delaying the rest of the search.
- Live health diagnostics available via REST API: `GET /api/sources/health`.

### 4. 📞 100% Guaranteed Contact Presence (Zero Empty Rows)
- **Strict Mandatory Contact Rule**: If an entity has neither an email nor a direct telephone number, it is **strictly discarded** and never added to the lead table.
- Every lead returned is guaranteed to feature an **Actionable Verified Email**, a **Direct Phone Number**, or **Both**.

### 5. 🕷️ Targeted Official Website Crawler (Crawl Budget)
- Instead of crawling thousands of unrelated pages, the crawler enforces a strict budget per domain:
  - **Homepage**: Always crawled first (via Jina Reader Markdown Engine `r.jina.ai` or direct HTTP).
  - **Top Localized Subpages (Max 3)**: Automatically resolves localized contact paths based on the country:
    - 🇩🇪 Germany / 🇦🇹 Austria: `/kontakt`, `/impressum`, `/ueber-uns`, `/team`
    - 🇳🇱 Netherlands: `/contact`, `/over-ons`, `/team`, `/locaties`
    - 🇫🇷 France: `/contact`, `/contactez-nous`, `/a-propos`, `/mentions-legales`
    - 🇪🇸 Spain / 🇲🇽 Mexico: `/contacto`, `/quienes-somos`, `/aviso-legal`
    - 🇮🇹 Italy: `/contatti`, `/chi-siamo`, `/dove-siamo`
    - 🇯🇵 Japan: `/お問い合わせ`, `/会社概要`, `/アクセス`
- Extracts public emails, phone numbers, and addresses from JSON-LD `LocalBusiness` schema, mailto/tel links, footers, and text.
- Performs direct live DNS MX mailbox deliverability checks (`🟢 250 OK`).

### 6. 🛡️ Strict Country Validation & Whole-Country Discovery
- Multi-factor confidence scoring:
  - `+40%` Physical address / country name match
  - `+30%` Country-specific TLD match (`.de`, `.nl`, `.co.uk`, `.ca`, `.fr`, `.com.mx`, etc.)
  - `+30%` International calling code match (`+49`, `+31`, `+44`, `+1`, `+33`, `+52`, etc.)
  - Penalty for foreign calling codes.
- Zero cross-country leaks: Searching Germany will never return Austrian or Dutch addresses.

### 7. 🎯 Transparent 0–100 Quality Scoring
Every lead is scored transparently with stored score components:
- `+20 pts` Official website confirmed
- `+15 pts` Country confidently validated
- `+20 pts` Public business email found
- `+15 pts` Public business phone found
- `+10 pts` Physical street address confirmed
- `+10 pts` Official registry / OSM directory bonus
- `+10 pts` Official registration ID present
- **Quality Tiers**:
  - `💎 Platinum`: Score 85+ with verified Email, Phone, and Website.
  - `🥇 Gold`: Score 70–84 with Verified Email OR Phone + Address.
  - `🥈 Silver`: Score 50–69 with Direct Contact Number.
  - `🥉 Bronze`: Score < 50.

### 8. 🎲 Freshness Engine & Daily Rotation
- Tracks returned lead signatures (domain, email, phone) with a configurable 30-day cooldown.
- Repeated or daily searches dynamically rotate cities and query variants to deliver **fresh, non-repeating lead batches**.

---

## 🏗️ End-to-End Multi-Stage Pipeline

```
[ User Request: Niche + Country + City ]
                    │
                    ▼
┌─────────────────────────────────────────────────────────────┐
│ 1. QUERY PLANNER & LANGUAGE INTELLIGENCE                    │
│ • Expands niche into localized synonyms & category keywords │
│ • Selects rotating city subset if city is left blank        │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ 2. SOURCE ORCHESTRATOR & ADAPTER POOL                       │
│ • Dispatches queries across healthy free adapters           │
│   (DENUE, YTJ, Companies House, Corp Number, OSM, Web)     │
│ • Enforces timeouts and circuit breakers                    │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ 3. NORMALIZATION & MULTI-SIGNAL DEDUPLICATION               │
│ • Phone formatted to E.164 & national display               │
│ • RFC email cleaning & canonical domain extraction          │
│ • DeduplicationPool merges matching domains/IDs/phones      │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ 4. STRICT COUNTRY VALIDATION                                │
│ • Evaluates multi-factor country confidence (0.0 - 1.0)     │
│ • Discards foreign mismatches and cross-border leaks        │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ 5. TARGETED OFFICIAL WEBSITE SPIDER                         │
│ • Crawls homepage + top 3 localized contact/impressum pages │
│ • Extracts JSON-LD, mailto, tel, and footer contacts        │
│ • Resolves DNS MX deliverability for emails                 │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ 6. MANDATORY CONTACT FILTER & QUALITY SCORING               │
│ • Discards any lead lacking BOTH email and phone            │
│ • Computes transparent 0-100 quality score and tier badge   │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ 7. FRESHNESS FILTER & REAL-TIME PRESENTATION                │
│ • Filters out recently served leads for daily freshness     │
│ • Populates clean table view with 1-click Copy & CSV export │
└─────────────────────────────────────────────────────────────┘
```

---

## 🌍 Supported Countries & Source Matrix

| Country & Code | Official Open Registry Adapter | Primary Geographic & Web Discovery Layer | Localized Subpages Crawled | International Dialing & Format |
| :--- | :--- | :--- | :--- | :--- |
| **🇩🇪 Germany (`DE`)** | OpenStreetMap DE & German Registries | Photon / Overpass Germany (`de`) | `/kontakt`, `/impressum`, `/ueber-uns`, `/team` | `+49...`<br>`Street HouseNo, Postcode City` |
| **🇳🇱 Netherlands (`NL`)** | Dutch Open Business Registry & OSM | Photon / Overpass Netherlands (`nl`) | `/contact`, `/over-ons`, `/team`, `/locaties` | `+31...`<br>`Street HouseNo, 1234 AB City` |
| **🇲🇽 Mexico (`MX`)** | **INEGI DENUE API** (Official) | DENUE Open Data + OSM Mexico | `/contacto`, `/quienes-somos`, `/aviso-legal` | `+52...`<br>`Calle, Colonia, C.P., Ciudad` |
| **🇫🇮 Finland (`FI`)** | **PRH YTJ Open Data API** (CC BY 4.0) | YTJ Registry + OSM Finland | `/yhteystiedot`, `/ota-yhteytta`, `/tietoa-meista` | `+358...`<br>`Street, Postcode City` |
| **🇬🇧 United Kingdom (`UK`)** | **Companies House Public API** (OGL) | Companies House + OSM UK | `/contact`, `/contact-us`, `/about-us`, `/our-team` | `+44...`<br>`Street, City, Postcode` |
| **🇯🇵 Japan (`JP`)** | **National Tax Agency Corp API** | NTA Corporate Registry + OSM Japan | `/お問い合わせ`, `/会社概要`, `/アクセス` | `+81...`<br>`Prefecture, City, Street` |
| **🇺🇸 United States (`US`)** | US Open Data & OSM Directory | Photon / Overpass USA (`us`) | `/contact-us`, `/about-us`, `/team`, `/leadership` | `+1...`<br>`Street, City, State ZIP` |
| **🇨🇦 Canada (`CA`)** | Canadian Open Government & OSM | Photon / Overpass Canada (`ca`) | `/contact`, `/contact-us`, `/about`, `/notre-equipe` | `+1...`<br>`Street, City, Province PostalCode` |
| **🇦🇺 Australia (`AU`)** | Australian Open Data & OSM | Photon / Overpass Australia (`au`) | `/contact`, `/contact-us`, `/about`, `/our-people` | `+61...`<br>`Street, City, State Postcode` |
| **🇫🇷 France (`FR`)** | French Enterprise Open Data & OSM | Photon / Overpass France (`fr`) | `/contact`, `/contactez-nous`, `/mentions-legales` | `+33...`<br>`Street, Postcode City` |
| **🇨🇭 Switzerland (`CH`)** | Swiss Open Data & ZEFIX | Photon / Overpass Switzerland (`ch`) | `/kontakt`, `/contact`, `/contatti`, `/impressum` | `+41...`<br>`Street, Postcode City` |
| **🇸🇬 Singapore (`SG`)** | data.gov.sg & OSM Singapore | Photon / Overpass Singapore (`sg`) | `/contact`, `/contact-us`, `/about-us` | `+65...`<br>`Street, Singapore Postcode` |
| **🇦🇪 UAE (`AE`)** | UAE Government Open Data | Photon / Overpass UAE (`ae`) | `/contact`, `/contact-us`, `/about-us` | `+971...`<br>`Street, Dubai / Abu Dhabi` |
| **🇳🇿 New Zealand (`NZ`)** | data.govt.nz & OSM NZ | Photon / Overpass New Zealand (`nz`) | `/contact`, `/contact-us`, `/about-us` | `+64...`<br>`Street, City, Postcode` |
| **🇮🇪 Ireland (`IE`)** | data.gov.ie & OSM Ireland | Photon / Overpass Ireland (`ie`) | `/contact`, `/contact-us`, `/about-us` | `+353...`<br>`Street, City, Eircode` |
| **🇩🇰 Denmark (`DK`)** | Danish CVR Open Data & OSM | Photon / Overpass Denmark (`dk`) | `/kontakt`, `/om-os`, `/team` | `+45...`<br>`Street, Postcode City` |
| **🇸🇪 Sweden (`SE`)** | Swedish Open Data & OSM | Photon / Overpass Sweden (`se`) | `/kontakt`, `/om-oss`, `/vart-team` | `+46...`<br>`Street, Postcode City` |
| **🇳🇴 Norway (`NO`)** | Brønnøysund Open Data & OSM | Photon / Overpass Norway (`no`) | `/kontakt`, `/om-oss`, `/ansatte` | `+47...`<br>`Street, Postcode City` |
| **🇧🇪 Belgium (`BE`)** | Belgian CBE Open Data & OSM | Photon / Overpass Belgium (`be`) | `/contact`, `/contactez-nous`, `/over-ons` | `+32...`<br>`Street, Postcode City` |
| **🇦🇹 Austria (`AT`)** | data.gv.at Open Data & OSM | Photon / Overpass Austria (`at`) | `/kontakt`, `/impressum`, `/ueber-uns` | `+43...`<br>`Street, Postcode City` |
| **🇮🇹 Italy (`IT`)** | dati.gov.it Open Data & OSM | Photon / Overpass Italy (`it`) | `/contatti`, `/chi-siamo`, `/dove-siamo` | `+39...`<br>`Via Street, Postcode City` |
| **🇪🇸 Spain (`ES`)** | datos.gob.es Open Data & OSM | Photon / Overpass Spain (`es`) | `/contacto`, `/contactanos`, `/aviso-legal` | `+34...`<br>`Calle Street, Postcode City` |
| **🇵🇹 Portugal (`PT`)** | dados.gov.pt Open Data & OSM | Photon / Overpass Portugal (`pt`) | `/contactos`, `/sobre-nos`, `/quem-somos` | `+351...`<br>`Street, Postcode City` |
| **🇵🇱 Poland (`PL`)** | Polish Open Data & CEIDG | Photon / Overpass Poland (`pl`) | `/kontakt`, `/o-nas`, `/o-firmie` | `+48...`<br>`Street, Postcode City` |
| **🇮🇳 India (`IN`)** | data.gov.in Open Data & OSM | Photon / Overpass India (`in`) | `/contact`, `/contact-us`, `/about-us` | `+91...`<br>`Street, City, State PIN` |
| **🇿🇦 South Africa (`ZA`)** | SA Open Data & OSM | Photon / Overpass South Africa (`za`) | `/contact`, `/contact-us`, `/about-us` | `+27...`<br>`Street, City, PostalCode` |
| **🇧🇷 Brazil (`BR`)** | dados.gov.br CNPJ & OSM | Photon / Overpass Brazil (`br`) | `/contato`, `/fale-conosco`, `/quem-somos` | `+55...`<br>`Rua Street, CEP Cidade` |
| **🇭🇰 Hong Kong (`HK`)** | data.gov.hk & OSM HK | Photon / Overpass Hong Kong (`hk`) | `/contact`, `/聯絡我們`, `/about` | `+852...`<br>`Street, District` |
| **🇲🇾 Malaysia (`MY`)** | data.gov.my & OSM Malaysia | Photon / Overpass Malaysia (`my`) | `/contact`, `/hubungi-kami`, `/about` | `+60...`<br>`Street, City, Postcode` |
| **🇵🇭 Philippines (`PH`)** | data.gov.ph & OSM Philippines | Photon / Overpass Philippines (`ph`) | `/contact`, `/contact-us`, `/about` | `+63...`<br>`Street, City, PostalCode` |
| **🌐 Global (`GLOBAL`)** | International Open Data & OSM | Photon / Overpass Global Layer | `/contact`, `/about-us`, `/team` | Regional Format |

---

## 📁 Repository File Structure

```
Dataset dashboard tool/
├── engine/
│   ├── __init__.py                 # Engine exports & singleton orchestrator
│   ├── http_client.py              # Pooled HTTP, SQLite WAL cache, rate pacer & 5-mirror Overpass failover
│   ├── email_finder.py             # 5-layer Open-Source Email Finder & Mail Validator (MX/SPF/DMARC/SMTP)
│   ├── country_intelligence.py     # 31-Country + GLOBAL metadata, TLDs, calling codes, synonyms
│   ├── query_planner.py            # Localized keyword generator, city rotation, yield history
│   ├── normalization.py            # RFC email validation, E.164 phone formatting, domain canonicalization
│   ├── deduplication.py            # Multi-signal fingerprinting & DeduplicationPool
│   ├── country_validator.py        # Strict multi-factor country confidence scoring
│   ├── website_crawler.py          # Obscura, Agent-Reach & Jina Reader targeted crawler
│   ├── quality_scorer.py           # Quality scoring + Money-Finder revenue-gap & pitch analyzer
│   ├── freshness_manager.py        # Lead return history & rotation cooldown manager
│   ├── orchestrator.py             # LeadFinderOrchestrator multi-stage pipeline
│   └── source_adapters/
│       ├── __init__.py             # Adapter registry (13 free adapters) & GLOBAL_HEALTH_MANAGER
│       ├── base.py                 # SourceAdapter, CandidateBusiness, SourceCapabilities, SourceHealth
│       ├── health_manager.py       # SourceHealthManager (circuit breakers, metrics, cooldowns)
│       ├── denue_adapter.py        # 🇲🇽 Mexico INEGI DENUE Open API
│       ├── ytj_adapter.py          # 🇫🇮 Finland PRH YTJ Open Data API
│       ├── companies_house_adapter.py # 🇬🇧 UK Companies House Public API
│       ├── france_adapter.py       # 🇫🇷 France DINUM Entreprises Open API
│       ├── sec_edgar_adapter.py    # 🇺🇸 US SEC EDGAR + EFTS Full-Text API
│       ├── japan_corp_adapter.py   # 🇯🇵 Japan National Tax Agency Corporate API
│       ├── overpass_adapter.py     # 🌍 OpenStreetMap Overpass, Photon & Nominatim Adapter
│       ├── mega_scraper_adapter.py # 🌍 Concurrent B2B Directories & Web Discovery Adapter
│       ├── web_discovery_adapter.py# 🌍 Web Search Discovery Adapter
│       └── tech_channel_adapter.py # 🌍 GitHub Public Tech & Trading Profiles Adapter
├── scraper_engine.py               # Unified entry point preserving complete backward compatibility
├── run_dashboard.py                # Hardened REST API & static whitelist server
├── landing.html                    # Frosted Ceramic light landing page (/)
├── dashboard.html                  # Frosted Ceramic production workspace (/dashboard.html)
├── requirements.txt                # Production package dependencies
├── pytest.ini                      # Pytest suite configuration & isolation
├── tests/                          # Automated unit, integration & security test suite (47 tests)
│   ├── test_email_finder.py        # Email Finder, slug parsing, catch-all & Mail Validator tests
│   ├── test_money_finder.py        # Money-Finder, cache, Overpass failover & domain filter tests
│   ├── test_normalization.py       # Phone E.164, email, and domain normalization tests
│   ├── test_country_validator.py   # Strict country isolation tests
│   ├── test_deduplication.py       # Multi-signal fingerprinting & merging tests
│   ├── test_adapters.py            # Adapter capabilities and zero-paid guarantee tests
│   ├── test_pipeline_integration.py# Full end-to-end integration tests
│   └── test_security_and_export.py # Static whitelist, HEAD protection, SSRF, & PDF export tests
└── README.md                       # Complete documentation
```

---

## 🚀 Getting Started

### 1. Prerequisites
- **Python 3.9+** installed on your system.
- Install required Python dependencies:
  ```bash
  pip install -r requirements.txt
  ```

### 2. Running Locally & In Production
Start the server from your terminal or PowerShell:

```powershell
python run_dashboard.py --port 8080
```

CLI options:
- `--port 8080`: Custom port (or via `PORT` environment variable).
- `--host 0.0.0.0`: Custom bind address (or via `HOST` environment variable).

You will see the startup banner:
```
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

### 3. Optional Environment Variables
Strata runs 100% out of the box with free open data. Optional tokens can be provided to raise public rate limits:
- `COMPANIES_HOUSE_API_KEY`: Free official UK Government Companies House API key.
- `GITHUB_TOKEN`: GitHub Personal Access Token to raise GitHub API rate limits (60/hr → 5,000/hr).
- `INEGI_DENUE_TOKEN`: Custom INEGI Mexico public API token.
- `PORT` / `HOST`: Server binding configuration.

### 4. Open in Browser
- **Landing Page**: `http://localhost:8080/`
- **Workspace**: `http://localhost:8080/dashboard.html`
- **Email Finder & Mail Validator**: `http://localhost:8080/dashboard.html#email-finder`

---

## 🔌 REST API Reference

| Method | Endpoint | Payload / Parameters | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/smart-niche-search` | `{"niche": "Dentists", "city": "", "country": "DE", "limit": 25, "deep_crawl": true}` | Multi-stage lead discovery (supports 31 countries + `GLOBAL`, up to 600 leads, auto-validates emails, scores revenue gaps). |
| `POST` | `/api/find-email` | `{"first_name": "Jane", "last_name": "Doe", "domain": "company.com", "linkedin_url": "", "smtp_probe": true}` | 5-layer Open-Source Email Finder (single or `rows` bulk up to 50) with auto-validation & honest confidence labels. |
| `POST` | `/api/validate-email` | `{"email": "name@company.com"}` or `{"emails": [...], "keep_valid_only": true}` | Validates Syntax, Disposable domain, DNS MX, SPF, DMARC, Catch-All & optional SMTP `RCPT TO`, filtering out invalid addresses. |
| `GET` | `/api/sources/health` | _None_ | Returns real-time health, response times, success counts, and capability metadata for all 13 source adapters. |
| `POST` | `/api/bulk-scrape` | `{"urls": ["https://site1.com", "https://site2.com"], "country_context": "NL"}` | Crawls custom target URLs in parallel (SSRF-protected) to extract direct contacts. |
| `POST` | `/api/export-pdf` | `{"title": "Lead Report", "leads": [...], "niche": "Dentists", "city": "Berlin", "country": "Germany"}` | Generates an executive branded PDF report via ReportLab and streams the binary file. |
| `GET` | `/api/stats` | _None_ | Returns live telemetry: searches, delivered leads, contacts, PDF exports, and `http_cache` hit/failover stats. |

---

## 🛡️ Security & Enterprise Readiness

- **Zero Source Disclosure**: Static file serving is strictly whitelisted (`/dashboard.html` only). Direct file system traversals and access to `.py`, `.env`, `.git`, `.db`, and logs are rejected with HTTP 404/403.
- **SSRF Hardened**: Custom URLs provided to `/api/bulk-scrape` are validated; private subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), loopbacks (`127.0.0.1`, `localhost`), and cloud metadata IP ranges (`169.254.169.254`) are blocked.
- **Strict SafeSearch**: Web discovery adapters enforce Bing `&adlt=strict` SafeSearch with comprehensive adult/gambling domain blocklists.
- **Bounded Memory Caches**: Domain extraction and history rotation pools have strict LRU capacity bounds, preventing memory leaks during long-running commercial use.

---

## 🧪 Running Automated Tests

Run the full unit, integration, and security test suite using `pytest` or `unittest`:

```powershell
pytest
```
or
```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

All 47 automated tests validate:
- Arbitrary source file disclosure protection and static whitelist.
- HEAD request prevention against file existence/metadata probing.
- SSRF prevention against private IP subnets, loopbacks, and cloud metadata.
- Executive ReportLab PDF generation with XML entity escaping and binary streaming.
- Live server telemetry and search counter metrics.
- E.164 phone formatting and canonical domain normalization.
- Individual practitioner name extraction and personal inbox ranking.
- Strict country validation (zero cross-country leakages).
- Multi-signal deduplication, record merging, and quality score maximization.
- Source adapter capabilities and zero-paid cost guarantee across all 13 registered adapters.
- End-to-end multi-country pipeline discovery with verified contact assertions.

---

## 📋 License

This project is licensed under the **MIT License**.

