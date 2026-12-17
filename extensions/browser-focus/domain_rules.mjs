const DOMAIN_CATEGORIES = new Map([
  ['github.com', 'development'],
  ['gitlab.com', 'development'],
  ['stackoverflow.com', 'development'],
  ['developer.mozilla.org', 'development'],
  ['docs.python.org', 'development'],
  ['grafana.com', 'development'],
  ['moodle.bogazici.edu.tr', 'education'],
  ['bogazici.edu.tr', 'education'],
  ['boun.edu.tr', 'education'],
  ['scholar.google.com', 'education'],
  ['arxiv.org', 'education'],
  ['coursera.org', 'education'],
  ['edx.org', 'education'],
  ['chatgpt.com', 'productivity'],
  ['claude.ai', 'productivity'],
  ['gemini.google.com', 'productivity'],
  ['openrouter.ai', 'productivity'],
  ['manus.im', 'productivity'],
  ['notion.so', 'productivity'],
  ['docs.google.com', 'productivity'],
  ['drive.google.com', 'productivity'],
  ['calendar.google.com', 'productivity'],
  ['mail.google.com', 'communication'],
  ['web.whatsapp.com', 'communication'],
  ['discord.com', 'communication'],
  ['slack.com', 'communication'],
  ['youtube.com', 'entertainment'],
  ['music.youtube.com', 'entertainment'],
  ['open.spotify.com', 'entertainment'],
  ['netflix.com', 'entertainment'],
  ['twitch.tv', 'entertainment'],
  ['x.com', 'social_media'],
  ['twitter.com', 'social_media'],
  ['instagram.com', 'social_media'],
  ['reddit.com', 'social_media'],
  ['linkedin.com', 'social_media'],
]);

const IPV4_RE = /^\d{1,3}(?:\.\d{1,3}){3}$/;
const BARE_DOMAIN_RE = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;

/**
 * Extract only the public bare hostname from an http/https URL.
 * Drops protocol, credentials, port, path, query string, and hash fragment.
 */
export function extractSafeDomain(rawUrl) {
  if (typeof rawUrl !== 'string' || !rawUrl.trim()) {
    return null;
  }
  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch {
    return null;
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return null;
  }
  let host = parsed.hostname.toLowerCase().replace(/\.$/, '');
  if (host.startsWith('www.')) {
    host = host.slice(4);
  }
  if (!host || host === 'localhost' || host.endsWith('.local') || IPV4_RE.test(host) || host.includes(':')) {
    return null;
  }
  if (!BARE_DOMAIN_RE.test(host)) {
    return null;
  }
  return host;
}

export function classifyDomain(domain, { allowListOnly = true, customAllowList = [] } = {}) {
  const clean = typeof domain === 'string' ? domain.toLowerCase().trim() : '';
  if (!clean || !BARE_DOMAIN_RE.test(clean)) {
    return null;
  }
  for (const [suffix, category] of DOMAIN_CATEGORIES.entries()) {
    if (clean === suffix || clean.endsWith(`.${suffix}`)) {
      return { domain: clean, category };
    }
  }
  for (const entry of customAllowList) {
    const normalized = String(entry || '').toLowerCase().trim().replace(/^www\./, '');
    if (normalized && (clean === normalized || clean.endsWith(`.${normalized}`))) {
      return { domain: clean, category: 'uncategorized' };
    }
  }
  if (allowListOnly) {
    return null;
  }
  return { domain: clean, category: 'uncategorized' };
}
