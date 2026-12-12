import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import SymptomStore, create_app


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "test-healthtrack.sqlite3"


@pytest.fixture
def client(database_path):
    application = create_app(database_path)
    with TestClient(application) as test_client:
        yield test_client


def create_payload(patient_id="patient-001", description="Headache", severity=5):
    return {
        "patient_id": patient_id,
        "description": description,
        "severity": severity,
    }


def test_saves_five_unique_sorted_entries_with_unique_ids(client):
    responses = [
        client.post(
            "/api/symptoms",
            json=create_payload(description=f"Symptom {index}", severity=index + 1),
        )
        for index in range(5)
    ]

    assert all(response.status_code == 201 for response in responses)
    assert all(
        response.json()["message"] == "Symptom entry saved."
        for response in responses
    )
    symptoms = client.get("/api/patients/patient-001/symptoms").json()["symptoms"]

    assert len(symptoms) == 5
    assert [item["timestamp"] for item in symptoms] == sorted(
        item["timestamp"] for item in symptoms
    )
    assert len({item["timestamp"] for item in symptoms}) == 5
    assert len({item["id"] for item in symptoms}) == 5
    assert [item["severity"] for item in symptoms] == [1, 2, 3, 4, 5]
    assert symptoms[0]["description"] == "Symptom 0"


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        (create_payload(patient_id="   "), "patient_id"),
        (create_payload(patient_id="\t\n"), "patient_id"),
        (create_payload(description="  "), "description"),
        (create_payload(description="\t\n"), "description"),
        (create_payload(severity=0), "severity"),
        (create_payload(severity=11), "severity"),
        (create_payload(severity=True), "severity"),
        (create_payload(severity=4.5), "severity"),
        (create_payload(severity="5"), "severity"),
    ],
)
def test_rejects_empty_values_and_invalid_severity(client, payload, field):
    response = client.post("/api/symptoms", json=payload)

    assert response.status_code == 422
    assert any(item["loc"][-1] == field for item in response.json()["detail"])


def test_rejects_missing_fields_and_description_over_limit(client):
    missing_severity = client.post(
        "/api/symptoms",
        json={"patient_id": "patient-001", "description": "Headache"},
    )
    too_long = client.post(
        "/api/symptoms",
        json=create_payload(description="x" * 1001),
    )

    assert missing_severity.status_code == 422
    assert too_long.status_code == 422


def test_patient_endpoint_returns_only_requested_patient_logs(client):
    assert client.post("/api/symptoms", json=create_payload()).status_code == 201
    assert (
        client.post(
            "/api/symptoms",
            json=create_payload(patient_id="patient-002", description="Cough"),
        ).status_code
        == 201
    )

    patient_one = client.get("/api/patients/patient-001/symptoms").json()["symptoms"]
    patient_two = client.get("/api/patients/patient-002/symptoms").json()["symptoms"]

    assert len(patient_one) == 1
    assert patient_one[0]["patient_id"] == "patient-001"
    assert len(patient_two) == 1
    assert patient_two[0]["patient_id"] == "patient-002"


def test_patient_histories_survive_switch_refresh_and_backend_restart(
    database_path,
):
    with TestClient(create_app(database_path)) as client:
        for description, severity in [
            ("Headache", 7),
            ("Fever", 8),
            ("Cough", 5),
        ]:
            response = client.post(
                "/api/symptoms",
                json=create_payload("P001", description, severity),
            )
            assert response.status_code == 201

        for description, severity in [("Body Pain", 6), ("Fatigue", 4)]:
            response = client.post(
                "/api/symptoms",
                json=create_payload("P002", description, severity),
            )
            assert response.status_code == 201

        p001_before_switch = client.get(
            "/api/patients/P001/symptoms"
        ).json()["symptoms"]
        p002 = client.get("/api/patients/P002/symptoms").json()["symptoms"]
        p001_after_switch = client.get(
            "/api/patients/P001/symptoms"
        ).json()["symptoms"]
        p002_after_switch = client.get(
            "/api/patients/P002/symptoms"
        ).json()["symptoms"]

    with TestClient(create_app(database_path)) as restarted_client:
        p001_after_restart = restarted_client.get(
            "/api/patients/P001/symptoms"
        ).json()["symptoms"]
        p002_after_restart = restarted_client.get(
            "/api/patients/P002/symptoms"
        ).json()["symptoms"]

    assert [item["description"] for item in p001_before_switch] == [
        "Headache",
        "Fever",
        "Cough",
    ]
    assert [item["description"] for item in p001_after_switch] == [
        "Headache",
        "Fever",
        "Cough",
    ]
    assert [item["description"] for item in p002] == ["Body Pain", "Fatigue"]
    assert [item["description"] for item in p002_after_switch] == [
        "Body Pain",
        "Fatigue",
    ]
    assert [item["description"] for item in p001_after_restart] == [
        "Headache",
        "Fever",
        "Cough",
    ]
    assert [item["description"] for item in p002_after_restart] == [
        "Body Pain",
        "Fatigue",
    ]
    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT count(*) FROM symptom_logs"
        ).fetchone()[0] == 5


