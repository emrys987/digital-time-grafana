import React from 'react';
import { groundingCheck, offlineSummary, type Fact, type Grounding } from './insights';

const KEY_STORE = 'digital-time-panel.anthropic-key';
const MODEL = 'claude-opus-5-5';
const NEON = '#E3F23A';
const INK = '#1E2324';

const SYSTEM = [
  'Sen kişisel dijital zaman panelinde haftalık özet yazıyorsun.',
  'Yalnızca verilen olgulardaki sayıları kullan; yeni sayı, yüzde veya tarih uydurma, hesap yapma.',
  'p ≥ 0,05 olan ilişkileri "belirgin değil" diye an; hiçbir ilişkiyi neden-sonuç gibi yazma.',
  'Mac uykusu gerçek uyku değildir, bunu unutma.',
  'Türkçe, en fazla 4 kısa cümle yaz; sonunda olgulara dayanan tek bir küçük deney öner.',
].join(' ');

function readKey(): string {
  try {
    return window.localStorage.getItem(KEY_STORE) ?? '';
  } catch {
    return '';
  }
}

const BASE_STORE = 'digital-time-panel.anthropic-base';

function apiBase(): string {
  try {
    return (window.localStorage.getItem(BASE_STORE) || 'https://api.anthropic.com').replace(/\/+$/, '');
  } catch {
    return 'https://api.anthropic.com';
  }
}

function describeStatus(status: number): string {
  if (status === 401) return 'API anahtarı geçersiz.';
  if (status === 403) return 'Bu anahtarın bu modele izni yok.';
  if (status === 429) return 'Hız sınırına takıldı; biraz sonra dene.';
  return `Claude API hatası (${status}).`;
}

/** Direct browser call to the Messages API; the key never leaves this browser except to api.anthropic.com. */
async function askClaude(key: string, facts: Fact[]): Promise<{ text: string; refused: boolean }> {
  const response = await fetch(`${apiBase()}/v1/messages`, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      'x-api-key': key,
      'anthropic-version': '2023-06-01',
      'anthropic-dangerous-direct-browser-access': 'true',
    },
    body: JSON.stringify({
      model: MODEL,
      max_tokens: 1000,
      system: SYSTEM,
      messages: [{ role: 'user', content: `Olgular:\n${facts.map((f) => `- ${f.text}`).join('\n')}` }],
    }),
  });
  if (!response.ok) {
    throw new Error(describeStatus(response.status));
  }
  const body = (await response.json()) as { stop_reason?: string; content?: Array<{ type: string; text?: string }> };
  const text = (body.content ?? [])
    .map((block) => (block.type === 'text' ? block.text ?? '' : ''))
    .join('')
    .trim();
  return { text, refused: body.stop_reason === 'refusal' };
}

type State =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'done'; text: string; grounding: Grounding; ai: boolean }
  | { kind: 'error'; text: string };

