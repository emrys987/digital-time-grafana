import type { Fact } from './insights';

export type AiProviderKind = 'gemini' | 'openai' | 'anthropic' | 'openrouter';

export const PROVIDER_LABELS: Record<AiProviderKind, string> = {
  gemini: 'Google Gemini',
  openai: 'ChatGPT (OpenAI)',
  anthropic: 'Claude (Anthropic)',
  openrouter: 'OpenRouter',
};

export const DEFAULT_MODELS: Record<AiProviderKind, string> = {
  gemini: 'gemini-2.5-flash',
  openai: 'gpt-4o-mini',
  anthropic: 'claude-sonnet-4-5',
  openrouter: 'google/gemini-2.5-flash',
};

export const DEFAULT_BASES: Record<AiProviderKind, string> = {
  gemini: 'https://generativelanguage.googleapis.com',
  openai: 'https://api.openai.com',
  anthropic: 'https://api.anthropic.com',
  openrouter: 'https://openrouter.ai/api',
};

export function detectProviderFromKey(rawKey: string, fallback: AiProviderKind = 'gemini'): AiProviderKind {
  const trimmed = rawKey.trim();
  if (trimmed.startsWith('AIza')) {
    return 'gemini';
  }
  if (trimmed.startsWith('sk-or-')) {
    return 'openrouter';
  }
  if (trimmed.startsWith('sk-ant-')) {
    return 'anthropic';
  }
  if (trimmed.startsWith('sk-')) {
    return 'openai';
  }
  return fallback;
}

export function buildAiRequest(
  provider: AiProviderKind,
  key: string,
  model: string,
  systemPrompt: string,
  facts: Fact[],
  baseOverride?: string,
): { url: string; init: RequestInit } {
  const cleanBase = (baseOverride?.trim() || DEFAULT_BASES[provider]).replace(/\/+$/, '');
  const chosenModel = model.trim() || DEFAULT_MODELS[provider];
  const userContent = `Olgular:\n${facts.map((f) => `- ${f.text}`).join('\n')}`;

  if (provider === 'gemini') {
    return {
      url: `${cleanBase}/v1beta/models/${encodeURIComponent(chosenModel)}:generateContent`,
      init: {
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          'x-goog-api-key': key,
        },
        body: JSON.stringify({
          systemInstruction: { parts: [{ text: systemPrompt }] },
          contents: [{ role: 'user', parts: [{ text: userContent }] }],
          generationConfig: { maxOutputTokens: 1000 },
        }),
      },
    };
  }

  if (provider === 'openai') {
    return {
      url: `${cleanBase}/v1/chat/completions`,
      init: {
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          authorization: `Bearer ${key}`,
        },
        body: JSON.stringify({
          model: chosenModel,
          max_completion_tokens: 1000,
          messages: [
            { role: 'system', content: systemPrompt },
            { role: 'user', content: userContent },
          ],
        }),
      },
    };
  }

  if (provider === 'openrouter') {
    return {
      url: `${cleanBase}/v1/chat/completions`,
      init: {
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          authorization: `Bearer ${key}`,
        },
        body: JSON.stringify({
          model: chosenModel,
          max_tokens: 1000,
          messages: [
            { role: 'system', content: systemPrompt },
            { role: 'user', content: userContent },
          ],
        }),
      },
    };
  }

  return {
    url: `${cleanBase}/v1/messages`,
    init: {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-api-key': key,
        'anthropic-version': '2023-06-01',
        'anthropic-dangerous-direct-browser-access': 'true',
      },
      body: JSON.stringify({
        model: chosenModel,
        max_tokens: 1000,
        system: systemPrompt,
        messages: [{ role: 'user', content: userContent }],
      }),
    },
  };
}

export function parseAiReply(provider: AiProviderKind, body: unknown): { text: string; refused: boolean } {
  if (!body || typeof body !== 'object') {
    return { text: '', refused: false };
  }
  if (provider === 'gemini') {
    const candidates = (
      body as {
        candidates?: Array<{ finishReason?: string; content?: { parts?: Array<{ text?: string }> } }>;
      }
    ).candidates;
    const first = Array.isArray(candidates) ? candidates[0] : undefined;
    const text = (first?.content?.parts ?? [])
      .map((part) => (typeof part.text === 'string' ? part.text : ''))
      .join('')
      .trim();
    const refused = first?.finishReason === 'SAFETY' || first?.finishReason === 'PROHIBITED_CONTENT';
    return { text, refused };
  }
  if (provider === 'openrouter' || provider === 'openai') {
    const choices = (body as { choices?: Array<{ finish_reason?: string; message?: { content?: string } }> }).choices;
    const first = Array.isArray(choices) ? choices[0] : undefined;
    const text = typeof first?.message?.content === 'string' ? first.message.content.trim() : '';
    return { text, refused: first?.finish_reason === 'content_filter' };
  }
  const anthropicBody = body as { stop_reason?: string; content?: Array<{ type: string; text?: string }> };
  const text = (anthropicBody.content ?? [])
    .map((block) => (block.type === 'text' ? block.text ?? '' : ''))
    .join('')
    .trim();
  return { text, refused: anthropicBody.stop_reason === 'refusal' };
}
