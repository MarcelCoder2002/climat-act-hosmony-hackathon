"""
db.py — Gestion SQLite des diagnostics carbone
"""

import sqlite3
import json
from pathlib import Path

DB_PATH = Path(__file__).parent / "carbon_agent.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def init_db():
    """Crée les tables si elles n'existent pas."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS diagnostics (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                company     TEXT    NOT NULL DEFAULT 'Anonyme',
                year        INTEGER NOT NULL,
                month       INTEGER NOT NULL DEFAULT 0,
                inputs_json TEXT    NOT NULL,
                results_json TEXT   NOT NULL,
                total_tco2e REAL    NOT NULL,
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Migration légère si la DB existait avant l'ajout du champ month
        cols = [r[1] for r in conn.execute("PRAGMA table_info(diagnostics)").fetchall()]
        if "month" not in cols:
            conn.execute("ALTER TABLE diagnostics ADD COLUMN month INTEGER NOT NULL DEFAULT 0")

        # Nettoyage des doublons avant création de l'index unique : on garde le plus récent par (company, year, month)
        duplicates = conn.execute("""
            DELETE FROM diagnostics WHERE id NOT IN (
                SELECT MAX(id) FROM diagnostics GROUP BY company, year, month
            )
        """)

        # Unicité logique: une entreprise ne doit avoir qu'un diagnostic par période
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_diagnostics_company_period ON diagnostics(company, year, month)"
        )

        conn.execute("""
            CREATE TABLE IF NOT EXISTS custom_factors (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                label       TEXT    NOT NULL,
                factor      REAL    NOT NULL,
                unit        TEXT    NOT NULL,
                category    TEXT    NOT NULL,
                scope       TEXT    NOT NULL,
                source      TEXT    NOT NULL,
                meta_json   TEXT    NOT NULL DEFAULT '{}',
                created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


def save_custom_factor(
    *,
    label: str,
    factor: float,
    unit: str,
    category: str,
    scope: str,
    source: str,
    meta: dict | None = None,
) -> int:
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO custom_factors (label, factor, unit, category, scope, source, meta_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                label,
                float(factor),
                unit,
                category,
                scope,
                source,
                json.dumps(meta or {}, ensure_ascii=False),
            ),
        )
        conn.commit()
        return cursor.lastrowid


def load_custom_factors() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, label, factor, unit, category, scope, source, meta_json,
                   strftime('%d/%m/%Y %H:%M', created_at)
            FROM custom_factors
            ORDER BY created_at DESC
            """
        ).fetchall()

    out: list[dict] = []
    for r in rows:
        out.append(
            {
                "id": r[0],
                "label": r[1],
                "factor": r[2],
                "unit": r[3],
                "category": r[4],
                "scope": r[5],
                "source": r[6],
                "meta": json.loads(r[7] or "{}"),
                "created_at": r[8],
            }
        )
    return out


def delete_custom_factor(custom_factor_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM custom_factors WHERE id = ?", (custom_factor_id,))
        conn.commit()


def save_diagnostic(company: str, year: int, month: int, inputs: dict, results: dict) -> int:
    """Sauvegarde un diagnostic et retourne son ID."""
    total_tco2e = results["total"] / 1000
    with get_connection() as conn:
        month_i = int(month or 0)
        existing = conn.execute(
            "SELECT id FROM diagnostics WHERE company = ? AND year = ? AND month = ?",
            (company, int(year), month_i),
        ).fetchone()

        if existing:
            diag_id = int(existing[0])
            conn.execute(
                """
                UPDATE diagnostics
                SET inputs_json = ?, results_json = ?, total_tco2e = ?, created_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (json.dumps(inputs), json.dumps(results), total_tco2e, diag_id),
            )
            conn.commit()
            return diag_id

        cursor = conn.execute(
            """
            INSERT INTO diagnostics (company, year, month, inputs_json, results_json, total_tco2e)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (company, int(year), month_i, json.dumps(inputs), json.dumps(results), total_tco2e),
        )
        conn.commit()
        return cursor.lastrowid


def load_diagnostics() -> list:
    """Retourne tous les diagnostics triés par date décroissante."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, company, year, month,
                   ROUND(total_tco2e, 2),
                   strftime('%d/%m/%Y %H:%M', created_at)
            FROM diagnostics
            ORDER BY created_at DESC
            """
        ).fetchall()
    return rows


def load_diagnostic_by_id(diag_id: int) -> dict | None:
    """Charge un diagnostic complet par son ID."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT inputs_json, results_json, company, year, month FROM diagnostics WHERE id = ?",
            (diag_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "inputs":  json.loads(row[0]),
        "results": json.loads(row[1]),
        "company": row[2],
        "year":    row[3],
        "month":   row[4],
    }


def delete_diagnostic(diag_id: int):
    """Supprime un diagnostic par son ID."""
    with get_connection() as conn:
        conn.execute("DELETE FROM diagnostics WHERE id = ?", (diag_id,))
        conn.commit()
