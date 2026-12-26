"""
Automated validation tests for Zippto Night Owl pipeline (Phase 9).
Verifies cleaning invariants, SQL reconciliation, and experiment integrity.
"""

import json
import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "zippto.db"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"


def _conn():
    return sqlite3.connect(DB_PATH)


def test_db_and_outputs_exist():
    assert DB_PATH.exists(), "zippto.db missing — run src/cleaning.py"
    assert (OUTPUTS_DIR / "cleaning_audit.json").exists()
    assert (OUTPUTS_DIR / "analysis_results.json").exists()


def test_zero_duplicates_and_no_test_orders():
    with _conn() as conn:
        n_rows, n_uniq = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders_delivered"
        ).fetchone()
        assert n_rows == n_uniq == 316981

        n_test = conn.execute(
            "SELECT COUNT(*) FROM orders_all_clean WHERE is_test = 1 OR customer_id = 'C_TEST_QA'"
        ).fetchone()[0]
        assert n_test == 0


def test_canonical_cities_only():
    with _conn() as conn:
        cities = {r[0] for r in conn.execute("SELECT DISTINCT city FROM orders_delivered").fetchall()}
        assert cities == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}


def test_refund_reconciliation_100_pct():
    with _conn() as conn:
        sum_deliv = conn.execute("SELECT SUM(refund_gmv) FROM orders_delivered").fetchone()[0]
        sum_ref = conn.execute("SELECT SUM(gmv) FROM refunds_clean").fetchone()[0]
        assert abs(sum_deliv - sum_ref) < 1e-4

        unmatched = conn.execute("""
            SELECT COUNT(*) FROM refunds_clean r
            LEFT JOIN orders_delivered d ON r.parent_order_id = d.order_id
            WHERE d.order_id IS NULL
        """).fetchone()[0]
        assert unmatched == 0


def test_night_window_and_store_nights():
    with _conn() as conn:
        pre_launch_night = conn.execute(
            "SELECT COUNT(*) FROM orders_delivered WHERE is_since_launch = 0 AND is_night = 1"
        ).fetchone()[0]
        assert pre_launch_night == 0

        sn_56 = conn.execute(
            "SELECT COUNT(*) FROM store_nights WHERE is_spillover_date = 0"
        ).fetchone()[0]
        assert sn_56 == 16 * 56

        sn_57 = conn.execute("SELECT COUNT(*) FROM store_nights").fetchone()[0]
        assert sn_57 == 16 * 57


def test_experiment_srm_and_user_count():
    with open(OUTPUTS_DIR / "analysis_results.json", "r", encoding="utf-8") as f:
        res = json.load(f)
    q12 = res["questions"]["Q12_experiment_night_orders_per_user"]
    assert q12["free_delivery_assigned"] + q12["control_assigned"] == 42000
    assert res["experiment_deep_dive"]["srm_check"]["p_value"] > 0.05
    assert res["experiment_deep_dive"]["city_balance"]["p_value"] > 0.05
