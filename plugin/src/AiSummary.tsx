import React from 'react';
import {
  buildAiRequest,
  DEFAULT_MODELS,
  detectProviderFromKey,
  parseAiReply,
  PROVIDER_LABELS,
  type AiProviderKind,
} from './aiProvider';
import { groundingCheck, offlineSummary, type Fact, type Grounding } from './insights';

const KEY_STORE = 'digital-time-panel.anthropic-key';
const PROVIDER_STORE = 'digital-time-panel.ai-provider';
const MODEL_STORE = 'digital-time-panel.ai-model';
const BASE_STORE = 'digital-time-panel.anthropic-base';
const NEON = '#E3F23A';
const INK = '#1E2324';

const SYSTEM = [
  'Sen kişisel dijital zaman panelinde haftalık özet yazıyorsun.',
  'Yalnızca verilen olgulardaki sayıları kullan; yeni sayı, yüzde veya tarih uydurma, hesap yapma.',
  'p ≥ 0,05 olan ilişkileri "belirgin değil" diye an; hiçbir ilişkiyi neden-sonuç gibi yazma.',
  'Mac uykusu gerçek uyku değildir, bunu unutma.',
  'Türkçe, en fazla 4 kısa cümle yaz; sonunda olgulara dayanan tek bir küçük deney öner.',
].join(' ');

function readStorage(name: string): string {
  try {
    return window.localStorage.getItem(name) ?? '';
  } catch {
    return '';
  }
}

function isProvider(value: string): value is AiProviderKind {
  return value === 'gemini' || value === 'openai' || value === 'anthropic' || value === 'openrouter';
}

function readProvider(): AiProviderKind {
  const stored = readStorage(PROVIDER_STORE);
  if (isProvider(stored)) {
    return stored;
  }
  return detectProviderFromKey(readStorage(KEY_STORE), 'gemini');
}

function shortProviderName(provider: AiProviderKind): string {
  if (provider === 'gemini') return 'Gemini';
  if (provider === 'openai') return 'ChatGPT';
  if (provider === 'openrouter') return 'OpenRouter';
  return 'Claude';
}

function describeStatus(provider: AiProviderKind, status: number): string {
  const label = shortProviderName(provider);
  if (status === 401) return `${label} API anahtarı geçersiz.`;
  if (status === 403) return 'Bu anahtarın seçili modele izni yok.';
  if (status === 404) return 'Seçili model adı bulunamadı; model kutusunu kontrol et.';
  if (status === 429) return 'Hız sınırına takıldı; biraz sonra dene.';
  return `${label} API hatası (${status}).`;
}

async function askModel(
  provider: AiProviderKind,
  key: string,
  model: string,
  facts: Fact[],
): Promise<{ text: string; refused: boolean }> {
  const baseOverride = provider === 'anthropic' ? readStorage(BASE_STORE) : '';
  const { url, init } = buildAiRequest(provider, key, model, SYSTEM, facts, baseOverride);
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(describeStatus(provider, response.status));
  }
  const body = (await response.json()) as unknown;
  return parseAiReply(provider, body);
}

type State =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'done'; text: string; grounding: Grounding; ai: boolean; providerLabel: string }
  | { kind: 'error'; text: string };

