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
const previewDialog = document.querySelector("#subscription-preview");
const previewTitle = document.querySelector("#subscription-preview-title");
const previewCount = document.querySelector("#preview-count");
const previewActions = document.querySelector("#preview-actions");
const previewCopyButton = document.querySelector("#preview-copy-button");
const closePreviewButton = document.querySelector("#close-preview");
const actionFeedback = document.querySelector("#action-feedback");
const themeKey = "recentexportedsubs-theme";
let currentPreviewGroup;
let feedbackTimeout;
const subscriptionNameObserver = new ResizeObserver((entries) => {
  for (const { target } of entries) {
    const button = target.querySelector(".subscription-name-button");
    const truncated = button.scrollWidth > button.clientWidth;
    button.disabled = !truncated;
    button.setAttribute("aria-label", truncated
      ? `Show full channel name: ${button.textContent}`
      : button.textContent);
    if (truncated) button.title = button.textContent;
    else button.removeAttribute("title");
  }
});
const iconPaths = {
  copy: "M10 8h8v12h-8zM7 16H6V4h8v2",
  file: "M6 3h8l4 4v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1ZM14 3v4h4M8 12h8M8 16h8",
  clipboard: "M9 4h6a2 2 0 0 1 2 2v14H7V6a2 2 0 0 1 2-2ZM10 3h4v3h-4zM9.5 11h5M9.5 15h5",
  share: "M19 5a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM9 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM19 19a2 2 0 1 1-4 0 2 2 0 0 1 4 0ZM9 11l6-4M9 13l6 4",
  refresh: "M20 7v5h-5M4 17v-5h5M5 9a7 7 0 0 1 12-2l3 5M4 12l3 5a7 7 0 0 0 12-2",
  scan: "M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14ZM16 16l5 5",
};

function setActionIcon(element, iconName, label, accessibleLabel = label) {
  const icon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  icon.classList.add("action-icon");
  icon.setAttribute("viewBox", "0 0 24 24");
  icon.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", iconPaths[iconName]);
  icon.append(path);

  const text = document.createElement("span");
  text.className = "action-label";
  text.textContent = label;
  element.classList.add("icon-action");
  element.setAttribute("aria-label", accessibleLabel);
  element.title = accessibleLabel;
  element.replaceChildren(icon, text);
}

setActionIcon(refreshButton, "refresh", "Refresh list");
setActionIcon(scanButton, "scan", "Scan public channels");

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

function hideActionFeedback() {
  if (actionFeedback.hidden) return;
  clearTimeout(feedbackTimeout);
  actionFeedback.classList.remove("action-feedback-visible");
  feedbackTimeout = setTimeout(() => {
    actionFeedback.hidden = true;
  }, 160);
}

document.addEventListener("pointerdown", (event) => {
  if (actionFeedback.hidden) return;
  const popup = actionFeedback.getBoundingClientRect();
  const inside = event.clientX >= popup.left && event.clientX <= popup.right
    && event.clientY >= popup.top && event.clientY <= popup.bottom;
  if (!inside) hideActionFeedback();
}, true);

function showActionFeedback(trigger, text, kind = "") {
  clearTimeout(feedbackTimeout);
  const dialog = trigger.closest("dialog[open]");
  const parent = dialog || document.body;
  if (actionFeedback.parentElement !== parent) parent.append(actionFeedback);

  actionFeedback.textContent = text;
  actionFeedback.className = `action-feedback${kind ? ` action-feedback-${kind}` : ""}`;
  actionFeedback.hidden = false;
  actionFeedback.classList.add("action-feedback-visible");

  const button = trigger.getBoundingClientRect();
  const popup = actionFeedback.getBoundingClientRect();
  const gutter = 12;
  const viewportWidth = document.documentElement.clientWidth;
  const left = Math.max(gutter, Math.min(button.left, viewportWidth - popup.width - gutter));
  const below = button.bottom + 8;
  const top = below + popup.height <= window.innerHeight - gutter
    ? below
    : Math.max(gutter, button.top - popup.height - 8);
  actionFeedback.style.left = `${left}px`;
  actionFeedback.style.top = `${top}px`;
  feedbackTimeout = setTimeout(hideActionFeedback, 2800);
}

function removeCopyFallback(container) {
  container.querySelector(".copy-fallback-toggle")?.remove();
  container.querySelector(".copy-fallback-share")?.remove();
  container.parentElement.querySelector(":scope > .copy-fallback-field")?.remove();
}

