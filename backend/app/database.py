import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from app.config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD

_connection_pool = None


def init_pool():
    global _connection_pool
    _connection_pool = pool.ThreadedConnectionPool(
        minconn=2,
        maxconn=20,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
    )


def get_pool():
    global _connection_pool
    if _connection_pool is None:
        init_pool()
    return _connection_pool


def get_db():
    """FastAPI dependency that yields a database connection.

    Commits only when the request handler succeeded. The previous version
    committed from a ``finally`` block, so a handler that wrote rows and then
    raised (a validation error, an authorization failure, an unexpected
    exception) still had its partial writes committed — e.g. an agency account
    was created even when the mandatory ID-proof upload was rejected. Failed
    requests must leave no trace.
    """
    p = get_pool()
    conn = p.getconn()
    conn.autocommit = False
    try:
        yield conn
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        # Drop anything still uncommitted so the connection goes back to the
        # pool clean and never leaks an open transaction to the next request.
        try:
            conn.rollback()
        except Exception:
            pass
        p.putconn(conn)


def execute_query(conn, query, params=None, fetch_one=False, fetch_all=False):
    """Helper to execute a query and optionally fetch results."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(query, params)
        if fetch_one:
            return cur.fetchone()
        if fetch_all:
            return cur.fetchall()
        return None


def get_raw_conn():
    """Get a raw connection from the pool (for startup migrations). Caller must return it."""
    p = get_pool()
    conn = p.getconn()
    return conn


def put_raw_conn(conn):
    """Return a raw connection back to the pool."""
    p = get_pool()
    p.putconn(conn)


def close_pool():
    global _connection_pool
    if _connection_pool:
        _connection_pool.closeall()
        _connection_pool = None
