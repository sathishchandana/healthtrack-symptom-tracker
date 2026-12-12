# HealthTrack Symptom Tracker

A symptom journal with a FastAPI JSON API, SQLite persistence, and the existing responsive HealthTrack dashboard. The dashboard loads its records and daily severity averages from the API; Chart.js 4.4.8 is served locally.

## Requirements

- Python 3.10 or later

## Run locally

Run these commands from the project folder containing `app.py` (your current folder if the prompt ends in `healthtrack-symptom-tracker\healthtrack-symptom-tracker>`):

```powershell
python -m pip install -r requirements.txt
python app.py
```

If your prompt is instead in the outer folder ending in `healthtrack-symptom-tracker>`, first enter the project folder:

```powershell
cd .\healthtrack-symptom-tracker
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). FastAPI's interactive API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

The persistent SQLite database is created at `instance/healthtrack.sqlite3`. To select another database, set `SYMPTOM_DB_PATH` before starting the server:

```powershell
$env:SYMPTOM_DB_PATH = "C:\data\healthtrack.sqlite3"
python app.py
```

## API

### Add a symptom

`POST /api/symptoms`

```json
{
  "patient_id": "patient-001",
  "description": "Mild headache",
  "severity": 3
}
```

Returns `201 Created` with a success message and the saved record. Patient ID and description must be non-empty strings after trimming; severity must be an integer from 1 through 10 (booleans, decimals, and numeric strings are rejected). Validation failures return `422` with field-specific details.

### List a patient's symptoms

`GET /api/patients/{patient_id}/symptoms`

Returns only that patient's records in ascending timestamp order. Each record contains `id`, `patient_id`, `description`, `severity`, and a UTC `timestamp`.

### Get severity trends

`GET /api/patients/{patient_id}/trends`

Returns average severity grouped by UTC date for the rolling 30 days. Dates with no symptom logs are omitted.

## Database and timestamps

SQLite assigns each record a unique integer primary key. Timestamps are UTC ISO 8601 strings with microsecond precision, made unique across records with a database index and a transaction-protected monotonic timestamp check. The app migrates the original `symptom_description` column to `description` without dropping stored entries; duplicate legacy timestamps are made unique during migration. The database and its records persist across application restarts.

## Tests

Run the pytest suite from the repository folder:

```powershell
python -m pytest -v
```

Tests use a separate temporary SQLite database and cover five rapid submissions, unique IDs and timestamps, ascending sorting, input validation, patient isolation, switching between P001 and P002, refreshing their histories, persistence after an app restart, rolling 30-day averages, legacy database migration, and dashboard/API wiring.

## Key decisions and privacy

- FastAPI provides request validation, JSON endpoints, and interactive API documentation. SQLite keeps setup local and dependency-light.
- Patient IDs are supplied by the user; this demo intentionally has no authentication or patient identity system. Do not expose it to the public internet or use it for real patient data without appropriate access controls, encryption, and privacy safeguards.
- Chart.js is bundled locally so the severity chart does not need a third-party CDN.
- The dashboard's existing layout and visual styling were preserved; only its API, loading/error states, and chart behavior were updated.
- HealthTrack is a journaling tool and does not provide medical advice.

## AI usage

GitHub Copilot in VS Code was used to assist with inspecting and updating the application, API validation, frontend integration, automated tests, and project documentation.
The AI-assisted changes were reviewed against the project requirements and verified by running the pytest test suite.
Chart.js is a vendored third-party library. Its MIT license is included at `static/vendor/CHARTJS-LICENSE.md`.

## Demo video

Record a screen-share demo locally after starting the app. Show creating and reviewing symptom entries, the severity trend, and the API/database implementation. The presenter should narrate the walkthrough and ensure the video meets the requested duration and size limits. No demo video is included in this repository.
