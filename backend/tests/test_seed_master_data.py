"""The seeded master data, held to the shape of the official NMIMS course list.

In the official workbook each cell reads like "MBA (Tech.) (Civil) (MPSTME-Mumbai)":
course, school and campus in one string. These tests keep the parsed seed clean.
seed.py is read as source and never executed (running it creates tables).
"""
import ast
import collections
import io
import os
import re

SEED = os.path.join(os.path.dirname(__file__), "..", "app", "db", "seed.py")


def _seed():
    src = io.open(SEED, encoding="utf-8").read()
    fn = next(n for n in ast.parse(src).body
              if isinstance(n, ast.FunctionDef) and n.name == "seed_master_data")
    return {n.targets[0].id: ast.literal_eval(n.value) for n in fn.body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}


DATA = _seed()
SCHOOLS = dict(DATA["schools_data"])
CAMPUSES = set(DATA["campuses_data"])
SCHOOL_CAMPUSES = DATA["school_campus_map"]
COURSES = DATA["courses"]


def _key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


class TestSeedMasterData(object):

    def test_every_course_points_at_a_known_school_and_one_of_its_campuses(self):
        for name, code, campus in COURSES:
            assert code in SCHOOLS, (name, code)
            assert campus in CAMPUSES, (name, campus)
            assert campus in SCHOOL_CAMPUSES[code], (name, code, campus)

    def test_every_school_campus_mapping_uses_known_schools_and_campuses(self):
        for code, campuses in SCHOOL_CAMPUSES.items():
            assert code in SCHOOLS, code
            assert set(campuses) <= CAMPUSES, code

    def test_no_course_is_listed_twice_for_the_same_school_and_campus(self):
        counts = collections.Counter((code, campus, _key(name)) for name, code, campus in COURSES)
        assert [k for k, n in counts.items() if n > 1] == []

    def test_course_names_do_not_carry_the_school_campus_tag(self):
        codes = "|".join(re.escape(c) for c in sorted(SCHOOLS, key=len, reverse=True))
        tag = re.compile(r"\(\s*(?:%s|Jyoti Dalal SLA)\s*(?:-[^()]*)?\)\s*$" % codes, re.I)
        assert [n for n, _code, _campus in COURSES if tag.search(n)] == []

    def test_course_names_are_trimmed_with_balanced_brackets(self):
        for name, _code, _campus in COURSES:
            assert name == name.strip() and "  " not in name, repr(name)
            assert name.count("(") == name.count(")"), name

    def test_the_merged_workbook_cell_is_two_separate_courses(self):
        # "Advanced Certificate Program in Wealth Management Certificate in
        # Corporate Communication" is two programmes written in one cell.
        names = {n for n, code, _campus in COURSES if code == "NGA-SCE"}
        assert "Advanced Certificate Program in Wealth Management" in names
        assert "Certificate in Corporate Communication" in names
        assert not any("Wealth Management Certificate in" in n for n in names)

    def test_animation_and_vfx_is_under_the_school_of_design(self):
        entry = "Bachelor of Science (Animation & VFX)"
        assert (entry, "SODesign", "Mumbai") in COURSES
        assert (entry, "SDSOS", "Mumbai") not in COURSES

    def test_school_names_match_the_official_list(self):
        assert SCHOOLS["SOBA"] == "School of Branding and Advertising"
