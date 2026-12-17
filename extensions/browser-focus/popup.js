const tokenInput = document.getElementById('token');
const customInput = document.getElementById('custom');
const allowOnlyInput = document.getElementById('allowOnly');
const statusBox = document.getElementById('status');

async function load() {
  const stored = await chrome.storage.local.get({
    ingestToken: '',
    allowListOnly: true,
    customAllowList: [],
    lastSyncStatus: 'Henüz gönderim yapılmadı.',
    pendingSessions: [],
  });
  if (stored.ingestToken) {
    tokenInput.placeholder = 'Anahtar kayıtlı (değiştirmek için yaz)';
  }
  customInput.value = (stored.customAllowList || []).join(', ');
  allowOnlyInput.checked = Boolean(stored.allowListOnly);
  statusBox.textContent = `${stored.lastSyncStatus} · Bekleyen: ${stored.pendingSessions.length}`;
}

document.getElementById('save').addEventListener('click', async () => {
  const updates = {
    allowListOnly: allowOnlyInput.checked,
    customAllowList: customInput.value
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean),
  };
  if (tokenInput.value.trim()) {
    updates.ingestToken = tokenInput.value.trim();
    tokenInput.value = '';
  }
  await chrome.storage.local.set(updates);
  await load();
});

document.getElementById('flush').addEventListener('click', () => {
  chrome.runtime.sendMessage({ type: 'FLUSH_NOW' }, () => void load());
});

void load();
