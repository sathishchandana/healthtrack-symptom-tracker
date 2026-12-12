import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path as ApiPath, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictInt, StrictStr, field_validator


ROOT = Path(__file__).resolve().parent
DEFAULT_DATABASE_PATH = ROOT / "instance" / "healthtrack.sqlite3"
APP_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; object-src 'none'; frame-ancestors 'none'"
)
SWAGGER_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data:; "
    "font-src 'self' data: https://cdn.jsdelivr.net; "
    "connect-src 'self'; object-src 'none'; frame-ancestors 'none'"
)
SWAGGER_PATHS = {"/docs", "/docs/oauth2-redirect"}
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )


def parse_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class SymptomCreate(BaseModel):
    patient_id: StrictStr
    description: StrictStr
    severity: StrictInt = Field(ge=1, le=10)

    @field_validator("patient_id", "description")
    @classmethod
    def require_nonempty_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be empty or whitespace")
        return value

    @field_validator("patient_id")
    @classmethod
    def limit_patient_id(cls, value: str) -> str:
        if len(value) > 100:
            raise ValueError("must be 100 characters or fewer")
        return value

    @field_validator("description")
    @classmethod
    def limit_description(cls, value: str) -> str:
        if len(value) > 1_000:
            raise ValueError("must be 1000 characters or fewer")
        return value


