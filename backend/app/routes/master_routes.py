"""Master data routes - schools, campuses, programmes, fee calculation."""
from fastapi import APIRouter, Depends, Query
from typing import Optional
from app.database import get_db, execute_query
from app.services.fee_service import calculate_fee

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
            """SELECT DISTINCT c.id, c.name
               FROM campuses c
               JOIN school_campuses sc ON sc.campus_id = c.id
               WHERE sc.school_id = %s
               ORDER BY c.name""",
            (school_id,),
            fetch_all=True,
        )
    else:
        rows = execute_query(conn, "SELECT id, name FROM campuses ORDER BY name", fetch_all=True)
    return {"campuses": [{"id": r["id"], "name": r["name"]} for r in rows]}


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
    return {
        "programmes": [
            {"id": r["id"], "name": r["name"], "schoolId": r["school_id"], "campusId": r["campus_id"]}
            for r in rows
        ]
    }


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
    conn=Depends(get_db),
):
    """Calculate fee for given year of passing and request type."""
    result = calculate_fee(conn, year_of_passing, request_type)
    return result
