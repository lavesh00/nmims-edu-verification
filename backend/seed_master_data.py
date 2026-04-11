"""
Seed script: Populate schools, campuses, school_campuses, and programmes
from the NMIMS Excel file (NMIMS List _ Courses.xlsx).

Strategy:
  - Use a hard-coded canonical SCHOOLS list (matching Excel "All School List")
    so the school↔campus matrix is deterministic, regardless of source quirks.
  - UPSERT schools by `code`. UPSERT campuses by `name`. INSERT-OR-IGNORE
    school_campuses links.
  - Read all courses from "All Schools and Courses" + every per-school sheet.
    Parse the trailing `(ABBREV-Campus)` token to find the school + campus.
  - When a course's (abbrev, campus) does not match an existing school_campus
    link (typo in source), fall back to a "sibling" school in the same family
    (e.g. SAMSOE↔SOE, KPMSOL↔SOL, ASMSOC↔SOC) that DOES have that campus.
  - Delete programmes that are not referenced by any verification_request, then
    re-insert the cleaned list. Verification-request FKs are preserved.

Usage:
  python seed_master_data.py [path_to_excel]
Requires: openpyxl, psycopg2
"""
import os
import sys
import re
import psycopg2
from psycopg2.extras import RealDictCursor

EXCEL_PATHS = [
    os.path.join(os.path.dirname(__file__), "..", "NMIMS List _ Courses.xlsx"),
    r"C:\Users\asus\Downloads\NMIMS List _ Courses.xlsx",
]

# ─────────────────────────────────────────────────────────────────────────────
# Canonical schools (mirrors Excel "All School List", consolidated)
# (code, full_name, [campuses])
# ─────────────────────────────────────────────────────────────────────────────
SCHOOLS = [
    ("SBM", "School of Business Management",
     ["Mumbai", "Bangalore", "Hyderabad", "Navi Mumbai", "Indore"]),
    ("MPSTME", "Mukesh Patel School of Technology Management & Engineering",
     ["Mumbai", "Shirpur"]),
    ("STME", "School of Technology Management & Engineering",
     ["Navi Mumbai", "Indore", "Hyderabad", "Chandigarh"]),
    ("PDSE", "Pravin Dalal School of Entrepreneurship & Family Business Management",
     ["Mumbai"]),
    ("ASMSOC", "Anil Surendra Modi School of Commerce",
     ["Mumbai"]),
    ("SOC", "School of Commerce",
     ["Bangalore", "Navi Mumbai", "Hyderabad", "Indore", "Chandigarh", "Dhule"]),
    ("KPMSOL", "Kirit P. Mehta School of Law",
     ["Mumbai"]),
    ("SOL", "School of Law",
     ["Bangalore", "Navi Mumbai", "Indore", "Hyderabad", "Chandigarh"]),
    ("SPPSPTM", "Shobhaben Pratapbhai Patel School of Pharmacy & Technology Management",
     ["Mumbai"]),
    ("SPTM", "School of Pharmacy & Technology Management",
     ["Shirpur", "Hyderabad", "Indore"]),
    ("SDSOS", "Sunandan Divatia School of Science",
     ["Mumbai"]),
    ("SOS", "School of Science",
     ["Hyderabad", "Navi Mumbai"]),
    ("SAMSOE", "Sarla Anil Modi School of Economics",
     ["Mumbai"]),
    ("SOE", "School of Economics",
     ["Bangalore"]),
    ("BSSA", "Balwant Sheth School of Architecture",
     ["Mumbai"]),
    ("SODesign", "School of Design",
     ["Mumbai"]),
    ("JDSLA", "Jyoti Dalal School of Liberal Arts",
     ["Mumbai"]),
    ("SOPA", "School of Performing Arts",
     ["Mumbai"]),
    ("SOHM", "School of Hospitality Management",
     ["Navi Mumbai"]),
    ("SOMS", "School of Mathematics, Applied Statistics & Analytics",
     ["Mumbai", "Navi Mumbai", "Hyderabad"]),
    ("SOBA", "School of Branding and Advertising",
     ["Mumbai"]),
    ("CDOE", "Centre of Distance and Online Education",
     ["Mumbai"]),
    ("SOA", "School of Aviation",
     ["Mumbai", "Shirpur"]),
    ("CIED", "Centre for Interior Environment & Design",
     ["Mumbai"]),
]

