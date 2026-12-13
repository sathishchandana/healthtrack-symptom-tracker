
# HealthTrack – Patient Symptom Tracker

## 1. Project Overview

HealthTrack is a web-based Patient Symptom Tracking application developed using Python and FastAPI. It allows patients to record their symptoms, provide severity levels, and view their symptom history over time.

The application stores symptom records in an SQLite database and displays them in a user-friendly dashboard. It also provides a chart to visualize average symptom severity over the last 30 days.

The main purpose of this project is to make symptom tracking simple, organized, and accessible.
## 2. Live Demo

The HealthTrack application is deployed on Render and can be accessed using the link below.

**Live Application:**  
https://healthtrack-symptom-tracker.onrender.com/

**GitHub Repository:**  
https://github.com/sathishchandana/healthtrack-symptom-tracker

You can open the live application to submit symptoms, view patient symptom history, and explore symptom trends.

## 2. Project Objectives

- Allow patients to submit symptom details.
- Store symptom records securely in a database.
- Retrieve symptom history for a particular patient.
- Validate symptom descriptions and severity levels.
- Display symptom records in chronological order.
- Visualize symptom trends using a line chart.
- Provide a simple and user-friendly interface.

## 3. Key Features

### 3.1 Symptom Submission
- Enter a patient ID.
- Enter a symptom description.
- Select symptom severity from 1 to 10.
- Submit symptom records through the dashboard.

### 3.2 Symptom History
- Retrieve all symptom records for a specific patient.
- Display symptom descriptions, severity levels, and timestamps.
- Show the oldest entries first and the latest entries at the bottom.

### 3.3 Input Validation
- Symptom descriptions cannot be empty.
- Severity must be between 1 and 10.
- Invalid requests return appropriate error responses.

### 3.4 Symptom Trend Visualization
- Displays average symptom severity over the last 30 days.
- Uses a line chart for easy visualization.
- Helps users understand changes in symptom severity over time.

### 3.5 Error Handling
- Handles invalid input.
- Handles API and server errors.
- Provides feedback when network requests fail.

## 4. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | REST API development |
| SQLite | Database management |
| HTML | Webpage structure |
| CSS | User interface styling |
| JavaScript | Frontend functionality and API integration |
| Chart.js | Symptom trend visualization |
| Pytest | Automated testing |
| Uvicorn | Running the FastAPI application |

## 5. Project Structure

```text
healthtrack-symptom-tracker/
│
├── app.py
├── requirements.txt
├── README.md
│
├── static/
│   ├── css/
│   ├── js/
│   └── vendor/
│
├── templates/
│   └── index.html
│
├── tests/
│   └── test_app.py
│
└── instance/
    └── healthtrack.db
```

Note: The structure above is illustrative. Check your actual folders and filenames before changing this section. The local database inside `instance/` is excluded from Git.

## 6. Installation and Setup

Follow these steps to run the project locally.

### Step 1: Clone the Repository

```bash
git clone https://github.com/sathishchandana/healthtrack-symptom-tracker.git
```

### Step 2: Navigate to the Project Folder

```bash
cd healthtrack-symptom-tracker
```

If your repository contains a nested project folder, navigate into the folder containing `app.py` and `requirements.txt`.

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

### Step 4: Activate the Virtual Environment

For Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### Step 5: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 6: Run the Application

```bash
python -m uvicorn app:app --reload
```

### Step 7: Open the Application

Open your browser and visit:

- Dashboard: http://127.0.0.1:8000/
- API Documentation: http://127.0.0.1:8000/docs
- OpenAPI Schema: http://127.0.0.1:8000/openapi.json

## 7. Database Design

The application uses SQLite to store patient symptom records.

Each symptom record contains the following information:

| Field | Description |
|---|---|
| Patient ID | Identifies the patient |
| Symptom Description | Describes the symptom |
| Severity | Symptom severity from 1 to 10 |
| Timestamp | Date and time when the symptom was recorded |

The application supports storing multiple symptom records for the same patient. Each record has its own timestamp, allowing symptom history to be displayed in chronological order.

## 8. API Documentation

The application provides REST API endpoints using FastAPI.

### 8.1 Submit a Symptom

**Endpoint:**

```http
POST /api/symptoms
```

**Purpose:**

Accepts a new symptom record and stores it in the database.

**Example Request:**

```json
{
  "patient_id": "P101",
  "symptom_description": "Headache",
  "severity": 7
}
```

The API validates the input before saving the record.

### 8.2 Retrieve Patient Symptoms

**Endpoint:**

```http
GET /api/patients/{patient_id}/symptoms
```

**Purpose:**

Retrieves all symptom records belonging to a particular patient.

The records are returned in ascending timestamp order.

**Example:**

```http
GET /api/patients/P101/symptoms
```

### 8.3 Retrieve Symptom Trends

**Endpoint:**

```http
GET /api/patients/{patient_id}/trends
```

**Purpose:**

Retrieves daily average symptom severity data for the patient's recent 30-day trend.

The returned data is used to display the symptom trend line chart.

## 9. Frontend Implementation

The frontend is developed using HTML, CSS, and JavaScript.

The dashboard provides:

- A form to submit symptom records.
- Input fields for patient ID, symptom description, and severity.
- A table to display patient symptom history.
- A line chart to visualize symptom trends.
- Error messages for invalid inputs and failed requests.

JavaScript communicates with the FastAPI backend using HTTP requests.

## 10. Testing

Automated tests are implemented using Pytest.

The tests cover:

- Saving multiple symptom records.
- Retrieving patient symptom history.
- Checking chronological sorting.
- Validating symptom descriptions.
- Validating severity values.
- Checking patient-specific data retrieval.
- Verifying database persistence.
- Checking symptom trend calculations.
- Testing dashboard and API security headers.

### Run Tests

Execute the following command from the project folder:

```bash
python -m pytest -v
```

**Test Results:**

Update this section with your actual final test output.

Example:

```text
20 passed
```

## 11. Key Design Decisions

### SQLite Database
SQLite was selected because it is lightweight, simple to configure, and suitable for this project.

### FastAPI Backend
FastAPI provides a simple way to create REST APIs and automatically generates interactive API documentation.

### Timestamp-Based Sorting
Symptom records are retrieved in ascending timestamp order so that patients can view their symptom history chronologically.

### Input Validation
Input validation helps prevent empty symptom descriptions and invalid severity values.

### Chart.js Visualization
Chart.js is used to display average symptom severity trends in a clear line chart.

### Automated Testing
Pytest is used to verify the correctness of API operations, database behavior, validation, and application functionality.

## 12. AI Usage Disclosure

GitHub Copilot in VS Code was used to assist with inspecting and updating the application, API validation, frontend integration, automated tests, and project documentation.

The AI-assisted changes were reviewed against the project requirements and verified by running the pytest test suite.

Chart.js is a vendored third-party library. Its MIT license is included at `static/vendor/CHARTJS-LICENSE.md`.

## 13. Future Enhancements

- Patient authentication and login.
- Secure role-based access.
- Export symptom history as PDF.
- Email notifications and reminders.
- Advanced symptom analytics.
- Integration with healthcare platforms.

## 14. Conclusion

HealthTrack provides a simple and organized way to record, store, retrieve, and visualize patient symptoms.

The project demonstrates the use of Python, FastAPI, SQLite, frontend technologies, REST APIs, data validation, and automated testing to develop a complete web application.

## 15. GitHub Repository

**Project Repository:**

https://github.com/sathishchandana/healthtrack-symptom-tracker
