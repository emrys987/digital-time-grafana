import { classifyDomain, extractSafeDomain } from './domain_rules.mjs';

const DEFAULT_API_URL = 'http://127.0.0.1:8092';
const FLUSH_ALARM = 'digital-time-flush';
const MIN_SESSION_MS = 3000;

let activeSession = null;
let idleState = 'active';
let windowFocused = true;

async function readSettings() {
  const stored = await chrome.storage.local.get({
    ingestUrl: DEFAULT_API_URL,
    ingestToken: '',
    allowListOnly: true,
    customAllowList: [],
    pendingSessions: [],
  });
  return stored;
}

async function closeActiveSession(nowIso = new Date().toISOString()) {
  if (!activeSession) return;
  const current = activeSession;
  activeSession = null;
  const elapsed = Date.parse(nowIso) - Date.parse(current.start);
  if (!Number.isFinite(elapsed) || elapsed < MIN_SESSION_MS) {
    return;
  }
  const { pendingSessions } = await readSettings();
  const next = [...pendingSessions, { ...current, end: nowIso }].slice(-400);
  await chrome.storage.local.set({ pendingSessions: next });
}

async function syncActiveTab() {
  const nowIso = new Date().toISOString();
  if (idleState !== 'active' || !windowFocused) {
    await closeActiveSession(nowIso);
    return;
  }
  const tabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  const tab = tabs[0];
  const bare = tab?.url ? extractSafeDomain(tab.url) : null;
  const settings = await readSettings();
  const matched = bare
    ? classifyDomain(bare, {
        allowListOnly: settings.allowListOnly,
        customAllowList: settings.customAllowList,
      })
    : null;

  if (!matched) {
    await closeActiveSession(nowIso);
    return;
  }
  if (activeSession && activeSession.domain === matched.domain) {
    return;
  }
  await closeActiveSession(nowIso);
  activeSession = {
    domain: matched.domain,
    category: matched.category,
    browser: 'Chromium',
    start: nowIso,
  };
}

async function flushPending() {
  await syncActiveTab();
  const { ingestUrl, ingestToken, pendingSessions } = await readSettings();
  if (!ingestToken || !pendingSessions.length) {
    return;
  }
  try {
    const response = await fetch(`${ingestUrl.replace(/\/+$/, '')}/v1/browser-focus`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${ingestToken}`,
      },
      body: JSON.stringify({ sessions: pendingSessions }),
    });
    if (response.ok) {
      await chrome.storage.local.set({
        pendingSessions: [],
        lastSyncStatus: `Synced ${pendingSessions.length} session(s) at ${new Date().toLocaleTimeString()}`,
      });
    } else {
      await chrome.storage.local.set({ lastSyncStatus: `Ingest API returned HTTP ${response.status}` });
    }
  } catch {
    await chrome.storage.local.set({ lastSyncStatus: 'Local ingest-api unreachable (run docker compose up -d)' });
  }
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.idle.setDetectionInterval(120);
  chrome.alarms.create(FLUSH_ALARM, { periodInMinutes: 1 });
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === FLUSH_ALARM) {
    void flushPending();
  }
});

chrome.tabs.onActivated.addListener(() => void syncActiveTab());
chrome.tabs.onUpdated.addListener((_tabId, changeInfo, tab) => {
  if (tab.active && changeInfo.url) {
    void syncActiveTab();
  }
});
chrome.windows.onFocusChanged.addListener((windowId) => {
  windowFocused = windowId !== chrome.windows.WINDOW_ID_NONE;
  void syncActiveTab();
});
chrome.idle.onStateChanged.addListener((newState) => {
  idleState = newState;
  void syncActiveTab();
});
chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg?.type === 'FLUSH_NOW') {
    flushPending().then(() => sendResponse({ ok: true }));
    return true;
  }
  return false;
});
