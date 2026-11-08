import os
import sys
import json
import html
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path


FIELDS = [
    "phone", "id", "first_name", "last_name", "gender",
    "current_city", "hometown", "marital_status", "employer",
    "registration_date"
]
FIELDS_COUNT = len(FIELDS)


def process_files(file_paths, db_path):
    total_records = 0
    valid_records = 0
    sample_records = []
    phone_hash_set = set()
    id_hash_set = set()
    duplicate_phones = 0
    duplicate_ids = 0

    SAMPLE_SIZE = 200
    PROGRESS_EVERY = 500000
    BATCH_SIZE = 8000

    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode = OFF")
    conn.execute("PRAGMA synchronous = OFF")
    conn.execute("PRAGMA cache_size = -200000")
    conn.execute("PRAGMA temp_store = MEMORY")
    conn.execute("PRAGMA locking_mode = EXCLUSIVE")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE records (
            rowid INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT,
            id TEXT,
            first_name TEXT,
            last_name TEXT,
            name TEXT,
            gender TEXT,
            current_city TEXT,
            hometown TEXT,
            marital_status TEXT,
            employer TEXT,
            registered TEXT,
            birthday TEXT
        )
    """)

    insert_sql = """
        INSERT INTO records
        (phone, id, first_name, last_name, name, gender,
         current_city, hometown, marital_status, employer, registered, birthday)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """
    batch = []

    def flush_batch():
        nonlocal batch
        if batch:
            cur.executemany(insert_sql, batch)
            conn.commit()
            batch = []

    for fpath in file_paths:
        fsize = os.path.getsize(fpath)
        fname = os.path.basename(fpath)
        print(f"Processing {fname} ({fsize/1024/1024:.1f} MB)...")
        with open(fpath, "rb") as f_raw:
            buf = f_raw.read()
            bytes_read = len(buf)
        try:
            text = buf.decode("utf-8", errors="replace")
        except Exception:
            text = buf.decode("latin-1", errors="replace")
        del buf
        lines = text.split("\n")
        del text

        file_total = 0
        for line in lines:
            if not line:
                continue
            file_total += 1
            total_records += 1

            if total_records % PROGRESS_EVERY == 0:
                flush_batch()
                print(f"  ... {total_records:,} records processed "
                      f"({(bytes_read/1024/1024):.0f} MB, "
                      f"valid: {valid_records:,})")

            parts = line.rstrip("\r").split(":")
            n = len(parts)
            phone = parts[0].strip() if 0 < n else ""
            rid = parts[1].strip() if 1 < n else ""
            first_name = parts[2].strip() if 2 < n else ""
            last_name = parts[3].strip() if 3 < n else ""
            gender = parts[4].lower() if 4 < n else ""
            current_city = parts[5].strip() if 5 < n else ""
            hometown = parts[6].strip() if 6 < n else ""
            marital_status = parts[7].strip().lower() if 7 < n else ""
            employer = parts[8].strip() if 8 < n else ""
            reg_date_raw = parts[9].strip() if 9 < n else ""
            birthday = ""
            if n > FIELDS_COUNT:
                last_extra = parts[-1].strip()
                if last_extra:
                    birthday = last_extra

            if not (first_name or last_name) or not phone:
                continue
            valid_records += 1

            name = f"{first_name} {last_name}".strip()
            gender_disp = gender.title() if gender else ""
            marital_disp = marital_status.title() if marital_status else ""

            reg_disp = ""
            if reg_date_raw and "0001" not in reg_date_raw:
                try:
                    reg_disp = reg_date_raw.split(" ")[0]
                except IndexError:
                    pass

            bday_disp = ""
            try:
                bp = birthday.split("/")
                if len(bp) == 3:
                    by = int(bp[2])
                    bm = int(bp[0])
                    bd = int(bp[1])
                    if 1900 <= by <= 2010 and 1 <= bm <= 12 and 1 <= bd <= 31:
                        bday_disp = birthday
            except (ValueError, IndexError):
                pass

            if phone:
                ph = hash(phone)
                if ph in phone_hash_set:
                    duplicate_phones += 1
                else:
                    phone_hash_set.add(ph)
            if rid:
                ih = hash(rid)
                if ih in id_hash_set:
                    duplicate_ids += 1
                else:
                    id_hash_set.add(ih)

            batch.append((
                phone, rid, first_name, last_name, name, gender_disp,
                current_city, hometown, marital_disp, employer,
                reg_disp, bday_disp
            ))

            if len(batch) >= BATCH_SIZE:
                cur.executemany(insert_sql, batch)
                conn.commit()
                batch = []

            if len(sample_records) < SAMPLE_SIZE:
                disp = {
                    "Phone": phone,
                    "ID": rid,
                    "Name": name,
                    "Gender": gender_disp,
                    "Current City": current_city,
                    "Hometown": hometown,
                    "Marital Status": marital_disp,
                    "Employer": employer,
                    "Registered": reg_disp,
                    "Birthday": bday_disp,
                }
                sample_records.append(disp)

        print(f"  Done {fname}: {file_total:,} lines")

    flush_batch()
    del phone_hash_set, id_hash_set

    before_dedup = cur.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    print(f"All records written ({before_dedup:,} rows before dedupe). Running duplicate removal...")

    score_expr = (
        "(CASE WHEN phone<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN id<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN name<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN current_city<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN hometown<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN marital_status<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN employer<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN registered<>'' THEN 1 ELSE 0 END + "
        "CASE WHEN birthday<>'' THEN 1 ELSE 0 END)"
    )

    cur.execute("CREATE INDEX _idx_tmp_phone ON records(phone) WHERE phone<>''")
    cur.execute("CREATE INDEX _idx_tmp_id ON records(id) WHERE id<>''")
    conn.commit()

    cur.execute(
        f"DELETE FROM records WHERE phone<>'' AND rowid NOT IN ("
        f"  SELECT keep FROM ("
        f"    SELECT rowid AS keep, phone, "
        f"      ROW_NUMBER() OVER (PARTITION BY phone ORDER BY {score_expr} DESC, rowid ASC) AS rn "
        f"    FROM records WHERE phone<>''"
        f"  ) WHERE rn = 1"
        f")"
    )
    conn.commit()
    removed_phone = before_dedup - cur.execute("SELECT changes()").fetchone()[0]
    removed_phone = before_dedup - cur.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    after_phone = cur.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    print(f"  Phone duplicates removed: {removed_phone:,} (kept {after_phone:,} rows)")

    cur.execute(
        f"DELETE FROM records WHERE id<>'' AND rowid NOT IN ("
        f"  SELECT keep FROM ("
        f"    SELECT rowid AS keep, id, "
        f"      ROW_NUMBER() OVER (PARTITION BY id ORDER BY {score_expr} DESC, rowid ASC) AS rn "
        f"    FROM records WHERE id<>''"
        f"  ) WHERE rn = 1"
        f")"
    )
    conn.commit()
    after_id = cur.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    removed_id = after_phone - after_id
    print(f"  ID duplicates removed:    {removed_id:,} (kept {after_id:,} rows)")

    row_key = (
        "COALESCE(phone,'')||'|'||COALESCE(id,'')||'|'||COALESCE(name,'')||'|'||"
        "COALESCE(gender,'')||'|'||COALESCE(current_city,'')||'|'||COALESCE(hometown,'')||'|'||"
        "COALESCE(marital_status,'')||'|'||COALESCE(employer,'')||'|'||"
        "COALESCE(registered,'')||'|'||COALESCE(birthday,'')"
    )
    cur.execute(
        f"DELETE FROM records WHERE rowid NOT IN ("
        f"  SELECT MIN(rowid) FROM records GROUP BY {row_key}"
        f")"
    )
    conn.commit()
    after_exact = cur.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    removed_exact = after_id - after_exact
    print(f"  Exact-row duplicates:     {removed_exact:,} (kept {after_exact:,} rows)")

    cur.execute("DROP INDEX IF EXISTS _idx_tmp_phone")
    cur.execute("DROP INDEX IF EXISTS _idx_tmp_id")
    conn.commit()

    removed_total = before_dedup - after_exact
    print(f"  Total duplicates removed: {removed_total:,}")

    print("Computing completeness scores & flags...")
    cur.execute("ALTER TABLE records ADD COLUMN completeness_score INTEGER DEFAULT 0")
    cur.execute("ALTER TABLE records ADD COLUMN is_complete INTEGER DEFAULT 0")
    cur.execute("""
        UPDATE records SET 
            completeness_score = (
                (CASE WHEN phone != '' AND phone IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN id != '' AND id IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN name != '' AND name IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN gender != '' AND gender IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN current_city != '' AND current_city IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN hometown != '' AND hometown IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN marital_status != '' AND marital_status IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN employer != '' AND employer IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN registered != '' AND registered IS NOT NULL THEN 1 ELSE 0 END) +
                (CASE WHEN birthday != '' AND birthday IS NOT NULL THEN 1 ELSE 0 END)
            )
    """)
    cur.execute("UPDATE records SET is_complete = (CASE WHEN completeness_score = 10 THEN 1 ELSE 0 END)")
    conn.commit()

    print("Creating indexes...")
    cur.execute("CREATE INDEX idx_records_name ON records(name)")
    cur.execute("CREATE INDEX idx_records_phone ON records(phone)")
    cur.execute("CREATE INDEX idx_records_id ON records(id)")
    cur.execute("CREATE INDEX idx_records_city ON records(current_city)")
    cur.execute("CREATE INDEX idx_records_hometown ON records(hometown)")
    cur.execute("CREATE INDEX idx_records_employer ON records(employer)")
    cur.execute("CREATE INDEX idx_records_gender ON records(gender)")
    cur.execute("CREATE INDEX idx_records_marital ON records(marital_status)")
    cur.execute("CREATE INDEX idx_records_completeness ON records(completeness_score)")
    cur.execute("CREATE INDEX idx_records_is_complete ON records(is_complete)")
    conn.commit()

    db_count = cur.execute("SELECT COUNT(*) FROM records").fetchone()[0]
    print(f"Computing charts from final deduped {db_count:,} rows...")

    def _cnt(sql, key_col, val_col="c"):
        c = Counter()
        for r in cur.execute(sql):
            k = r[key_col]
            if k is None:
                continue
            k = k.strip() if isinstance(k, str) else k
            if not k:
                continue
            c[k] = int(r[val_col])
        return c

    gender_counter = _cnt("SELECT gender, COUNT(*) AS c FROM records GROUP BY gender", "gender")
    marital_counter = _cnt("SELECT marital_status, COUNT(*) AS c FROM records GROUP BY marital_status", "marital_status")
    current_city_counter = _cnt("SELECT current_city, COUNT(*) AS c FROM records GROUP BY current_city", "current_city")
    hometown_counter = _cnt("SELECT hometown, COUNT(*) AS c FROM records GROUP BY hometown", "hometown")
    employer_counter = _cnt("SELECT employer, COUNT(*) AS c FROM records WHERE LENGTH(employer) < 80 GROUP BY employer", "employer")
    last_name_counter = _cnt("SELECT last_name, COUNT(*) AS c FROM records GROUP BY last_name", "last_name")
    first_name_counter = _cnt("SELECT first_name, COUNT(*) AS c FROM records GROUP BY first_name", "first_name")
    reg_year_counter = Counter()
    reg_month_counter = Counter()
    for r in cur.execute("SELECT registered FROM records WHERE registered<>''"):
        s = r[0].split(" ")[0]
        try:
            m_str, d_str, y_str = s.split("/")
            y = int(y_str)
            m = int(m_str)
            reg_year_counter[y] += 1
            reg_month_counter[f"{y:04d}-{m:02d}"] += 1
        except (ValueError, IndexError):
            pass
    birth_year_counter = _cnt(
        "SELECT CAST(SUBSTR(birthday, LENGTH(birthday)-3, 4) AS INTEGER) AS byear, COUNT(*) AS c "
        "FROM records WHERE birthday LIKE '%/____' GROUP BY byear",
        "byear",
    )

    unique_phones = cur.execute("SELECT COUNT(DISTINCT phone) FROM records WHERE phone<>''").fetchone()[0]
    unique_ids = cur.execute("SELECT COUNT(DISTINCT id) FROM records WHERE id<>''").fetchone()[0]

    conn.close()
    print(f"Database finalized. Rows in records table: {db_count:,}")

    return {
        "total_records": total_records,
        "valid_records": valid_records,
        "db_count": db_count,
        "gender": gender_counter,
        "marital": marital_counter,
        "current_cities": current_city_counter,
        "hometowns": hometown_counter,
        "employers": employer_counter,
        "last_names": last_name_counter,
        "first_names": first_name_counter,
        "reg_years": reg_year_counter,
        "reg_months": reg_month_counter,
        "birth_years": birth_year_counter,
        "sample": sample_records,
        "duplicate_phones": duplicate_phones,
        "duplicate_ids": duplicate_ids,
        "removed_phone_dups": removed_phone,
        "removed_id_dups": removed_id,
        "removed_exact_dups": removed_exact,
        "removed_total_dups": removed_total,
        "before_dedup": before_dedup,
        "unique_phones": unique_phones,
        "unique_ids": unique_ids,
    }


def counter_to_list(counter, top_n=15, min_count=1):
    items = [(k, v) for k, v in counter.items() if v >= min_count]
    items.sort(key=lambda x: -x[1])
    return items[:top_n]


def generate_html(stats, output_path, source_files, use_api=True):
    gender_items = counter_to_list(stats["gender"], top_n=10, min_count=1)
    marital_items = counter_to_list(stats["marital"], top_n=10, min_count=1)
    city_items = counter_to_list(stats["current_cities"], top_n=20, min_count=1)
    hometown_items = counter_to_list(stats["hometowns"], top_n=20, min_count=1)
    employer_items = counter_to_list(stats["employers"], top_n=20, min_count=1)
    lastname_items = counter_to_list(stats["last_names"], top_n=20, min_count=1)
    firstname_items = counter_to_list(stats["first_names"], top_n=20, min_count=1)

    reg_years = sorted(stats["reg_years"].items())
    reg_year_labels = json.dumps([str(y) for y, _ in reg_years])
    reg_year_values = json.dumps([v for _, v in reg_years])

    birth_years = sorted(stats["birth_years"].items())
    birth_year_labels = json.dumps([str(y) for y, _ in birth_years])
    birth_year_values = json.dumps([v for _, v in birth_years])

    reg_months = sorted(stats["reg_months"].items())
    reg_month_labels = json.dumps([m for m, _ in reg_months])
    reg_month_values = json.dumps([v for _, v in reg_months])

    total = stats["total_records"]
    valid = stats["valid_records"]
    male = stats["gender"].get("Male", 0) or stats["gender"].get("male", 0)
    female = stats["gender"].get("Female", 0) or stats["gender"].get("female", 0)
    pct_valid = (valid / total * 100) if total else 0
    pct_male = (male / (male + female) * 100) if (male + female) else 0
    pct_female = (female / (male + female) * 100) if (male + female) else 0

    top_city = city_items[0][0] if city_items else "N/A"
    top_city_count = city_items[0][1] if city_items else 0
    top_employer = employer_items[0][0] if employer_items else "N/A"
    top_employer_count = employer_items[0][1] if employer_items else 0
    top_last = lastname_items[0][0] if lastname_items else "N/A"
    top_last_count = lastname_items[0][1] if lastname_items else 0

    source_files_json = json.dumps([os.path.basename(f) for f in source_files])

    def bar_data(items, label):
        return {
            "labels": json.dumps([html.escape(str(k)) for k, _ in items]),
            "values": json.dumps([v for _, v in items]),
            "label": label,
        }

    gender_bar = bar_data(gender_items, "Count")
    marital_bar = bar_data(marital_items, "Count")
    city_bar = bar_data(city_items, "Residents")
    hometown_bar = bar_data(hometown_items, "People")
    employer_bar = bar_data(employer_items, "Employees")
    lastname_bar = bar_data(lastname_items, "Count")
    firstname_bar = bar_data(firstname_items, "Count")

    color_palette = [
        "#FF6384", "#36A2EB", "#FFCE56", "#4BC0C0", "#9966FF",
        "#FF9F40", "#FF6384", "#C9CBCF", "#7BC225", "#E7E9ED",
        "#FF4D6D", "#4895EF", "#F72585", "#4CC9F0", "#4361EE",
        "#560BAD", "#3A0CA3", "#7209B7", "#B5179E", "#F72585"
    ]
    colors_json = json.dumps(color_palette)

    all_marital = sorted({k.title() for k in stats["marital"].keys() if k})
    marital_options = "".join(
        f'<option value="{html.escape(m)}">{html.escape(m)}</option>' for m in all_marital
    )

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    api_mode_js = "true" if use_api else "false"
    db_count = stats.get("db_count", valid)
    removed_total_dups = stats.get("removed_total_dups", 0)
    before_dedup = stats.get("before_dedup", db_count)
    removed_id_dups = stats.get("removed_id_dups", 0)
    removed_phone_dups = stats.get("removed_phone_dups", 0)
    pct_after_dedup = (db_count / before_dedup * 100) if before_dedup else 100.0

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Netherlands Citizens Dataset Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
  :root {{
    --bg: #0f172a;
    --card-bg: #1e293b;
    --card-border: #334155;
    --text: #e2e8f0;
    --text-muted: #94a3b8;
    --accent: #38bdf8;
    --accent2: #a78bfa;
    --success: #4ade80;
    --warning: #facc15;
    --danger: #f87171;
    --male: #36A2EB;
    --female: #FF6384;
    --row-hover: #293548;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    background: linear-gradient(135deg, var(--bg) 0%, #1a1f3a 100%);
    color: var(--text);
    min-height: 100vh;
    line-height: 1.6;
  }}
  .container {{
    max-width: 1400px;
    margin: 0 auto;
    padding: 2rem 1.5rem;
  }}
  header {{
    text-align: center;
    margin-bottom: 2.5rem;
    padding-bottom: 1.5rem;
    border-bottom: 1px solid var(--card-border);
  }}
  header h1 {{
    font-size: 2.2rem;
    background: linear-gradient(90deg, var(--accent), var(--accent2));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 0.5rem;
  }}
  header p.subtitle {{
    color: var(--text-muted);
    font-size: 1rem;
  }}
  header .meta {{
    margin-top: 0.8rem;
    font-size: 0.85rem;
    color: var(--text-muted);
  }}
  .banner {{
    background: linear-gradient(90deg, rgba(56,189,248,0.12), rgba(167,139,250,0.12));
    border: 1px solid rgba(56,189,248,0.3);
    border-radius: 10px;
    padding: 0.8rem 1.2rem;
    margin-bottom: 1.5rem;
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }}
  .banner strong {{ color: var(--accent); }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 1.25rem;
    margin-bottom: 2rem;
  }}
  .kpi-card {{
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: 12px;
    padding: 1.5rem;
    transition: transform 0.2s, box-shadow 0.2s;
    position: relative;
    overflow: hidden;
  }}
  .kpi-card:hover {{
    transform: translateY(-3px);
    box-shadow: 0 10px 30px rgba(56, 189, 248, 0.15);
  }}
  .kpi-card::before {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    background: linear-gradient(90deg, var(--accent), var(--accent2));
  }}
  .kpi-label {{
    font-size: 0.8rem;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 0.5rem;
  }}
  .kpi-value {{
    font-size: 1.9rem;
    font-weight: 700;
    color: var(--text);
  }}
  .kpi-sub {{
    font-size: 0.8rem;
    color: var(--text-muted);
    margin-top: 0.3rem;
  }}
  .gender-bar {{
    display: flex;
    height: 10px;
    border-radius: 6px;
    overflow: hidden;
    margin-top: 0.6rem;
    background: #0f172a;
  }}
  .gender-bar .male {{ background: var(--male); width: {pct_male:.1f}%; }}
  .gender-bar .female {{ background: var(--female); width: {pct_female:.1f}%; }}
  .gender-legend {{
    display: flex;
    justify-content: space-between;
    margin-top: 0.4rem;
    font-size: 0.75rem;
    color: var(--text-muted);
  }}
  .gender-legend span.m {{ color: var(--male); }}
  .gender-legend span.f {{ color: var(--female); }}
  .chart-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(480px, 1fr));
    gap: 1.5rem;
    margin-bottom: 2rem;
  }}
  .chart-card {{
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: 12px;
    padding: 1.5rem;
  }}
  .chart-card h2 {{
    font-size: 1.15rem;
    margin-bottom: 1rem;
    color: var(--text);
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }}
  .chart-card h2::before {{
    content: '';
    display: inline-block;
    width: 4px;
    height: 1.1rem;
    background: linear-gradient(180deg, var(--accent), var(--accent2));
    border-radius: 2px;
  }}
  .chart-wrap {{
    position: relative;
    height: 320px;
  }}
  .chart-wrap.tall {{ height: 360px; }}
  .chart-wrap.wide-bar {{ height: 380px; }}
  .section {{
    background: var(--card-bg);
    border: 1px solid var(--card-border);
    border-radius: 12px;
    padding: 1.5rem;
    margin-bottom: 2rem;
  }}
  .section h2 {{
    font-size: 1.25rem;
    margin-bottom: 1rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }}
  .section h2::before {{
    content: '';
    display: inline-block;
    width: 4px;
    height: 1.2rem;
    background: linear-gradient(180deg, var(--accent), var(--accent2));
    border-radius: 2px;
  }}
  .filters {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem;
    margin-bottom: 1rem;
  }}
  .filters input, .filters select {{
    background: #0f172a;
    color: var(--text);
    border: 1px solid var(--card-border);
    border-radius: 8px;
    padding: 0.55rem 0.9rem;
    font-size: 0.9rem;
    outline: none;
    transition: border 0.2s;
  }}
  .filters input:focus, .filters select:focus {{
    border-color: var(--accent);
  }}
  .filters input {{ flex: 1; min-width: 220px; }}
  .spinner {{
    display: inline-block;
    width: 0.9em;
    height: 0.9em;
    border: 2px solid rgba(148,163,184,0.3);
    border-top-color: var(--accent);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
    vertical-align: middle;
    margin-right: 0.4rem;
  }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  .table-wrap {{
    overflow-x: auto;
    border-radius: 8px;
    border: 1px solid var(--card-border);
    max-height: 600px;
    overflow-y: auto;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88rem;
  }}
  thead {{
    background: #0f172a;
    position: sticky;
    top: 0;
    z-index: 2;
  }}
  th {{
    padding: 0.85rem 1rem;
    text-align: left;
    color: var(--text-muted);
    font-weight: 600;
    text-transform: uppercase;
    font-size: 0.72rem;
    letter-spacing: 0.5px;
    border-bottom: 1px solid var(--card-border);
    white-space: nowrap;
    cursor: pointer;
    user-select: none;
    position: sticky;
    top: 0;
    background: #0f172a;
  }}
  th:hover {{ color: var(--accent); }}
  th .sort-ind {{ margin-left: 0.3rem; opacity: 0.4; }}
  th.active .sort-ind {{ opacity: 1; color: var(--accent); }}
  td {{
    padding: 0.75rem 1rem;
    border-bottom: 1px solid rgba(51, 65, 85, 0.5);
    white-space: nowrap;
  }}
  tr:hover td {{ background: var(--row-hover); }}
  tbody tr:last-child td {{ border-bottom: none; }}
  .pill {{
    display: inline-block;
    padding: 0.15rem 0.55rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 500;
  }}
  .pill.male {{ background: rgba(54, 162, 235, 0.18); color: #7bbff3; }}
  .pill.female {{ background: rgba(255, 99, 132, 0.18); color: #ffa2b5; }}
  .pill.married {{ background: rgba(74, 222, 128, 0.15); color: #86efac; }}
  .pill.single {{ background: rgba(250, 204, 21, 0.15); color: #fde68a; }}
  .pill.relationship {{ background: rgba(167, 139, 250, 0.15); color: #c4b5fd; }}
  .pill.other {{ background: rgba(148, 163, 184, 0.15); color: #cbd5e1; }}
  .results-info {{
    font-size: 0.8rem;
    color: var(--text-muted);
    margin-bottom: 0.7rem;
  }}
  .pagination {{
    display: flex;
    gap: 0.4rem;
    justify-content: center;
    margin-top: 1rem;
    flex-wrap: wrap;
  }}
  .pagination button {{
    background: #0f172a;
    color: var(--text);
    border: 1px solid var(--card-border);
    border-radius: 6px;
    padding: 0.4rem 0.8rem;
    cursor: pointer;
    font-size: 0.82rem;
    transition: all 0.2s;
  }}
  .pagination button:hover:not(:disabled) {{
    border-color: var(--accent);
    color: var(--accent);
  }}
  .pagination button.active {{
    background: var(--accent);
    color: #0f172a;
    border-color: var(--accent);
    font-weight: 600;
  }}
  .pagination button:disabled {{
    opacity: 0.4;
    cursor: not-allowed;
  }}
  .page-jump {{
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    margin-left: 0.5rem;
  }}
  .page-jump input {{
    width: 70px;
    background: #0f172a;
    color: var(--text);
    border: 1px solid var(--card-border);
    border-radius: 5px;
    padding: 0.3rem 0.5rem;
    font-size: 0.8rem;
  }}
  footer {{
    text-align: center;
    padding-top: 1.5rem;
    margin-top: 2rem;
    border-top: 1px solid var(--card-border);
    color: var(--text-muted);
    font-size: 0.8rem;
  }}
  @media (max-width: 600px) {{
    .chart-grid {{ grid-template-columns: 1fr; }}
    header h1 {{ font-size: 1.5rem; }}
    .kpi-value {{ font-size: 1.5rem; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <h1>Netherlands Citizens Dataset Dashboard</h1>
    <p class="subtitle">Interactive analysis of citizen demographic records</p>
    <div class="meta">
      Source files: {", ".join(html.escape(os.path.basename(f)) for f in source_files)} &nbsp;|&nbsp;
      Generated: {generated_at}
    </div>
  </header>

  <div class="banner">
    <span>&#10003;</span>
    <div>All <strong>{db_count:,}</strong> valid records from {len(source_files)} dataset file(s) are stored in the SQLite backend.
    Browse the complete dataset using server-side search, filtering, sorting, and pagination below.</div>
  </div>

  <section class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">Total Records (Raw Lines)</div>
      <div class="kpi-value">{total:,}</div>
      <div class="kpi-sub">Line count across all {len(source_files)} source files</div>
    </div>
    <div class="kpi-card" style="border-left:4px solid var(--success);">
      <div class="kpi-label">Final Unique Records</div>
      <div class="kpi-value" style="color:var(--success);">{db_count:,}</div>
      <div class="kpi-sub">{pct_after_dedup:.1f}% of pre-dedup kept · browseable via API pagination</div>
    </div>
    <div class="kpi-card" style="border-left:4px solid var(--warning);">
      <div class="kpi-label">Duplicates Removed</div>
      <div class="kpi-value" style="color:var(--warning);">{removed_total_dups:,}</div>
      <div class="kpi-sub">By ID: {removed_id_dups:,} · By phone: {removed_phone_dups:,}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Gender Split</div>
      <div class="kpi-value" style="font-size:1.2rem;">
        <span style="color:var(--male);">M {male:,}</span>
        &nbsp;·&nbsp;
        <span style="color:var(--female);">F {female:,}</span>
      </div>
      <div class="gender-bar"><div class="male"></div><div class="female"></div></div>
      <div class="gender-legend">
        <span class="m">Male {pct_male:.1f}%</span>
        <span class="f">Female {pct_female:.1f}%</span>
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Unique Phones (post-dedup)</div>
      <div class="kpi-value">{stats['unique_phones']:,}</div>
      <div class="kpi-sub">All distinct phone numbers in final dataset</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Top Current City</div>
      <div class="kpi-value" style="font-size:1.15rem;">{html.escape(top_city)}</div>
      <div class="kpi-sub">{top_city_count:,} residents</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Top Employer</div>
      <div class="kpi-value" style="font-size:1.05rem;">{html.escape(top_employer)}</div>
      <div class="kpi-sub">{top_employer_count:,} employees</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Most Common Surname</div>
      <div class="kpi-value" style="font-size:1.15rem;">{html.escape(top_last)}</div>
      <div class="kpi-sub">{top_last_count:,} people</div>
    </div>
  </section>

  <section class="chart-grid">
    <div class="chart-card">
      <h2>Gender Distribution</h2>
      <div class="chart-wrap"><canvas id="genderChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Marital Status</h2>
      <div class="chart-wrap"><canvas id="maritalChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Top 20 Current Cities</h2>
      <div class="chart-wrap wide-bar"><canvas id="cityChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Top 20 Hometowns</h2>
      <div class="chart-wrap wide-bar"><canvas id="hometownChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Registrations by Year</h2>
      <div class="chart-wrap tall"><canvas id="regYearChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Registrations by Month</h2>
      <div class="chart-wrap tall"><canvas id="regMonthChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Top 20 Employers</h2>
      <div class="chart-wrap wide-bar"><canvas id="employerChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Birth Year Distribution</h2>
      <div class="chart-wrap tall"><canvas id="birthYearChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Top 20 Last Names</h2>
      <div class="chart-wrap wide-bar"><canvas id="lastnameChart"></canvas></div>
    </div>
    <div class="chart-card">
      <h2>Top 20 First Names</h2>
      <div class="chart-wrap wide-bar"><canvas id="firstnameChart"></canvas></div>
    </div>
  </section>

  <section class="section">
    <h2>All Records (browse the full {db_count:,}-row dataset)</h2>
    <div class="filters">
      <input type="text" id="searchInput" placeholder="Search name, phone, ID, city, hometown, employer...">
      <select id="genderFilter">
        <option value="">All Genders</option>
        <option value="Male">Male</option>
        <option value="Female">Female</option>
      </select>
      <select id="maritalFilter">
        <option value="">All Marital Status</option>
        {marital_options}
      </select>
      <select id="pageSize">
        <option value="25">25 / page</option>
        <option value="50">50 / page</option>
        <option value="100">100 / page</option>
        <option value="250" selected>250 / page</option>
      </select>
    </div>
    <div class="results-info" id="resultsInfo">
      <span class="spinner"></span>Loading dataset info...
    </div>
    <div class="table-wrap">
      <table id="recordsTable">
        <thead>
          <tr>
            <th data-key="rowid" data-col="rowid">#<span class="sort-ind">&#8645;</span></th>
            <th data-key="phone" data-col="phone">Phone<span class="sort-ind">&#8645;</span></th>
            <th data-key="id" data-col="id">ID<span class="sort-ind">&#8645;</span></th>
            <th data-key="name" data-col="name">Name<span class="sort-ind">&#8645;</span></th>
            <th data-key="gender" data-col="gender">Gender<span class="sort-ind">&#8645;</span></th>
            <th data-key="current_city" data-col="current_city">Current City<span class="sort-ind">&#8645;</span></th>
            <th data-key="hometown" data-col="hometown">Hometown<span class="sort-ind">&#8645;</span></th>
            <th data-key="marital_status" data-col="marital_status">Marital Status<span class="sort-ind">&#8645;</span></th>
            <th data-key="employer" data-col="employer">Employer<span class="sort-ind">&#8645;</span></th>
            <th data-key="registered" data-col="registered">Registered<span class="sort-ind">&#8645;</span></th>
            <th data-key="birthday" data-col="birthday">Birthday<span class="sort-ind">&#8645;</span></th>
          </tr>
        </thead>
        <tbody id="recordsBody">
          <tr><td colspan="11" style="text-align:center;padding:2rem;color:var(--text-muted);">
            <span class="spinner"></span>Loading records from database...
          </td></tr>
        </tbody>
      </table>
    </div>
    <div class="pagination" id="pagination"></div>
  </section>

  <footer>
    Dashboard generated automatically &nbsp;|&nbsp; Raw records: {total:,} &nbsp;|&nbsp; DB records: {db_count:,}
  </footer>
</div>

<script>
const PALETTE = {colors_json};
const USE_API = {api_mode_js};
const SOURCE_FILES = {source_files_json};
const DB_TOTAL = {db_count};

function makePie(ctx, labels, values, title) {{
  return new Chart(ctx, {{
    type: 'doughnut',
    data: {{
      labels: labels,
      datasets: [{{
        data: values,
        backgroundColor: PALETTE.slice(0, values.length),
        borderColor: '#1e293b',
        borderWidth: 2
      }}]
    }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      plugins: {{
        legend: {{
          position: 'right',
          labels: {{ color: '#e2e8f0', font: {{ size: 11 }}, boxWidth: 14 }}
        }}
      }}
    }}
  }});
}}

function makeHBar(ctx, labels, values, axisLabel) {{
  return new Chart(ctx, {{
    type: 'bar',
    data: {{
      labels: labels,
      datasets: [{{
        label: axisLabel,
        data: values,
        backgroundColor: PALETTE.slice(0, values.length),
        borderRadius: 5,
        borderSkipped: false
      }}]
    }},
    options: {{
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {{
        legend: {{ display: false }},
        tooltip: {{ callbacks: {{ label: (c) => c.parsed.x.toLocaleString() }} }}
      }},
      scales: {{
        x: {{
          ticks: {{ color: '#94a3b8', callback: (v) => v >= 1000 ? (v/1000).toFixed(1)+'k' : v }},
          grid: {{ color: 'rgba(148, 163, 184, 0.1)' }}
        }},
        y: {{
          ticks: {{ color: '#e2e8f0', font: {{ size: 11 }} }},
          grid: {{ display: false }}
        }}
      }}
    }}
  }});
}}

function makeLine(ctx, labels, values, color) {{
  return new Chart(ctx, {{
    type: 'line',
    data: {{
      labels: labels,
      datasets: [{{
        label: 'Count',
        data: values,
        borderColor: color,
        backgroundColor: color + '33',
        fill: true,
        tension: 0.3,
        pointRadius: 3,
        pointHoverRadius: 5,
        borderWidth: 2
      }}]
    }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      plugins: {{
        legend: {{ display: false }},
        tooltip: {{ callbacks: {{ label: (c) => c.parsed.y.toLocaleString() }} }}
      }},
      scales: {{
        x: {{
          ticks: {{ color: '#94a3b8', maxRotation: 45, minRotation: 0, font: {{ size: 10 }} }},
          grid: {{ color: 'rgba(148, 163, 184, 0.1)' }}
        }},
        y: {{
          ticks: {{ color: '#94a3b8', callback: (v) => v >= 1000 ? (v/1000).toFixed(1)+'k' : v }},
          grid: {{ color: 'rgba(148, 163, 184, 0.1)' }}
        }}
      }}
    }}
  }});
}}

makePie(document.getElementById('genderChart'), {gender_bar['labels']}, {gender_bar['values']}, 'Gender');
makePie(document.getElementById('maritalChart'), {marital_bar['labels']}, {marital_bar['values']}, 'Marital');
makeHBar(document.getElementById('cityChart'), {city_bar['labels']}, {city_bar['values']}, 'Residents');
makeHBar(document.getElementById('hometownChart'), {hometown_bar['labels']}, {hometown_bar['values']}, 'People');
makeLine(document.getElementById('regYearChart'), {reg_year_labels}, {reg_year_values}, '#38bdf8');
const rmLabels = {reg_month_labels};
const rmValues = {reg_month_values};
if (rmLabels.length > 60) {{
  const step = Math.ceil(rmLabels.length / 60);
  makeLine(document.getElementById('regMonthChart'),
    rmLabels.filter((_, i) => i % step === 0),
    rmValues.filter((_, i) => i % step === 0), '#a78bfa');
}} else {{
  makeLine(document.getElementById('regMonthChart'), rmLabels, rmValues, '#a78bfa');
}}
makeHBar(document.getElementById('employerChart'), {employer_bar['labels']}, {employer_bar['values']}, 'Employees');
makeLine(document.getElementById('birthYearChart'), {birth_year_labels}, {birth_year_values}, '#4ade80');
makeHBar(document.getElementById('lastnameChart'), {lastname_bar['labels']}, {lastname_bar['values']}, 'Count');
makeHBar(document.getElementById('firstnameChart'), {firstname_bar['labels']}, {firstname_bar['values']}, 'Count');

/* ===== Server-side powered records table ===== */
(function() {{
  const searchInput = document.getElementById('searchInput');
  const genderFilter = document.getElementById('genderFilter');
  const maritalFilter = document.getElementById('maritalFilter');
  const pageSizeSel = document.getElementById('pageSize');
  const tbody = document.getElementById('recordsBody');
  const pagDiv = document.getElementById('pagination');
  const infoDiv = document.getElementById('resultsInfo');
  const headers = document.querySelectorAll('#recordsTable th');

  let sortCol = 'rowid';
  let sortAsc = true;
  let currentPage = 1;
  let searchDebounce = null;
  let cacheKey = '';
  let cachedTotal = null;

  function maritalClass(ms) {{
    const k = (ms || '').toLowerCase();
    if (k.includes('married')) return 'married';
    if (k.includes('single')) return 'single';
    if (k.includes('relationship') || k.includes('engaged')) return 'relationship';
    if (k) return 'other';
    return '';
  }}
  function genderClass(g) {{
    const k = (g || '').toLowerCase();
    if (k === 'male') return 'male';
    if (k === 'female') return 'female';
    return 'other';
  }}

  function buildUrl() {{
    const params = new URLSearchParams();
    params.set('page', currentPage);
    params.set('size', pageSizeSel.value);
    const q = (searchInput.value || '').trim();
    if (q) params.set('q', q);
    if (genderFilter.value) params.set('gender', genderFilter.value);
    if (maritalFilter.value) params.set('marital', maritalFilter.value);
    params.set('sort', sortCol);
    params.set('order', sortAsc ? 'asc' : 'desc');
    return '/api/records?' + params.toString();
  }}

  async function loadPage() {{
    const url = buildUrl();
    tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;padding:2rem;color:var(--text-muted);">
      <span class="spinner"></span>Fetching page ${{currentPage}} from server...
    </td></tr>`;
    try {{
      const resp = await fetch(url);
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const data = await resp.json();
      cachedTotal = data.total;
      renderRows(data.rows, data.total, data.page, data.size);
      renderPagination(data.total, data.page, data.size);
      const from = (data.page - 1) * data.size + 1;
      const to = Math.min(data.page * data.size, data.total);
      const totalPages = Math.max(1, Math.ceil(data.total / data.size));
      const q = (searchInput.value || '').trim();
      const gf = genderFilter.value;
      const mf = maritalFilter.value;
      let ctx = '';
      if (q) ctx += ` · search: "${{q}}"`;
      if (gf) ctx += ` · gender: ${{gf}}`;
      if (mf) ctx += ` · marital: ${{mf}}`;
      infoDiv.innerHTML =
        `Showing <strong>${{from.toLocaleString()}}–${{to.toLocaleString()}}</strong> ` +
        `of <strong>${{data.total.toLocaleString()}}</strong> total record${{data.total === 1 ? '' : 's'}} ` +
        `<span style="color:var(--text-muted);">` +
        `· (page ${{data.page.toLocaleString()}} of ${{totalPages.toLocaleString()}}, ${{data.size.toLocaleString()}} per page · use <strong>Prev / Next</strong> or the <strong>Go to page</strong> box to browse the entire dataset)` +
        `</span>${{ctx}}`;
    }} catch (err) {{
      const alt = !!(window.location.protocol === 'file:');
      let msg = 'Failed to load records from API.';
      if (alt) msg += '<br><em>Tip: you opened this file directly (file://). Start the dashboard server: <code style="background:#0f172a;padding:2px 6px;border-radius:4px;">python run_dashboard.py</code></em>';
      else msg += ' ' + err.message;
      tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;padding:2rem;color:var(--danger);">${{msg}}</td></tr>`;
      pagDiv.innerHTML = '';
      infoDiv.innerHTML = '';
    }}
  }}

  function renderRows(rows, total, page, size) {{
    if (!rows || rows.length === 0) {{
      tbody.innerHTML = `<tr><td colspan="11" style="text-align:center;padding:2.5rem;color:var(--text-muted);">
        No records matched your filters.
      </td></tr>`;
      return;
    }}
    let h = '';
    rows.forEach(r => {{
      const genderPill = r.gender
        ? `<span class="pill ${{genderClass(r.gender)}}">${{r.gender}}</span>` : '';
      const maritalPill = r.marital_status
        ? `<span class="pill ${{maritalClass(r.marital_status)}}">${{r.marital_status}}</span>` : '';
      h += `<tr>
        <td style="color:var(--text-muted);">${{r.rowid}}</td>
        <td>${{r.phone || ''}}</td>
        <td>${{r.id || ''}}</td>
        <td><strong>${{r.name || ''}}</strong></td>
        <td>${{genderPill}}</td>
        <td>${{r.current_city || ''}}</td>
        <td>${{r.hometown || ''}}</td>
        <td>${{maritalPill}}</td>
        <td>${{r.employer || ''}}</td>
        <td>${{r.registered || ''}}</td>
        <td>${{r.birthday || ''}}</td>
      </tr>`;
    }});
    tbody.innerHTML = h;
    headers.forEach(th => {{
      th.classList.remove('active');
      const col = th.getAttribute('data-col');
      if (col === sortCol) {{
        th.classList.add('active');
        const ind = th.querySelector('.sort-ind');
        if (ind) ind.textContent = sortAsc ? '&#9650;' : '&#9660;';
      }} else {{
        const ind = th.querySelector('.sort-ind');
        if (ind) ind.innerHTML = '&#8645;';
      }}
    }});
  }}

  function renderPagination(total, page, size) {{
    pagDiv.innerHTML = '';
    const totalPages = Math.max(1, Math.ceil(total / size));
    function mk(label, pageN, opts = {{}}) {{
      const b = document.createElement('button');
      b.textContent = label;
      if (pageN === page) b.classList.add('active');
      if (opts.disabled) b.disabled = true;
      b.addEventListener('click', () => {{ currentPage = pageN; loadPage(); }});
      pagDiv.appendChild(b);
    }}
    mk('Prev', page - 1, {{ disabled: page === 1 }});
    const win = 2;
    for (let p = 1; p <= totalPages; p++) {{
      if (p === 1 || p === totalPages || (p >= page - win && p <= page + win)) {{
        mk(p, p);
      }} else if (p === page - win - 1 || p === page + win + 1) {{
        const span = document.createElement('span');
        span.textContent = '…';
        span.style.color = '#64748b';
        span.style.alignSelf = 'center';
        span.style.padding = '0 0.3rem';
        pagDiv.appendChild(span);
      }}
    }}
    mk('Next', page + 1, {{ disabled: page === totalPages }});
    const jumpWrap = document.createElement('div');
    jumpWrap.className = 'page-jump';
    jumpWrap.innerHTML = `<span style="color:var(--text-muted);font-size:0.8rem;">Go to</span>
      <input type="number" min="1" max="${{totalPages}}" placeholder="page">
      <button style="background:#0f172a;color:var(--text);border:1px solid var(--card-border);border-radius:5px;padding:0.3rem 0.6rem;cursor:pointer;font-size:0.8rem;">Go</button>`;
    const inp = jumpWrap.querySelector('input');
    const btn = jumpWrap.querySelector('button');
    const go = () => {{
      let v = parseInt(inp.value, 10);
      if (!isNaN(v) && v >= 1 && v <= totalPages) {{ currentPage = v; loadPage(); }}
    }};
    btn.addEventListener('click', go);
    inp.addEventListener('keydown', e => {{ if (e.key === 'Enter') go(); }});
    pagDiv.appendChild(jumpWrap);
  }}

  /* Event listeners */
  searchInput.addEventListener('input', () => {{
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(() => {{ currentPage = 1; loadPage(); }}, 320);
  }});
  genderFilter.addEventListener('change', () => {{ currentPage = 1; loadPage(); }});
  maritalFilter.addEventListener('change', () => {{ currentPage = 1; loadPage(); }});
  pageSizeSel.addEventListener('change', () => {{ currentPage = 1; loadPage(); }});
  headers.forEach(th => {{
    th.addEventListener('click', () => {{
      const col = th.getAttribute('data-col');
      if (!col) return;
      if (sortCol === col) sortAsc = !sortAsc;
      else {{ sortCol = col; sortAsc = true; }}
      loadPage();
    }});
  }});

  loadPage();
}})();
</script>
</body>
</html>
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    return output_path


def main():
    base_dir = Path(__file__).resolve().parent
    default_files = [
        base_dir / "Netherland 01.txt",
        base_dir / "Netherland 02.txt",
    ]

    if len(sys.argv) > 1:
        input_files = [Path(p) for p in sys.argv[1:]]
    else:
        input_files = [f for f in default_files if f.exists()]

    if not input_files:
        print("ERROR: No dataset files found. Usage:")
        print("  python dashboard_generator.py [file1.txt file2.txt ...]")
        sys.exit(1)

    for f in input_files:
        if not f.exists():
            print(f"ERROR: File not found: {f}")
            sys.exit(1)

    print(f"Found {len(input_files)} dataset file(s):")
    for f in input_files:
        sz = f.stat().st_size / 1024 / 1024
        print(f"  - {f.name} ({sz:.1f} MB)")
    print()

    db_path = base_dir / "records.db"
    print(f"SQLite DB path: {db_path.name}")
    print("Parsing, aggregating, and inserting all records into SQLite...")
    start = datetime.now()
    stats = process_files([str(f) for f in input_files], str(db_path))
    elapsed = (datetime.now() - start).total_seconds()
    print(f"Done in {elapsed:.1f}s.")
    print(f"  Raw lines:       {stats['total_records']:,}")
    print(f"  Valid records:   {stats['valid_records']:,}")
    print(f"  DB inserted:     {stats.get('db_count', 'N/A'):,}")
    db_size_mb = os.path.getsize(db_path) / 1024 / 1024
    print(f"  DB file size:    {db_size_mb:.1f} MB")
    print()

    output_path = base_dir / "dashboard.html"
    print(f"Generating HTML dashboard -> {output_path.name} ...")
    generate_html(stats, str(output_path), [str(f) for f in input_files], use_api=True)
    print(f"Dashboard saved to: {output_path}")
    print(f"File size: {output_path.stat().st_size/1024:.1f} KB")
    print()
    print("NEXT: Start the dashboard server to browse ALL records:")
    print("  python run_dashboard.py")
    print()
    print("Then open: http://localhost:8080/dashboard.html")


if __name__ == "__main__":
    main()