function showCopyFallback(container, text, label, title, trigger) {
  removeCopyFallback(container);
  const canShare = typeof navigator.share === "function";

  const manual = document.createElement("button");
  const fallbackButtons = [manual];
  manual.className = "button button-secondary copy-fallback-toggle";
  manual.type = "button";
  manual.setAttribute("aria-expanded", "false");
  setActionIcon(manual, "clipboard", "Manual copy", `Manual copy ${label}`);
  const manualField = document.createElement("div");
  manualField.className = "copy-fallback-field";
  manualField.hidden = true;
  const textLabel = document.createElement("label");
  textLabel.textContent = label;
  const textArea = document.createElement("textarea");
  textArea.readOnly = true;
  textArea.value = text;
  textArea.rows = 2;
  textLabel.append(textArea);
  manualField.append(textLabel);
  manual.addEventListener("click", () => {
    const expanded = manual.getAttribute("aria-expanded") !== "true";
    manual.setAttribute("aria-expanded", String(expanded));
    manualField.hidden = !expanded;
    if (expanded) {
      textArea.focus({ preventScroll: true });
      textArea.select();
    }
  });
  if (canShare) {
    const share = document.createElement("button");
    share.className = "button button-secondary copy-fallback-share";
    share.type = "button";
    setActionIcon(share, "share", "Send link", `Send ${label} to another app or person`);
    share.addEventListener("click", async () => {
      try {
        let shareUrl = null;
        try {
          const parsed = new URL(text);
          if (parsed.protocol === "https:") shareUrl = parsed.href;
        } catch {
          shareUrl = null;
        }
        await navigator.share(shareUrl ? { title, url: shareUrl } : { title, text });
        showActionFeedback(share, "The share sheet closed.", "success");
      } catch (error) {
        const cancelled = error?.name === "AbortError";
        showActionFeedback(
          share,
          cancelled ? "Sharing was cancelled." : "Could not open the share sheet.",
          cancelled ? "" : "error",
        );
      }
    });
    fallbackButtons.push(share);
  }

  manual.setAttribute("aria-expanded", "true");
  manualField.hidden = false;
  container.append(...fallbackButtons);
  container.parentElement.append(manualField);
  textArea.focus({ preventScroll: true });
  textArea.select();
  showActionFeedback(
    trigger,
    `Copy failed. ${label} is selected below. Tap the field for Copy${canShare ? " or choose Send link." : "."}`,
    "error",
  );
}

async function copyText(text, container, trigger, label, title) {
  try {
    await navigator.clipboard.writeText(text);
    removeCopyFallback(container);
    showActionFeedback(trigger, `${title} copied.`, "success");
  } catch {
    showCopyFallback(container, text, label, title, trigger);
  }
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
  info.className = "subscription-info";
  const title = document.createElement("h3");
  title.className = "subscription-name";
  const titleButton = document.createElement("button");
  titleButton.className = "subscription-name-button";
  titleButton.type = "button";
  titleButton.disabled = true;
  titleButton.textContent = group.name;
  titleButton.setAttribute("aria-label", `Show full channel name: ${group.name}`);
  subscriptionNameObserver.observe(info);
  titleButton.addEventListener("click", () => {
    if (titleButton.scrollWidth > titleButton.clientWidth) {
      showActionFeedback(titleButton, group.name);
    }
  });
  title.append(titleButton);
  const count = document.createElement("p");
  count.className = "subscription-count";
  count.textContent = `${group.count} config${group.count === 1 ? "" : "s"}`;
  info.append(title, count);

  const actions = document.createElement("div");
  actions.className = "subscription-actions";
  const copy = document.createElement("button");
  copy.className = "button button-primary subscription-copy-button";
  copy.type = "button";
  setActionIcon(copy, "copy", "Copy URL", `Copy ${group.name} subscription URL`);
  copy.addEventListener("click", () => copyText(
    group.url,
    actions,
    copy,
    `${group.name} subscription URL`,
    `${group.name} subscription URL`,
  ));

  const preview = document.createElement("button");
  preview.className = "button button-secondary subscription-preview-button";
  preview.type = "button";
  setActionIcon(preview, "file", "Preview", `Preview ${group.name} subscription file`);
  preview.addEventListener("click", () => {
    openSubscriptionPreview(group, preview);
  });
  actions.append(copy, preview);
  row.append(info, actions);
  return row;
}

function openSubscriptionPreview(group, trigger) {
  if (typeof previewDialog.showModal !== "function") {
    showActionFeedback(trigger, "Preview is not supported here. Use Copy URL to add the list to your client.", "error");
    return;
  }

  currentPreviewGroup = group;
  previewTitle.textContent = `${group.name} subscription`;
  previewCount.textContent = `${group.count} configs`;
  setActionIcon(previewCopyButton, "copy", "Copy URL", `Copy ${group.name} subscription URL`);
  previewActions.querySelector(".copy-fallback")?.remove();
  previewDialog.showModal();
}

previewCopyButton.addEventListener("click", () => copyText(
  currentPreviewGroup.url,
  previewActions,
  previewCopyButton,
  `${currentPreviewGroup.name} subscription URL`,
  `${currentPreviewGroup.name} subscription URL`,
));
previewDialog.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && previewDialog.open) {
    event.preventDefault();
    previewDialog.close();
  }
});
closePreviewButton.addEventListener("click", () => previewDialog.close());

function showCatalog(catalog, cached = false) {
  subscriptionNameObserver.disconnect();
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
    const actions = document.createElement("div");
    actions.className = "result-actions";
    const copy = document.createElement("button");
    copy.className = "button button-secondary result-copy";
    copy.type = "button";
    setActionIcon(copy, "copy", "Copy config links", `Copy config links for @${item.channel}`);
    copy.addEventListener("click", () => copyText(
      item.configs.join("\n"),
      actions,
      copy,
      `Config links for @${item.channel}`,
      `Config links for @${item.channel}`,
    ));
    actions.append(copy);
    row.append(actions);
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