def test_trends_are_averaged_by_utc_date_over_rolling_30_days(
    client, database_path
):
    now = datetime.now(timezone.utc)
    recent = now - timedelta(days=2)
    recent_same_day = recent + timedelta(minutes=5)
    older_than_window = now - timedelta(days=31)
    rows = [
        ("patient-001", "Recent mild", 2, recent),
        ("patient-001", "Recent moderate", 4, recent_same_day),
        ("patient-001", "Outside window", 10, older_than_window),
        ("patient-002", "Different patient", 10, recent + timedelta(seconds=1)),
    ]
    with sqlite3.connect(database_path) as connection:
        connection.executemany(
            """
            INSERT INTO symptom_logs
                (patient_id, description, severity, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            [
                (
                    patient_id,
                    description,
                    severity,
                    timestamp.isoformat(timespec="microseconds").replace(
                        "+00:00", "Z"
                    ),
                )
                for patient_id, description, severity, timestamp in rows
            ],
        )

    response = client.get("/api/patients/patient-001/trends")
    trends = response.json()["trends"]

    assert response.status_code == 200
    assert trends == [
        {"date": recent.date().isoformat(), "average_severity": 3.0}
    ]


def test_records_persist_after_app_restart(database_path):
    with TestClient(create_app(database_path)) as first_client:
        created = first_client.post(
            "/api/symptoms", json=create_payload(description="Persistent cough")
        )
        assert created.status_code == 201
        original_id = created.json()["symptom"]["id"]

    with TestClient(create_app(database_path)) as restarted_client:
        symptoms = restarted_client.get(
            "/api/patients/patient-001/symptoms"
        ).json()["symptoms"]

    assert len(symptoms) == 1
    assert symptoms[0]["id"] == original_id
    assert symptoms[0]["description"] == "Persistent cough"


def test_database_schema_has_required_fields_and_timestamp_constraint(
    database_path,
):
    SymptomStore(database_path)
    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(symptom_logs)")
        }
        indexes = connection.execute("PRAGMA index_list(symptom_logs)").fetchall()
        timestamp_index_is_unique = any(
            row[2]
            and connection.execute(
                f"PRAGMA index_info({row[1]})"
            ).fetchone()[2]
            == "timestamp"
            for row in indexes
        )

    assert {"id", "patient_id", "description", "severity", "timestamp"} <= columns
    assert timestamp_index_is_unique


def test_migrates_existing_database_without_losing_records(tmp_path):
    database_path = tmp_path / "legacy.sqlite3"
    timestamp = "2026-12-01T10:00:00.000000Z"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE symptom_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id TEXT NOT NULL,
                symptom_description TEXT NOT NULL,
                severity INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                UNIQUE (patient_id, timestamp)
            )
            """
        )
        connection.executemany(
            """
            INSERT INTO symptom_logs
                (patient_id, symptom_description, severity, timestamp)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("patient-001", "Legacy headache", 4, timestamp),
                ("patient-002", "Legacy cough", 6, timestamp),
            ],
        )

    store = SymptomStore(database_path)
    all_records = store.list_logs("patient-001") + store.list_logs("patient-002")

    assert {record["description"] for record in all_records} == {
        "Legacy headache",
        "Legacy cough",
    }
    assert len({record["timestamp"] for record in all_records}) == 2


def test_dashboard_loads_chartjs_and_uses_real_api(client):
    page = client.get("/")
    frontend = client.get("/static/app.js")

    assert page.status_code == 200
    assert "/static/vendor/chart.umd.js" in page.text
    assert frontend.status_code == 200
    assert 'fetch("/api/symptoms"' in frontend.text
    assert "/api/patients/" in frontend.text
    assert "new Chart(" in frontend.text


def test_swagger_docs_csp_allows_swagger_ui_resources(client):
    response = client.get("/docs")
    oauth_redirect = client.get("/docs/oauth2-redirect")
    policy = response.headers["content-security-policy"]

    assert response.status_code == 200
    assert "swagger-ui-bundle.js" in response.text
    assert "https://cdn.jsdelivr.net" in response.text
    assert "'unsafe-inline'" in policy
    assert "https://cdn.jsdelivr.net" in policy
    assert "object-src 'none'" in policy
    assert "frame-ancestors 'none'" in policy
    assert oauth_redirect.status_code == 200
    assert (
        oauth_redirect.headers["content-security-policy"]
        == policy
    )


def test_openapi_and_dashboard_keep_security_headers_and_restrictive_csp(client):
    openapi = client.get("/openapi.json")
    dashboard = client.get("/")
    dashboard_policy = dashboard.headers["content-security-policy"]

    assert openapi.status_code == 200
    assert openapi.headers["content-type"].startswith("application/json")
    assert openapi.headers["x-content-type-options"] == "nosniff"
    assert dashboard.status_code == 200
    assert dashboard.headers["x-content-type-options"] == "nosniff"
    assert dashboard.headers["referrer-policy"] == "no-referrer"
    assert "script-src 'self';" in dashboard_policy
    assert "style-src 'self';" in dashboard_policy
    assert "'unsafe-inline'" not in dashboard_policy
    assert "https://cdn.jsdelivr.net" not in dashboard_policy