export const AiSummary: React.FC<{ facts: Fact[]; wide: boolean }> = ({ facts, wide }) => {
  const [provider, setProvider] = React.useState<AiProviderKind>(readProvider);
  const [key, setKey] = React.useState(() => readStorage(KEY_STORE));
  const [model, setModel] = React.useState(() => readStorage(MODEL_STORE) || DEFAULT_MODELS[readProvider()]);
  const [draft, setDraft] = React.useState('');
  const [state, setState] = React.useState<State>({ kind: 'idle' });

  const changeProvider = (next: AiProviderKind) => {
    setProvider(next);
    const nextModel = !model || model === DEFAULT_MODELS[provider] ? DEFAULT_MODELS[next] : model;
    setModel(nextModel);
    try {
      window.localStorage.setItem(PROVIDER_STORE, next);
      window.localStorage.setItem(MODEL_STORE, nextModel);
    } catch {
      /* storage blocked */
    }
  };

  const changeModel = (nextModel: string) => {
    setModel(nextModel);
    try {
      window.localStorage.setItem(MODEL_STORE, nextModel);
    } catch {
      /* storage blocked */
    }
  };

  const saveKey = () => {
    const value = draft.trim();
    const detected = value ? detectProviderFromKey(value, provider) : provider;
    const nextModel = detected !== provider ? DEFAULT_MODELS[detected] : model;
    try {
      if (value) {
        window.localStorage.setItem(KEY_STORE, value);
        window.localStorage.setItem(PROVIDER_STORE, detected);
        window.localStorage.setItem(MODEL_STORE, nextModel);
      } else {
        window.localStorage.removeItem(KEY_STORE);
      }
    } catch {
      /* storage blocked */
    }
    setProvider(detected);
    setModel(nextModel);
    setKey(value);
    setDraft('');
  };

  const offline = () => {
    const text = offlineSummary(facts);
    setState({ kind: 'done', text, grounding: groundingCheck(text, facts), ai: false, providerLabel: 'Çevrimdışı' });
  };

  const ask = async () => {
    if (!key) return offline();
    setState({ kind: 'loading' });
    const label = shortProviderName(provider);
    try {
      const { text, refused } = await askModel(provider, key, model, facts);
      if (refused || text === '') {
        setState({ kind: 'error', text: 'Model bu isteği yanıtlamadı; çevrimdışı özeti kullan.' });
        return;
      }
      setState({
        kind: 'done',
        text,
        grounding: groundingCheck(text, facts),
        ai: true,
        providerLabel: `${label} · sayı kontrolü`,
      });
    } catch (error) {
      setState({
        kind: 'error',
        text:
          error instanceof TypeError
            ? `${label} API’ye bağlanılamadı (ağ?).`
            : error instanceof Error
              ? error.message
              : 'Özet alınamadı.',
      });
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

  const actionLabel =
    state.kind === 'loading'
      ? 'Yazılıyor…'
      : key
        ? `${shortProviderName(provider)} ile özetle`
        : 'Özetle';

  return (
    <section className="dtp-tile" data-testid="dtp-ai" style={{ gridColumn: '1 / -1', background: INK, color: '#F4F4F0', gap: 14, padding: wide ? '18px 20px' : '16px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <div className="dtp-label" style={{ fontSize: 11, color: NEON }}>Haftalık özet · önce istatistik</div>
          <div style={{ fontSize: wide ? 30 : 24, fontWeight: 500, letterSpacing: '-.02em', marginTop: 2 }}>Bu hafta ne oldu?</div>
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {button(actionLabel, () => void ask(), true)}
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
            <span className="dtp-label" style={{ fontSize: 10 }}>{state.providerLabel}</span>
            <span className="dtp-num" style={{ fontSize: 30, fontWeight: 300 }}>{`${state.grounding.matched}/${state.grounding.checked}`}</span>
            <span className="dtp-label" style={{ fontSize: 10 }}>
              {state.grounding.unmatched.length === 0 ? 'sayı veriyle doğrulandı' : `doğrulanmayan: ${state.grounding.unmatched.join(', ')}`}
            </span>
          </div>
        </div>
      )}
      {state.kind === 'error' && <div className="dtp-label" style={{ fontSize: 11, color: '#F2B8B8' }}>{state.text}</div>}

      <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
        <select
          aria-label="AI sağlayıcısı"
          value={provider}
          onChange={(event) => changeProvider(event.currentTarget.value as AiProviderKind)}
          style={{ background: '#2A3133', color: '#F4F4F0', border: 'none', boxShadow: 'inset 0 0 0 1px #5E6A6C', padding: '8px 10px', fontSize: 12 }}
        >
          {(Object.keys(PROVIDER_LABELS) as AiProviderKind[]).map((kind) => (
            <option key={kind} value={kind}>{PROVIDER_LABELS[kind]}</option>
          ))}
        </select>
        <input
          type="text"
          value={model}
          onChange={(event) => changeModel(event.currentTarget.value)}
          placeholder={DEFAULT_MODELS[provider]}
          aria-label="AI model adı"
          style={{ flex: '0 1 200px', background: 'transparent', color: '#F4F4F0', border: 'none', boxShadow: 'inset 0 0 0 1px #5E6A6C', padding: '8px 10px', fontSize: 12 }}
        />
        <input
          type="password"
          value={draft}
          onChange={(event) => setDraft(event.currentTarget.value)}
          placeholder={key ? 'Anahtar kayıtlı · değiştirmek için yenisini yaz' : 'Gemini / ChatGPT / Claude / OpenRouter anahtarı (yalnız bu tarayıcıda)'}
          aria-label="API anahtarı"
          style={{ flex: '1 1 240px', background: 'transparent', color: '#F4F4F0', border: 'none', boxShadow: 'inset 0 0 0 1px #5E6A6C', padding: '8px 10px', fontSize: 12 }}
        />
        {button(draft.trim() ? 'Kaydet' : key ? 'Anahtarı sil' : 'Kaydet', saveKey)}
        <span className="dtp-label" style={{ fontSize: 10, color: '#8D9695' }}>Modele yalnızca yukarıdaki olgu metinleri gider</span>
      </div>
    </section>
  );
};
