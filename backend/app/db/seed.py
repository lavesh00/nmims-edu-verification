"""
Seed script: creates tables, seeds schools/campuses/programmes, admin user, and fee rules.
Run with: python -m app.db.seed

Running it again is safe: existing tables and data are left as they are.
"""
import os
import sys
import psycopg2
import bcrypt as _bcrypt

class _BcryptHelper:
    @staticmethod
    def hash(password: str) -> str:
        return _bcrypt.hashpw(password.encode("utf-8"), _bcrypt.gensalt()).decode("utf-8")
    @staticmethod
    def verify(password: str, hashed: str) -> bool:
        return _bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

bcrypt = _BcryptHelper()

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app.config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
from app.db.schema_check import missing_columns


def get_conn():
    return psycopg2.connect(host=DB_HOST, port=DB_PORT, database=DB_NAME, user=DB_USER, password=DB_PASSWORD)


def run_schema(conn):
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r") as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
    print("[OK] Schema created.")



def seed_master_data(conn):
    """Seed schools, campuses, school_campuses, and programmes from NMIMS official data."""

    # ── 24 Schools + additional centres ────────────────────────
    schools_data = [
        ("SBM", "School of Business Management"),
        ("MPSTME", "Mukesh Patel School of Technology Management & Engineering"),
        ("STME", "School of Technology Management & Engineering"),
        ("PDSE", "Pravin Dalal School of Entrepreneurship & Family Business Management"),
        ("ASMSOC", "Anil Surendra Modi School of Commerce"),
        ("SOC", "School of Commerce"),
        ("KPMSOL", "Kirit P. Mehta School of Law"),
        ("SOL", "School of Law"),
        ("SPPSPTM", "Shobhaben Pratapbhai Patel School of Pharmacy & Technology Management"),
        ("SPTM", "School of Pharmacy & Technology Management"),
        ("SDSOS", "Sunandan Divatia School of Science"),
        ("SOS", "School of Science"),
        ("SAMSOE", "Sarla Anil Modi School of Economics"),
        ("SOE", "School of Economics"),
        ("BSSA", "Balwant Sheth School of Architecture"),
        ("SODesign", "School of Design"),
        ("SLA", "Jyoti Dalal School of Liberal Arts"),
        ("SOPA", "School of Performing Arts"),
        ("SOHM", "School of Hospitality Management"),
        ("SOMS", "School of Mathematics, Applied Statistics & Analytics"),
        ("SOBA", "School of Branding and Advertising"),
        ("NGA-SCE", "Centre of Distance and Online Education"),
        ("SOA", "School of Aviation"),
        ("SAST", "School of Agricultural Sciences & Technology"),
        ("CIED", "Centre for Interior Environment & Design"),
        ("COE", "Centre of Excellence"),
    ]

    campuses_data = [
        "Mumbai", "Shirpur", "Bangalore", "Hyderabad",
        "Navi Mumbai", "Indore", "Dhule", "Chandigarh",
    ]

    # School-campus mappings (from official NMIMS table)
    school_campus_map = {
        "SBM": ["Mumbai", "Bangalore", "Hyderabad", "Navi Mumbai", "Indore"],
        "MPSTME": ["Mumbai", "Shirpur"],
        "STME": ["Navi Mumbai", "Indore", "Hyderabad", "Chandigarh"],
        "PDSE": ["Mumbai"],
        "ASMSOC": ["Mumbai"],
        "SOC": ["Bangalore", "Navi Mumbai", "Hyderabad", "Indore", "Chandigarh", "Dhule"],
        "KPMSOL": ["Mumbai"],
        "SOL": ["Bangalore", "Navi Mumbai", "Indore", "Hyderabad", "Chandigarh"],
        "SPPSPTM": ["Mumbai"],
        "SPTM": ["Shirpur", "Hyderabad", "Indore"],
        "SDSOS": ["Mumbai", "Bangalore"],
        "SOS": ["Hyderabad", "Navi Mumbai", "Bangalore"],
        "SAMSOE": ["Mumbai", "Bangalore"],
        "SOE": ["Bangalore", "Navi Mumbai"],
        "BSSA": ["Mumbai"],
        "SODesign": ["Mumbai"],
        "SLA": ["Mumbai"],
        "SOPA": ["Mumbai"],
        "SOHM": ["Navi Mumbai"],
        "SOMS": ["Mumbai", "Navi Mumbai", "Hyderabad"],
        "SOBA": ["Mumbai"],
        "NGA-SCE": ["Mumbai"],
        "SOA": ["Mumbai", "Shirpur"],
        "SAST": ["Shirpur"],
        "CIED": ["Mumbai"],
        "COE": ["Mumbai"],
    }

    # ── All courses: (programme_name, school_code, campus_name) ──
    courses = [
        # ============================================================
        # SBM - School of Business Management
        # ============================================================
        # SBM Mumbai
        ("MBA", "SBM", "Mumbai"),
        ("MBA (Human Resources)", "SBM", "Mumbai"),
        ("MBA-Pharmaceuticals Management", "SBM", "Mumbai"),
        ("Post Graduate Certificate in Business Management-Defence", "SBM", "Mumbai"),
        ("PGDBA TCS e Serve", "SBM", "Mumbai"),
        ("PGDBM-ICICI Program", "SBM", "Mumbai"),
        ("MBA Part Time Social Entrepreneurship", "SBM", "Mumbai"),
        ("MBA Part Time", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Business Management (MPE)", "SBM", "Mumbai"),
        ("Diploma in Social Entrepreneurship", "SBM", "Mumbai"),
        ("Executive MBA", "SBM", "Mumbai"),
        ("MBA Actuarial Science", "SBM", "Mumbai"),
        ("MBA Banking", "SBM", "Mumbai"),
        ("MBA Capital Markets", "SBM", "Mumbai"),
        ("Executive MBA in Pharmaceutical Management", "SBM", "Mumbai"),
        ("E MBA Mercedes Benz", "SBM", "Mumbai"),
        ("E MBA (Lupin Ltd.)", "SBM", "Mumbai"),
        ("MBA Law", "SBM", "Mumbai"),
        ("MBA - Advertising and Communication Management", "SBM", "Mumbai"),
        ("MBA - Decision Science Analytics", "SBM", "Mumbai"),
        ("MBA - Defence", "SBM", "Mumbai"),
        ("MBA - Global Business", "SBM", "Mumbai"),
        ("MBA - Retail Management", "SBM", "Mumbai"),
        ("MBA - Rural Marketing", "SBM", "Mumbai"),
        ("MBA - Service Management", "SBM", "Mumbai"),
        ("MBA (Digital Transformation)", "SBM", "Mumbai"),
        ("MBA (Real Estate Management)", "SBM", "Mumbai"),
        ("Diploma in Business Management", "SBM", "Mumbai"),
        ("Diploma in Financial Management", "SBM", "Mumbai"),
        ("Diploma in Human Resource Management", "SBM", "Mumbai"),
        ("Diploma in Management Studies", "SBM", "Mumbai"),
        ("Diploma in Marketing Management", "SBM", "Mumbai"),
        ("Diploma in Sales and Marketing Management", "SBM", "Mumbai"),
        ("Diploma in Investment Management (DIM)", "SBM", "Mumbai"),
        ("Diploma in International Trade Management", "SBM", "Mumbai"),
        ("Diploma in Personnel Management and Industrial Relations", "SBM", "Mumbai"),
        ("Advanced Diploma in Risk and Insurance Management (ADRIM)", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Actuarial Science", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Advertising and Communication Management", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Business Administration", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Business Management", "SBM", "Mumbai"),
        ("Post Graduate Diploma in General Management", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Human Resources", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Management", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Pharmaceuticals Management", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Real Estate Management", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Rural Marketing", "SBM", "Mumbai"),
        ("Master of Administrative Management (Mumbai University)", "SBM", "Mumbai"),
        ("Master of Human Resources Development Management (Mumbai University)", "SBM", "Mumbai"),
        ("Master of Financial Management (Mumbai University)", "SBM", "Mumbai"),
        ("Master of Management Studies (Mumbai University)", "SBM", "Mumbai"),
        ("Master of Marketing Management (Mumbai University)", "SBM", "Mumbai"),
        ("Master of Business Administration (Executive - Pharma Management) - DRL Course", "SBM", "Mumbai"),
        ("Master of Business Administration (Part Time - Customised Programme for AIRTEL Executives)", "SBM", "Mumbai"),
        ("Doctor of Philosophy", "SBM", "Mumbai"),
        # SBM Bangalore
        ("Post Graduate Diploma in Business Management (MPE)", "SBM", "Bangalore"),
        ("PGDM", "SBM", "Bangalore"),
        ("MBA", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Business Management - Executive", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Banking and Financial Services", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Data Science and Analytics (Executive)", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Management(Executive)", "SBM", "Bangalore"),
        ("Master of Business Administration", "SBM", "Bangalore"),
        # SBM Hyderabad
        ("PGDM", "SBM", "Hyderabad"),
        ("Post Graduate Diploma in Management - Executive", "SBM", "Hyderabad"),
        ("Post Graduate Diploma in Business Management (MPE)", "SBM", "Hyderabad"),
        ("Master of Business Administration", "SBM", "Hyderabad"),
        # SBM Indore
        ("PG Diploma in Business Mgmt", "SBM", "Indore"),
        ("Master of Business Administration", "SBM", "Indore"),
        # SBM Navi Mumbai
        ("Post Graduate Diploma in Management", "SBM", "Navi Mumbai"),
        ("Master of Business Administration", "SBM", "Navi Mumbai"),

        # ============================================================
        # MPSTME - Mukesh Patel School of Technology Management & Engineering
        # ============================================================
        # MPSTME Mumbai
        ("B Tech (Civil Engineering)", "MPSTME", "Mumbai"),
        ("B Tech (Computer Engineering)", "MPSTME", "Mumbai"),
        ("B Tech (Information Technology)", "MPSTME", "Mumbai"),
        ("B Tech (Mechanical Engineering)", "MPSTME", "Mumbai"),
        ("B Tech (Mechatronics Engineering)", "MPSTME", "Mumbai"),
        ("B.Tech (Electronics Telecomm. Engg)", "MPSTME", "Mumbai"),
        ("B.Tech (Civil Engg.) (Integrated)", "MPSTME", "Mumbai"),
        ("B.Tech (Comp. Engg.) (Integrated)", "MPSTME", "Mumbai"),
        ("B.Tech (EXTC Engg.) (Integrated)", "MPSTME", "Mumbai"),
        ("B.Tech (Mech. Engg.) (Integrated)", "MPSTME", "Mumbai"),
        ("M.Tech (Computer Engineering)", "MPSTME", "Mumbai"),
        ("M.Tech (Electronics Engineering)", "MPSTME", "Mumbai"),
        ("M.Tech (Electronics Telecommunication)", "MPSTME", "Mumbai"),
        ("M.Tech (Industrial Automation)", "MPSTME", "Mumbai"),
        ("M.Tech (Information Technology)", "MPSTME", "Mumbai"),
        ("M.Tech (Data Sciences)", "MPSTME", "Mumbai"),
        ("M. Tech Artificial Intelligence", "MPSTME", "Mumbai"),
        ("MBA (Tech.) (Chemical)", "MPSTME", "Mumbai"),
        ("MBA (Tech.) (Civil)", "MPSTME", "Mumbai"),
        ("MBA (Tech.) (Computer)", "MPSTME", "Mumbai"),
        ("MBA (Tech.) (Elec Telecommunication)", "MPSTME", "Mumbai"),
        ("MBA (Tech.) (Information Technology)", "MPSTME", "Mumbai"),
        ("MBA (Tech.) (Mechanical)", "MPSTME", "Mumbai"),
        ("MBA (Tech) (Electrical Engg.)", "MPSTME", "Mumbai"),
        ("MBA (TECH) (MANUFACTURING)", "MPSTME", "Mumbai"),
        ("MCA", "MPSTME", "Mumbai"),
        ("MS PROGRAM - MSEPM", "MPSTME", "Mumbai"),
        ("MS PROGRAM - MSIS", "MPSTME", "Mumbai"),
        ("MS PROGRAM - MSBIA", "MPSTME", "Mumbai"),
        ("Pre. Ph.D Engineering", "MPSTME", "Mumbai"),
        ("Pre. Ph.D Technology Management", "MPSTME", "Mumbai"),
        ("Certificate Program in Business Analytic", "MPSTME", "Mumbai"),
        ("PGDM (Real Estate Construction Mang)", "MPSTME", "Mumbai"),
        ("B. Tech Electronics", "MPSTME", "Mumbai"),
        ("B.Tech. (Electrical Engineering)", "MPSTME", "Mumbai"),
        ("B.Tech Artificial Intelligence", "MPSTME", "Mumbai"),
        ("B.Tech Cyber Security", "MPSTME", "Mumbai"),
        ("B. Tech Computer Science and Business System", "MPSTME", "Mumbai"),
        ("B.Tech Data Science", "MPSTME", "Mumbai"),
        # MPSTME Shirpur
        ("B.Tech (Civil Engineering)", "MPSTME", "Shirpur"),
        ("B Tech (Computer Engineering)", "MPSTME", "Shirpur"),
        ("B Tech (Information Technology)", "MPSTME", "Shirpur"),
        ("B Tech (Mechanical Engineering)", "MPSTME", "Shirpur"),
        ("B Tech (Mechatronics Engineering)", "MPSTME", "Shirpur"),
        ("B.Tech (Electronics and Telecomm. Engg)", "MPSTME", "Shirpur"),
        ("B. Tech (Textile Technology)", "MPSTME", "Shirpur"),
        ("MBA (Tech.) (Civil)", "MPSTME", "Shirpur"),
        ("MBA (Tech.) (Computer)", "MPSTME", "Shirpur"),
        ("MBA (Tech.) (Elec and Telecommunication)", "MPSTME", "Shirpur"),
        ("MBA (Tech.) (Information Technology)", "MPSTME", "Shirpur"),
        ("MBA (Tech.) (Mechanical)", "MPSTME", "Shirpur"),
        ("Diploma in Textile Technology", "MPSTME", "Shirpur"),
        ("PG Diploma in Textile process", "MPSTME", "Shirpur"),

        # ============================================================
        # STME - School of Technology Management & Engineering
        # ============================================================
        ("MBA Tech (COMPUTER)", "STME", "Navi Mumbai"),
        ("B.Tech Computer Science and Business System (Specialization)", "STME", "Navi Mumbai"),
        ("B Tech Computer Engineering", "STME", "Navi Mumbai"),
        ("B Tech Artificial Intelligence AND Data Science", "STME", "Navi Mumbai"),
        ("MBA TECH-COMPUTER", "STME", "Indore"),
        ("B.TECH COMPUTER SCIENCE AND BUSINESS SYSTEM", "STME", "Indore"),

        # ============================================================
        # SPPSPTM - Shobhaben Pratapbhai Patel School of Pharmacy & Technology Management
        # ============================================================
        ("B.Pharm and M.PHARM", "SPPSPTM", "Mumbai"),
        ("B.Pharm and MBA(Pharma.Tech.)", "SPPSPTM", "Mumbai"),
        ("Bachelor of Pharmacy", "SPPSPTM", "Mumbai"),
        ("M. Pharm.(Drug Developt. Regulty Sci.)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmaceutics)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmacology)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Quality Assurance)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Q A) and MBA(PT HCM)", "SPPSPTM", "Mumbai"),
        ("M.Pharm(Pharmaceutics) and MBA(PT HCM)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharm.Analysis) and MBA(PT HCM)", "SPPSPTM", "Mumbai"),
        ("D Pharm", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmaceutical Engineering)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharm Biotechnology)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Clinical Pharmacy)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmaceutical Chemistry)", "SPPSPTM", "Mumbai"),
        ("M.Pharm(Clinical Pharmacy) and MBA(PT HCM)", "SPPSPTM", "Mumbai"),
        ("M.Pharm(Industrial Pharmacy)+MBA(PT HC)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Industrial Pharmacy)", "SPPSPTM", "Mumbai"),
        ("M.Sc Applied Pharm Analysis", "SPPSPTM", "Mumbai"),
        ("M.Sc Applied Pharm Bio Informatics", "SPPSPTM", "Mumbai"),
        ("M.Sc Applied Pharm Microbiology", "SPPSPTM", "Mumbai"),
        ("P T M.Pharm (Pharmaceutical Chemistry)", "SPPSPTM", "Mumbai"),
        ("P T M.Pharm (Pharmacology)", "SPPSPTM", "Mumbai"),
        ("P T M.Pharm (Pharmaceutics)", "SPPSPTM", "Mumbai"),
        ("M. Pharma (Pharmaceutical Chemistry)", "SPPSPTM", "Mumbai"),
        ("M.Pharma (Pharm Anaysis)", "SPPSPTM", "Mumbai"),
        ("Pre Ph.D. (Pharm. Sciences)", "SPPSPTM", "Mumbai"),
        ("Pre Ph.D. (Applied Ph. Sc.)", "SPPSPTM", "Mumbai"),
        ("Doctor of Philosophy (Applied Pharm Sc.)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharma Tech) and MBA(PT and HCM)", "SPPSPTM", "Mumbai"),
        ("Doctor of Philosophy (Pharm Sci)", "SPPSPTM", "Mumbai"),

        # ============================================================
        # SPTM - School of Pharmacy & Technology Management
        # ============================================================
        # SPTM Shirpur
        ("B.Pharm and M.PHARM", "SPTM", "Shirpur"),
        ("B.Pharm and MBA (Pharma.Tech.)", "SPTM", "Shirpur"),
        ("Bachelor of Pharmacy", "SPTM", "Shirpur"),
        ("M.Pharm (Pharmaceutics)", "SPTM", "Shirpur"),
        ("M.Pharm (Pharmacology)", "SPTM", "Shirpur"),
        ("M.Pharm (Quality Assurance)", "SPTM", "Shirpur"),
        ("M.Pharm (Q A) and MBA(PT HCM)", "SPTM", "Shirpur"),
        ("M.Pharm(Pharmaceutics) and MBA(PT HCM)", "SPTM", "Shirpur"),
        ("M.Pharm (Pharm.Analysis) and MBA(PT HCM)", "SPTM", "Shirpur"),
        ("M. Pharma (Pharmaceutical Chemistry)", "SPTM", "Shirpur"),
        ("D.Pharm", "SPTM", "Shirpur"),
        # SPTM Hyderabad
        ("B.Pharm + MBA (Pharma Tech.)", "SPTM", "Hyderabad"),

        # ============================================================
        # BSSA - Balwant Sheth School of Architecture
        # ============================================================
        ("Bachelor of Architecture", "BSSA", "Mumbai"),
        ("Master of Architecture", "BSSA", "Mumbai"),

        # ============================================================
        # SDSOS - Sunandan Divatia School of Science
        # ============================================================
        ("Certificate Course in Molecular Medicine", "SDSOS", "Mumbai"),
        ("Certificate Course in Molecular Oncology", "SDSOS", "Mumbai"),
        ("M.Sc -Biological Sciences", "SDSOS", "Mumbai"),
        ("M.Sc -Chemical Sciences", "SDSOS", "Mumbai"),
        ("M.Sc (Statistics)", "SDSOS", "Mumbai"),
        ("Ph.D in Biological Sciences", "SDSOS", "Mumbai"),
        ("Ph.D in Chemical Sciences", "SDSOS", "Mumbai"),
        ("Master of Physiotherapy", "SDSOS", "Mumbai"),
        ("P.G. Diploma in Non-Invasive Cardiology", "SDSOS", "Mumbai"),
        ("Bachelor of Science (App Stat and Anal)", "SDSOS", "Mumbai"),
        ("MSc 5 Yr Integrated in Biomedical Science", "SDSOS", "Mumbai"),
        ("M.Sc. (Applied Statistics and Analytics)", "SDSOS", "Mumbai"),
        ("B.Sc. in Biomedical Science", "SDSOS", "Mumbai"),
        ("B. Sc. (Animation and VFX)", "SDSOS", "Mumbai"),
        ("M.Sc. (Applied Psychology)", "SDSOS", "Mumbai"),
        ("M.Sc. Statistics And Data Science", "SDSOS", "Mumbai"),
        ("B.Sc. (Applied Psychology)", "SDSOS", "Mumbai"),
        ("B.Sc. (Data Science)", "SDSOS", "Mumbai"),
        # SDSOS Bangalore
        ("Bachelor of Science (Statistics and Analytics)", "SDSOS", "Bangalore"),

        # ============================================================
        # SOS - School of Science
        # ============================================================
        ("Bachelor of Science (ASA)", "SOS", "Navi Mumbai"),
        ("B.Sc (Applied Statistics and Analytics)", "SOS", "Navi Mumbai"),
        ("BSc Applied Psychology", "SOS", "Navi Mumbai"),
        ("BSc Data Science", "SOS", "Navi Mumbai"),
        ("BSc Artificial Intelligence", "SOS", "Navi Mumbai"),
        ("Bachelor of Science (Statistics and Analytics)", "SOS", "Bangalore"),
        ("BACHELOR OF SCIENCE (APPLIED STATISTICS and ANALYTICS)", "SOS", "Bangalore"),
        ("B.Sc. (Applied Statistics And Analytics)", "SOS", "Hyderabad"),

        # ============================================================
        # ASMSOC - Anil Surendra Modi School of Commerce
        # ============================================================
        ("B.Com (Hons.)", "ASMSOC", "Mumbai"),
        ("B.Sc.(Finance)", "ASMSOC", "Mumbai"),
        ("Bachelor of Business Administration", "ASMSOC", "Mumbai"),
        ("PGDBM (Tourism)", "ASMSOC", "Mumbai"),
        ("M.sc. Finance", "ASMSOC", "Mumbai"),
        ("Master in Management Studies", "ASMSOC", "Mumbai"),

        # ============================================================
        # SOC - School of Commerce
        # ============================================================
        ("Bachelor of Business Administration", "SOC", "Navi Mumbai"),
        ("Bachelor of Commerce with (Honours)", "SOC", "Navi Mumbai"),
        ("B.Sc Finance", "SOC", "Navi Mumbai"),
        ("BSC Economics", "SOC", "Navi Mumbai"),
        ("BACHELOR OF BUSINESS ADMINISTRATION", "SOC", "Indore"),
        ("BACHELOR OF COMMERCE (HONS.)", "SOC", "Indore"),
        ("B.Sc Finance", "SOC", "Indore"),
        ("BSC Economics", "SOC", "Indore"),
        ("BACHELOR OF BUSINESS ADMINISTRATION", "SOC", "Bangalore"),
        ("B.Sc.Finance", "SOC", "Bangalore"),
        ("B.Com.(Hons.)", "SOC", "Bangalore"),
        ("BBA", "SOC", "Hyderabad"),
        ("B.Com (Hons)", "SOC", "Hyderabad"),
        ("B.Sc Finance", "SOC", "Hyderabad"),
        ("BSC Economics", "SOC", "Hyderabad"),
        ("B.B.A", "SOC", "Dhule"),
        ("B.Com (Hons.)", "SOC", "Dhule"),

        # ============================================================
        # SAMSOE - Sarla Anil Modi School of Economics
        # ============================================================
        ("B.Sc (Economics)", "SAMSOE", "Mumbai"),
        ("M.Sc (Economics)", "SAMSOE", "Mumbai"),
        ("BSC Economics", "SAMSOE", "Bangalore"),

        # ============================================================
        # SOE - School of Economics
        # ============================================================
        ("B.Sc. Economics", "SOE", "Navi Mumbai"),

        # ============================================================
        # KPMSOL - Kirit P. Mehta School of Law (Mumbai)
        # ============================================================
        ("BA L.L.B (Hons)", "KPMSOL", "Mumbai"),
        ("BBA L.L.B(Hons)", "KPMSOL", "Mumbai"),
        ("LL.M (Corporate Law)", "KPMSOL", "Mumbai"),
        ("LL.M (Intellectual Property Law)", "KPMSOL", "Mumbai"),
        ("Certi. Course in Intellectual Property", "KPMSOL", "Mumbai"),
        ("DIPLOMA IN DRUG REGULATORY IP", "KPMSOL", "Mumbai"),
        ("P G Diploma in IPRM", "KPMSOL", "Mumbai"),
        ("PG Dip. In Patent Law and Practice", "KPMSOL", "Mumbai"),
        ("LL.M (Constitutional Law)", "KPMSOL", "Mumbai"),
        ("LL.M (Financial Regulations)", "KPMSOL", "Mumbai"),
        # ============================================================
        # SOL - School of Law (Bangalore, Navi Mumbai, Indore, Hyderabad, Chandigarh)
        # ============================================================
        # SOL Bangalore
        ("B.A. LL.B.(Hons.)", "SOL", "Bangalore"),
        ("B.B.A. LLB (HONS.)", "SOL", "Bangalore"),
        ("LLB (HONS.)", "SOL", "Bangalore"),
        # SOL Navi Mumbai
        ("B.A LLB (Hons.)", "SOL", "Navi Mumbai"),
        ("BBA LLB (Hons.)", "SOL", "Navi Mumbai"),
        # SOL Indore
        ("B.A LLB (HONS.)", "SOL", "Indore"),
        ("BBA LLB (HONS.)", "SOL", "Indore"),
        # SOL Hyderabad
        ("B.B.A. LL.B.(Hons.)", "SOL", "Hyderabad"),
        ("LL.B.(Hons.)", "SOL", "Hyderabad"),

        # ============================================================
        # SODesign - School of Design
        # ============================================================
        ("Bachelor of Design", "SODesign", "Mumbai"),
        ("Bachelor of Science (Animation & VFX)", "SODesign", "Mumbai"),

        # ============================================================
        # SLA - Jyoti Dalal School of Liberal Arts
        # ============================================================
        ("Bachelor of Arts", "SLA", "Mumbai"),

        # ============================================================
        # SOPA - School of Performing Arts
        # ============================================================
        ("Bachelor of Performing Arts", "SOPA", "Mumbai"),
        ("Bachelor of Arts - Music (Western Contemporary Music)", "SOPA", "Mumbai"),
        ("B.A. Music (Indian Music)", "SOPA", "Mumbai"),

        # ============================================================
        # SOHM - School of Hospitality Management
        # ============================================================
        ("BBA-Hospitality Operations and Management", "SOHM", "Navi Mumbai"),

        # ============================================================
        # SOMS - School of Mathematics, Applied Statistics & Analytics
        # ============================================================
        ("Bachelor of Science in Mathematics (Honors)", "SOMS", "Mumbai"),

        # ============================================================
        # SOBA - School of Branding and Advertising
        # ============================================================
        ("Bachelor of Business Administration in Branding and Advertising", "SOBA", "Mumbai"),

        # ============================================================
        # CIED - Centre for Interior Environment & Design
        # ============================================================
        ("B.A. (Honours) Interior Environment And Design", "CIED", "Mumbai"),

        # ============================================================
        # COE - Centre of Excellence
        # ============================================================
        ("Master of Business Administration - Business Analytics", "COE", "Mumbai"),
        ("Post Graduate Diploma in Business Analytics", "COE", "Mumbai"),

        # ============================================================
        # SAST - School of Agricultural Sciences & Technology
        # ============================================================
        ("Bachelor of Science in Agriculture", "SAST", "Shirpur"),

        # ============================================================
        # PDSE - Pravin Dalal School of Entrepreneurship & Family Business Management
        # ============================================================
        ("MBA-Entrepreneurship and Family Business", "PDSE", "Mumbai"),
        ("Integrated MBA Entrepreneurship and Family Business", "PDSE", "Mumbai"),
        ("Bachelor of Business Administration (Entrepreneurship and Family Business) Exit after 3 Years", "PDSE", "Mumbai"),
        ("Bachelor in Business Management and Marketing", "PDSE", "Mumbai"),
        ("MBA (Entrepreneurship)", "PDSE", "Mumbai"),

        # ============================================================
        # NGA-SCE - Centre of Distance and Online Education
        # ============================================================
        ("Post Graduate Diploma in Financial Management", "NGA-SCE", "Mumbai"),
        ("Advanced Certificate Program In Business Management", "NGA-SCE", "Mumbai"),
        ("Advanced Certificate Program in Digital Marketing", "NGA-SCE", "Mumbai"),
        ("Advanced Certificate Program in Operations Management", "NGA-SCE", "Mumbai"),
        ("Advanced Certificate Program in Wealth Management", "NGA-SCE", "Mumbai"),
        ("Certificate in Business Management", "NGA-SCE", "Mumbai"),
        ("Certificate in Digital Marketing", "NGA-SCE", "Mumbai"),
        ("Certificate in Information Technology Management - Enterprise Solutions", "NGA-SCE", "Mumbai"),
        ("Certificate in Information Technology Management - Emerging Trends", "NGA-SCE", "Mumbai"),
        ("Certificate in Operations Management", "NGA-SCE", "Mumbai"),
        ("Certificate in Project Management", "NGA-SCE", "Mumbai"),
        ("Certificate in Wealth Management", "NGA-SCE", "Mumbai"),
        ("Certificate in Corporate Communication", "NGA-SCE", "Mumbai"),
        ("Diploma in Banking Financial Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Business Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Financial Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Financial Planning and Wealth Management", "NGA-SCE", "Mumbai"),
        ("Diploma in General Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Human Resource Management", "NGA-SCE", "Mumbai"),
        ("Diploma in International Trade Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Marketing Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Retail Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Supply Chain Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Service Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Banking and Finance Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Operations Management", "NGA-SCE", "Mumbai"),
        ("Diploma in Business Management for Bajaj Finance Limited", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Banking Financial Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in General Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Human Resource Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in International Trade Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Information Technology and Systems Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Marketing Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Marketing Management-MLI", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Retail Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Supply Chain Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Operations Management", "NGA-SCE", "Mumbai"),
        ("PG Diploma in Operations Management", "NGA-SCE", "Mumbai"),
        ("PGDBM (Information Technology and Systems Management)", "NGA-SCE", "Mumbai"),
        ("Management Program in Data Visualization", "NGA-SCE", "Mumbai"),
        ("Executive Program in Big Data and Machine Learning", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Business Management", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Business Management - Specialization in Sales", "NGA-SCE", "Mumbai"),
        ("Certificate Program in IT Management", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Operations Management", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Project Management", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Women Leadership CP-WL", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Managerial Effectiveness CP-ME", "NGA-SCE", "Mumbai"),
        ("Professional Diploma in Digital Marketing", "NGA-SCE", "Mumbai"),
        ("Professional Diploma in Wealth Management", "NGA-SCE", "Mumbai"),
        ("Professional Diploma in Digital Marketing PDDM", "NGA-SCE", "Mumbai"),
        ("MBA (WX) for Working Executives", "NGA-SCE", "Mumbai"),
        ("Master of Science in Applied Finance", "NGA-SCE", "Mumbai"),
        ("MBA Executive - Specialization in Business Analytics", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Banking and Finance Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Financial Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Human Resource Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Marketing Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Retail Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in International Trade Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Supply Chain Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Operations Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management with specialization in Information Technology and Systems Management", "NGA-SCE", "Mumbai"),
        ("Bachelors of Business Administration", "NGA-SCE", "Mumbai"),
        ("B.Com Bachelor of Commerce", "NGA-SCE", "Mumbai"),
        ("BBA Bachelor of Business Administration", "NGA-SCE", "Mumbai"),
        ("BBA-BA Bachelor of Business Administration (Business Analytics)", "NGA-SCE", "Mumbai"),
        ("M.Sc (AI) Master of Science (Artificial Intelligence)", "NGA-SCE", "Mumbai"),
        ("M.Sc. (AI)-DL Master of Science (Artificial Intelligence and Deep Learning)", "NGA-SCE", "Mumbai"),
        ("M.Sc. (AI) - DO Master of Science (Artificial Intelligence and Dev Ops)", "NGA-SCE", "Mumbai"),
        ("M.Sc. (AI and ML Ops) Master of Science (Artificial Intelligence and Machine Learning Ops)", "NGA-SCE", "Mumbai"),
        ("PC-DS Professional Certificate in Data Science", "NGA-SCE", "Mumbai"),
        ("PD-DS Professional Diploma in Data Science", "NGA-SCE", "Mumbai"),
        ("PC-DM Professional Certificate in Digital Marketing", "NGA-SCE", "Mumbai"),
        ("C-DMA Certificate in Digital Marketing Analytics", "NGA-SCE", "Mumbai"),
        ("C-SEM Certificate in Search Engine Marketing", "NGA-SCE", "Mumbai"),
        ("C-SEM and DMA Certificate in Search Engine Marketing and Digital Marketing Analytics", "NGA-SCE", "Mumbai"),
        ("C-SEM and SMM Certificate in Search Engine Marketing and Social Media and Content Marketing", "NGA-SCE", "Mumbai"),
        ("C-SMM Certificate in Social Media and Content Marketing", "NGA-SCE", "Mumbai"),
        ("C-SMM and DMA Certificate in Social Media and Content Marketing and Digital Marketing Analytics", "NGA-SCE", "Mumbai"),
        # NGA-SCE MBA programmes
        ("Master of Business Administration - Business Management MBA (BM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Operations Management MBA (OM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Human Resource Management MBA (HRM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Financial Management MBA (FM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Banking and Finance Management MBA (BFM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - International Trade Management MBA (ITM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Marketing Management MBA (MM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Supply Chain Management MBA (SCM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Retail Management MBA (RM)", "NGA-SCE", "Mumbai"),
        ("Master of Business Administration - Information Technology and Systems Management MBA (ITSM)", "NGA-SCE", "Mumbai"),
        ("Master of Science in Artificial Intelligence M.Sc. (AI)", "NGA-SCE", "Mumbai"),
        ("Master of Science in Artificial Intelligence - Deep Learning M.Sc. (AI) - DL", "NGA-SCE", "Mumbai"),
        ("Master of Science in Artificial Intelligence - Dev Ops M.Sc. (AI) - DO", "NGA-SCE", "Mumbai"),
        ("Bachelor of Business Administration BBA", "NGA-SCE", "Mumbai"),
        ("Bachelor of Business Administration - Business Analytics BBA-BA", "NGA-SCE", "Mumbai"),
        ("Professional Certificate in Data Science PC-DS", "NGA-SCE", "Mumbai"),
        ("Professional Diploma in Data Science PD-DS", "NGA-SCE", "Mumbai"),
        ("Certificate in Search Engine Marketing C-SEM", "NGA-SCE", "Mumbai"),
        ("Certificate in Social Media and Content Marketing C-SMM", "NGA-SCE", "Mumbai"),
        ("Certificate in Digital Marketing Analytics C-DMA", "NGA-SCE", "Mumbai"),
        ("Certificate in Search Engine Marketing and Digital Marketing Analytics C-SEM and DMA", "NGA-SCE", "Mumbai"),
        ("Certificate in Search Engine Marketing and Social Media and Content Marketing C-SEM and SMM", "NGA-SCE", "Mumbai"),
        ("Professional Certificate in Digital Marketing PC-DM", "NGA-SCE", "Mumbai"),
        ("Certificate in Social Media and Content Marketing and Digital Marketing Analytics C-SMM and DMA", "NGA-SCE", "Mumbai"),
        ("Others", "NGA-SCE", "Mumbai"),
    ]

    with conn.cursor() as cur:
        # Check if already seeded
        cur.execute("SELECT COUNT(*) FROM schools")
        if cur.fetchone()[0] > 0:
            print("[SKIP] Master data already seeded.")
            return

        # Insert schools
        school_id_map = {}
        for code, full_name in schools_data:
            cur.execute(
                "INSERT INTO schools (code, full_name) VALUES (%s, %s) RETURNING id",
                (code, full_name),
            )
            school_id_map[code] = cur.fetchone()[0]

        # Insert campuses
        campus_id_map = {}
        for campus in campuses_data:
            cur.execute(
                "INSERT INTO campuses (name) VALUES (%s) RETURNING id",
                (campus,),
            )
            campus_id_map[campus] = cur.fetchone()[0]

        # Build school_campuses from the official mapping
        for school_code, campus_list in school_campus_map.items():
            if school_code in school_id_map:
                for campus_name in campus_list:
                    if campus_name in campus_id_map:
                        cur.execute(
                            "INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                            (school_id_map[school_code], campus_id_map[campus_name]),
                        )

        # Insert programmes (dedup by name+school+campus)
        seen = set()
        inserted = 0
        for prog_name, school_code, campus_name in courses:
            key = (prog_name.strip(), school_code, campus_name)
            if key in seen:
                continue
            seen.add(key)
            if school_code in school_id_map and campus_name in campus_id_map:
                cur.execute(
                    "INSERT INTO programmes (name, school_id, campus_id) VALUES (%s, %s, %s)",
                    (prog_name.strip(), school_id_map[school_code], campus_id_map[campus_name]),
                )
                inserted += 1

    conn.commit()
    print(f"[OK] Seeded {len(schools_data)} schools, {len(campuses_data)} campuses, {inserted} programmes.")


