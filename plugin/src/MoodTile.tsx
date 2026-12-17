import React from 'react';
import { dailyMood, mergeMood, MOOD_LABELS, moodLabel, type MoodEntry } from './studio';
import type { LiveState } from './useLiveMood';

const NEON = '#F58CC6';
// Grey → pink: 1 Berbat is a cool grey, 5 Süper a bright pink. Means between steps are blended.
const MOOD_STOPS: Array<[number, number, number]> = [
  [200, 204, 203],
  [216, 196, 206],
  [232, 184, 210],
  [242, 160, 205],
  [255, 110, 196],
];

export function moodColor(score: number): string {
  const t = Math.min(4, Math.max(0, score - 1));
  const i = Math.min(3, Math.floor(t));
  const f = t - i;
  const [a, b] = [MOOD_STOPS[i], MOOD_STOPS[i + 1]];
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(',')})`;
}
const INK = '#1E2324';
const SCORES = [5, 4, 3, 2, 1];

type Status = { kind: 'idle' } | { kind: 'saving'; score: number } | { kind: 'saved'; score: number; at: Date } | { kind: 'error'; text: string };

const weekday = new Intl.DateTimeFormat('tr-TR', { weekday: 'short', timeZone: 'UTC' });
const dayNum = new Intl.DateTimeFormat('tr-TR', { day: 'numeric', timeZone: 'UTC' });
const clock = new Intl.DateTimeFormat('tr-TR', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Istanbul' });
const one = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 1, minimumFractionDigits: 1 });

/**
 * Daylio-style 1–5 mood logging. Blocks run grey (1) → pink (5) and always carry the score and word as text.
 * Grafana only reads the database, so a click goes to the local mood service (`make up` starts it).
 */
export const MoodTile: React.FC<{
  entries: MoodEntry[];
  days: string[];
  timeZone: string;
  apiUrl: string;
  datasetKind: string;
  wide: boolean;
  live?: LiveState;
}> = ({ entries, days, timeZone, apiUrl, datasetKind, wide, live = 'off' }) => {
  const [added, setAdded] = React.useState<MoodEntry[]>([]);
  const [status, setStatus] = React.useState<Status>({ kind: 'idle' });

  // Entries that reached the query after a refresh replace the optimistic ones.
  const all = mergeMood(entries, added);
  const week = dailyMood(all, days, timeZone);
  const today = week[week.length - 1];
  const known = week.filter((day) => day.mean !== null);
  const weekMean = known.length > 0 ? known.reduce((sum, day) => sum + (day.mean ?? 0), 0) / known.length : null;

  const save = async (score: number) => {
    setStatus({ kind: 'saving', score });
    try {
      const response = await fetch(`${apiUrl.replace(/\/+$/, '')}/mood`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ score, dataset_kind: datasetKind }),
      });
      if (response.status !== 201) {
        throw new Error(String(response.status));
      }
      const body = (await response.json()) as { logged_at_utc?: string };
      const at = new Date(body.logged_at_utc ?? Date.now());
      setAdded((list) => [...list, { time: at, score }]);
      setStatus({ kind: 'saved', score, at });
    } catch {
      setStatus({ kind: 'error', text: 'Kaydedilemedi · kayıt servisi açık mı? (make up)' });
    }
  };

  const statusText =
    status.kind === 'saving'
      ? 'Kaydediliyor…'
      : status.kind === 'saved'
        ? `Kaydedildi · ${status.score} ${MOOD_LABELS[status.score]} · ${clock.format(status.at)}`
        : status.kind === 'error'
          ? status.text
          : today?.count
            ? `Bugün ${today.count} kayıt · son: ${today.last} ${MOOD_LABELS[today.last ?? 3]}`
            : 'Bugün henüz kayıt yok';

  return (
    <section
      className="dtp-tile"
      data-testid="dtp-mood"
      style={{ gridColumn: '1 / -1', background: INK, color: '#F4F4F0', gap: 14, padding: wide ? '18px 20px' : '16px' }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <div className="dtp-label" style={{ fontSize: 11, color: NEON }}>
            Duygu · 1–5
            <span data-testid="dtp-live" style={{ marginLeft: 8, color: live === 'live' ? NEON : '#8D9695' }}>
              {live === 'live' ? '● canlı' : live === 'off' ? '' : '○ bağlanıyor'}
            </span>
          </div>
          <div style={{ fontSize: wide ? 30 : 24, fontWeight: 500, letterSpacing: '-.02em', marginTop: 2 }}>Bugün nasılsın?</div>
        </div>
        <div className="dtp-label" role="status" style={{ fontSize: 11, color: status.kind === 'error' ? '#F2B8B8' : '#B9C0BF' }}>
          {statusText}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: `repeat(5, minmax(0,1fr))`, gap: 6 }}>
        {SCORES.map((score) => {
          const isLast = today?.last === score;
          return (
            <button
              key={score}
              type="button"
              disabled={status.kind === 'saving'}
              onClick={() => void save(score)}
              aria-label={`${score} · ${MOOD_LABELS[score]} olarak kaydet`}
              style={{
                all: 'unset',
                boxSizing: 'border-box',
                cursor: status.kind === 'saving' ? 'wait' : 'pointer',
                background: moodColor(score),
                color: INK,
                padding: wide ? '12px 14px' : '10px',
                minHeight: wide ? 92 : 74,
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
                outline: isLast ? '3px solid #F4F4F0' : 'none',
                outlineOffset: -3,
                opacity: status.kind === 'saving' && status.score !== score ? 0.55 : 1,
              }}
            >
              <span className="dtp-num" style={{ fontSize: wide ? 44 : 32, fontWeight: 300, lineHeight: 0.9, letterSpacing: '-.04em' }}>{score}</span>
              <span className="dtp-label" style={{ fontSize: wide ? 14 : 12 }}>{MOOD_LABELS[score]}</span>
            </button>
          );
        })}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: `repeat(${week.length}, minmax(0,1fr)) ${wide ? 'minmax(130px,.9fr)' : ''}`, gap: 6 }}>
        {week.map((day) => {
          const noon = new Date(`${day.date}T12:00:00Z`);
          const has = day.mean !== null;
          return (
            <div
              key={day.date}
              title={has ? `${day.count} kayıt · ortalama ${one.format(day.mean ?? 0)}` : 'Kayıt yok: bilinmiyor, 0 değil'}
              style={{
                background: has ? moodColor(day.mean ?? 3) : 'transparent',
                color: has ? INK : '#8D9695',
                border: has ? 'none' : '1px dashed #5E6A6C',
                padding: '8px 10px',
                minHeight: 70,
                boxSizing: 'border-box',
                display: 'flex',
                flexDirection: 'column',
                justifyContent: 'space-between',
              }}
            >
              <span className="dtp-label" style={{ fontSize: 10 }}>{`${weekday.format(noon)} ${dayNum.format(noon)}`}</span>
              {has ? (
                <span style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                  <span className="dtp-num" style={{ fontSize: 22, fontWeight: 300, lineHeight: 1, letterSpacing: '-.03em' }}>{one.format(day.mean ?? 0)}</span>
                  <span className="dtp-label" style={{ fontSize: 12, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{moodLabel(day.mean ?? 3)}</span>
                </span>
              ) : (
                <span className="dtp-label" style={{ fontSize: 13 }}>—</span>
              )}
            </div>
          );
        })}
        {wide && (
          <div style={{ border: `1px solid ${NEON}`, padding: '8px 10px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
            <span className="dtp-label" style={{ fontSize: 10, color: NEON }}>Hafta ortalaması</span>
            <span className="dtp-label" style={{ fontSize: 13 }}>{weekMean === null ? 'Veri yok' : `${one.format(weekMean)} · ${moodLabel(weekMean)}`}</span>
          </div>
        )}
      </div>
    </section>
  );
};
