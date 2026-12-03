const form = document.querySelector("#channel-form");
const input = document.querySelector("#channel-input");
const message = document.querySelector("#message");
const resultList = document.querySelector("#result-list");
const emptyState = document.querySelector("#empty-state");
const resultSummary = document.querySelector("#result-summary");
const results = document.querySelector("#results");
const saveButton = document.querySelector("#save-button");
const scanButton = document.querySelector("#scan-button");
const themeButton = document.querySelector("#theme-toggle");
const sunIcon = themeButton.querySelector(".theme-icon-sun");
const moonIcon = themeButton.querySelector(".theme-icon-moon");
const themeKey = "recentexportedsubs-theme";

function setMessage(text, kind = "") {
  message.textContent = text;
  message.className = `message${kind ? ` message-${kind}` : ""}`;
}

async function request(path, channels) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ channels }),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status}).`);
  }
  return data;
}

function channelText() {
  return input.value.trim();
}

function clearResults() {
  resultList.replaceChildren();
  resultSummary.textContent = "";
  emptyState.hidden = false;
  results.setAttribute("aria-busy", "false");
}

function statusLabel(status) {
  if (status === "OK") return "Preview available";
  if (status === "PRIVATE") return "No public preview";
  if (status.startsWith("HTTP")) return `Telegram returned ${status}`;
  if (status === "ERROR") return "Scan failed";
  return status || "No status";
}

function renderResult(item) {
  const row = document.createElement("li");
  row.className = "result-row";
  const heading = document.createElement("div");
  heading.className = "result-channel";
  const name = document.createElement("h3");
  name.textContent = `@${item.channel}`;
  const title = document.createElement("p");
  title.className = "channel-title";
  title.textContent = item.title || "Title not available";
  heading.append(name, title);

  const state = document.createElement("p");
  state.className = "result-state";
  state.textContent = statusLabel(item.status);

  const facts = document.createElement("dl");
  facts.className = "result-facts";
  const fields = [
    ["Newest post", item.newest_h == null ? "Not available" : `${item.newest_h} hours ago`],
    ["Posts in 48 hours", item.posts_48h ?? "Not available"],
    ["Config links in preview", item.cfg_hits ?? "Not available"],
  ];
  for (const [label, value] of fields) {
    const pair = document.createElement("div");
    const term = document.createElement("dt");
    term.textContent = label;
    const detail = document.createElement("dd");
    detail.textContent = String(value);
    pair.append(term, detail);
    facts.append(pair);
  }
  row.append(heading, state, facts);
  return row;
}

function showResults(data) {
  resultList.replaceChildren(...data.results.map(renderResult));
  emptyState.hidden = data.results.length > 0;
  resultSummary.textContent = data.results.length
    ? `${data.results.length} channel${data.results.length === 1 ? "" : "s"} scanned`
    : "No results were returned.";
  if (!data.results.length) {
    emptyState.textContent = "No results were returned. Check the names and scan again.";
  }
}

function setBusy(isBusy) {
  scanButton.disabled = isBusy;
  saveButton.disabled = isBusy;
  input.disabled = isBusy;
  results.setAttribute("aria-busy", String(isBusy));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setBusy(true);
  setMessage("Saving your channel list...");
  try {
    const data = await request("/api/channels", channelText());
    input.value = data.channels.map((name) => `@${name}`).join("\n");
    setMessage(`Saved ${data.channels.length} public channel${data.channels.length === 1 ? "" : "s"}.`, "success");
  } catch (error) {
    setMessage(error.message, "error");
  } finally {
    setBusy(false);
  }
});

scanButton.addEventListener("click", async () => {
  setBusy(true);
  clearResults();
  emptyState.textContent = "Reading public channel previews. This may take a little while...";
  setMessage("Scanning public channels...");
  try {
    const data = await request("/api/scan", channelText());
    input.value = data.channels.map((name) => `@${name}`).join("\n");
    showResults(data);
    setMessage("Scan complete. Config links are counted, not opened or tested.", "success");
  } catch (error) {
    emptyState.textContent = "No scan results yet. Fix the issue below and try again.";
    setMessage(error.message, "error");
  } finally {
    setBusy(false);
  }
});

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const isDark = theme === "dark";
  themeButton.setAttribute("aria-pressed", String(isDark));
  themeButton.title = isDark ? "Switch to light theme" : "Switch to dark theme";
  themeButton.setAttribute("aria-label", themeButton.title);
  sunIcon.hidden = !isDark;
  moonIcon.hidden = isDark;
}

const savedTheme = localStorage.getItem(themeKey);
setTheme(savedTheme === "light" || savedTheme === "dark"
  ? savedTheme
  : (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));

themeButton.addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  localStorage.setItem(themeKey, nextTheme);
  setTheme(nextTheme);
});

async function loadSavedChannels() {
  setMessage("Loading saved channels...");
  try {
    const response = await fetch("/api/channels");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
    input.value = data.channels.map((name) => `@${name}`).join("\n");
    setMessage(data.channels.length ? "Saved channel list loaded." : "");
  } catch (error) {
    setMessage(error.message, "error");
  }
}

loadSavedChannels();