# Map the abbreviation found in a course string suffix → canonical school code
ABBREV_TO_CODE = {
    "SBM": "SBM",
    "MPSTME": "MPSTME",
    "STME": "STME",
    "PDSE": "PDSE",
    "ASMSOC": "ASMSOC",
    "SOC": "SOC",
    "SOL": "KPMSOL",       # SOL appears in Mumbai courses → Kirit P Mehta
    "KPMSOL": "KPMSOL",
    "SPPSPTM": "SPPSPTM",
    "SPTM": "SPTM",
    "SDSOS": "SDSOS",
    "SOS": "SOS",
    "SAMSOE": "SAMSOE",
    "SOE": "SOE",
    "BSSA": "BSSA",
    "SODesign": "SODesign",
    "Jyoti Dalal SLA": "JDSLA",
    "JDSLA": "JDSLA",
    "SOPA": "SOPA",
    "SOHM": "SOHM",
    "SOMS": "SOMS",
    "SOBA": "SOBA",
    "COE": "CDOE",
    "NGA-SCE": "CDOE",
    "CDOE": "CDOE",
    "SAST": "SOA",         # Agriculture → School of Aviation/Agri Sciences (Shirpur)
    "CIED": "CIED",
}

# School families — used as fallback when a course's parsed (abbrev, campus)
# doesn't match the primary school's campus list. We walk the family in order.
FAMILIES = {
    "SBM": ["SBM"],
    "MPSTME": ["MPSTME", "STME"],
    "STME": ["STME", "MPSTME"],
    "ASMSOC": ["ASMSOC", "SOC"],
    "SOC": ["SOC", "ASMSOC"],
    "KPMSOL": ["KPMSOL", "SOL"],
    "SOL": ["SOL", "KPMSOL"],
    "SPPSPTM": ["SPPSPTM", "SPTM"],
    "SPTM": ["SPTM", "SPPSPTM"],
    "SDSOS": ["SDSOS", "SOS"],
    "SOS": ["SOS", "SDSOS"],
    "SAMSOE": ["SAMSOE", "SOE"],
    "SOE": ["SOE", "SAMSOE"],
}

# Normalise common campus name variants from the Excel
CAMPUS_ALIASES = {
    "bengaluru": "Bangalore",
    "bengalaru": "Bangalore",
    "bangalore": "Bangalore",
    "mumbai": "Mumbai",
    "navi mumbai": "Navi Mumbai",
    "shirpur": "Shirpur",
    "shipur": "Shirpur",  # source typo
    "hyderabad": "Hyderabad",
    "indore": "Indore",
    "chandigarh": "Chandigarh",
    "dhule": "Dhule",
}

# Per-sheet fallback: when a course on a school sheet has no parseable
# (ABBREV-Campus) suffix, use the sheet name to infer the school.
SHEET_TO_CODE = {
    "SBM": "SBM",
    "STME": "MPSTME",
    "SOE": "SAMSOE",
    "SOL": "KPMSOL",
    "SOC": "ASMSOC",
    "SDSOS": "SDSOS",
    "SOMS": "SOMS",
    "SOPA": "SOPA",
    "SOHM": "SOHM",
    "SOBA": "SOBA",
    "BSSA": "BSSA",
    "SODesign": "SODesign",
    "Jyoti Dalal SLA": "JDSLA",
    "NGA-SCE": "CDOE",
    "COE": "CDOE",
    "PDSE-Mumbai": "PDSE",
    "CIED-Mumba": "CIED",
    "SAST": "SOA",
    "SPPSPTM": "SPPSPTM",
}


def normalise_campus(name: str) -> str:
    return CAMPUS_ALIASES.get(name.strip().lower(), name.strip())


def get_db_conn():
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nmims")
    return psycopg2.connect(db_url, cursor_factory=RealDictCursor)


