"""
Seed script: creates tables, seeds schools/campuses/programmes, admin user, and fee rules.
Run with: python -m app.db.seed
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


def run_migrations(conn):
    """Run incremental migrations for existing databases that may be missing newer columns."""
    migrations = [
        # Add tracking_number column to verification_requests if it doesn't exist
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_name = 'verification_requests' AND column_name = 'tracking_number'
            ) THEN
                ALTER TABLE verification_requests ADD COLUMN tracking_number VARCHAR(20) UNIQUE;
                RAISE NOTICE 'Added tracking_number column to verification_requests';
            END IF;
        END $$;
        """,
        # GrayQuest payment gateway columns on payments table
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_application_code VARCHAR(100);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_order_code VARCHAR(200);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_reference_id VARCHAR(200);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_redirection_url TEXT;",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_payment_method VARCHAR(50);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_payment_code VARCHAR(200);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_bank_reference_id VARCHAR(200);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS invoice_number VARCHAR(50);",
        "ALTER TABLE payments ADD COLUMN IF NOT EXISTS invoice_generated_at TIMESTAMPTZ;",
        # Payment webhook logs table
        """
        CREATE TABLE IF NOT EXISTS payment_webhook_logs (
            id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            event           VARCHAR(100) NOT NULL,
            reference_id    VARCHAR(200),
            application_code VARCHAR(100),
            order_code      VARCHAR(200),
            payment_status  VARCHAR(50),
            amount          NUMERIC(10,2),
            raw_payload     JSONB NOT NULL,
            source_ip       VARCHAR(45),
            processed       BOOLEAN NOT NULL DEFAULT FALSE,
            created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """,
        # GrayQuest indexes
        "CREATE INDEX IF NOT EXISTS idx_pay_gq_ref ON payments(gq_reference_id);",
        "CREATE INDEX IF NOT EXISTS idx_pay_gq_app ON payments(gq_application_code);",
        "CREATE INDEX IF NOT EXISTS idx_pay_invoice ON payments(invoice_number);",
        "CREATE INDEX IF NOT EXISTS idx_whl_event ON payment_webhook_logs(event);",
        "CREATE INDEX IF NOT EXISTS idx_whl_ref ON payment_webhook_logs(reference_id);",
        "CREATE INDEX IF NOT EXISTS idx_whl_app ON payment_webhook_logs(application_code);",
        # Forwarded to admin column
        "ALTER TABLE verification_requests ADD COLUMN IF NOT EXISTS forwarded_to_admin_id UUID REFERENCES admin_users(id);",
        # Update fee rules to match required amounts
        """
        DO $$
        BEGIN
            UPDATE fee_rules SET base_amount = 4000.00 WHERE request_type = 'Regular' AND min_years_ago = 0 AND max_years_ago = 3 AND base_amount != 4000.00;
            UPDATE fee_rules SET base_amount = 5000.00 WHERE request_type = 'Regular' AND min_years_ago = 4 AND max_years_ago = 5 AND base_amount != 5000.00;
            UPDATE fee_rules SET base_amount = 6000.00 WHERE request_type = 'Regular' AND min_years_ago = 6 AND max_years_ago = 10 AND base_amount != 6000.00;
            UPDATE fee_rules SET base_amount = 8000.00 WHERE request_type = 'Regular' AND min_years_ago = 11 AND base_amount != 8000.00;
            UPDATE fee_rules SET base_amount = 10000.00 WHERE request_type = 'Urgent' AND base_amount != 10000.00;
        END $$;
        """,
    ]
    with conn.cursor() as cur:
        for migration_sql in migrations:
            cur.execute(migration_sql)
    conn.commit()
    print("[OK] Migrations applied.")


