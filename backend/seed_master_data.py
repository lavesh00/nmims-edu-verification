"""
Seed script: Populate schools, campuses, school_campuses, and programmes
from the NMIMS Excel file (NMIMS List _ Courses.xlsx).

Usage:
  python seed_master_data.py [path_to_excel]

Defaults to looking for the Excel file in common locations.
Requires: openpyxl, psycopg2
"""
import os
import sys
import re
import psycopg2
from psycopg2.extras import RealDictCursor

# Try to find the Excel file
EXCEL_PATHS = [
    os.path.join(os.path.dirname(__file__), "..", "NMIMS List _ Courses.xlsx"),
    r"C:\Users\asus\Downloads\NMIMS List _ Courses.xlsx",
]

def get_db_conn():
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nmims")
    return psycopg2.connect(db_url, cursor_factory=RealDictCursor)

def parse_campus_names(campus_str: str) -> list:
    """Extract campus names from strings like '(Mumbai, Shirpur)' or '(Bengalaru, Hyderabad, Navi Mumbai)'."""
    campus_str = campus_str.strip()
    # Remove outer parens
    campus_str = campus_str.strip("() ")
    if not campus_str:
        return []
    # Split by comma
    names = [c.strip() for c in campus_str.split(",") if c.strip()]
    # Normalize common variations
    normalized = []
    for n in names:
        n = n.replace("Bengalaru", "Bangalore").replace("Bengaluru", "Bangalore")
        normalized.append(n)
    return normalized

def parse_course_campus(course_name: str):
    """Extract programme name and campus hint from course strings like 'MBA (SBM-Mumbai)'."""
    # Pattern: Course Name (SCHOOL_CODE-Campus)
    match = re.search(r'\(([^)]+)\)\s*$', course_name.strip())
    if match:
        inner = match.group(1)
        # Check if it has a dash (school-campus pattern)
        if '-' in inner:
            parts = inner.rsplit('-', 1)
            campus = parts[1].strip() if len(parts) > 1 else ""
            return course_name.strip(), campus
        else:
            return course_name.strip(), ""
    return course_name.strip(), ""