def seed_admin(conn):
    """Create the first super admin from the ADMIN_DEFAULT_* settings in .env.

    Runs only while the database has no admin account at all, so re-running the
    seed or changing these settings later never adds a second super admin.
    Further admins are created from the Admin Dashboard.
    """
    import os as _os
    import secrets as _secrets
    from fastapi import HTTPException
    from app.security import validate_email_address, validate_password

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM admin_users")
        if cur.fetchone()[0] > 0:
            print("[SKIP] An admin account already exists (ADMIN_DEFAULT_* settings are only used for the first one).")
            return

        username = _os.getenv("ADMIN_DEFAULT_USERNAME", "").strip() or "admin"
        full_name = _os.getenv("ADMIN_DEFAULT_FULL_NAME", "").strip() or "System Administrator"
        email = _os.getenv("ADMIN_DEFAULT_EMAIL", "").strip() or None
        password = _os.getenv("ADMIN_DEFAULT_PASSWORD", "")

        # Same limits as creating an admin from the dashboard.
        problems = []
        if not 3 <= len(username) <= 100:
            problems.append("ADMIN_DEFAULT_USERNAME must be 3-100 characters")
        if len(full_name) > 200:
            problems.append("ADMIN_DEFAULT_FULL_NAME must be at most 200 characters")
        if email:
            try:
                email = validate_email_address(email, "ADMIN_DEFAULT_EMAIL")
            except HTTPException as e:
                problems.append(str(e.detail))
        generated = not password
        if generated:
            password = _secrets.token_urlsafe(16)
        else:
            try:
                validate_password(password)
            except HTTPException as e:
                problems.append("ADMIN_DEFAULT_PASSWORD: %s" % e.detail)
        if problems:
            print("[STOP] Cannot create the first admin: %s." % "; ".join(problems))
            print("       Fix these in backend/.env and run the seed again.")
            sys.exit(1)

        if generated:
            # Printed once so the operator can sign in; they must save it now.
            print(f"[WARN] ADMIN_DEFAULT_PASSWORD not set. Generated random password: {password}")
            print("[WARN] Save this password now — it will not be shown again.")
        if not email:
            print("[WARN] ADMIN_DEFAULT_EMAIL not set: 'Forgot Password?' cannot be used for this admin "
                  "until an email is added.")

        password_hash = bcrypt.hash(password)
        cur.execute(
            """INSERT INTO admin_users (username, password_hash, full_name, email, role)
               VALUES (%s, %s, %s, %s, %s)""",
            (username, password_hash, full_name, email, "super_admin"),
        )
    conn.commit()
    print(f"[OK] First admin created (username: {username}, role: super_admin).")


