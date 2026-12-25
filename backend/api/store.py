"""Predictions and model versions in PostgreSQL."""
from pathlib import Path

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from ml.features import FEATURES

SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
FIELDS = f"id, created_at, model_version, source, device, {', '.join(FEATURES)}, score, risk, outside_range"


class Store:
    def __init__(self, url):
        self.pool = ConnectionPool(url, min_size=1, max_size=8, timeout=5, kwargs={"row_factory": dict_row}, open=True)
        self.pool.wait(timeout=30)
        with self.pool.connection() as connection:
            connection.execute(SCHEMA)

    def register(self, card):
        """Every prediction refers to the exact model that made it, also after a newer one has replaced it."""
        with self.pool.connection() as connection:
            connection.execute(
                "INSERT INTO model_versions (version, sha256, family, card) VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (version) DO UPDATE SET card = EXCLUDED.card",
                (card["version"], card["sha256"], card["family"], Jsonb(card)))

    def save(self, version, source, assessments, device=None):
        """All or nothing. Returns the stored rows."""
        columns = [*FEATURES, "score", "risk", "outside_range"]
        with self.pool.connection() as connection, connection.cursor() as cursor:
            cursor.executemany(
                f"INSERT INTO predictions (model_version, source, device, {', '.join(columns)}) "
                f"VALUES (%s, %s, %s{', %s' * len(columns)}) RETURNING {FIELDS}",
                [(version, source, device, *(assessment[column] for column in columns)) for assessment in assessments],
                returning=True)
            return [result.fetchone() for result in cursor.results()]

    def predictions(self, source=None, risk=None, before=None, limit=50):
        """Newest first. `before` is the id of the last one already seen, so new arrivals do not shift the pages."""
        filters = {"source = %s": source, "risk = %s": risk, "id < %s": before}
        used = {condition: value for condition, value in filters.items() if value is not None}
        where = f"WHERE {' AND '.join(used)}" if used else ""
        with self.pool.connection() as connection:
            return connection.execute(
                f"SELECT {FIELDS} FROM predictions {where} ORDER BY id DESC LIMIT %s", (*used.values(), limit)).fetchall()

    def devices(self, readings=60):
        """Every device with its latest readings, oldest first."""
        with self.pool.connection() as connection:
            rows = connection.execute(
                f"SELECT latest.* FROM (SELECT DISTINCT device FROM predictions WHERE device IS NOT NULL) known "
                f"CROSS JOIN LATERAL (SELECT {FIELDS} FROM predictions WHERE device = known.device "
                f"ORDER BY id DESC LIMIT %s) latest ORDER BY latest.device, latest.id", (readings,)).fetchall()
        devices = {}
        for row in rows:
            devices.setdefault(row["device"], []).append(row)
        return [{"device": device, "readings": latest} for device, latest in devices.items()]

    def versions(self):
        with self.pool.connection() as connection:
            return connection.execute(
                "SELECT version, family, registered_at, count(predictions.id) AS predictions FROM model_versions "
                "LEFT JOIN predictions ON model_version = version GROUP BY version ORDER BY registered_at DESC").fetchall()

    def ready(self):
        with self.pool.connection(timeout=2) as connection:
            connection.execute("SELECT 1")
