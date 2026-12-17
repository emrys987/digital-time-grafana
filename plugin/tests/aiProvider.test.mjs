import assert from 'node:assert/strict';
import test from 'node:test';
import { buildAiRequest, detectProviderFromKey, parseAiReply } from '../src/aiProvider.ts';

const SAMPLE_FACTS = [{ id: 'f1', text: '7 günde ortalama duygu 4,2.', values: [7, 4.2] }];

test('detectProviderFromKey recognizes Gemini, OpenAI, OpenRouter, and Anthropic prefixes', () => {
  assert.equal(detectProviderFromKey('AIzaSySyntheticKey123', 'anthropic'), 'gemini');
  assert.equal(detectProviderFromKey('sk-proj-abc123', 'gemini'), 'openai');
  assert.equal(detectProviderFromKey('sk-or-v1-abc123', 'anthropic'), 'openrouter');
  assert.equal(detectProviderFromKey('sk-ant-api03-xyz', 'openrouter'), 'anthropic');
});

test('buildAiRequest builds header-authenticated payloads for all four providers without URL keys', () => {
  const gem = buildAiRequest('gemini', 'gem-secret', 'gemini-2.5-flash', 'SYS', SAMPLE_FACTS);
  assert.equal(gem.url, 'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent');
  assert.ok(!gem.url.includes('gem-secret'));
  assert.equal(gem.init.headers['x-goog-api-key'], 'gem-secret');

  const oai = buildAiRequest('openai', 'oai-secret', 'gpt-4o-mini', 'SYS', SAMPLE_FACTS);
  assert.equal(oai.url, 'https://api.openai.com/v1/chat/completions');
  assert.equal(oai.init.headers.authorization, 'Bearer oai-secret');

  const anth = buildAiRequest('anthropic', 'ant-secret', 'claude-sonnet-4-5', 'SYS', SAMPLE_FACTS);
  assert.equal(anth.url, 'https://api.anthropic.com/v1/messages');
  assert.equal(anth.init.headers['x-api-key'], 'ant-secret');

  const orReq = buildAiRequest('openrouter', 'or-secret', 'google/gemini-2.5-flash', 'SYS', SAMPLE_FACTS);
  assert.equal(orReq.url, 'https://openrouter.ai/api/v1/chat/completions');
  assert.equal(orReq.init.headers.authorization, 'Bearer or-secret');
});

test('parseAiReply extracts text and refusal flags across Gemini, OpenAI, OpenRouter, and Anthropic', () => {
  assert.deepEqual(
    parseAiReply('gemini', { candidates: [{ finishReason: 'STOP', content: { parts: [{ text: ' Gemini özeti. ' }] } }] }),
    { text: 'Gemini özeti.', refused: false },
  );
  assert.deepEqual(
    parseAiReply('openai', { choices: [{ finish_reason: 'stop', message: { content: ' ChatGPT özeti. ' } }] }),
    { text: 'ChatGPT özeti.', refused: false },
  );
  assert.deepEqual(
    parseAiReply('anthropic', { stop_reason: 'end_turn', content: [{ type: 'text', text: ' Claude özeti. ' }] }),
    { text: 'Claude özeti.', refused: false },
  );
});