def seed_fee_rules(conn):
    """Seed fee calculation rules."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM fee_rules")
        if cur.fetchone()[0] > 0:
            print("[SKIP] Fee rules already seeded.")
            return

        rules = [
            ("Regular", 0, 3, 4000.00, 18.00),
            ("Regular", 4, 5, 5000.00, 18.00),
            ("Regular", 6, 10, 6000.00, 18.00),
            ("Regular", 11, None, 8000.00, 18.00),
            ("Urgent", None, None, 10000.00, 18.00),
        ]
        for rt, min_y, max_y, base, gst in rules:
            cur.execute(
                """INSERT INTO fee_rules (request_type, min_years_ago, max_years_ago, base_amount, gst_percentage)
                   VALUES (%s, %s, %s, %s, %s)""",
                (rt, min_y, max_y, base, gst),
            )
    conn.commit()
    print("[OK] Fee rules seeded.")


def schema_exists(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('schools') IS NOT NULL")
        return cur.fetchone()[0]


def main():
    print("Connecting to database...")
    conn = get_conn()
    try:
        if schema_exists(conn):
            # Never run schema.sql over existing tables: it would stop at the
            # first table that already exists. Check they match it instead.
            with conn.cursor() as cur:
                missing = missing_columns(cur)
            conn.rollback()
            if missing:
                print("[STOP] The tables already exist but are missing: %s" % ", ".join(missing))
                print("       Run `python -m app.db.upgrade_existing_db` once, then run the seed again.")
                sys.exit(1)
            print("[SKIP] Tables already exist and match schema.sql.")
        else:
            print("Creating schema...")
            run_schema(conn)
        print("Seeding master data...")
        seed_master_data(conn)
        print("Seeding admin user...")
        seed_admin(conn)
        print("Seeding fee rules...")
        seed_fee_rules(conn)
        print("\n=== Database setup complete! ===")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
