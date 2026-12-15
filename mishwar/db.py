"""
Thin layer between the website and SQL Server.

  rows(sql, *params)    -> list of dicts       (views / table-valued functions)
  row(sql, *params)     -> one dict or None
  scalar(sql, *params)  -> one value           (scalar functions, e.g. login validation)
  call(proc, **params)  -> the procedure's RETURN code (0, -1 ... -9)

Every business rule lives in the Milestone 2 procedures; this file only sends
parameters and reads results back. Parameters are always sent with "?"
placeholders, never pasted into the SQL text, so input cannot inject SQL.
"""
import logging

import pyodbc
from flask import g

from . import config

log = logging.getLogger("db")

DB_ERROR = "db_error"  # returned by call() when SQL Server raised an error


def _pick_driver():
    if config.DB_DRIVER:
        return config.DB_DRIVER
    installed = pyodbc.drivers()
    for name in ("ODBC Driver 17 for SQL Server", "ODBC Driver 18 for SQL Server", "SQL Server"):
        if name in installed:
            return name
    raise RuntimeError("No SQL Server ODBC driver found. Install 'ODBC Driver 17 for SQL Server'.")


def connection_string():
    driver = _pick_driver()
    parts = [f"DRIVER={{{driver}}}", f"SERVER={config.DB_SERVER}", f"DATABASE={config.DB_NAME}"]
    if config.DB_USER:
        parts += [f"UID={config.DB_USER}", f"PWD={config.DB_PASSWORD}"]
    else:
        parts.append("Trusted_Connection=yes")
    if "18" in driver:
        parts.append("TrustServerCertificate=yes")
    return ";".join(parts) + ";"


def _conn():
    if "db" not in g:
        g.db = pyodbc.connect(connection_string(), autocommit=True)
    return g.db


def close(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _first_result(cur):
    while cur.description is None:
        if not cur.nextset():
            return None
    return cur


def rows(sql, *params):
    cur = _conn().cursor()
    cur.execute("SET NOCOUNT ON; " + sql, params)
    if _first_result(cur) is None:
        return []
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def row(sql, *params):
    result = rows(sql, *params)
    return result[0] if result else None


def scalar(sql, *params):
    cur = _conn().cursor()
    cur.execute("SET NOCOUNT ON; " + sql, params)
    if _first_result(cur) is None:
        return None
    r = cur.fetchone()
    return r[0] if r else None


def call(proc, **params):
    """EXEC a Milestone 2 procedure with named parameters and return its RETURN code."""
    names = list(params)
    args = ", ".join(f"@{n} = ?" for n in names)
    sql = f"SET NOCOUNT ON; DECLARE @rc INT; EXEC @rc = dbo.{proc} {args}; SELECT @rc AS rc;"
    try:
        cur = _conn().cursor()
        cur.execute(sql, [params[n] for n in names])
        if _first_result(cur) is None:
            return DB_ERROR
        return cur.fetchone()[0]
    except pyodbc.Error as exc:  # e.g. a CHECK constraint fired; never shown raw to the user
        log.error("%s failed: %s", proc, exc)
        return DB_ERROR
