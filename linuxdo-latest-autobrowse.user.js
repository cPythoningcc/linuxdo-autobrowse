// ==UserScript==
// @name         Linux.do Latest Gentle Browser
// @namespace    local.codex.linuxdo
// @version      0.2.0
// @description  Browse linux.do/latest topics at a slow, limited, user-controlled pace.
// @match        https://linux.do/*
// @include      https://linux.do/*
// @run-at       document-idle
// @noframes
// @grant        none
// ==/UserScript==

(() => {
  "use strict";

  const STORAGE_KEY = "linuxdo_latest_gentle_browser_v1";
  const DEFAULTS = {
    running: false,
    latestUrl: "https://linux.do/",
    maxVisits: 8,
    minStaySec: 20,
    maxStaySec: 45,
    visited: [],
    status: "Ready",
  };

  const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));
  const clamp = (value, min, max) => Math.max(min, Math.min(max, value));
  const randomInt = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min;

  function safeLocalStorage() {
    try {
      const testKey = `${STORAGE_KEY}_test`;
      window.localStorage.setItem(testKey, "1");
      window.localStorage.removeItem(testKey);
      return window.localStorage;
    } catch {
      return null;
    }
  }

  function readState() {
    const storage = safeLocalStorage();
    if (!storage) {
      return { ...DEFAULTS };
    }

    try {
      return { ...DEFAULTS, ...JSON.parse(storage.getItem(STORAGE_KEY) || "{}") };
    } catch {
      return { ...DEFAULTS };
    }
  }

  function writeState(nextState) {
    const storage = safeLocalStorage();
    if (!storage) {
      return;
    }
    storage.setItem(STORAGE_KEY, JSON.stringify({ ...readState(), ...nextState }));
  }

  function isLatestPage() {
    const path = window.location.pathname.replace(/\/+$/, "") || "/";
    return path === "/" || path === "/latest";
  }

  function isTopicPage() {
    return window.location.pathname.startsWith("/t/");
  }

  function topicKey(href) {
    const url = new URL(href, window.location.href);
    const parts = url.pathname.split("/").filter(Boolean);
    const topicIndex = parts.indexOf("t");
    const id = topicIndex >= 0 ? parts[topicIndex + 2] || parts[topicIndex + 1] : "";
    return /^\d+$/.test(id) ? `topic:${id}` : `${url.origin}${url.pathname}`;
  }

  function collectTopicLinks() {
    const selectors = [
      "a.title.raw-link.raw-topic-link[href*='/t/']",
      "a.raw-topic-link[href*='/t/']",
      "tr.topic-list-item a[href*='/t/']",
      "a[href^='/t/']",
      "a[href*='linux.do/t/']",
    ];
    const seen = new Set();
    const links = [];

    for (const selector of selectors) {
      for (const element of document.querySelectorAll(selector)) {
        const url = new URL(element.href, window.location.href);
        if (url.origin !== window.location.origin || !url.pathname.startsWith("/t/")) {
          continue;
        }

        url.hash = "";
        const key = topicKey(url.href);
        const title = element.textContent.trim().replace(/\s+/g, " ");
        if (seen.has(key) || title.length < 2 || /^\d+(\.\d+)?k?$/i.test(title)) {
          continue;
        }

        seen.add(key);
        links.push({ element, key, title, url: url.href });
      }
    }

    return links;
  }

  function panelText(state) {
    const visited = Array.isArray(state.visited) ? state.visited.length : 0;
    return `${state.running ? "Running" : "Paused"} | ${visited}/${state.maxVisits} | ${state.status}`;
  }

  function updateStatus(status) {
    if (status) {
      writeState({ status });
    }
    const statusNode = document.getElementById("ldb-status");
    if (statusNode) {
      statusNode.textContent = panelText(readState());
    }
  }

  function stop(status) {
    writeState({ running: false, status });
    updateStatus();
  }

  function renderPanel() {
    document.getElementById("linuxdo-tampermonkey-diagnostic-badge")?.remove();
    document.getElementById("linuxdo-gentle-browser-panel")?.remove();

    const state = readState();
    const panel = document.createElement("div");
    panel.id = "linuxdo-gentle-browser-panel";
    panel.innerHTML = `
      <div class="ldb-title">Linux.do Gentle Browser</div>
      <div class="ldb-row">
        <label>Visits <input id="ldb-max" type="number" min="1" max="50" value="${state.maxVisits}"></label>
        <label>Stay <input id="ldb-min" type="number" min="5" max="600" value="${state.minStaySec}">-<input id="ldb-max-stay" type="number" min="5" max="600" value="${state.maxStaySec}">s</label>
      </div>
      <div id="ldb-status" class="ldb-status">${panelText(state)}</div>
      <div class="ldb-actions">
        <button id="ldb-start" type="button">Start</button>
        <button id="ldb-stop" type="button">Stop</button>
        <button id="ldb-reset" type="button">Reset</button>
      </div>
    `;

    if (!document.getElementById("linuxdo-gentle-browser-style")) {
      const style = document.createElement("style");
      style.id = "linuxdo-gentle-browser-style";
      style.textContent = `
        #linuxdo-gentle-browser-panel {
          position: fixed !important;
          right: 18px !important;
          bottom: 18px !important;
          z-index: 2147483647 !important;
          width: 300px !important;
          padding: 14px !important;
          color: #ffffff !important;
          background: #111827 !important;
          border: 3px solid #facc15 !important;
          border-radius: 8px !important;
          box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45) !important;
          font: 14px/1.4 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
        }
        #linuxdo-gentle-browser-panel .ldb-title {
          margin-bottom: 8px !important;
          color: #facc15 !important;
          font-size: 16px !important;
          font-weight: 800 !important;
        }
        #linuxdo-gentle-browser-panel .ldb-row {
          display: grid !important;
          grid-template-columns: 1fr !important;
          gap: 7px !important;
          margin-bottom: 9px !important;
        }
        #linuxdo-gentle-browser-panel label {
          display: flex !important;
          align-items: center !important;
          gap: 6px !important;
          justify-content: space-between !important;
          color: #ffffff !important;
        }
        #linuxdo-gentle-browser-panel input {
          width: 58px !important;
          padding: 4px 6px !important;
          color: #111827 !important;
          background: #ffffff !important;
          border: 1px solid #d1d5db !important;
          border-radius: 4px !important;
        }
        #linuxdo-gentle-browser-panel .ldb-status {
          min-height: 18px !important;
          margin: 9px 0 !important;
          color: #bbf7d0 !important;
          word-break: break-word !important;
        }
        #linuxdo-gentle-browser-panel .ldb-actions {
          display: flex !important;
          gap: 8px !important;
        }
        #linuxdo-gentle-browser-panel button {
          flex: 1 !important;
          min-width: 0 !important;
          padding: 7px 9px !important;
          color: #111827 !important;
          background: #facc15 !important;
          border: 0 !important;
          border-radius: 6px !important;
          cursor: pointer !important;
          font-weight: 800 !important;
        }
        #linuxdo-gentle-browser-panel button:hover {
          background: #fde047 !important;
        }
        .linuxdo-gentle-browser-target {
          outline: 4px solid #facc15 !important;
          outline-offset: 4px !important;
          border-radius: 6px !important;
        }
      `;
      document.head.appendChild(style);
    }

    document.body.appendChild(panel);

    panel.querySelector("#ldb-start").addEventListener("click", () => {
      const maxVisits = clamp(Number(panel.querySelector("#ldb-max").value) || DEFAULTS.maxVisits, 1, 50);
      const minStaySec = clamp(Number(panel.querySelector("#ldb-min").value) || DEFAULTS.minStaySec, 5, 600);
      const maxStaySec = clamp(Number(panel.querySelector("#ldb-max-stay").value) || DEFAULTS.maxStaySec, minStaySec, 600);

      writeState({
        running: true,
        latestUrl: isLatestPage() ? window.location.href : DEFAULTS.latestUrl,
        maxVisits,
        minStaySec,
        maxStaySec,
        visited: [],
        status: "Starting",
      });
      updateStatus();
      window.setTimeout(() => {
        if (isLatestPage()) {
          visitNextFromLatest();
        } else {
          window.location.href = readState().latestUrl;
        }
      }, randomInt(700, 1600));
    });

    panel.querySelector("#ldb-stop").addEventListener("click", () => stop("Stopped by user"));
    panel.querySelector("#ldb-reset").addEventListener("click", () => {
      writeState({ ...DEFAULTS, visited: [], status: "Reset" });
      updateStatus();
    });
  }

  async function visitNextFromLatest() {
    let state = readState();
    if (!state.running || !isLatestPage()) {
      return;
    }

    const visited = new Set(state.visited || []);
    if (visited.size >= state.maxVisits) {
      stop("Visit limit reached");
      return;
    }

    let candidates = collectTopicLinks().filter((link) => !visited.has(link.key));
    if (candidates.length === 0) {
      updateStatus("Looking for more topics");
      window.scrollBy({ top: randomInt(500, 1000), behavior: "smooth" });
      await sleep(randomInt(1500, 2600));
      candidates = collectTopicLinks().filter((link) => !visited.has(link.key));
    }

    if (candidates.length === 0) {
      stop("No unvisited topic links found");
      return;
    }

    const target = candidates[0];
    writeState({
      lastTargetKey: target.key,
      lastTargetUrl: target.url,
      status: `Opening: ${target.title.slice(0, 80)}`,
    });
    updateStatus();

    target.element.classList.add("linuxdo-gentle-browser-target");
    target.element.scrollIntoView({ block: "center", behavior: "smooth" });
    await sleep(randomInt(1000, 2400));

    if (!readState().running) {
      return;
    }
    target.element.click();
    window.setTimeout(() => {
      if (isTopicPage() && readState().running) {
        browseTopicThenReturn();
      }
    }, randomInt(1600, 3200));
  }

  async function browseTopicThenReturn() {
    let state = readState();
    if (!state.running || !isTopicPage()) {
      return;
    }

    const key = topicKey(window.location.href);
    const targetKey = state.lastTargetKey || key;
    const targetUrl = state.lastTargetUrl || window.location.href;
    const stayMs = randomInt(state.minStaySec, state.maxStaySec) * 1000;
    const startedAt = Date.now();

    updateStatus(`Reading for about ${Math.round(stayMs / 1000)}s`);
    await sleep(randomInt(900, 1800));

    while (Date.now() - startedAt < stayMs) {
      state = readState();
      if (!state.running) {
        return;
      }

      const direction = Math.random() < 0.85 ? 1 : -1;
      window.scrollBy({ top: randomInt(180, 720) * direction, behavior: "smooth" });
      await sleep(randomInt(2500, 6500));
    }

    state = readState();
    const visited = new Set(state.visited || []);
    visited.add(key);
    visited.add(targetKey);
    visited.add(topicKey(targetUrl));

    writeState({
      visited: Array.from(visited),
      status: visited.size >= state.maxVisits ? "Visit limit reached" : "Returning to latest",
      running: visited.size < state.maxVisits,
    });
    updateStatus();

    await sleep(randomInt(1000, 2200));
    window.location.href = state.latestUrl || DEFAULTS.latestUrl;
  }

  function init() {
    if (!isLatestPage() && !isTopicPage()) {
      return;
    }

    renderPanel();
    const state = readState();
    if (!state.running) {
      return;
    }

    window.setTimeout(() => {
      if (isLatestPage()) {
        visitNextFromLatest();
      } else if (isTopicPage()) {
        browseTopicThenReturn();
      }
    }, randomInt(900, 2000));
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