def main():
    from openpyxl import load_workbook

    # Find Excel file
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

    # ========================================
    # 1. Parse schools and campuses from "All School List" sheet
    # ========================================
    school_sheet = wb["All School List"]
    schools_data = []  # (name, [campuses])
    all_campus_names = set()

    for row in school_sheet.iter_rows(min_row=2, values_only=True):
        sr, name, campuses_str = row[0], row[1], row[2] if len(row) > 2 else ""
        if not name or not str(sr).strip().isdigit():
            continue
        name = str(name).strip()
        campuses_str = str(campuses_str or "").strip()
        campus_list = parse_campus_names(campuses_str)
        schools_data.append((name, campus_list))
        all_campus_names.update(campus_list)

    # Add any missing campuses from course data
    all_campus_names.add("Mumbai")  # Ensure common ones exist
    all_campus_names.add("Shirpur")
    all_campus_names.add("Dhule")

    print(f"Found {len(schools_data)} schools, {len(all_campus_names)} unique campuses")

    # ========================================
    # 2. Insert campuses
    # ========================================
    campus_id_map = {}  # name -> id
    for campus_name in sorted(all_campus_names):
        if not campus_name:
            continue
        cur.execute(
            "INSERT INTO campuses (name) VALUES (%s) ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name RETURNING id",
            (campus_name,),
        )
        row = cur.fetchone()
        campus_id_map[campus_name] = row["id"]

    print(f"Inserted/updated {len(campus_id_map)} campuses")

    # ========================================
    # 3. Insert schools and school_campuses
    # ========================================
    school_id_map = {}  # full_name -> id
    # Create a code from the name
    def make_code(name: str) -> str:
        # Extract abbreviation from name or use first letters
        words = name.replace("'", "").split()
        if len(words) <= 3:
            return "".join(w[0].upper() for w in words if w[0].isalpha())[:10]
        # For longer names, take capital letters
        caps = "".join(c for c in name if c.isupper())
        if len(caps) >= 3:
            return caps[:10]
        return "".join(w[0].upper() for w in words if w and w[0].isalpha())[:10]

    used_codes = set()
    for school_name, campus_list in schools_data:
        code = make_code(school_name)
        # Ensure unique
        orig_code = code
        counter = 1
        while code in used_codes:
            code = f"{orig_code}{counter}"
            counter += 1
        used_codes.add(code)

        cur.execute(
            """INSERT INTO schools (code, full_name) VALUES (%s, %s)
               ON CONFLICT (code) DO UPDATE SET full_name = EXCLUDED.full_name RETURNING id""",
            (code, school_name),
        )
        row = cur.fetchone()
        school_id = row["id"]
        school_id_map[school_name] = school_id

        # Link school to campuses
        for campus_name in campus_list:
            if campus_name in campus_id_map:
                cur.execute(
                    """INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s)
                       ON CONFLICT (school_id, campus_id) DO NOTHING""",
                    (school_id, campus_id_map[campus_name]),
                )

    print(f"Inserted/updated {len(school_id_map)} schools")

    # ========================================
    # 4. Parse and insert programmes from "All Schools and Courses" sheet
    # ========================================
    courses_sheet = wb["All Schools and Courses"]
    programmes_inserted = 0

    # Also parse from individual school sheets
    all_courses = []

    # From "All Schools and Courses" sheet
    for row in courses_sheet.iter_rows(min_row=2, values_only=True):
        course_name = str(row[1] if len(row) > 1 and row[1] else row[0] or "").strip()
        if not course_name or course_name == "---Select---":
            continue
        all_courses.append(course_name)

    # Also from individual school sheets
    skip_sheets = {"All School List", "All Schools and Courses"}
    for sheet_name in wb.sheetnames:
        if sheet_name in skip_sheets:
            continue
        ws = wb[sheet_name]
        for row in ws.iter_rows(min_row=2, values_only=True):
            val = str(row[0] or "").strip()
            if val and val != "Course Name":
                all_courses.append(val)

    # Deduplicate
    all_courses = list(set(all_courses))
    print(f"Found {len(all_courses)} unique courses/programmes")

    # Map school codes from course names to school IDs
    # Build a lookup: school abbreviation -> school_id
    school_abbrev_map = {}
    for school_name, school_id in school_id_map.items():
        code = make_code(school_name)
        school_abbrev_map[code] = school_id

    # Also build specific known mappings
    known_mappings = {
        "SBM": "School of Business Management",
        "MPSTME": "Mukesh Patel School of Technology Management & Engineering",
        "STME": "School of Technology Management & Engineering",
        "SPPSPTM": "Shobhaben Pratapbhai Patel School of Pharmacy & Technology Management",
        "SPTM": "School of Pharmacy & Technology Management",
        "SDSOS": "Sunandan Divatia School of Science",
        "SOS": "School of Science",
        "SAMSOE": "Sarla Anil Modi School of Economics",
        "SOE": "School of Economics",
        "SOL": "School of Law",
        "ASMSOC": "Anil Surendra Modi School of Commerce",
        "SOC": "School of Commerce",
        "PDSE": "Pravin Dalal School of Entrepreneurship & Family Business Management",
        "BSSA": "Balwant Sheth School of Architecture",
        "SODesign": "School of Design",
        "NGA-SCE": "Centre of Distance and Online Education",
        "SOPA": "School of Performing Arts",
        "SOHM": "School of Hospitality Management",
        "SOBA": "School of Branding and Advertising",
        "SOMS": "School of Mathematics, Applied Statistics & Analytics",
        "COE": "Centre of Distance and Online Education",
        "CIED": "School of Design",
        "SAST": "School of Design",  # Agriculture school
    }

    for abbrev, full_name in known_mappings.items():
        if full_name in school_id_map:
            school_abbrev_map[abbrev] = school_id_map[full_name]

    # Default school for unmatched
    default_school_id = list(school_id_map.values())[0] if school_id_map else None

    # Default campus
    mumbai_campus_id = campus_id_map.get("Mumbai")

    for course in all_courses:
        # Parse school and campus from course name
        _, campus_hint = parse_course_campus(course)

        # Try to find school from the course name
        school_id = default_school_id
        for abbrev, sid in school_abbrev_map.items():
            if f"({abbrev}-" in course or f"({abbrev})" in course:
                school_id = sid
                break

        # Find campus
        campus_id = mumbai_campus_id  # default
        if campus_hint:
            campus_hint_normalized = campus_hint.replace("Bengalaru", "Bangalore").replace("Bengaluru", "Bangalore")
            if campus_hint_normalized in campus_id_map:
                campus_id = campus_id_map[campus_hint_normalized]

        if school_id and campus_id:
            cur.execute(
                """INSERT INTO programmes (name, school_id, campus_id)
                   SELECT %s, %s, %s
                   WHERE NOT EXISTS (
                       SELECT 1 FROM programmes WHERE name = %s AND school_id = %s AND campus_id = %s
                   )""",
                (course, school_id, campus_id, course, school_id, campus_id),
            )
            if cur.rowcount > 0:
                programmes_inserted += 1

    conn.commit()
    print(f"Inserted {programmes_inserted} new programmes")
    print("Seed complete!")

    cur.close()
    conn.close()

if __name__ == "__main__":
    main()