def seed_master_data(conn):
    """Seed schools, campuses, school_campuses, and programmes from NMIMS XLSX data."""

    schools_data = [
        ("SBM", "School of Business Management"),
        ("MPSTME", "Mukesh Patel School of Technology Management & Engineering"),
        ("SPPSPTM", "Shobhaben Pratapbhai Patel School of Pharmacy & Technology Management"),
        ("SPTM", "School of Pharmacy & Technology Management"),
        ("BSSA", "Balwant Sheth School of Architecture"),
        ("SDSOS", "Sunandan Divatia School of Science"),
        ("ASMSOC", "Anil Surendra Modi School of Commerce"),
        ("SAMSOE", "Sarla Anil Modi School of Economics"),
        ("SOL", "Kirit P. Mehta School of Law"),
        ("SODesign", "School of Design"),
        ("SLA", "Jyoti Dalal School of Liberal Arts"),
        ("SAST", "School of Agricultural Sciences & Technology"),
        ("NGA-SCE", "Centre of Distance & Online Education"),
        ("SOC", "School of Commerce"),
        ("STME", "School of Technology Management & Engineering"),
        ("SOS", "School of Science"),
        ("SOHM", "School of Hospitality Management"),
        ("SOPA", "School of Performing Arts"),
        ("CIED", "Centre for Interior Environment & Design"),
        ("SOMS", "School of Mathematical Sciences"),
        ("SOBA", "School of Branding & Advertising"),
        ("COE", "Centre of Excellence"),
        ("SOE", "School of Economics"),
        ("PDSE", "Pravin Dalal School of Entrepreneurship & Family Business Management"),
    ]

    campuses_data = [
        "Mumbai", "Shirpur", "Bangalore", "Hyderabad",
        "Navi Mumbai", "Indore", "Dhule", "Chandigarh",
    ]

    # All courses from XLSX: (programme_name, school_code, campus_name)
    courses = [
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
        ("MBA (Digital Transformation)", "SBM", "Mumbai"),
        ("MBA (Real Estate Management)", "SBM", "Mumbai"),
        ("Master of Business Administration (Executive - Pharma Management)", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Rural Marketing", "SBM", "Mumbai"),
        ("Master of Administrative Management", "SBM", "Mumbai"),
        ("Master of Human Resources Development Management", "SBM", "Mumbai"),
        ("Master of Financial Management", "SBM", "Mumbai"),
        ("Master of Management Studies", "SBM", "Mumbai"),
        ("Master of Marketing Management", "SBM", "Mumbai"),
        ("Doctor of Philosophy", "SBM", "Mumbai"),
        ("Post Graduate Diploma in Business Management (MPE)", "SBM", "Bangalore"),
        ("PGDM", "SBM", "Bangalore"),
        ("MBA", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Business Management - Executive", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Banking and Financial Services", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Data Science and Analytics (Executive)", "SBM", "Bangalore"),
        ("Post Graduate Diploma in Management(Executive)", "SBM", "Bangalore"),
        ("Master of Business Administration", "SBM", "Bangalore"),
        ("PGDM", "SBM", "Hyderabad"),
        ("Post Graduate Diploma in Management - Executive", "SBM", "Hyderabad"),
        ("Post Graduate Diploma in Business Management (MPE)", "SBM", "Hyderabad"),
        ("Post Graduate Diploma in Management(Executive)", "SBM", "Hyderabad"),
        ("Master of Business Administration", "SBM", "Hyderabad"),
        ("PG Diploma in Business Mgmt", "SBM", "Indore"),
        ("Master of Business Administration", "SBM", "Indore"),
        ("Post Graduate Diploma in Management", "SBM", "Navi Mumbai"),
        ("Master of Business Administration", "SBM", "Navi Mumbai"),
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
        ("B.Tech Artificial Intelligence", "MPSTME", "Mumbai"),
        ("B.Tech Cyber Security", "MPSTME", "Mumbai"),
        ("B. Tech Computer Science and Business System", "MPSTME", "Mumbai"),
        ("M. Tech Artificial Intelligence", "MPSTME", "Mumbai"),
        ("B Tech Data Science", "MPSTME", "Mumbai"),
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
        # SPPSPTM Mumbai
        ("B.Pharm and M.PHARM", "SPPSPTM", "Mumbai"),
        ("B.Pharm and MBA(Pharma.Tech.)", "SPPSPTM", "Mumbai"),
        ("Bachelor of Pharmacy", "SPPSPTM", "Mumbai"),
        ("M. Pharm.(Drug Developt. Regulty Sci.)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmaceutics)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmacology)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Quality Assurance)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmaceutical Engineering)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharm Biotechnology)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Clinical Pharmacy)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Pharmaceutical Chemistry)", "SPPSPTM", "Mumbai"),
        ("M.Pharm (Industrial Pharmacy)", "SPPSPTM", "Mumbai"),
        ("D Pharm", "SPPSPTM", "Mumbai"),
        ("M.Sc Applied Pharm Analysis", "SPPSPTM", "Mumbai"),
        ("M.Sc Applied Pharm Bio Informatics", "SPPSPTM", "Mumbai"),
        ("M.Sc Applied Pharm Microbiology", "SPPSPTM", "Mumbai"),
        ("Pre Ph.D. (Pharm. Sciences)", "SPPSPTM", "Mumbai"),
        ("Pre Ph.D. (Applied Ph. Sc.)", "SPPSPTM", "Mumbai"),
        ("Doctor of Philosophy (Applied Pharm Sc.)", "SPPSPTM", "Mumbai"),
        ("Doctor of Philosophy (Pharm Sci)", "SPPSPTM", "Mumbai"),
        # SPTM Shirpur
        ("B.Pharm and M.PHARM", "SPTM", "Shirpur"),
        ("B.Pharm and MBA (Pharma.Tech.)", "SPTM", "Shirpur"),
        ("Bachelor of Pharmacy", "SPTM", "Shirpur"),
        ("M.Pharm (Pharmaceutics)", "SPTM", "Shirpur"),
        ("M.Pharm (Pharmacology)", "SPTM", "Shirpur"),
        ("M.Pharm (Quality Assurance)", "SPTM", "Shirpur"),
        ("D.Pharm", "SPTM", "Shirpur"),
        # SPTM Hyderabad
        ("B.Pharm + MBA (Pharma Tech.)", "SPTM", "Hyderabad"),
        # BSSA Mumbai
        ("Bachelor of Architecture", "BSSA", "Mumbai"),
        ("Master of Architecture", "BSSA", "Mumbai"),
        # SDSOS Mumbai
        ("Certificate Course in Molecular Medicine", "SDSOS", "Mumbai"),
        ("Certificate Course in Molecular Oncology", "SDSOS", "Mumbai"),
        ("M.Sc - Biological Sciences", "SDSOS", "Mumbai"),
        ("M.Sc - Chemical Sciences", "SDSOS", "Mumbai"),
        ("M.Sc (Statistics)", "SDSOS", "Mumbai"),
        ("Ph.D in Biological Sciences", "SDSOS", "Mumbai"),
        ("Ph.D in Chemical Sciences", "SDSOS", "Mumbai"),
        ("Master of Physiotherapy", "SDSOS", "Mumbai"),
        ("P.G. Diploma in Non-Invasive Cardiology", "SDSOS", "Mumbai"),
        ("MSc 5 Yr Integrated in Biomedical Science", "SDSOS", "Mumbai"),
        ("M.Sc. (Applied Statistics and Analytics)", "SDSOS", "Mumbai"),
        ("B.Sc. in Biomedical Science", "SDSOS", "Mumbai"),
        ("Bachelor of Science (Applied Statistics and Analytics)", "SDSOS", "Mumbai"),
        ("B. Sc. (Animation and VFX)", "SDSOS", "Mumbai"),
        ("M.Sc. (Applied Psychology)", "SDSOS", "Mumbai"),
        ("M.Sc. Statistics And Data Science", "SDSOS", "Mumbai"),
        ("B.Sc. (Applied Psychology)", "SDSOS", "Mumbai"),
        ("B.Sc. (Data Science)", "SDSOS", "Mumbai"),
        ("Bachelor of Science (Animation & VFX)", "SDSOS", "Mumbai"),
        # SDSOS Bangalore
        ("Bachelor of Science (Statistics and Analytics)", "SDSOS", "Bangalore"),
        # ASMSOC Mumbai
        ("B.Com (Hons.)", "ASMSOC", "Mumbai"),
        ("B.Sc.(Finance)", "ASMSOC", "Mumbai"),
        ("Bachelor of Business Administration", "ASMSOC", "Mumbai"),
        ("PGDBM (Tourism)", "ASMSOC", "Mumbai"),
        ("M.sc. Finance", "ASMSOC", "Mumbai"),
        ("Master in Management Studies", "ASMSOC", "Mumbai"),
        # SAMSOE
        ("B.Sc (Economics)", "SAMSOE", "Mumbai"),
        ("M.Sc (Economics)", "SAMSOE", "Mumbai"),
        ("BSC Economics", "SAMSOE", "Bangalore"),
        # SOL Mumbai
        ("LL.M (Corporate Law)", "SOL", "Mumbai"),
        ("LL.M (Intellectual Property Law)", "SOL", "Mumbai"),
        ("Certi. Course in Intellectual Property", "SOL", "Mumbai"),
        ("DIPLOMA IN DRUG REGULATORY IP", "SOL", "Mumbai"),
        ("P G Diploma in IPRM", "SOL", "Mumbai"),
        ("PG Dip. In Patent Law and Practice", "SOL", "Mumbai"),
        ("BA L.L.B (Hons)", "SOL", "Mumbai"),
        ("BBA L.L.B(Hons)", "SOL", "Mumbai"),
        ("LL.M (Constitutional Law)", "SOL", "Mumbai"),
        ("LL.M (Financial Regulations)", "SOL", "Mumbai"),
        # SOL other campuses
        ("B.A LLB (Hons.)", "SOL", "Navi Mumbai"),
        ("BBA LLB (Hons.)", "SOL", "Navi Mumbai"),
        ("B.A LLB (HONS.)", "SOL", "Indore"),
        ("BBA LLB (HONS.)", "SOL", "Indore"),
        ("B.A. LL.B.(Hons.)", "SOL", "Bangalore"),
        ("B.B.A. LLB (HONS.)", "SOL", "Bangalore"),
        ("B.B.A. LL.B.(Hons.)", "SOL", "Hyderabad"),
        ("LL.B.(Hons.)", "SOL", "Hyderabad"),
        ("LLB (HONS.)", "SOL", "Bangalore"),
        # SODesign
        ("Bachelor of Design", "SODesign", "Mumbai"),
        # SLA
        ("Bachelor of Arts", "SLA", "Mumbai"),
        # SAST
        ("Bachelor of Science in Agriculture", "SAST", "Shirpur"),
        # NGA-SCE (Centre of Distance & Online Education)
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
        ("Post Graduate Diploma in Banking Financial Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Business Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in General Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Human Resource Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in International Trade Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Information Technology and Systems Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Marketing Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Retail Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Supply Chain Management", "NGA-SCE", "Mumbai"),
        ("Post Graduate Diploma in Operations Management", "NGA-SCE", "Mumbai"),
        ("Management Program in Data Visualization", "NGA-SCE", "Mumbai"),
        ("Executive Program in Big Data and Machine Learning", "NGA-SCE", "Mumbai"),
        ("Certificate Program in Business Management", "NGA-SCE", "Mumbai"),
        ("Professional Diploma in Digital Marketing", "NGA-SCE", "Mumbai"),
        ("MBA (WX) for Working Executives", "NGA-SCE", "Mumbai"),
        ("Professional Diploma in Wealth Management", "NGA-SCE", "Mumbai"),
        ("Master of Science in Applied Finance", "NGA-SCE", "Mumbai"),
        ("Diploma in Business Management for Bajaj Finance Limited", "NGA-SCE", "Mumbai"),
        ("MBA Executive - Specialization in Business Analytics", "NGA-SCE", "Mumbai"),
        ("Bachelors of Business Administration", "NGA-SCE", "Mumbai"),
        ("B.Com Bachelor of Commerce", "NGA-SCE", "Mumbai"),
        ("BBA Bachelor of Business Administration", "NGA-SCE", "Mumbai"),
        ("BBA-BA Bachelor of Business Administration (Business Analytics)", "NGA-SCE", "Mumbai"),
        ("M.Sc (AI) Master of Science (Artificial Intelligence)", "NGA-SCE", "Mumbai"),
        ("M.Sc. (AI)-DL Master of Science (AI and Deep Learning)", "NGA-SCE", "Mumbai"),
        ("M.Sc. (AI) - DO Master of Science (AI and Dev Ops)", "NGA-SCE", "Mumbai"),
        ("M.Sc. (AI and ML Ops) Master of Science (AI and Machine Learning Ops)", "NGA-SCE", "Mumbai"),
        ("PC-DS Professional Certificate in Data Science", "NGA-SCE", "Mumbai"),
        ("PD-DS Professional Diploma in Data Science", "NGA-SCE", "Mumbai"),
        ("PC-DM Professional Certificate in Digital Marketing", "NGA-SCE", "Mumbai"),
        ("C-DMA Certificate in Digital Marketing Analytics", "NGA-SCE", "Mumbai"),
        ("C-SEM Certificate in Search Engine Marketing", "NGA-SCE", "Mumbai"),
        ("C-SMM Certificate in Social Media and Content Marketing", "NGA-SCE", "Mumbai"),
        ("MBA - Business Management", "NGA-SCE", "Mumbai"),
        ("MBA - Operations Management", "NGA-SCE", "Mumbai"),
        ("MBA - Human Resource Management", "NGA-SCE", "Mumbai"),
        ("MBA - Financial Management", "NGA-SCE", "Mumbai"),
        ("MBA - Banking and Finance Management", "NGA-SCE", "Mumbai"),
        ("MBA - International Trade Management", "NGA-SCE", "Mumbai"),
        ("MBA - Marketing Management", "NGA-SCE", "Mumbai"),
        ("MBA - Supply Chain Management", "NGA-SCE", "Mumbai"),
        ("MBA - Retail Management", "NGA-SCE", "Mumbai"),
        ("MBA - Information Technology and Systems Management", "NGA-SCE", "Mumbai"),
        ("Others", "NGA-SCE", "Mumbai"),
        # SOC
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
        # STME
        ("MBA Tech (COMPUTER)", "STME", "Navi Mumbai"),
        ("B.Tech Computer Science and Business System", "STME", "Navi Mumbai"),
        ("B Tech Computer Engineering", "STME", "Navi Mumbai"),
        ("B Tech Artificial Intelligence AND Data Science", "STME", "Navi Mumbai"),
        ("MBA TECH-COMPUTER", "STME", "Indore"),
        ("B.TECH COMPUTER SCIENCE AND BUSINESS SYSTEM", "STME", "Indore"),
        # SOS
        ("Bachelor of Science (ASA)", "SOS", "Navi Mumbai"),
        ("B.Sc (Applied Statistics and Analytics)", "SOS", "Navi Mumbai"),
        ("BSc Applied Psychology", "SOS", "Navi Mumbai"),
        ("BSc Data Science", "SOS", "Navi Mumbai"),
        ("BSc Artificial Intelligence", "SOS", "Navi Mumbai"),
        ("Bachelor of Science (Statistics and Analytics)", "SOS", "Bangalore"),
        ("BACHELOR OF SCIENCE (APPLIED STATISTICS and ANALYTICS)", "SOS", "Bangalore"),
        ("B.Sc. (Applied Statistics And Analytics)", "SOS", "Hyderabad"),
        # SOHM
        ("BBA-Hospitality Operations and Management", "SOHM", "Navi Mumbai"),
        # SOPA
        ("Bachelor of Performing Arts", "SOPA", "Mumbai"),
        ("Bachelor of Arts - Music (Western Contemporary Music)", "SOPA", "Mumbai"),
        ("B.A. Music (Indian Music)", "SOPA", "Mumbai"),
        # CIED
        ("B.A. (Honours) Interior Environment And Design", "CIED", "Mumbai"),
        # SOMS
        ("Bachelor of Science in Mathematics (Honors)", "SOMS", "Mumbai"),
        # SOBA
        ("Bachelor of Business Administration in Branding and Advertising", "SOBA", "Mumbai"),
        # COE
        ("Master of Business Administration - Business Analytics", "COE", "Mumbai"),
        ("Post Graduate Diploma in Business Analytics", "COE", "Mumbai"),
        # SOE
        ("B.Sc. Economics", "SOE", "Navi Mumbai"),
        # PDSE
        ("MBA-Entrepreneurship and Family Business", "PDSE", "Mumbai"),
        ("Integrated MBA Entrepreneurship and Family Business", "PDSE", "Mumbai"),
        ("Bachelor of Business Administration (Entrepreneurship and Family Business)", "PDSE", "Mumbai"),
        ("Bachelor in Business Management and Marketing", "PDSE", "Mumbai"),
        ("MBA (Entrepreneurship)", "PDSE", "Mumbai"),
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

        # Build school_campuses from courses
        sc_pairs = set()
        for _, school_code, campus_name in courses:
            sc_pairs.add((school_code, campus_name))

        for school_code, campus_name in sc_pairs:
            if school_code in school_id_map and campus_name in campus_id_map:
                cur.execute(
                    "INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (school_id_map[school_code], campus_id_map[campus_name]),
                )

        # Insert programmes
        for prog_name, school_code, campus_name in courses:
            if school_code in school_id_map and campus_name in campus_id_map:
                cur.execute(
                    "INSERT INTO programmes (name, school_id, campus_id) VALUES (%s, %s, %s)",
                    (prog_name, school_id_map[school_code], campus_id_map[campus_name]),
                )

    conn.commit()
    print(f"[OK] Seeded {len(schools_data)} schools, {len(campuses_data)} campuses, {len(courses)} programmes.")


def seed_admin(conn):
    """Seed default admin user: admin / admin123"""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM admin_users WHERE username = 'admin'")
        if cur.fetchone()[0] > 0:
            print("[SKIP] Admin user already exists.")
            return

        password_hash = bcrypt.hash("admin123")
        cur.execute(
            """INSERT INTO admin_users (username, password_hash, full_name, email, role)
               VALUES (%s, %s, %s, %s, %s)""",
            ("admin", password_hash, "System Administrator", "admin@nmims.edu", "super_admin"),
        )
    conn.commit()
    print("[OK] Default admin user created (admin / admin123).")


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


def main():
    print("Connecting to database...")
    conn = get_conn()
    try:
        print("Creating schema...")
        run_schema(conn)
        print("Running migrations...")
        run_migrations(conn)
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