def parse_course_suffix(course: str):
    """Extract (clean_name, abbrev, campus) from a course string.

    Examples:
      'MBA (SBM-Mumbai)'                  → ('MBA', 'SBM', 'Mumbai')
      'B.Com (Hons.) (ASMSOC-Mumbai)'     → ('B.Com (Hons.)', 'ASMSOC', 'Mumbai')
      'Bachelor of Design (SODesign)'     → ('Bachelor of Design', 'SODesign', '')
      'PG Diploma (NGA-SCE)'              → ('PG Diploma', 'NGA-SCE', '')
    """
    course = (course or "").strip()
    m = re.search(r"\(([^()]+)\)\s*$", course)
    if not m:
        return course, "", ""
    inner = m.group(1).strip()
    clean = course[: m.start()].strip()
    # Try ABBREV-Campus split
    if "-" in inner:
        # Take the LAST dash so abbreviations like NGA-SCE stay intact when
        # they have no campus suffix. We only split if the right side looks
        # like a campus (capitalised word(s)).
        left, right = inner.rsplit("-", 1)
        right_norm = normalise_campus(right)
        if right_norm in {v for v in CAMPUS_ALIASES.values()}:
            return clean, left.strip(), right_norm
    return clean, inner, ""


def main():
    from openpyxl import load_workbook

    excel_path = sys.argv[1] if len(sys.argv) > 1 else None
    if not excel_path:
        for p in EXCEL_PATHS:
            if os.path.exists(p):
                excel_path = p
                break
    if not excel_path or not os.path.exists(excel_path):
        print("ERROR: Excel file not found. Pass path as argument.")
        sys.exit(1)

    print(f"Reading: {excel_path}")
    wb = load_workbook(excel_path, data_only=True)

    conn = get_db_conn()
    cur = conn.cursor()

    # ────────────────────────────────────────────────────────────────────────
    # 1. Upsert campuses
    # ────────────────────────────────────────────────────────────────────────
    all_campuses = sorted({c for _, _, cs in SCHOOLS for c in cs})
    campus_id_map = {}
    for cn in all_campuses:
        cur.execute(
            "INSERT INTO campuses (name) VALUES (%s) "
            "ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name RETURNING id",
            (cn,),
        )
        campus_id_map[cn] = cur.fetchone()["id"]
    print(f"Upserted {len(campus_id_map)} campuses")

    # ────────────────────────────────────────────────────────────────────────
    # 2a. Merge legacy/duplicate schools into their canonical counterparts.
    #     Earlier seeds created codes like NGA-SCE, COE, SLA which map to
    #     the same school as our canonical CDOE / JDSLA. Re-point any
    #     references and drop the duplicates.
    # ────────────────────────────────────────────────────────────────────────
    LEGACY_MERGES = {
        "NGA-SCE": "CDOE",
        "COE": "CDOE",
        "SLA": "JDSLA",
        "SAST": "SOA",
    }
    for legacy_code, canonical_code in LEGACY_MERGES.items():
        cur.execute("SELECT id FROM schools WHERE code = %s", (legacy_code,))
        legacy = cur.fetchone()
        if not legacy:
            continue
        cur.execute("SELECT id FROM schools WHERE code = %s", (canonical_code,))
        canon = cur.fetchone()
        if not canon:
            # Canonical not yet inserted — skip; the canonical insert below
            # will create it, and re-running the seed will then merge.
            continue
        legacy_id = legacy["id"]
        canon_id = canon["id"]
        if legacy_id == canon_id:
            continue
        cur.execute("UPDATE programmes SET school_id = %s WHERE school_id = %s", (canon_id, legacy_id))
        cur.execute("UPDATE verification_requests SET school_id = %s WHERE school_id = %s", (canon_id, legacy_id))
        # school_campuses will cascade on the DELETE below
        cur.execute("DELETE FROM schools WHERE id = %s", (legacy_id,))
        print(f"Merged legacy school {legacy_code} -> {canonical_code}")

    # ────────────────────────────────────────────────────────────────────────
    # 2b. Upsert schools (by code) and re-link school_campuses
    # ────────────────────────────────────────────────────────────────────────
    school_id_map = {}     # code → id
    school_campuses = {}   # code → set(campus_id)
    for code, full_name, campuses in SCHOOLS:
        cur.execute(
            "INSERT INTO schools (code, full_name) VALUES (%s, %s) "
            "ON CONFLICT (code) DO UPDATE SET full_name = EXCLUDED.full_name RETURNING id",
            (code, full_name),
        )
        sid = cur.fetchone()["id"]
        school_id_map[code] = sid
        school_campuses[code] = set()
        for cn in campuses:
            cid = campus_id_map[cn]
            cur.execute(
                "INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s) "
                "ON CONFLICT (school_id, campus_id) DO NOTHING",
                (sid, cid),
            )
            school_campuses[code].add(cid)
    print(f"Upserted {len(school_id_map)} schools and their campus links")

    # ────────────────────────────────────────────────────────────────────────
    # 3. Collect courses from every relevant sheet (with sheet provenance)
    # ────────────────────────────────────────────────────────────────────────
    course_sources = {}  # course string → sheet name (best-effort)
    skip_sheets = {"All School List"}
    for sheet_name in wb.sheetnames:
        if sheet_name in skip_sheets:
            continue
        ws = wb[sheet_name]
        for row in ws.iter_rows(values_only=True):
            for cell in row:
                if not cell:
                    continue
                val = str(cell).strip()
                if not val or val in {"---Select---", "Course Name", "Name of School"}:
                    continue
                if len(val) < 3:
                    continue
                # Prefer per-school sheets over the global "All Schools and Courses"
                if val not in course_sources or sheet_name != "All Schools and Courses":
                    course_sources[val] = sheet_name
    print(f"Collected {len(course_sources)} unique course strings from Excel")

    # ────────────────────────────────────────────────────────────────────────
    # 4. Resolve each course → (school_id, campus_id)
    # ────────────────────────────────────────────────────────────────────────
    def resolve(course: str, sheet_name: str = ""):
        clean, abbrev, campus = parse_course_suffix(course)
        # Map abbreviation to code
        primary_code = ABBREV_TO_CODE.get(abbrev)
        if not primary_code:
            # Fall back to the sheet name (e.g. SODesign, Jyoti Dalal SLA)
            primary_code = SHEET_TO_CODE.get(sheet_name)
            if not primary_code:
                return None
            # Treat the whole original string (sans trailing parens that
            # weren't an abbrev) as the clean course name.
            if not clean:
                clean = course.strip()
        # Determine campus
        if campus:
            campus = normalise_campus(campus)
            cid = campus_id_map.get(campus)
        else:
            # No campus in suffix → default to primary school's first campus
            primary_id = school_id_map[primary_code]
            primary_campuses = school_campuses[primary_code]
            cid = next(iter(primary_campuses)) if primary_campuses else None
        if not cid:
            return None

        # Walk the family until we find a school that has this campus
        family = FAMILIES.get(primary_code, [primary_code])
        for code in family:
            sid = school_id_map.get(code)
            if sid and cid in school_campuses[code]:
                return clean, sid, cid

        # Last resort: stick with the primary school even if it lacks the
        # campus link — add the link dynamically (data correction).
        sid = school_id_map[primary_code]
        cur.execute(
            "INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s) "
            "ON CONFLICT (school_id, campus_id) DO NOTHING",
            (sid, cid),
        )
        school_campuses[primary_code].add(cid)
        return clean, sid, cid

    resolved = []     # list of (name, school_id, campus_id)
    skipped = []
    for c, sheet_name in course_sources.items():
        r = resolve(c, sheet_name)
        if r:
            resolved.append(r)
        else:
            skipped.append(c)
    print(f"Resolved {len(resolved)} programmes; skipped {len(skipped)}")
    if skipped:
        print("  Sample skipped:")
        for s in skipped[:5]:
            print("   ", s)

    # ────────────────────────────────────────────────────────────────────────
    # 5. Refresh programmes
    #    Delete only programmes NOT referenced by verification_requests, so we
    #    can clean stale data without breaking historical FKs.
    # ────────────────────────────────────────────────────────────────────────
    cur.execute(
        "DELETE FROM programmes WHERE id NOT IN ("
        "  SELECT DISTINCT programme_id FROM verification_requests "
        "  WHERE programme_id IS NOT NULL"
        ")"
    )
    deleted = cur.rowcount
    print(f"Deleted {deleted} stale (unreferenced) programmes")

    # Insert resolved programmes (skip exact duplicates)
    inserted = 0
    for name, sid, cid in resolved:
        cur.execute(
            "INSERT INTO programmes (name, school_id, campus_id) "
            "SELECT %s, %s, %s WHERE NOT EXISTS ("
            "  SELECT 1 FROM programmes WHERE name = %s AND school_id = %s AND campus_id = %s"
            ")",
            (name, sid, cid, name, sid, cid),
        )
        if cur.rowcount > 0:
            inserted += 1
    print(f"Inserted {inserted} programmes")

    conn.commit()
    cur.close()
    conn.close()
    print("Seed complete!")


if __name__ == "__main__":
    main()
