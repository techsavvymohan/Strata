# -*- coding: utf-8 -*-
"""
LeadFinder AI — High-Performance Production REST API & Web Server.
Pure Real-Time In-Memory Execution with Zero Database Persistence.
Hardened with strict static whitelisting, SSRF protection, live telemetry, and ReportLab PDF export.
"""

import os
import sys
import warnings
import logging

# Filter deprecation warnings from third-party libraries (e.g. Scrapling, lxml)
warnings.filterwarnings("ignore")
logging.getLogger("scrapling").setLevel(logging.ERROR)

# Ensure local project directory is first in sys.path to avoid collisions
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

import io
import json
import time
import socket
import ipaddress
import argparse
import traceback
import concurrent.futures
from urllib.parse import urlparse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import scraper_engine
import engine
from engine import email_finder
from engine.blood_browser_bridge import GLOBAL_BLOOD_BROWSER

# Global thread-safe telemetry & session metrics
SERVER_STATS = {
    "start_time": time.time(),
    "total_searches": 0,
    "total_leads_delivered": 0,
    "total_emails_discovered": 0,
    "total_phones_discovered": 0,
    "pdf_exports_completed": 0,
    "bulk_scrapes_completed": 0,
    "email_finder_lookups": 0,
}

# SSRF Blocked IP ranges & hostnames
BLOCKED_HOSTNAMES = {
    "localhost", "127.0.0.1", "::1", "0.0.0.0",
    "169.254.169.254", "metadata.google.internal", "instance-data",
    "metadata", "internal", "local", "broadcasthost"
}


def _is_private_or_blocked_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str)
        return (
            ip.is_private or
            ip.is_loopback or
            ip.is_link_local or
            ip.is_reserved or
            ip.is_multicast or
            ip.is_unspecified
        )
    except Exception:
        return False


def _is_ssrf_safe_url(url_str: str) -> bool:
    """Validates that a URL is http/https and does not target internal/private infrastructure."""
    if not url_str or not isinstance(url_str, str):
        return False
    url_clean = url_str.strip()
    url_lower = url_clean.lower()
    if not (url_lower.startswith("http://") or url_lower.startswith("https://")):
        return False
    try:
        parsed = urlparse(url_clean)
        hostname = (parsed.hostname or "").strip().lower()
        if not hostname:
            return False
        if hostname in BLOCKED_HOSTNAMES:
            return False
        
        # Block special internal/local suffixes
        if any(hostname.endswith(sfx) for sfx in [".localhost", ".local", ".internal", ".lan", ".home"]):
            return False

        # Direct IP check
        clean_host = hostname.strip("[]")
        try:
            if _is_private_or_blocked_ip(clean_host):
                return False
        except Exception:
            pass

        # String-based private subnet guard
        if clean_host.startswith(("10.", "192.168.", "127.", "0.", "169.254.", "100.64.")):
            return False
        if clean_host.startswith("172."):
            parts = clean_host.split(".")
            if len(parts) >= 2 and parts[1].isdigit():
                snd = int(parts[1])
                if 16 <= snd <= 31:
                    return False

        # Attempt DNS resolution check to prevent DNS rebinding
        try:
            addr_info = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
            for item in addr_info:
                ip_resolved = item[4][0]
                if _is_private_or_blocked_ip(ip_resolved):
                    return False
        except (socket.gaierror, socket.herror, OSError):
            # In offline/mock test environments, fictional domains may not resolve
            pass

        return True
    except Exception:
        return False