/** Weekly summary: statistics come from the panel; Claude only words them, and every number it writes is checked. */
export const AiSummary: React.FC<{ facts: Fact[]; wide: boolean }> = ({ facts, wide }) => {
  const [key, setKey] = React.useState(readKey);
  const [draft, setDraft] = React.useState('');
  const [state, setState] = React.useState<State>({ kind: 'idle' });

  const saveKey = () => {
    const value = draft.trim();
    try {
      if (value) window.localStorage.setItem(KEY_STORE, value);
      else window.localStorage.removeItem(KEY_STORE);
    } catch {
      /* storage blocked: keep it for this page only */
    }
    setKey(value);
    setDraft('');
  };

  const offline = () => {
    const text = offlineSummary(facts);
    setState({ kind: 'done', text, grounding: groundingCheck(text, facts), ai: false });
  };

  const ask = async () => {
    if (!key) return offline();
    setState({ kind: 'loading' });
    try {
      const { text, refused } = await askClaude(key, facts);
      if (refused || text === '') {
        setState({ kind: 'error', text: 'Model bu isteği yanıtlamadı; çevrimdışı özeti kullan.' });
        return;
      }
      setState({ kind: 'done', text, grounding: groundingCheck(text, facts), ai: true });
    } catch (error) {
      setState({ kind: 'error', text: error instanceof TypeError ? 'Claude API’ye bağlanılamadı (ağ?).' : error instanceof Error ? error.message : 'Özet alınamadı.' });
    }
  };

  const button = (label: string, onClick: () => void, primary = false) => (
    <button
      type="button"
      onClick={onClick}
      className="dtp-label"
      style={{ all: 'unset', cursor: 'pointer', fontSize: 11, padding: '8px 12px', background: primary ? NEON : 'transparent', color: primary ? INK : '#F4F4F0', boxShadow: primary ? 'none' : 'inset 0 0 0 1px #5E6A6C' }}
    >
      {label}
    </button>
  );

  return (
    <section className="dtp-tile" data-testid="dtp-ai" style={{ gridColumn: '1 / -1', background: INK, color: '#F4F4F0', gap: 14, padding: wide ? '18px 20px' : '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <div className="dtp-label" style={{ fontSize: 11, color: NEON }}>Haftalık özet · önce istatistik</div>
          <div style={{ fontSize: wide ? 30 : 24, fontWeight: 500, letterSpacing: '-.02em', marginTop: 2 }}>Bu hafta ne oldu?</div>
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {button(state.kind === 'loading' ? 'Yazılıyor…' : key ? 'Claude ile özetle' : 'Özetle', () => void ask(), true)}
          {key && button('Çevrimdışı özet', offline)}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: `repeat(auto-fill, minmax(${wide ? 260 : 200}px, 1fr))`, gap: 6 }}>
        {facts.length === 0 ? (
          <div className="dtp-note" style={{ color: '#B9C0BF' }}>Bu aralıkta istatistik çıkaracak kadar veri yok.</div>
        ) : (
          facts.map((fact) => (
            <div key={fact.id} className="dtp-note" style={{ boxShadow: 'inset 0 0 0 1px #3E4A4C', padding: '10px 12px', color: '#E6E8E6' }}>
              {fact.text}
            </div>
          ))
        )}
      </div>

      {state.kind === 'done' && (
        <div style={{ display: 'grid', gridTemplateColumns: wide ? 'minmax(0,1fr) 180px' : '1fr', gap: 6 }}>
          <p style={{ margin: 0, fontSize: wide ? 18 : 15, lineHeight: 1.45, fontWeight: 300, background: '#2A3133', padding: '14px 16px' }}>{state.text}</p>
          <div
            data-testid="dtp-grounding"
            style={{ background: state.grounding.unmatched.length === 0 ? NEON : '#F2B8B8', color: INK, padding: '12px 14px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
          >
            <span className="dtp-label" style={{ fontSize: 10 }}>{state.ai ? 'Claude · sayı kontrolü' : 'Çevrimdışı'}</span>
            <span className="dtp-num" style={{ fontSize: 30, fontWeight: 300 }}>{`${state.grounding.matched}/${state.grounding.checked}`}</span>
            <span className="dtp-label" style={{ fontSize: 10 }}>
              {state.grounding.unmatched.length === 0 ? 'sayı veriyle doğrulandı' : `doğrulanmayan: ${state.grounding.unmatched.join(', ')}`}
            </span>
          </div>
        </div>
      )}
      {state.kind === 'error' && <div className="dtp-label" style={{ fontSize: 11, color: '#F2B8B8' }}>{state.text}</div>}

      <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
        <input
          type="password"
          value={draft}
          onChange={(event) => setDraft(event.currentTarget.value)}
          placeholder={key ? 'Anahtar kayıtlı · değiştirmek için yenisini yaz' : 'Anthropic API anahtarı (yalnız bu tarayıcıda saklanır)'}
          aria-label="Anthropic API anahtarı"
          style={{ flex: '1 1 260px', background: 'transparent', color: '#F4F4F0', border: 'none', boxShadow: 'inset 0 0 0 1px #5E6A6C', padding: '8px 10px', fontSize: 12 }}
        />
        {button(draft.trim() ? 'Kaydet' : key ? 'Anahtarı sil' : 'Kaydet', saveKey)}
        <span className="dtp-label" style={{ fontSize: 10, color: '#8D9695' }}>Claude’a yalnızca yukarıdaki olgu metinleri gider</span>
      </div>
    </section>
  );
};