class SymptomStore:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def initialize(self) -> None:
        with closing(sqlite3.connect(self.database_path, timeout=10)) as connection:
            with connection:
                exists = connection.execute(
                    "SELECT 1 FROM sqlite_master "
                    "WHERE type = 'table' AND name = 'symptom_logs'"
                ).fetchone()
                if not exists:
                    connection.execute(
                        """
                        CREATE TABLE symptom_logs (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            patient_id TEXT NOT NULL
                                CHECK (length(trim(patient_id)) > 0),
                            description TEXT NOT NULL
                                CHECK (length(trim(description)) > 0),
                            severity INTEGER NOT NULL
                                CHECK (severity BETWEEN 1 AND 10),
                            timestamp TEXT NOT NULL
                        )
                        """
                    )
                else:
                    columns = {
                        row[1]
                        for row in connection.execute(
                            "PRAGMA table_info(symptom_logs)"
                        ).fetchall()
                    }
                    if "description" not in columns and "symptom_description" in columns:
                        connection.execute(
                            "ALTER TABLE symptom_logs "
                            "RENAME COLUMN symptom_description TO description"
                        )
                    elif "description" not in columns:
                        raise RuntimeError(
                            "The existing symptom_logs table has no description column."
                        )

                self._make_existing_timestamps_unique(connection)
                connection.execute(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS
                        symptom_logs_unique_timestamp
                    ON symptom_logs (timestamp)
                    """
                )
                connection.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                        symptom_logs_patient_timestamp
                    ON symptom_logs (patient_id, timestamp)
                    """
                )

    @staticmethod
    def _make_existing_timestamps_unique(
        connection: sqlite3.Connection,
    ) -> None:
        rows = connection.execute(
            "SELECT id, timestamp FROM symptom_logs ORDER BY timestamp ASC, id ASC"
        ).fetchall()
        previous: datetime | None = None
        for record_id, timestamp in rows:
            current = parse_timestamp(timestamp)
            if previous is not None and current <= previous:
                current = previous + timedelta(microseconds=1)
                timestamp = current.isoformat(timespec="microseconds").replace(
                    "+00:00", "Z"
                )
                connection.execute(
                    "UPDATE symptom_logs SET timestamp = ? WHERE id = ?",
                    (timestamp, record_id),
                )
            previous = current

    def add_log(
        self, patient_id: str, description: str, severity: int
    ) -> dict[str, object]:
        with closing(
            sqlite3.connect(self.database_path, timeout=10)
        ) as connection:
            connection.row_factory = sqlite3.Row
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                latest = connection.execute(
                    "SELECT timestamp FROM symptom_logs "
                    "ORDER BY timestamp DESC LIMIT 1"
                ).fetchone()
                timestamp = utc_timestamp()
                if latest and timestamp <= latest["timestamp"]:
                    timestamp = (
                        parse_timestamp(latest["timestamp"])
                        + timedelta(microseconds=1)
                    ).isoformat(timespec="microseconds").replace("+00:00", "Z")
                cursor = connection.execute(
                    """
                    INSERT INTO symptom_logs
                        (patient_id, description, severity, timestamp)
                    VALUES (?, ?, ?, ?)
                    """,
                    (patient_id, description, severity, timestamp),
                )
                row = connection.execute(
                    "SELECT id, patient_id, description, severity, timestamp "
                    "FROM symptom_logs WHERE id = ?",
                    (cursor.lastrowid,),
                ).fetchone()
                return dict(row)

    def list_logs(self, patient_id: str) -> list[dict[str, object]]:
        with closing(sqlite3.connect(self.database_path, timeout=10)) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT id, patient_id, description, severity, timestamp
                FROM symptom_logs
                WHERE patient_id = ?
                ORDER BY timestamp ASC
                """,
                (patient_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def daily_averages(
        self, patient_id: str, days: int = 30
    ) -> list[dict[str, object]]:
        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=days)
        ).isoformat(timespec="microseconds").replace("+00:00", "Z")
        with closing(sqlite3.connect(self.database_path, timeout=10)) as connection:
            rows = connection.execute(
                """
                SELECT date(timestamp) AS date, AVG(severity) AS average_severity
                FROM symptom_logs
                WHERE patient_id = ? AND timestamp >= ?
                GROUP BY date(timestamp)
                ORDER BY date(timestamp) ASC
                """,
                (patient_id, cutoff),
            ).fetchall()
        return [
            {"date": row[0], "average_severity": round(row[1], 2)}
            for row in rows
        ]


def create_app(database_path: str | Path | None = None) -> FastAPI:
    store = SymptomStore(
        database_path
        or os.environ.get("SYMPTOM_DB_PATH", str(DEFAULT_DATABASE_PATH))
    )
    application = FastAPI(title="HealthTrack Symptom Tracker", version="1.0.0")
    application.state.symptom_store = store

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            SWAGGER_CSP if request.url.path in SWAGGER_PATHS else APP_CSP
        )
        return response

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(ROOT / "templates" / "index.html")

    @application.post("/api/symptoms", status_code=201)
    def create_symptom(payload: SymptomCreate, request: Request):
        store_for_request: SymptomStore = request.app.state.symptom_store
        try:
            symptom = store_for_request.add_log(
                payload.patient_id, payload.description, payload.severity
            )
        except sqlite3.Error as error:
            logging.exception("Could not save symptom log")
            raise HTTPException(
                status_code=500, detail="Unable to save symptom entry right now."
            ) from error
        return {"message": "Symptom entry saved.", "symptom": symptom}

    @application.get("/api/patients/{patient_id}/symptoms")
    def get_patient_symptoms(
        patient_id: Annotated[str, ApiPath(min_length=1, max_length=100)],
        request: Request,
    ):
        patient_id = patient_id.strip()
        if not patient_id:
            raise HTTPException(
                status_code=422, detail="Patient ID cannot be empty or whitespace."
            )
        try:
            symptoms = request.app.state.symptom_store.list_logs(patient_id)
        except sqlite3.Error as error:
            logging.exception("Could not retrieve symptom logs")
            raise HTTPException(
                status_code=500, detail="Unable to retrieve symptom logs right now."
            ) from error
        return {"symptoms": symptoms}

    @application.get("/api/patients/{patient_id}/trends")
    def get_patient_trends(
        patient_id: Annotated[str, ApiPath(min_length=1, max_length=100)],
        request: Request,
    ):
        patient_id = patient_id.strip()
        if not patient_id:
            raise HTTPException(
                status_code=422, detail="Patient ID cannot be empty or whitespace."
            )
        try:
            trends = request.app.state.symptom_store.daily_averages(patient_id)
        except sqlite3.Error as error:
            logging.exception("Could not retrieve symptom trends")
            raise HTTPException(
                status_code=500, detail="Unable to retrieve symptom trends right now."
            ) from error
        return {"trends": trends}

    application.mount(
        "/static",
        StaticFiles(directory=ROOT / "static"),
        name="static",
    )
    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
