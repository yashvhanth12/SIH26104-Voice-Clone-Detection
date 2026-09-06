const M3_URL = window.M3_ANALYZE_URL || "/analyze";
const form = document.getElementById("analysis-form");
const result = document.getElementById("result");
const status = document.getElementById("status");

function fixtureWaveform() {
  return Array.from({length: 1600}, (_, i) =>
    0.1 * Math.sin(2 * Math.PI * 440 * i / 16000));
}

function renderAnalysis(data) {
  // M4 displays M3's source-of-truth values; it does not calculate risk.
  const level = data.risk_level.toUpperCase();
  result.className = `risk-${data.risk_level}`;
  document.getElementById("risk-level").textContent = level;
  document.getElementById("ai-probability").textContent =
    `${(data.ai_probability * 100).toFixed(2)}%`;
  document.getElementById("risk-score").textContent = data.risk_score.toFixed(2);
  document.getElementById("predicted-label").textContent =
    data.predicted_label === 1 ? "AI_GENERATED" : "REAL";
  document.getElementById("model-version").textContent = data.model_version;
  document.getElementById("analysis-status").textContent = "Analysis complete";
  document.getElementById("alert").dataset.action = data.security?.action || "display_only";
  document.getElementById("alert").textContent = {
    LOW: "Normal / safe indication.",
    MEDIUM: "Caution: recommend independent verification.",
    HIGH: data.risk_score >= 90
      ? "Strong impersonation warning: hold and escalate."
      : "Strong impersonation warning: require secondary verification."
  }[level] + (data.security ? ` Action: ${data.security.message}` : "");
  result.classList.remove("hidden");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  status.textContent = "Analyzing...";
  result.classList.add("hidden");
  const payload = {
    waveform: fixtureWaveform(),
    sample_rate: 16000,
    chunk_id: document.getElementById("chunk-id").value,
    language: document.getElementById("language").value
  };
  try {
    const response = await fetch(M3_URL, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload)
    });
    if (!response.ok) throw new Error(`M3 returned HTTP ${response.status}`);
    renderAnalysis(await response.json());
    status.textContent = "M3 analysis received.";
  } catch (error) {
    status.textContent = `Analysis unavailable: ${error.message}`;
  }
});
