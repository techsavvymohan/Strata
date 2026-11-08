# ⚡ LeadFinder AI — Enterprise Free-First B2B & Verified Leads Intelligence

> **High-Performance Multi-Stage Discovery & Enrichment Engine Running Exclusively on 100% Free/Open Data Sources, Public Registries, OpenStreetMap, Search Discovery & Official Website Crawling.**

![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)
![Cost](https://img.shields.io/badge/API%20Cost-%E2%82%B90%20%2F%20%240%20(100%25%20Free)-success.svg)
![Architecture](https://img.shields.io/badge/architecture-Source%20Adapter%20Pipeline-indigo.svg)
![Zero Database](https://img.shields.io/badge/storage-Pure%20Real--Time%20(No%20DB)-blue.svg)
![Cloudflare Tunnel](https://img.shields.io/badge/cloudflare-global%20https-F38020.svg)
![License](https://img.shields.io/badge/license-MIT-purple.svg)

---

## 📖 Overview

**LeadFinder AI** is an enterprise-grade, multi-stage lead discovery and enrichment platform designed to discover, enrich, verify, and export authentic business leads across global markets at **₹0 / $0 per month**.

Unlike traditional tools that rely on expensive paid data providers or single brittle web scrapers, LeadFinder AI operates a decoupled **Source-Adapter Pipeline**:
1. **Official Open Government APIs & Registries** (e.g. Mexico INEGI DENUE, Finland YTJ, UK Companies House, Japan Corporate Number).
2. **OpenStreetMap Overpass & Photon Geocoding Engine** (city-bounded geographic discovery with category tag strategies and OSM node metadata enrichment).
3. **Web Search & Tech Developer Discovery** (DuckDuckGo HTML parsing & GitHub developer commit channel).
4. **Targeted Official Website Crawler** (Jina Reader Markdown Engine + direct HTTP contact subpage spiders with strict domain crawl budgets).
5. **Strict Country Validation & Deduplication** (100% country isolation and multi-signal fingerprinting).
6. **Transparent Quality Scoring & Freshness Rotation** (0–100 quality scoring, Tier assignment, and daily non-repeating results).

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
│   ├── country_intelligence.py     # 31-Country metadata, TLDs, calling codes, synonyms
│   ├── query_planner.py            # Localized keyword generator, city rotation, yield history
│   ├── normalization.py            # RFC email validation, E.164 phone formatting, domain canonicalization
│   ├── deduplication.py            # Multi-signal fingerprinting & DeduplicationPool
│   ├── country_validator.py        # Strict multi-factor country confidence scoring
│   ├── website_crawler.py          # Jina Reader & targeted crawler with crawl budget
│   ├── quality_scorer.py           # 0-100 Transparent quality scoring & tier classifier
│   ├── freshness_manager.py        # Lead return history & rotation cooldown manager
│   ├── orchestrator.py             # LeadFinderOrchestrator multi-stage pipeline
│   └── source_adapters/
│       ├── __init__.py             # Adapter registry and GLOBAL_HEALTH_MANAGER
│       ├── base.py                 # SourceAdapter, CandidateBusiness, SourceCapabilities, SourceHealth
│       ├── health_manager.py       # SourceHealthManager (circuit breakers, metrics, cooldowns)
│       ├── denue_adapter.py        # 🇲🇽 Mexico INEGI DENUE Open API
│       ├── ytj_adapter.py          # 🇫🇮 Finland PRH YTJ Open Data API
│       ├── companies_house_adapter.py # 🇬🇧 UK Companies House Public API
│       ├── japan_corp_adapter.py   # 🇯🇵 Japan National Tax Agency Corporate API
│       ├── overpass_adapter.py     # 🌍 OpenStreetMap Overpass & Photon Geocoder Adapter
│       ├── web_discovery_adapter.py# 🌍 DuckDuckGo & Jina Search Discovery Adapter
│       └── tech_channel_adapter.py # 🌍 GitHub Tech Developer & Commit Channel Adapter
├── scraper_engine.py               # Unified entry point preserving complete backward compatibility
├── run_dashboard.py                # Stateless backend REST API & server
├── dashboard.html                  # Clean Data List Web Application UI
├── requirements.txt                # Production package dependencies
├── pytest.ini                      # Pytest suite configuration & isolation
├── tests/                          # Automated unit and integration test suite
│   ├── test_normalization.py       # Phone E.164, email, and domain normalization tests
│   ├── test_country_validator.py   # Strict country isolation tests
│   ├── test_deduplication.py       # Multi-signal fingerprinting & merging tests
│   ├── test_adapters.py            # Adapter capabilities and zero-paid guarantee tests
│   ├── test_pipeline_integration.py# Full end-to-end integration test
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
 [SERVER] LeadFinder AI Enterprise Server Running
 [SERVER] Dashboard URL: http://localhost:8080/dashboard.html
 [SERVER] Health API:    http://localhost:8080/api/sources/health
 [SERVER] Live Telemetry: http://localhost:8080/api/stats
 [SERVER] Security: Static whitelist active (Zero source disclosure)
 [SERVER] Export: ReportLab Enterprise PDF engine active
============================================================
```

### 3. Optional Environment Variables
LeadFinder AI runs 100% out of the box with free open data. For enterprise users with proprietary or high-volume API tokens, optional keys can be provided:
- `COMPANIES_HOUSE_API_KEY`: Free official UK Government Companies House API key.
- `GITHUB_TOKEN`: GitHub Personal Access Token to raise GitHub API rate limits.
- `INEGI_DENUE_TOKEN`: Custom INEGI Mexico public API token.
- `PORT` / `HOST`: Server binding configuration.

### 4. Open in Browser
Navigate to:
👉 **`http://localhost:8080/dashboard.html`**

---

## 🔌 REST API Reference

| Method | Endpoint | Payload / Parameters | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/smart-niche-search` | `{"niche": "Dentists", "city": "", "country": "DE", "limit": 100, "deep_crawl": true}` | Primary entry point for multi-stage lead discovery with 100% contact presence guarantee. Strict bounded limit (1–250). |
| `GET` | `/api/sources/health` | _None_ | Returns real-time health, response times, success counts, and capability metadata for all source adapters. |
| `POST` | `/api/bulk-scrape` | `{"urls": ["https://site1.com", "https://site2.com"], "country_context": "NL"}` | Crawls a list of custom target URLs in parallel (SSRF-protected) using Scrapling + Jina Reader to extract direct contacts. |
| `POST` | `/api/export-pdf` | `{"title": "Lead Report", "leads": [...], "niche": "Dentists", "city": "Berlin", "country": "Germany"}` | Generates an executive, publication-grade branded PDF report via ReportLab and streams binary file attachment. |
| `GET` | `/api/stats` | _None_ | Returns real-time telemetry: active searches, total delivered leads, verified contact counts, PDF export counts, and uptime. |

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

All 22 automated tests validate:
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

