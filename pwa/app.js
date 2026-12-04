const CATALOG_URL = "https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/index.json";
const FILE_BASE = "https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/";
const CATALOG_CACHE_KEY = "recentexportedsubs-pwa-catalog-v1";
const CHANNELS_KEY = "recentexportedsubs-pwa-channels-v1";
const ENDPOINT_KEY = "recentexportedsubs-pwa-endpoint-v1";
const CONFIG_SCHEMES = new Set(["vmess", "vless", "trojan", "ss", "ssr", "socks", "http", "hy2", "hysteria", "hysteria2", "tuic", "wireguard"]);
const LOCALE_KEY = "recentexportedsubs-locale";
const ANDROID_APK_PREFERENCE_KEY = "recentexportedsubs-android-apk-prompt-v1";
const localeSelect = document.querySelector("#language-select");
let persian = {};

function interpolate(template, values = {}) {
  return template.replace(/\{([a-zA-Z0-9_]+)\}/g, (_, key) => String(values[key] ?? ""));
}

function t(template, values = {}) {
  const translated = document.documentElement.lang === "fa" ? (persian[template] || template) : template;
  return interpolate(translated, values);
}

function applyTranslations() {
  document.querySelectorAll("[data-i18n]").forEach((element) => {
    if (!element.dataset.i18nOriginal) element.dataset.i18nOriginal = element.textContent;
    element.textContent = document.documentElement.lang === "fa"
      ? t(element.dataset.i18n)
      : element.dataset.i18nOriginal;
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((element) => {
    element.setAttribute("aria-label", t(element.dataset.i18nAria));
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((element) => {
    element.placeholder = t(element.dataset.i18nPlaceholder);
  });
  document.querySelectorAll("[data-i18n-title]").forEach((element) => {
    element.title = t(element.dataset.i18nTitle);
  });
  document.querySelectorAll("[data-i18n-meta]").forEach((element) => {
    element.setAttribute("content", t(element.dataset.i18nMeta));
  });
}

async function setLocale(locale) {
  const nextLocale = locale === "fa" ? "fa" : "en";
  if (nextLocale === "fa" && !Object.keys(persian).length) {
    try {
      const response = await fetch("./locales/fa.json", { cache: "no-cache" });
      if (!response.ok) throw new Error("Persian locale could not be loaded.");
      persian = await response.json();
    } catch {
      persian = {};
    }
  }
  document.documentElement.lang = nextLocale;
  document.documentElement.dir = nextLocale === "fa" ? "rtl" : "ltr";
  localeSelect.value = nextLocale;
  writeStorage(LOCALE_KEY, nextLocale);
  applyTranslations();
  setActionIcon(refreshButton, "refresh", t("Refresh list"), t("Refresh list"));
  setActionIcon(scanButton, "scan", t("Scan public channels"), t("Scan public channels"));
  setTheme(document.documentElement.dataset.theme || "light");
  if (subscriptionList.childElementCount) loadCatalog();
}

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
const androidApkDialog = document.querySelector("#android-apk-dialog");
const closeAndroidApkButton = document.querySelector("#close-android-apk");
const androidApkActionLink = document.querySelector("#android-apk-action");
const introAndroidApkLink = document.querySelector(".android-download-intro");
const appSplash = document.querySelector("#app-splash");
const appSplashError = document.querySelector("#app-splash-error");
const appSplashRetry = document.querySelector("#app-splash-retry");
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
      ? t("Show full channel name: {name}", { name: button.textContent })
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

setActionIcon(refreshButton, "refresh", t("Refresh list"));
setActionIcon(scanButton, "scan", t("Scan public channels"));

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

function readAndroidApkPreference() {
  const saved = readStorage(ANDROID_APK_PREFERENCE_KEY);
  if (saved) return saved;
  try {
    return sessionStorage.getItem(ANDROID_APK_PREFERENCE_KEY);
  } catch {
    return null;
  }
}

function writeAndroidApkPreference(value) {
  if (writeStorage(ANDROID_APK_PREFERENCE_KEY, value)) return true;
  try {
    sessionStorage.setItem(ANDROID_APK_PREFERENCE_KEY, value);
    return true;
  } catch {
    return false;
  }
}

function isAndroidDevice() {
  const userAgent = navigator.userAgent || "";
  if (/iPhone|iPad|iPod/i.test(userAgent)) return false;
  return /Android/i.test(userAgent)
    || /^Android$/i.test(navigator.userAgentData?.platform || navigator.platform);
}

function setupAndroidApkDownload() {
  if (!isAndroidDevice()) return;

  const downloadLinks = document.querySelectorAll("[data-android-download]");
  downloadLinks.forEach((link) => {
    link.hidden = false;
    link.addEventListener("click", () => {
      writeAndroidApkPreference("downloaded");
    });
  });
  androidApkActionLink.addEventListener("click", () => {
    androidApkDialog.close();
    introAndroidApkLink.hidden = false;
  });

  if (readAndroidApkPreference()) {
    introAndroidApkLink.hidden = false;
    return;
  }

  introAndroidApkLink.hidden = true;
  if (typeof androidApkDialog.showModal !== "function"
    || !writeAndroidApkPreference("shown")) {
    introAndroidApkLink.hidden = false;
    return;
  }
  androidApkDialog.showModal();
  androidApkDialog.addEventListener("cancel", () => {
    introAndroidApkLink.hidden = false;
  });
  androidApkDialog.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    androidApkDialog.close();
    introAndroidApkLink.hidden = false;
  });
  closeAndroidApkButton.addEventListener("click", () => {
    androidApkDialog.close();
    introAndroidApkLink.hidden = false;
  });
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const isDark = theme === "dark";
  themeButton.setAttribute("aria-pressed", String(isDark));
  themeButton.title = isDark ? t("Switch to light theme") : t("Switch to dark theme");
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
  setActionIcon(manual, "clipboard", t("Manual copy"), t("Manual copy {label}", { label }));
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
    setActionIcon(share, "share", t("Send link"), t("Send {label} to another app or person", { label }));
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
        showActionFeedback(share, t("The share sheet closed."), "success");
      } catch (error) {
        const cancelled = error?.name === "AbortError";
        showActionFeedback(
          share,
          cancelled ? t("Sharing was cancelled.") : t("Could not open the share sheet."),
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
    t("Copy failed. {label} is selected below.", { label }) + (canShare ? " " + t("Tap the field for Copy or choose Send link.") : " " + t("Tap the field for Copy.")),
    "error",
  );
}

async function copyText(text, container, trigger, label, title) {
  try {
    await navigator.clipboard.writeText(text);
    removeCopyFallback(container);
    showActionFeedback(trigger, t("{title} copied.", { title }), "success");
  } catch {
    showCopyFallback(container, text, label, title, trigger);
  }
}

function normalizeCatalog(value) {
  if (!value || typeof value !== "object" || !value.groups || typeof value.groups !== "object") {
    throw new Error(t("The GitHub catalog is missing its groups."));
  }
  const groups = Object.entries(value.groups).map(([name, metadata]) => {
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(name)
      || !metadata || metadata.file !== `${name}.txt`
      || !Number.isSafeInteger(metadata.count) || metadata.count < 0) {
      throw new Error(t("The GitHub catalog contains an invalid subscription entry."));
    }
    return { name, count: metadata.count, url: new URL(metadata.file, FILE_BASE).href };
  });
  if (!groups.length) {
    throw new Error(t("The GitHub catalog does not list any subscription files."));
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
  titleButton.setAttribute("aria-label", t("Show full channel name: {name}", { name: group.name }));
  subscriptionNameObserver.observe(info);
  titleButton.addEventListener("click", () => {
    if (titleButton.scrollWidth > titleButton.clientWidth) {
      showActionFeedback(titleButton, group.name);
    }
  });
  title.append(titleButton);
  const count = document.createElement("p");
  count.className = "subscription-count";
  count.textContent = t("{count} configs", { count: group.count });
  info.append(title, count);

  const actions = document.createElement("div");
  actions.className = "subscription-actions";
  const copy = document.createElement("button");
  copy.className = "button button-primary subscription-copy-button";
  copy.type = "button";
  setActionIcon(copy, "copy", t("Copy URL"), t("Copy {name} subscription URL", { name: group.name }));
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
  setActionIcon(preview, "file", t("Preview"), t("Preview {name} subscription file", { name: group.name }));
  preview.addEventListener("click", () => {
    openSubscriptionPreview(group, preview);
  });
  actions.append(copy, preview);
  row.append(info, actions);
  return row;
}

function openSubscriptionPreview(group, trigger) {
  if (typeof previewDialog.showModal !== "function") {
    showActionFeedback(trigger, t("Preview is not supported here. Use Copy URL to add the list to your client."), "error");
    return;
  }

  currentPreviewGroup = group;
  previewTitle.textContent = t("{name} subscription", { name: group.name });
  previewCount.textContent = t("{count} configs", { count: group.count });
  setActionIcon(previewCopyButton, "copy", t("Copy URL"), t("Copy {name} subscription URL", { name: group.name }));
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
    ? t("Last generated {date}", { date: new Intl.DateTimeFormat(document.documentElement.lang === "fa" ? "fa-IR" : undefined, { dateStyle: "medium", timeStyle: "short" }).format(updated) }) + (cached ? " · " + t("saved copy") : "")
    : cached ? t("Showing a saved copy of the last loaded catalog.") : "";
  setMessage(
    catalogMessage,
    cached ? t("GitHub could not be reached. These saved links may be out of date.")
      : t("{count} public subscription files loaded from GitHub.", { count: catalog.groups.length }),
    cached ? "error" : "success",
  );
}

async function loadCatalog() {
  refreshButton.disabled = true;
  catalogSection.setAttribute("aria-busy", "true");
  setMessage(catalogMessage, t("Loading the public catalog from GitHub…"));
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
      throw new Error(t("GitHub returned HTTP {status}.", { status: response.status }));
    }
    const source = await response.json();
    const catalog = normalizeCatalog(source);
    const saved = writeStorage(CATALOG_CACHE_KEY, JSON.stringify(source));
    showCatalog(catalog);
    if (!saved) {
      setMessage(catalogMessage, t("{count} public files loaded. This browser could not save an offline catalog copy.", { count: catalog.groups.length }), "success");
    }
  } catch (error) {
    const reason = error.name === "AbortError"
      ? t("The GitHub catalog request timed out. Check your connection and refresh.")
      : `${error.message} ${t("Check your connection and refresh.")}`;
    const cached = readStorage(CATALOG_CACHE_KEY);
    if (cached) {
      try {
        showCatalog(normalizeCatalog(JSON.parse(cached)), true);
      } catch {
        subscriptionList.replaceChildren();
        catalogUpdated.textContent = "";
        setMessage(catalogMessage, `${reason} ${t("The saved catalog is invalid.")}`, "error");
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
    throw new Error(t("Enter a complete scanner API URL."));
  }
  if (url.protocol !== "https:"
    || url.username || url.password || url.search || url.hash
    || !url.pathname.endsWith("/api/scan-configs")) {
    throw new Error(t("Use an HTTPS scanner URL ending in /api/scan-configs, without a query or credentials."));
  }
  return url.href;
}

function validateScanResults(data) {
  if (!data || !Array.isArray(data.results)) {
    throw new Error(t("The scanner returned no channel results."));
  }
  return data.results.map((item) => {
    if (!item || typeof item.channel !== "string" || typeof item.status !== "string") {
      throw new Error(t("The scanner returned an invalid channel result."));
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
  const parts = [item.status === "OK" ? t("Preview scanned") : item.status];
  if (item.configs.length) parts.push(t("{count} config links", { count: item.configs.length }));
  if (item.detail) parts.push(item.detail);
  if (item.omitted) parts.push(t("Unsupported response entries were left out."));
  detail.textContent = parts.join(" · ");
  content.append(title, detail);
  row.append(content);

  if (item.configs.length) {
    const actions = document.createElement("div");
    actions.className = "result-actions";
    const copy = document.createElement("button");
    copy.className = "button button-secondary result-copy";
    copy.type = "button";
    setActionIcon(copy, "copy", t("Copy config links"), t("Copy config links for @{channel}", { channel: item.channel }));
    copy.addEventListener("click", () => copyText(
      item.configs.join("\n"),
      actions,
      copy,
      t("Config links for @{channel}", { channel: item.channel }),
      t("Config links for @{channel}", { channel: item.channel }),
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
    setMessage(scanMessage, t("Enter at least one public channel."), "error");
    return;
  }
  if (!/^[\x21-\x7e]{32,512}$/.test(token)) {
    setMessage(scanMessage, t("Enter the 32 to 512 character token from your scanner service."), "error");
    return;
  }

  writeStorage(ENDPOINT_KEY, endpoint);
  writeStorage(CHANNELS_KEY, channels);
  scanButton.disabled = true;
  scanResults.setAttribute("aria-busy", "true");
  resultList.replaceChildren();
  setMessage(scanMessage, t("Contacting your scanner. This can take a little while."));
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
      throw new Error(t("Scanner returned an invalid response (HTTP {status}).", { status: response.status }));
    }
    if (!response.ok) {
      throw new Error(typeof data.error === "string" ? data.error : t("Scanner returned HTTP {status}.", { status: response.status }));
    }
    const results = validateScanResults(data);
    resultList.replaceChildren(...results.map(renderResult));
    setMessage(scanMessage, results.length
      ? t("{count} channels scanned. Configs are copied only when you choose.", { count: results.length })
      : t("The scanner returned no channel results."));
  } catch (error) {
    setMessage(
      scanMessage,
      error.name === "AbortError" ? t("The scan timed out. Check the service and try again.")
        : error instanceof TypeError ? t("Could not reach that service. Check the HTTPS URL and its allowed PWA origin.")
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
    setMessage(catalogMessage, t("The page works online, but this browser could not enable offline app-shell support."), "error");
  });
}

localeSelect.addEventListener("change", () => setLocale(localeSelect.value));

async function initializeAppShell() {
  const appStylesheet = document.querySelector("#app-stylesheet");
  if (!appStylesheet.sheet || !appStylesheet.sheet.cssRules.length) {
    throw new Error("The app stylesheet could not be loaded.");
  }

  await setLocale(readStorage(LOCALE_KEY) || "en");
  await Promise.all([
    document.fonts.ready,
    appSplash.querySelector("img").decode(),
  ]);
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    await new Promise((resolve) => setTimeout(resolve, 640));
  }

  document.documentElement.removeAttribute("data-app-loading");
  appSplash.classList.add("is-leaving");
  if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
    await new Promise((resolve) => setTimeout(resolve, 220));
  }
  appSplash.remove();
  setupAndroidApkDownload();
}

initializeAppShell().catch((error) => {
  appSplashError.hidden = false;
  appSplashRetry.hidden = false;
  console.error("The PWA could not finish starting.", error);
});
loadCatalog();
