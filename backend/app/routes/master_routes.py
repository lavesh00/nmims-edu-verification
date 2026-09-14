"""Master data routes - schools, campuses, programmes, fee calculation."""
from fastapi import APIRouter, Depends, Query, HTTPException, Body
from typing import Optional, Dict, Any
from app.database import get_db, execute_query
from app.services.fee_service import calculate_fee
from app.auth import get_current_admin

router = APIRouter(prefix="/api/master", tags=["master"])


@router.get("/schools")
def get_schools(conn=Depends(get_db)):
    """Get all schools."""
    rows = execute_query(conn, "SELECT id, code, full_name FROM schools ORDER BY full_name", fetch_all=True)
    return {"schools": [{"id": r["id"], "code": r["code"], "fullName": r["full_name"]} for r in rows]}


@router.get("/campuses")
def get_campuses(school_id: Optional[int] = Query(None), conn=Depends(get_db)):
    """Get campuses, optionally filtered by school_id."""
    if school_id:
        rows = execute_query(
            conn,
            # The sort expression has to be in the select list for SELECT
            # DISTINCT; without it Postgres raises InvalidColumnReference and
            # the campus dropdown 500s for every school.
            """SELECT DISTINCT c.id, c.name,
                      (c.name = 'Unknown / Campus Not Known') AS is_unknown
               FROM campuses c
               JOIN school_campuses sc ON sc.campus_id = c.id
               WHERE sc.school_id = %s
               ORDER BY is_unknown, c.name""",
            (school_id,),
            fetch_all=True,
        )
    else:
        rows = execute_query(
            conn,
            "SELECT id, name FROM campuses ORDER BY (name = 'Unknown / Campus Not Known'), name",
            fetch_all=True,
        )
    return {"campuses": [{"id": r["id"], "name": r["name"]} for r in rows]}


def _programmes_out(rows):
    return {
        "programmes": [
            {"id": r["id"], "name": r["name"], "schoolId": r["school_id"], "campusId": r["campus_id"]}
            for r in (rows or [])
        ]
    }


@router.get("/programmes")
def get_programmes(
    school_id: Optional[int] = Query(None),
    campus_id: Optional[int] = Query(None),
    conn=Depends(get_db),
):
    """Get programmes, optionally filtered by school_id and/or campus_id."""
    query = "SELECT id, name, school_id, campus_id FROM programmes WHERE 1=1"
    params = []

    if school_id:
        query += " AND school_id = %s"
        params.append(school_id)
    if campus_id:
        query += " AND campus_id = %s"
        params.append(campus_id)

    query += " ORDER BY name"
    rows = execute_query(conn, query, params if params else None, fetch_all=True)

    if school_id and campus_id and not rows:
        # Nothing is recorded for this campus: either the "Unknown / Campus Not
        # Known" placeholder, or a campus the official NMIMS list gives the
        # school without listing any course there (STME Hyderabad, SOL
        # Chandigarh, ...). An empty list leaves the required Programme field
        # unfillable, so offer every programme the school runs instead, one
        # entry per name (the same programme exists once per campus).
        rows = execute_query(
            conn,
            """SELECT DISTINCT ON (name) id, name, school_id, campus_id
               FROM programmes
               WHERE school_id = %s
               ORDER BY name, id""",
            (school_id,),
            fetch_all=True,
        )
    return _programmes_out(rows)


@router.get("/fee-rules")
def get_fee_rules(conn=Depends(get_db)):
    """Get all active fee rules."""
    rows = execute_query(
        conn,
        "SELECT * FROM fee_rules WHERE is_active = TRUE ORDER BY request_type, min_years_ago",
        fetch_all=True,
    )
    return {
        "rules": [
            {
                "id": r["id"],
                "requestType": r["request_type"],
                "minYearsAgo": r["min_years_ago"],
                "maxYearsAgo": r["max_years_ago"],
                "baseAmount": float(r["base_amount"]),
                "gstPercentage": float(r["gst_percentage"]),
            }
            for r in rows
        ]
    }


