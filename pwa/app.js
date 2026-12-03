const CATALOG_URL = "https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/index.json";
const FILE_BASE = "https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/";
const CATALOG_CACHE_KEY = "recentexportedsubs-pwa-catalog-v1";
const CHANNELS_KEY = "recentexportedsubs-pwa-channels-v1";
const ENDPOINT_KEY = "recentexportedsubs-pwa-endpoint-v1";
const CONFIG_SCHEMES = new Set(["vmess", "vless", "trojan", "ss", "ssr", "socks", "http", "hy2", "hysteria", "hysteria2", "tuic", "wireguard"]);

const themeButton = document.querySelector("#theme-toggle");
const catalogSection = document.querySelector(".catalog");
const catalogMessage = document.querySelector("#catalog-message");
const catalogUpdated = document.querySelector("#catalog-updated");
const subscriptionList = document.querySelector("#subscription-list");
const refreshButton = document.querySelector("#refresh-catalog");
const scanForm = document.querySelector("#scan-form");
const endpointInput = document.querySelector("#scanner-endpoint");
const channelInput = document.querySelector("#channel-input");
const tokenInput = document.querySelector("#scanner-token");
const scanButton = document.querySelector("#scan-button");
const scanResults = document.querySelector("#scan-results");
const scanMessage = document.querySelector("#scan-message");
const resultList = document.querySelector("#result-list");
const themeKey = "recentexportedsubs-theme";

function readStorage(key) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    return false;
  }
  return true;
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const isDark = theme === "dark";
  themeButton.setAttribute("aria-pressed", String(isDark));
  themeButton.title = isDark ? "Switch to light theme" : "Switch to dark theme";
  themeButton.setAttribute("aria-label", themeButton.title);
  themeButton.querySelector(".theme-icon-sun").hidden = !isDark;
  themeButton.querySelector(".theme-icon-moon").hidden = isDark;
}

const savedTheme = readStorage(themeKey);
setTheme(savedTheme === "light" || savedTheme === "dark"
  ? savedTheme
  : (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));

themeButton.addEventListener("click", () => {
  const nextTheme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(nextTheme);
  writeStorage(themeKey, nextTheme);
});

function setMessage(element, text, kind = "") {
  element.textContent = text;
  element.className = `message${kind ? ` message-${kind}` : ""}`;
}

function normalizeCatalog(value) {
  if (!value || typeof value !== "object" || !value.groups || typeof value.groups !== "object") {
    throw new Error("The GitHub catalog is missing its groups.");
  }
  const groups = Object.entries(value.groups).map(([name, metadata]) => {
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(name)
      || !metadata || metadata.file !== `${name}.txt`
      || !Number.isSafeInteger(metadata.count) || metadata.count < 0) {
      throw new Error("The GitHub catalog contains an invalid subscription entry.");
    }
    return { name, count: metadata.count, url: new URL(metadata.file, FILE_BASE).href };
  });
  if (!groups.length) {
    throw new Error("The GitHub catalog does not list any subscription files.");
  }
  groups.sort((left, right) => left.name === "Export" ? -1
    : right.name === "Export" ? 1
      : left.name.localeCompare(right.name));
  return { generated: typeof value.generated === "string" ? value.generated : "", groups };
}

function renderSubscription(group) {
  const row = document.createElement("li");
  row.className = "subscription-row";
  const info = document.createElement("div");
  const title = document.createElement("h3");
  title.className = "subscription-name";
  title.textContent = group.name;
  const count = document.createElement("p");
  count.className = "subscription-count";
  count.textContent = `${group.count} config${group.count === 1 ? "" : "s"}`;
  info.append(title, count);

  const copy = document.createElement("button");
  copy.className = "button button-primary";
  copy.type = "button";
  copy.textContent = "Copy URL";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(group.url);
      setMessage(catalogMessage, `${group.name} subscription URL copied.`, "success");
    } catch {
      setMessage(catalogMessage, "Clipboard access failed. Open the file and copy its URL from Safari.", "error");
    }
  });

  const open = document.createElement("a");
  open.href = group.url;
  open.target = "_blank";
  open.rel = "noopener noreferrer";
  open.textContent = "Open file";
  open.setAttribute("aria-label", `Open ${group.name} subscription file`);
  row.append(info, copy, open);
  return row;
}

function showCatalog(catalog, cached = false) {
  subscriptionList.replaceChildren(...catalog.groups.map(renderSubscription));
  const updated = catalog.generated ? new Date(catalog.generated) : null;
  catalogUpdated.textContent = updated && !Number.isNaN(updated.valueOf())
    ? `Last generated ${new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(updated)}${cached ? " · saved copy" : ""}`
    : cached ? "Showing a saved copy of the last loaded catalog." : "";
  setMessage(
    catalogMessage,
    cached ? "GitHub could not be reached. These saved links may be out of date."
      : `${catalog.groups.length} public subscription files loaded from GitHub.`,
    cached ? "error" : "success",
  );
}

