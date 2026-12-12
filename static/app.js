const form = document.querySelector("#symptom-form");
const patientInput = document.querySelector("#patient-id");
const descriptionInput = document.querySelector("#description");
const severityInput = document.querySelector("#severity");
const severityValue = document.querySelector("#severity-value");
const feedback = document.querySelector("#form-feedback");
const symptomRows = document.querySelector("#symptom-rows");
const entryCount = document.querySelector("#entry-count");
const chartContainer = document.querySelector("#trend-chart");

let severityChart;
let currentSymptoms = [];
let currentPatientId = "";
let loadSequence = 0;

severityInput.addEventListener("input", () => {
  severityValue.value = `${severityInput.value} / 10`;
});

patientInput.addEventListener("change", () => {
  loadPatientData();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFeedback();

  const patientId = patientInput.value.trim();
  const description = descriptionInput.value.trim();
  if (!patientId) {
    showFeedback("Enter a patient ID before saving.", true);
    patientInput.focus();
    return;
  }
  if (!description) {
    showFeedback("Enter a symptom description before saving.", true);
    descriptionInput.focus();
    return;
  }

  const button = form.querySelector("button[type='submit']");
  button.disabled = true;
  showFeedback("Saving symptom entry…");
  try {
    const response = await fetch("/api/symptoms", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        patient_id: patientId,
        description,
        severity: Number(severityInput.value),
      }),
    });
    const result = await readResponse(response);
    if (patientInput.value.trim() === patientId) {
      if (currentPatientId !== patientId) currentSymptoms = [];
      currentPatientId = patientId;
      currentSymptoms = [...currentSymptoms, result.symptom].sort(
        (left, right) => left.timestamp.localeCompare(right.timestamp),
      );
      renderLogs(currentSymptoms);
    }
    descriptionInput.value = "";
    showFeedback(result.message || "Symptom entry saved.");
    await loadPatientData({ keepSuccess: true });
  } catch (error) {
    showFeedback(error.message, true);
  } finally {
    button.disabled = false;
  }
});

async function loadPatientData({ keepSuccess = false } = {}) {
  const patientId = patientInput.value.trim();
  const sequence = ++loadSequence;
  if (!patientId) {
    currentPatientId = "";
    currentSymptoms = [];
    renderLogs([]);
    entryCount.textContent = "0 entries";
    appendEmptyRow("Enter a patient ID to see logged symptoms.");
    showChartMessage("Choose a patient ID to view your trend.");
    clearFeedback();
    return;
  }

  const patientChanged = currentPatientId !== patientId;
  if (patientChanged) currentSymptoms = [];
  currentPatientId = patientId;
  if (!keepSuccess) showFeedback("Loading symptoms and severity trends…");
  entryCount.textContent = "Loading…";
  symptomRows.replaceChildren();
  appendEmptyRow("Loading symptom history…");
  showChartMessage("Loading severity trends…");

  try {
    const encodedId = encodeURIComponent(patientId);
    const [logResponse, trendResponse] = await Promise.all([
      fetch(`/api/patients/${encodedId}/symptoms`),
      fetch(`/api/patients/${encodedId}/trends`),
    ]);
    const [logData, trendData] = await Promise.all([
      readResponse(logResponse),
      readResponse(trendResponse),
    ]);
    if (sequence !== loadSequence || patientInput.value.trim() !== patientId) return;
    currentSymptoms = logData.symptoms;
    renderLogs(currentSymptoms);
    renderTrends(trendData.trends);
    if (!keepSuccess) showFeedback("");
  } catch (error) {
    if (sequence !== loadSequence || patientInput.value.trim() !== patientId) return;
    symptomRows.replaceChildren();
    appendEmptyRow("Could not load entries. Check your connection and try again.");
    entryCount.textContent = "Unavailable";
    showChartMessage("Trend could not be loaded.");
    showFeedback(error.message || "Could not load this patient’s entries.", true);
  }
}

async function readResponse(response) {
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg).join(" ")
      : data.detail || data.error;
    throw new Error(detail || `Request failed (${response.status}).`);
  }
  return data;
}

function renderLogs(logs) {
  symptomRows.replaceChildren();
  entryCount.textContent = `${logs.length} ${logs.length === 1 ? "entry" : "entries"}`;
  if (!logs.length) {
    appendEmptyRow("No symptoms logged for this patient yet.");
    return;
  }
  for (const log of logs) {
    const row = document.createElement("tr");
    const description = document.createElement("td");
    description.textContent = log.description;
    const severity = document.createElement("td");
    const pill = document.createElement("span");
    pill.className = `severity-pill${log.severity >= 8 ? " high" : ""}`;
    pill.textContent = `${log.severity} / 10`;
    severity.append(pill);
    const date = document.createElement("td");
    date.textContent = formatTimestamp(log.timestamp);
    row.append(description, severity, date);
    symptomRows.append(row);
  }
}

function renderTrends(trends) {
  if (!trends.length) {
    showChartMessage("No entries in the last 30 days.");
    return;
  }
  if (typeof Chart === "undefined") {
    showChartMessage("The severity chart could not be loaded. Refresh and try again.");
    return;
  }

  if (severityChart) severityChart.destroy();
  const canvas = document.createElement("canvas");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "Average symptom severity over the last 30 days");
  canvas.height = 145;
  chartContainer.replaceChildren(canvas);
  severityChart = new Chart(canvas, {
    type: "line",
    data: {
      labels: trends.map((item) => item.date),
      datasets: [{
        label: "Average severity",
        data: trends.map((item) => item.average_severity),
        borderColor: "#14866d",
        backgroundColor: "rgba(20, 134, 109, 0.12)",
        pointBackgroundColor: "#ffffff",
        pointBorderColor: "#14866d",
        pointBorderWidth: 2,
        pointRadius: 4,
        borderWidth: 2.5,
        tension: 0.3,
        fill: true,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (context) => `Average severity: ${context.parsed.y}`,
          },
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { color: "#96a1ab", maxTicksLimit: 5, maxRotation: 0 },
        },
        y: {
          min: 1,
          max: 10,
          ticks: { stepSize: 3, color: "#96a1ab" },
          grid: { color: "#edf1f4" },
        },
      },
    },
  });
}

function showChartMessage(message) {
  if (severityChart) {
    severityChart.destroy();
    severityChart = undefined;
  }
  const empty = document.createElement("p");
  empty.className = "empty-chart";
  empty.textContent = message;
  chartContainer.replaceChildren(empty);
}

function appendEmptyRow(message) {
  const row = document.createElement("tr");
  const cell = document.createElement("td");
  cell.className = "table-empty";
  cell.colSpan = 3;
  cell.textContent = message;
  row.append(cell);
  symptomRows.append(row);
}

function formatTimestamp(timestamp) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return timestamp;
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function showFeedback(message, isError = false) {
  feedback.textContent = message;
  feedback.classList.toggle("error", isError);
}

function clearFeedback() {
  showFeedback("");
}