@router.get("/calculate-fee")
def calc_fee(
    year_of_passing: str = Query(...),
    request_type: str = Query("Regular"),
    requester_type: str = Query("student"),
    conn=Depends(get_db),
):
    """Calculate fee for given year of passing and request type."""
    result = calculate_fee(conn, year_of_passing, request_type, requester_type)
    return result


# ============================================================
# ADMIN MASTER DATA MANAGEMENT (Super Admin Only)
# ============================================================

@router.post("/admin/schools")
def create_school(data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    code = data.get("code", "").strip()
    full_name = data.get("full_name", "").strip()
    if not code or not full_name:
        raise HTTPException(status_code=400, detail="code and full_name are required")
    existing = execute_query(conn, "SELECT id FROM schools WHERE code = %s", (code,), fetch_one=True)
    if existing:
        raise HTTPException(status_code=400, detail="School code already exists")
    row = execute_query(conn, "INSERT INTO schools (code, full_name) VALUES (%s, %s) RETURNING id, code, full_name", (code, full_name), fetch_one=True)
    # Link the "Unknown / Campus Not Known" sentinel campus so applicants who
    # don't know their campus can still select it for this new school.
    execute_query(
        conn,
        """INSERT INTO school_campuses (school_id, campus_id)
           SELECT %s, c.id FROM campuses c WHERE c.name = 'Unknown / Campus Not Known'
           ON CONFLICT (school_id, campus_id) DO NOTHING""",
        (row["id"],),
    )
    conn.commit()
    return {"id": row["id"], "code": row["code"], "fullName": row["full_name"]}


@router.patch("/admin/schools/{school_id}")
def update_school(school_id: int, data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    updates, params = [], []
    if "code" in data:
        updates.append("code = %s"); params.append(data["code"])
    if "full_name" in data:
        updates.append("full_name = %s"); params.append(data["full_name"])
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    params.append(school_id)
    execute_query(conn, f"UPDATE schools SET {', '.join(updates)} WHERE id = %s", params)
    conn.commit()
    return {"message": "School updated"}


@router.delete("/admin/schools/{school_id}")
def delete_school(school_id: int, admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    execute_query(conn, "DELETE FROM school_campuses WHERE school_id = %s", (school_id,))
    execute_query(conn, "DELETE FROM programmes WHERE school_id = %s", (school_id,))
    execute_query(conn, "DELETE FROM schools WHERE id = %s", (school_id,))
    conn.commit()
    return {"message": "School deleted"}


@router.post("/admin/campuses")
def create_campus(data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    name = data.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")
    row = execute_query(conn, "INSERT INTO campuses (name) VALUES (%s) RETURNING id, name", (name,), fetch_one=True)
    conn.commit()
    return {"id": row["id"], "name": row["name"]}


@router.patch("/admin/campuses/{campus_id}")
def update_campus(campus_id: int, data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    if "name" not in data:
        raise HTTPException(status_code=400, detail="name is required")
    execute_query(conn, "UPDATE campuses SET name = %s WHERE id = %s", (data["name"], campus_id))
    conn.commit()
    return {"message": "Campus updated"}


@router.delete("/admin/campuses/{campus_id}")
def delete_campus(campus_id: int, admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    execute_query(conn, "DELETE FROM school_campuses WHERE campus_id = %s", (campus_id,))
    execute_query(conn, "DELETE FROM programmes WHERE campus_id = %s", (campus_id,))
    execute_query(conn, "DELETE FROM campuses WHERE id = %s", (campus_id,))
    conn.commit()
    return {"message": "Campus deleted"}


@router.post("/admin/programmes")
def create_programme(data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    name = data.get("name", "").strip()
    school_id = data.get("school_id")
    campus_ids = data.get("campus_ids")  # list of campus IDs
    campus_id = data.get("campus_id")    # single campus ID (backward compat)
    if campus_ids and isinstance(campus_ids, list):
        if not name or not school_id:
            raise HTTPException(status_code=400, detail="name and school_id are required")
        created = []
        for cid in campus_ids:
            row = execute_query(conn, "INSERT INTO programmes (name, school_id, campus_id) VALUES (%s, %s, %s) RETURNING id, name, school_id, campus_id", (name, school_id, cid), fetch_one=True)
            execute_query(conn, "INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (school_id, cid))
            created.append({"id": row["id"], "name": row["name"], "schoolId": row["school_id"], "campusId": row["campus_id"]})
        conn.commit()
        return created
    else:
        if not name or not school_id or not campus_id:
            raise HTTPException(status_code=400, detail="name, school_id, and campus_id are required")
        row = execute_query(conn, "INSERT INTO programmes (name, school_id, campus_id) VALUES (%s, %s, %s) RETURNING id, name, school_id, campus_id", (name, school_id, campus_id), fetch_one=True)
        execute_query(conn, "INSERT INTO school_campuses (school_id, campus_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (school_id, campus_id))
        conn.commit()
        return {"id": row["id"], "name": row["name"], "schoolId": row["school_id"], "campusId": row["campus_id"]}


@router.patch("/admin/programmes/{programme_id}")
def update_programme(programme_id: int, data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    updates, params = [], []
    for field in ("name", "school_id", "campus_id"):
        if field in data:
            updates.append(f"{field} = %s"); params.append(data[field])
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    params.append(programme_id)
    execute_query(conn, f"UPDATE programmes SET {', '.join(updates)} WHERE id = %s", params)
    conn.commit()
    return {"message": "Programme updated"}


@router.delete("/admin/programmes/{programme_id}")
def delete_programme(programme_id: int, admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    execute_query(conn, "DELETE FROM programmes WHERE id = %s", (programme_id,))
    conn.commit()
    return {"message": "Programme deleted"}


@router.get("/admin/fee-rules")
def get_all_fee_rules(admin=Depends(get_current_admin), conn=Depends(get_db)):
    rows = execute_query(conn, "SELECT * FROM fee_rules ORDER BY request_type, min_years_ago", fetch_all=True)
    return {"rules": [{"id": r["id"], "requestType": r["request_type"], "minYearsAgo": r["min_years_ago"], "maxYearsAgo": r["max_years_ago"], "baseAmount": float(r["base_amount"]), "gstPercentage": float(r["gst_percentage"]), "isActive": r["is_active"]} for r in (rows or [])]}


@router.patch("/admin/fee-rules/{rule_id}")
def update_fee_rule(rule_id: int, data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    updates, params = [], []
    for field in ("base_amount", "gst_percentage", "min_years_ago", "max_years_ago", "request_type", "is_active"):
        if field in data:
            updates.append(f"{field} = %s"); params.append(data[field])
    if not updates:
        raise HTTPException(status_code=400, detail="Nothing to update")
    params.append(rule_id)
    execute_query(conn, f"UPDATE fee_rules SET {', '.join(updates)} WHERE id = %s", params)
    conn.commit()
    return {"message": "Fee rule updated"}


@router.post("/admin/fee-rules")
def create_fee_rule(data: Dict[str, Any] = Body(...), admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    row = execute_query(conn, """INSERT INTO fee_rules (request_type, min_years_ago, max_years_ago, base_amount, gst_percentage)
        VALUES (%s, %s, %s, %s, %s) RETURNING *""",
        (data["request_type"], data.get("min_years_ago"), data.get("max_years_ago"), data["base_amount"], data.get("gst_percentage", 18.00)),
        fetch_one=True)
    conn.commit()
    return {"id": row["id"], "message": "Fee rule created"}


@router.delete("/admin/fee-rules/{rule_id}")
def delete_fee_rule(rule_id: int, admin=Depends(get_current_admin), conn=Depends(get_db)):
    if admin.get("role") != "super_admin":
        raise HTTPException(status_code=403, detail="Super admin only")
    execute_query(conn, "DELETE FROM fee_rules WHERE id = %s", (rule_id,))
    conn.commit()
    return {"message": "Fee rule deleted"}