async function loadCatalog() {
  refreshButton.disabled = true;
  catalogSection.setAttribute("aria-busy", "true");
  setMessage(catalogMessage, "Loading the public catalog from GitHub…");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch(CATALOG_URL, {
      cache: "no-cache",
      credentials: "omit",
      redirect: "error",
      signal: controller.signal,
    });
    if (!response.ok) {
      throw new Error(`GitHub returned HTTP ${response.status}.`);
    }
    const source = await response.json();
    const catalog = normalizeCatalog(source);
    const saved = writeStorage(CATALOG_CACHE_KEY, JSON.stringify(source));
    showCatalog(catalog);
    if (!saved) {
      setMessage(catalogMessage, `${catalog.groups.length} public files loaded. This browser could not save an offline catalog copy.`, "success");
    }
  } catch (error) {
    const reason = error.name === "AbortError"
      ? "The GitHub catalog request timed out. Check your connection and refresh."
      : `${error.message} Check your connection and refresh.`;
    const cached = readStorage(CATALOG_CACHE_KEY);
    if (cached) {
      try {
        showCatalog(normalizeCatalog(JSON.parse(cached)), true);
      } catch {
        subscriptionList.replaceChildren();
        catalogUpdated.textContent = "";
        setMessage(catalogMessage, `${reason} The saved catalog is invalid.`, "error");
      }
    } else {
      setMessage(catalogMessage, reason, "error");
    }
  } finally {
    clearTimeout(timeout);
    refreshButton.disabled = false;
    catalogSection.setAttribute("aria-busy", "false");
  }
}

refreshButton.addEventListener("click", loadCatalog);

function scannerUrl(value) {
  let url;
  try {
    url = new URL(value.trim());
  } catch {
    throw new Error("Enter a complete scanner API URL.");
  }
  if (url.protocol !== "https:"
    || url.username || url.password || url.search || url.hash
    || !url.pathname.endsWith("/api/scan-configs")) {
    throw new Error("Use an HTTPS scanner URL ending in /api/scan-configs, without a query or credentials.");
  }
  return url.href;
}

function validateScanResults(data) {
  if (!data || !Array.isArray(data.results)) {
    throw new Error("The scanner returned no channel results.");
  }
  return data.results.map((item) => {
    if (!item || typeof item.channel !== "string" || typeof item.status !== "string") {
      throw new Error("The scanner returned an invalid channel result.");
    }
    const source = Array.isArray(item.configs) ? item.configs : [];
    const configs = source.filter((line) => {
      if (typeof line !== "string") return false;
      const scheme = line.slice(0, line.indexOf("://")).toLowerCase();
      return CONFIG_SCHEMES.has(scheme) && line.length <= 8192;
    });
    return {
      channel: item.channel,
      status: item.status,
      detail: typeof item.detail === "string" ? item.detail : "",
      configs,
      omitted: configs.length !== source.length,
    };
  });
}

function renderResult(item) {
  const row = document.createElement("li");
  row.className = "result-row";
  const content = document.createElement("div");
  const title = document.createElement("h3");
  title.textContent = `@${item.channel}`;
  const detail = document.createElement("p");
  detail.className = "result-detail";
  const parts = [item.status === "OK" ? "Preview scanned" : item.status];
  if (item.configs.length) parts.push(`${item.configs.length} config links`);
  if (item.detail) parts.push(item.detail);
  if (item.omitted) parts.push("Unsupported response entries were left out.");
  detail.textContent = parts.join(" · ");
  content.append(title, detail);
  row.append(content);

  if (item.configs.length) {
    const copy = document.createElement("button");
    copy.className = "button button-secondary result-copy";
    copy.type = "button";
    copy.textContent = "Copy config links";
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(item.configs.join("\n"));
        setMessage(scanMessage, `Copied ${item.configs.length} config links for @${item.channel}.`, "success");
      } catch {
        setMessage(scanMessage, "Clipboard access failed. Check this page's Safari permissions.", "error");
      }
    });
    row.append(copy);
  }
  return row;
}

scanForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  let endpoint;
  try {
    endpoint = scannerUrl(endpointInput.value);
  } catch (error) {
    setMessage(scanMessage, error.message, "error");
    return;
  }
  const channels = channelInput.value.trim();
  const token = tokenInput.value;
  if (!channels) {
    setMessage(scanMessage, "Enter at least one public channel.", "error");
    return;
  }
  if (!/^[\x21-\x7e]{32,512}$/.test(token)) {
    setMessage(scanMessage, "Enter the 32 to 512 character token from your scanner service.", "error");
    return;
  }

  writeStorage(ENDPOINT_KEY, endpoint);
  writeStorage(CHANNELS_KEY, channels);
  scanButton.disabled = true;
  scanResults.setAttribute("aria-busy", "true");
  resultList.replaceChildren();
  setMessage(scanMessage, "Contacting your scanner. This can take a little while.");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 120000);
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      mode: "cors",
      credentials: "omit",
      redirect: "error",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ channels }),
      signal: controller.signal,
    });
    let data;
    try {
      data = await response.json();
    } catch {
      throw new Error(`Scanner returned an invalid response (HTTP ${response.status}).`);
    }
    if (!response.ok) {
      throw new Error(typeof data.error === "string" ? data.error : `Scanner returned HTTP ${response.status}.`);
    }
    const results = validateScanResults(data);
    resultList.replaceChildren(...results.map(renderResult));
    setMessage(scanMessage, results.length
      ? `${results.length} channel${results.length === 1 ? "" : "s"} scanned. Configs are copied only when you choose.`
      : "The scanner returned no channel results.");
  } catch (error) {
    setMessage(
      scanMessage,
      error.name === "AbortError" ? "The scan timed out. Check the service and try again."
        : error instanceof TypeError ? "Could not reach that service. Check the HTTPS URL and its allowed PWA origin."
          : error.message,
      "error",
    );
  } finally {
    clearTimeout(timeout);
    scanButton.disabled = false;
    scanResults.setAttribute("aria-busy", "false");
  }
});

const savedEndpoint = readStorage(ENDPOINT_KEY);
const savedChannels = readStorage(CHANNELS_KEY);
if (savedEndpoint) endpointInput.value = savedEndpoint;
if (savedChannels) channelInput.value = savedChannels;

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("./service-worker.js").catch(() => {
    setMessage(catalogMessage, "The page works online, but this browser could not enable offline app-shell support.", "error");
  });
}

loadCatalog();