class RealTimeLeadFinderHandler(SimpleHTTPRequestHandler):
    """
    Production-hardened HTTP request handler for LeadFinder AI.
    Enforces strict static file whitelisting, preventing arbitrary file/source code disclosure.
    """

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_HEAD(self):
        """Strict whitelist for HEAD requests to prevent metadata or source code disclosure."""
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        if not path:
            path = "/"

        if path in ("/", "/index.html", "/landing.html", "/dashboard.html"):
            target_name = "dashboard.html" if path == "/dashboard.html" else "landing.html"
            target_file = os.path.join(PROJECT_DIR, target_name)
            if os.path.isfile(target_file):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(os.path.getsize(target_file)))
                self.end_headers()
                return
            else:
                self.send_response(404)
                self.end_headers()
                return

        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        if path in ("/api/sources/health", "/api/stats", "/api/blood-browser/status"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            return

        self.send_response(404)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        if not path:
            path = "/"

        # ── 1. LANDING PAGE & WHITELISTED STATIC ASSETS ─────────
        if path in ("/", "/index.html", "/landing.html", "/dashboard.html"):
            target_name = "dashboard.html" if path == "/dashboard.html" else "landing.html"
            target_file = os.path.join(PROJECT_DIR, target_name)
            if os.path.isfile(target_file):
                try:
                    with open(target_file, "rb") as f:
                        content = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                    return
                except Exception as e:
                    self._send_json(500, {"success": False, "error": f"Failed reading {target_name}: {e}"})
                    return
            else:
                self._send_json(404, {"success": False, "error": f"{target_name} not found"})
                return

        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        # ── 3. HEALTH DIAGNOSTICS API ───────────────────────────
        if path == "/api/sources/health":
            reports = engine.GLOBAL_HEALTH_MANAGER.get_all_health_reports()
            self._send_json(200, {
                "success": True,
                "sources": reports,
                "uptime_seconds": round(time.time() - SERVER_STATS["start_time"], 1)
            })
            return

        # ── 3b. BLOOD BROWSER ENGINE STATUS ─────────────────────
        if path == "/api/blood-browser/status":
            self._send_json(200, {
                "success": True,
                "blood_browser": GLOBAL_BLOOD_BROWSER.get_status(),
            })
            return

        # ── 4. LIVE TELEMETRY & STATS API ───────────────────────
        if path == "/api/stats":
            uptime = round(time.time() - SERVER_STATS["start_time"], 1)
            reports = engine.GLOBAL_HEALTH_MANAGER.get_all_health_reports()
            healthy_sources = sum(
                1 for r in reports.values()
                if (r.get("status") or r.get("health", {}).get("status")) == "healthy"
            )

            self._send_json(200, {
                "success": True,
                "uptime_seconds": uptime,
                "total_searches": SERVER_STATS["total_searches"],
                "total_leads_delivered": SERVER_STATS["total_leads_delivered"],
                "total_emails_discovered": SERVER_STATS["total_emails_discovered"],
                "total_phones_discovered": SERVER_STATS["total_phones_discovered"],
                "pdf_exports_completed": SERVER_STATS["pdf_exports_completed"],
                "bulk_scrapes_completed": SERVER_STATS["bulk_scrapes_completed"],
                "active_sources_count": len(reports),
                "healthy_sources_count": healthy_sources,
                "http_cache": engine.http_client.get_cache_stats(),
                "blood_browser": GLOBAL_BLOOD_BROWSER.get_status(),
                "mode": "stateless_in_memory_no_db"
            })
            return

        # ── 5. STRICT SECURITY: REJECT ALL OTHER GET REQUESTS ───
        # Prevents arbitrary file exposure (.py, .git, .env, .db, logs)
        self._send_json(404, {"success": False, "error": "Resource not found or access denied"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # ── 1. REAL-TIME MULTI-STAGE NICHE SEARCH ────────────────
        if path == "/api/smart-niche-search":
            try:
                body = self._read_json_body()
                niche = str(body.get("niche", "People & Business Professionals")).strip()
                if not niche:
                    niche = "People & Business Professionals"
                city = str(body.get("city", "")).strip()
                country = str(body.get("country") or body.get("country_code") or "US").strip().upper()
                # Strict bounds: 1 to 600 (supports bulk 500)
                limit = min(max(int(body.get("limit", 100)), 1), 600)
                deep_crawl = bool(body.get("deep_crawl", True))

                result = scraper_engine.smart_niche_search(
                    niche=niche,
                    city=city,
                    country_code=country,
                    limit=limit,
                    deep_crawl=deep_crawl
                )

                # Update live telemetry
                leads = result.get("leads", [])
                SERVER_STATS["total_searches"] += 1
                SERVER_STATS["total_leads_delivered"] += len(leads)
                SERVER_STATS["total_emails_discovered"] += sum(1 for l in leads if l.get("email"))
                SERVER_STATS["total_phones_discovered"] += sum(1 for l in leads if l.get("phone"))

                self._send_json(200, result)
                return

            except ValueError as ve:
                self._send_json(400, {"success": False, "error": str(ve)})
                return
            except Exception as e:
                traceback.print_exc()
                self._send_json(500, {"success": False, "error": str(e)})
                return

        # ── 2. CONCURRENT BULK URL CRAWLER ──────────────────────
        elif path == "/api/bulk-scrape":
            try:
                body = self._read_json_body()
                raw_urls = body.get("urls", [])
                country_context = str(body.get("country_context", "US")).strip().upper()

                if not raw_urls or not isinstance(raw_urls, list):
                    raise ValueError("No valid target URLs provided (expected array of strings)")

                # Validate and sanitize target URLs with SSRF protection
                valid_urls = []
                for u in raw_urls[:25]:
                    u_clean = str(u).strip()
                    if _is_ssrf_safe_url(u_clean):
                        valid_urls.append(u_clean)

                if not valid_urls:
                    raise ValueError("No acceptable external URLs provided")

                # Concurrent extraction across target domains (max 5 parallel workers)
                all_discovered = []
                def scrape_single(u_target):
                    res_leads = []
                    try:
                        crawled = scraper_engine.deep_crawl_domain_contacts(u_target, max_pages=3, country_code=country_context)
                        for l in crawled:
                            norm = scraper_engine.verify_and_normalize_lead(l, country_code=country_context)
                            if norm.get("email") or norm.get("phone"):
                                res_leads.append(norm)
                    except Exception:
                        pass
                    return res_leads

                with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(valid_urls), 8)) as pool:
                    future_to_url = {pool.submit(scrape_single, u): u for u in valid_urls}
                    for f in concurrent.futures.as_completed(future_to_url, timeout=18.0):
                        try:
                            found = f.result(timeout=0.5)
                            all_discovered.extend(found)
                        except Exception:
                            pass

                SERVER_STATS["bulk_scrapes_completed"] += 1
                SERVER_STATS["total_leads_delivered"] += len(all_discovered)

                self._send_json(200, {
                    "success": True,
                    "count": len(all_discovered),
                    "all_leads": all_discovered
                })
                return

            except ValueError as ve:
                self._send_json(400, {"success": False, "error": str(ve)})
                return
            except Exception as e:
                traceback.print_exc()
                self._send_json(500, {"success": False, "error": str(e)})
                return

        # ── 2b. OPEN-SOURCE EMAIL FINDER (Name/LinkedIn Slug + Domain) ─
        elif path == "/api/find-email":
            try:
                body = self._read_json_body()
                smtp_probe = bool(body.get("smtp_probe", True))
                crawl_public = bool(body.get("crawl_public", True))
                rows = body.get("rows")

                if isinstance(rows, list):
                    if not rows:
                        raise ValueError("No rows provided for bulk email lookup")
                    safe_rows = []
                    for item in rows[:50]:
                        if not isinstance(item, dict):
                            continue
                        dom_raw = str(item.get("domain", "")).strip()
                        if dom_raw:
                            dom_clean = email_finder.normalize_domain(dom_raw)
                            if dom_clean and not _is_ssrf_safe_url(f"https://{dom_clean}"):
                                continue
                        safe_rows.append(item)
                    if not safe_rows:
                        raise ValueError("No valid public domains provided")
                    results = email_finder.find_emails_bulk(
                        safe_rows, smtp_probe=smtp_probe, crawl_public=crawl_public
                    )
                    SERVER_STATS["email_finder_lookups"] += len(results)
                    self._send_json(200, {
                        "success": True,
                        "mode": "bulk",
                        "count": len(results),
                        "results": results,
                    })
                    return

                # Single lookup
                dom_raw = str(body.get("domain", "")).strip()
                if dom_raw:
                    dom_clean = email_finder.normalize_domain(dom_raw)
                    if dom_clean and not _is_ssrf_safe_url(f"https://{dom_clean}"):
                        raise ValueError("Blocked or invalid target domain (SSRF protection)")

                res = email_finder.find_work_email(
                    first_name=str(body.get("first_name", "")),
                    last_name=str(body.get("last_name", "")),
                    domain=dom_raw,
                    company=str(body.get("company", "")),
                    linkedin_url=str(body.get("linkedin_url", "")),
                    smtp_probe=smtp_probe,
                    crawl_public=crawl_public,
                )
                SERVER_STATS["email_finder_lookups"] += 1
                self._send_json(200 if res.get("success") else 400, res)
                return

            except ValueError as ve:
                self._send_json(400, {"success": False, "error": str(ve)})
                return
            except Exception as e:
                traceback.print_exc()
                self._send_json(500, {"success": False, "error": str(e)})
                return

        # ── 2c. OPEN-SOURCE MAIL VALIDATOR (Syntax + MX + SPF/DMARC + SMTP) ─
        elif path == "/api/validate-email":
            try:
                body = self._read_json_body()
                smtp_probe = bool(body.get("smtp_probe", True))
                emails = body.get("emails")

                if isinstance(emails, list):
                    if not emails:
                        raise ValueError("No email addresses provided")
                    keep_valid = bool(body.get("keep_valid_only", True))
                    bulk_out = email_finder.validate_emails_bulk(
                        emails, smtp_probe=smtp_probe, keep_valid_only=keep_valid
                    )
                    results = bulk_out["results"]
                    SERVER_STATS["email_finder_lookups"] += len(emails[:50])
                    self._send_json(200, {
                        "success": True,
                        "mode": "bulk",
                        "count": len(results),
                        "filtered_invalid_count": bulk_out["filtered_invalid_count"],
                        "results": results,
                    })
                    return

                email_raw = str(body.get("email", "")).strip()
                if not email_raw:
                    raise ValueError("Provide an email address to validate")
                res = email_finder.validate_email(email_raw, smtp_probe=smtp_probe)
                res["is_valid"] = email_finder.is_valid_email_result(res)
                SERVER_STATS["email_finder_lookups"] += 1
                self._send_json(200, res)
                return

            except ValueError as ve:
                self._send_json(400, {"success": False, "error": str(ve)})
                return
            except Exception as e:
                traceback.print_exc()
                self._send_json(500, {"success": False, "error": str(e)})
                return

        # ── 2d. BLOOD BROWSER VISUAL SCREENSHOT AUDIT ───────────
        elif path == "/api/blood-browser/screenshot":
            try:
                body = self._read_json_body()
                url = str(body.get("url", "")).strip()
                if not url.startswith(("http://", "https://")):
                    url = "https://" + url if url else ""
                if not url or not _is_ssrf_safe_url(url):
                    raise ValueError("Invalid or blocked URL (SSRF protection)")
                if not GLOBAL_BLOOD_BROWSER.is_available():
                    self._send_json(503, {"success": False, "error": "Blood Browser binary/server not available"})
                    return
                full_page = bool(body.get("full_page", False))
                quality = int(body.get("quality", 72))
                img_bytes, meta = GLOBAL_BLOOD_BROWSER.take_screenshot_jpeg(
                    url, viewport="1280x720", quality=quality, full_page=full_page
                )
                if not img_bytes:
                    self._send_json(502, {"success": False, "error": meta.get("error", "Screenshot failed")})
                    return
                import base64
                b64 = base64.b64encode(img_bytes).decode("ascii")
                self._send_json(200, {
                    "success": True,
                    "url": url,
                    "image_data_url": f"data:image/jpeg;base64,{b64}",
                    "meta": meta,
                })
                return
            except ValueError as ve:
                self._send_json(400, {"success": False, "error": str(ve)})
                return
            except Exception as e:
                traceback.print_exc()
                self._send_json(500, {"success": False, "error": str(e)})
                return

        # ── 2e. BLOOD BROWSER JS RENDER / EXTRACT ───────────────
        elif path == "/api/blood-browser/render":
            try:
                body = self._read_json_body()
                url = str(body.get("url", "")).strip()
                if not url.startswith(("http://", "https://")):
                    url = "https://" + url if url else ""
                if not url or not _is_ssrf_safe_url(url):
                    raise ValueError("Invalid or blocked URL (SSRF protection)")
                if not GLOBAL_BLOOD_BROWSER.is_available():
                    self._send_json(503, {"success": False, "error": "Blood Browser binary/server not available"})
                    return
                raw_outputs = body.get("outputs") or ["markdown", "html", "data"]
                allowed_outputs = {"html", "markdown", "text", "data"}
                outputs = tuple(str(o) for o in raw_outputs if str(o) in allowed_outputs) or ("markdown",)
                script = body.get("script")
                res = GLOBAL_BLOOD_BROWSER.render_page(
                    url,
                    outputs=outputs,
                    script=str(script) if script else None,
                    timeout_ms=min(int(body.get("timeout_ms", 10000)), 20000),
                )
                if not res:
                    self._send_json(502, {"success": False, "error": "Blood Browser render failed"})
                    return
                self._send_json(200, {"success": True, **res})
                return
            except ValueError as ve:
                self._send_json(400, {"success": False, "error": str(ve)})
                return
            except Exception as e:
                traceback.print_exc()
                self._send_json(500, {"success": False, "error": str(e)})
                return

        # ── 3. EXECUTIVE REAL-TIME PDF EXPORT ────────────────────
        elif path == "/api/export-pdf":
            try:
                body = self._read_json_body()
                leads = body.get("leads", [])
                title = str(body.get("title", "Executive Verified Leads Report")).strip()
                niche = str(body.get("niche", "")).strip()
                city = str(body.get("city", "")).strip()
                country = str(body.get("country", "")).strip()

                if not leads:
                    self._send_json(400, {
                        "success": False,
                        "error": "No leads provided in payload for PDF generation"
                    })
                    return

                # Generate publication-grade PDF via ReportLab
                pdf_bytes = engine.generate_leads_pdf(
                    leads=leads,
                    title=title,
                    niche=niche,
                    city=city,
                    country=country
                )

                SERVER_STATS["pdf_exports_completed"] += 1

                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Disposition", 'attachment; filename="LeadFinder_Verified_Leads.pdf"')
                self.send_header("Content-Length", str(len(pdf_bytes)))
                self.end_headers()
                self.wfile.write(pdf_bytes)
                return

            except Exception as e:
                traceback.print_exc()
                status = 503 if "ReportLab is not installed" in str(e) else 500
                self._send_json(status, {"success": False, "error": f"PDF Export Failed: {e}"})
                return

        self._send_json(404, {"success": False, "error": "Endpoint not found"})

    def _read_json_body(self) -> dict:
        """Safely reads and parses JSON request payload."""
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length <= 0:
            return {}
        # Max payload size: 10 MB
        if content_length > 10 * 1024 * 1024:
            raise ValueError("Payload exceeds maximum permitted size (10 MB)")
        raw_data = self.rfile.read(content_length).decode("utf-8")
        return json.loads(raw_data)

    def _send_json(self, status_code: int, data: dict):
        """Helper to send JSON response with UTF-8 encoding."""
        res_body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(res_body)))
        self.end_headers()
        self.wfile.write(res_body)

    def log_message(self, format, *args):
        """Custom clean logging to stdout."""
        sys.stdout.write(f"[{time.strftime('%H:%M:%S')}] {self.address_string()} - {format % args}\n")
        sys.stdout.flush()


def run_server(port=8080, host=""):
    server_address = (host, port)
    httpd = ThreadingHTTPServer(server_address, RealTimeLeadFinderHandler)
    display_host = host if host else "localhost"
    print("============================================================")
    print(" [SERVER] Strata Enterprise Server Running")
    print(f" [SERVER] Landing URL:   http://{display_host}:{port}/")
    print(f" [SERVER] Workspace URL: http://{display_host}:{port}/dashboard.html")
    print(f" [SERVER] Health API:    http://{display_host}:{port}/api/sources/health")
    print(f" [SERVER] Live Telemetry: http://{display_host}:{port}/api/stats")
    print(" [SERVER] Security: Static whitelist active (Zero source disclosure)")
    print(" [SERVER] Export: ReportLab Enterprise PDF engine active")
    print("============================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[SERVER] Gracefully shutting down...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LeadFinder AI Production Server")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8080)), help="Port to listen on (default 8080)")
    parser.add_argument("--host", type=str, default=os.environ.get("HOST", ""), help="Host interface to bind to (default: all interfaces)")
    args = parser.parse_args()

    run_server(port=args.port, host=args.host)
