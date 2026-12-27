const form = document.querySelector("#form");
const fileInput = document.querySelector("#file");
const fileLabel = document.querySelector("#file-label");
const sourceSelect = document.querySelector("#source");
const targetSelect = document.querySelector("#target");
const statusEl = document.querySelector("#status");
const go = document.querySelector("#go");
const bar = document.querySelector("#bar");
const barFill = document.querySelector("#bar-fill");
const download = document.querySelector("#download");

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  fileLabel.textContent = file ? file.name : "Choose a subtitle file";
});

function setStatus(message, isError) {
  statusEl.textContent = message;
  statusEl.classList.toggle("error", Boolean(isError));
}

function fillSelect(select, languages, selected, includeAuto) {
  select.innerHTML = "";
  if (includeAuto) {
    const auto = document.createElement("option");
    auto.value = "auto";
    auto.textContent = "Detect automatically";
    select.appendChild(auto);
  }
  for (const language of languages) {
    const option = document.createElement("option");
    option.value = language.code;
    option.textContent = language.name;
    select.appendChild(option);
  }
  select.value = selected;
}

async function loadLanguages() {
  setStatus("Loading languages…");
  const response = await fetch("/api/languages");
  const body = await response.json();
  if (!response.ok) {
    setStatus(body.detail || "Could not load languages. Check the internet once so language packages can be listed.", true);
    return;
  }
  fillSelect(sourceSelect, body.languages, "auto", true);
  const hasEnglish = body.languages.some((language) => language.code === "en");
  fillSelect(targetSelect, body.languages, hasEnglish ? "en" : body.languages[0].code, false);
  setStatus("First conversion of a language pair downloads its model, then stays on this computer.");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) {
    setStatus("Choose a subtitle file first.", true);
    return;
  }
  download.hidden = true;
  bar.hidden = false;
  barFill.style.width = "0%";
  go.disabled = true;
  setStatus("Uploading…");

  const data = new FormData();
  data.append("file", file);
  data.append("source", sourceSelect.value);
  data.append("target", targetSelect.value);

  try {
    const response = await fetch("/api/jobs", { method: "POST", body: data });
    const body = await response.json();
    if (!response.ok) {
      throw new Error(body.detail || "Upload failed.");
    }
    await poll(body.id);
  } catch (error) {
    setStatus(error.message, true);
    go.disabled = false;
  }
});

async function poll(id) {
  const response = await fetch(`/api/jobs/${id}`);
  const job = await response.json();
  if (!response.ok) {
    throw new Error(job.detail || "Lost track of the conversion.");
  }
  const pct = job.total ? Math.round((job.done / job.total) * 100) : 0;
  barFill.style.width = `${pct}%`;
  setStatus(job.message);
  if (job.status === "done") {
    download.hidden = false;
    download.href = `/api/jobs/${id}/download`;
    download.download = job.filename;
    go.disabled = false;
    return;
  }
  if (job.status === "error") {
    throw new Error(job.error || "Translation failed.");
  }
  await new Promise((resolve) => setTimeout(resolve, 700));
  return poll(id);
}

loadLanguages().catch((error) => setStatus(error.message, true));
