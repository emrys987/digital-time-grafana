import React from 'react';
import type { Field, PanelProps } from '@grafana/data';
import { findTimeField } from './findTimeField';
import { buildHeatmap } from './heatmap';
import { CSS, Label, PALETTE, StudioView } from './StudioView';
import type { MoodEntry } from './studio';

export const DEFAULT_DEVELOPER = 'Deniz Karasakal & Tuna Taçkın';

export interface TimeMapOptions {
  title?: string;
  developerName?: string;
  showWeather?: boolean;
  rowsToShow?: number;
  viewMode?: 'studio' | 'table' | 'heatmap';
  defaultMetric?: string;
  showMood?: boolean;
  moodApiUrl?: string;
}

type Props = PanelProps<TimeMapOptions>;

function readValue(field: Field | undefined, row: number): unknown {
  return field?.values[row];
}

function numericValue(field: Field | undefined, row: number, divisor = 1): number | null {
  const value = readValue(field, row);
  return typeof value === 'number' && Number.isFinite(value) ? value / divisor : null;
}

function formatMetric(value: number | null, fractionDigits = 0): string {
  if (value === null) {
    return '—';
  }
  return new Intl.NumberFormat('tr-TR', { maximumFractionDigits: fractionDigits }).format(value);
}

function formatTime(value: unknown): string {
  if (value === null || value === undefined) {
    return '—';
  }
  const parsed = value instanceof Date ? value : new Date(typeof value === 'number' ? value : String(value));
  if (Number.isNaN(parsed.getTime())) {
    return '—';
  }
  return new Intl.DateTimeFormat('tr-TR', {
    timeZone: 'Europe/Istanbul',
    dateStyle: 'short',
    timeStyle: 'short',
  }).format(parsed);
}

const HEATMAP_METRICS: Record<string, { label: string; short: string; unit: string; divisor: number; hue: string; lang?: string }> = {
  github_events: { label: 'GitHub etkinliği', short: 'GitHub', unit: 'olay', divisor: 1, hue: '#4D80E6', lang: 'en' },
  ai_tokens: { label: 'AI token', short: 'AI', unit: 'token', divisor: 1, hue: '#8E6BB8', lang: 'en' },
  screen_seconds: { label: 'Ekran süresi', short: 'Ekran', unit: 'dk', divisor: 60, hue: '#B9C716' },
  class_seconds: { label: 'Ders süresi', short: 'Ders', unit: 'dk', divisor: 60, hue: '#7F9868' },
  spotify_play_count: { label: 'Spotify dinleme', short: 'Parça', unit: 'parça', divisor: 1, hue: '#B5628F' },
  spotify_listened_seconds: { label: 'Spotify dinlenen süre', short: 'Müzik', unit: 'dk', divisor: 60, hue: '#6E4F78' },
  mac_sleep_seconds: { label: 'Mac uykuda', short: 'Uyku', unit: 'dk', divisor: 60, hue: '#47585C' },
};

function formatCell(value: number | null, divisor: number): string {
  if (value === null) return '';
  return new Intl.NumberFormat('tr-TR', {
    notation: 'compact',
    maximumFractionDigits: 1,
  }).format(value / divisor);
}

function formatDay(date: string): string {
  return new Intl.DateTimeFormat('tr-TR', {
    weekday: 'short',
    day: '2-digit',
    month: '2-digit',
    timeZone: 'UTC',
  }).format(new Date(`${date}T12:00:00Z`));
}

/** Low → high: neon yellow, marker green, blue (the colours of the bingo-card reference). */
const RAMP: Array<[number, [number, number, number]]> = [
  [0, [244, 248, 196]],
  [0.3, [227, 242, 58]],
  [0.65, [111, 180, 99]],
  [1, [77, 128, 230]],
];
const EMPTY = '#E6E5E0';

function rampColor(share: number): string {
  const t = Math.max(0, Math.min(1, share));
  for (let i = 1; i < RAMP.length; i++) {
    const [p1, c1] = RAMP[i];
    const [p0, c0] = RAMP[i - 1];
    if (t <= p1) {
      const k = (t - p0) / (p1 - p0);
      const mix = c0.map((c, j) => Math.round(c + (c1[j] - c) * k));
      return `rgb(${mix.join(',')})`;
    }
  }
  return `rgb(${RAMP[RAMP.length - 1][1].join(',')})`;
}

const HeatmapView: React.FC<{
  fields: Field[];
  timeField: Field | undefined;
  options: TimeMapOptions;
  width: number;
  height: number;
  from: Date;
  to: Date;
}> = ({ fields, timeField, options, width, height, from, to }) => {
  const [metric, setMetric] = React.useState(options.defaultMetric ?? 'github_events');
  const selected = HEATMAP_METRICS[metric] ?? HEATMAP_METRICS.github_events;
  const selectedField = fields.find((field) => field.name === metric);
  const points = Array.from({ length: timeField?.values.length ?? 0 }, (_, row) => ({
    time: timeField?.values[row],
    value: selectedField?.values[row],
  }));
  const grid = buildHeatmap(points, from, to);
  const numericValues = grid.days.flatMap((day) => day.cells).filter((value): value is number => value !== null);
  const maximum = Math.max(0, ...numericValues);
  const developer = options.developerName || DEFAULT_DEVELOPER;
  const wide = width >= 1000;

  return (
    <div className="dtp" lang="tr" style={{ width, height, overflow: 'auto', boxSizing: 'border-box', padding: wide ? '22px 26px' : '16px' }}>
      <style>{CSS}</style>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16, flexWrap: 'wrap', borderBottom: '1px solid #CFCFCA', paddingBottom: 12, marginBottom: 16 }}>
        <div>
          <Label>
            Isı haritası · <span lang={selected.lang ?? 'tr'}>{selected.label}</span> · {selected.unit} · Europe/Istanbul
          </Label>
          <h2 style={{ margin: '4px 0 0', fontSize: wide ? 34 : 26, fontWeight: 500, letterSpacing: '-.03em', lineHeight: 1.02 }}>
            Haftanın <em style={{ fontWeight: 200, fontStyle: 'italic', color: 'inherit' }}>ritmi</em>
          </h2>
        </div>
        <div className="dtp-label" style={{ fontSize: 11, color: PALETTE.ink2, textAlign: 'right' }}>Developed by {developer}</div>
      </header>

      <div role="radiogroup" aria-label="Isı haritası ölçütü" style={{ display: 'flex', flexWrap: 'wrap', marginBottom: 14 }}>
        {Object.entries(HEATMAP_METRICS).map(([key, definition]) => {
          const active = key === metric;
          return (
            <button
              key={key}
              type="button"
              role="radio"
              lang={definition.lang ?? 'tr'}
              aria-checked={active}
              onClick={() => setMetric(key)}
              className="dtp-label"
              style={{
                fontSize: 11,
                padding: '8px 14px',
                cursor: 'pointer',
                border: 'none',
                borderRadius: 0,
                background: active ? PALETTE.ink : 'transparent',
                color: active ? '#fff' : PALETTE.ink2,
                boxShadow: active ? 'none' : 'inset 0 0 0 1px #D5D4CF',
                marginRight: -1,
              }}
            >
              {definition.short}
            </button>
          );
        })}
      </div>

      <div style={{ overflowX: 'auto' }}>
        <div
          role="grid"
          aria-label={`${selected.label} — haftalık saat dağılımı`}
          style={{ display: 'grid', gridTemplateColumns: '78px repeat(24, minmax(24px, 1fr))', gap: 2, minWidth: 760 }}
        >
          <div role="columnheader" />
          {grid.hours.map((hour) => (
            <div key={`hour-${hour}`} role="columnheader" className="dtp-label" style={{ fontSize: 10, color: PALETTE.ink2, padding: '0 0 4px 2px' }}>
              {hour % 3 === 0 ? String(hour).padStart(2, '0') : ''}
            </div>
          ))}
          {grid.days.flatMap((day) => [
            <div key={`${day.date}-label`} role="rowheader" className="dtp-label" style={{ alignSelf: 'center', fontSize: 11, color: PALETTE.ink2, whiteSpace: 'nowrap' }}>
              {formatDay(day.date)}
            </div>,
            ...day.cells.map((value, hour) => {
              const display = formatCell(value, selected.divisor);
              const share = value === null || value <= 0 || maximum <= 0 ? 0 : Math.sqrt(value / maximum);
              const label = value === null
                ? `${day.date} ${String(hour).padStart(2, '0')}:00 — Veri yok`
                : `${day.date} ${String(hour).padStart(2, '0')}:00 — ${display || '0'} ${selected.unit}`;
              return (
                <div
                  key={`${day.date}-${hour}`}
                  role="gridcell"
                  aria-label={label}
                  title={label}
                  className="dtp-num"
                  style={{
                    height: wide ? 34 : 28,
                    display: 'grid',
                    placeItems: 'center',
                    fontSize: 10,
                    background: value === null ? 'transparent' : share === 0 ? EMPTY : rampColor(share),
                    boxShadow: value === null ? 'inset 0 0 0 1px #DEDDD8' : 'none',
                    color: share > 0.8 ? '#fff' : PALETTE.ink,
                  }}
                >
                  {share > 0 ? display : ''}
                </div>
              );
            }),
          ])}
        </div>
      </div>

      <footer style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 16, flexWrap: 'wrap', borderTop: '1px solid #CFCFCA', marginTop: 16, paddingTop: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <Label>Az</Label>
            <span style={{ width: 140, height: 10, background: `linear-gradient(90deg, ${RAMP.map(([p, c]) => `rgb(${c.join(',')}) ${p * 100}%`).join(', ')})` }} />
            <Label>Çok</Label>
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 14, height: 10, background: EMPTY }} />
            <Label>0 · bilinen sıfır</Label>
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 14, height: 10, boxShadow: 'inset 0 0 0 1px #CFCFCA' }} />
            <Label>Boş · veri yok</Label>
          </span>
        </div>
        {metric === 'mac_sleep_seconds' && <Label>Mac uykusu gerçek uykuyu kanıtlamaz</Label>}
      </footer>
    </div>
  );
};

const MOOD_FIELD = 'mood_score';

function moodEntries(fields: Field[]): MoodEntry[] {
  const time = findTimeField(fields);
  const score = fields.find((item) => item.name === MOOD_FIELD);
  const entries: MoodEntry[] = [];
  for (let i = 0; i < (time?.values.length ?? 0); i++) {
    const raw = time?.values[i];
    const value = Number(score?.values[i]);
    const at = raw instanceof Date ? raw : new Date(typeof raw === 'number' ? raw : String(raw ?? ''));
    if (Number.isInteger(value) && !Number.isNaN(at.getTime())) {
      entries.push({ time: at, score: value });
    }
  }
  return entries;
}

export const TimeMapPanel: React.FC<Props> = ({ options, data, width, height, timeRange, replaceVariables }) => {
  const hasMood = (item: { fields: Field[] }) => item.fields.some((field) => field.name === MOOD_FIELD);
  const frame = data.series.find((item) => !hasMood(item));
  const moodFrame = data.series.find(hasMood);
  const fields = frame?.fields ?? [];
  const field = (name: string) => fields.find((item) => item.name === name);
  const timeField = findTimeField(fields);
  if (options.viewMode === 'studio') {
    return (
      <StudioView
        fields={fields}
        timeField={timeField}
        developer={options.developerName || DEFAULT_DEVELOPER}
        width={width}
        height={height}
        from={timeRange.from.toDate()}
        to={timeRange.to.toDate()}
        mood={
          options.showMood === false
            ? null
            : {
                entries: moodFrame ? moodEntries(moodFrame.fields) : [],
                apiUrl: options.moodApiUrl || 'http://127.0.0.1:8091',
                datasetKind: replaceVariables('${dataset_kind}') === 'synthetic' ? 'synthetic' : 'personal',
              }
        }
      />
    );
  }
  if (options.viewMode === 'heatmap') {
    return (
      <HeatmapView
        fields={fields}
        timeField={timeField}
        options={options}
        width={width}
        height={height}
        from={timeRange.from.toDate()}
        to={timeRange.to.toDate()}
      />
    );
  }
  const rowCount = timeField?.values.length ?? 0;
  const limit = Math.max(5, Math.min(options.rowsToShow ?? 24, 168));
  const startIndex = Math.max(0, rowCount - limit);
  const rows = Array.from({ length: rowCount - startIndex }, (_, offset) => startIndex + offset).reverse();
  const showWeather = options.showWeather ?? true;

  return (
    <div style={{ width, height, overflow: 'auto', padding: 12, boxSizing: 'border-box' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 12 }}>
        <h3 style={{ margin: '0 0 10px', fontSize: 16 }}>{options.title || 'Saatlik zaman dağılımı'}</h3>
        <span style={{ fontSize: 11, opacity: 0.7 }}>Developed by {options.developerName || DEFAULT_DEVELOPER}</span>
      </div>
      {rows.length === 0 ? (
        <div style={{ padding: '24px 8px', opacity: 0.8 }}>
          <div>Seçilen aralıkta veri yok.</div>
          <small>Eksik veri sıfır etkinlik olarak yorumlanmaz.</small>
        </div>
      ) : (
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #555' }}>
              <th style={{ padding: '7px 5px' }}>Tarih / saat (İstanbul)</th>
              <th style={{ padding: '7px 5px' }}>GitHub etkinliği</th>
              <th style={{ padding: '7px 5px' }}>Commit</th>
              <th style={{ padding: '7px 5px' }}>AI token</th>
              <th style={{ padding: '7px 5px' }}>Ekran süresi (dk)</th>
              <th style={{ padding: '7px 5px' }}>Ders (dk)</th>
              {showWeather && <th style={{ padding: '7px 5px' }}>Sıcaklık (°C)</th>}
              {showWeather && <th style={{ padding: '7px 5px' }}>Yağış (mm)</th>}
            </tr>
          </thead>
          <tbody>
            {rows.map((index) => (
              <tr key={`${String(readValue(timeField, index))}-${index}`} style={{ borderBottom: '1px solid #333' }}>
                <td style={{ padding: '6px 5px', whiteSpace: 'nowrap' }}>{formatTime(readValue(timeField, index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('github_events'), index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('github_commits'), index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('ai_tokens'), index))}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('screen_seconds'), index, 60), 1)}</td>
                <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('class_seconds'), index, 60), 1)}</td>
                {showWeather && <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('temperature_c'), index), 1)}</td>}
                {showWeather && <td style={{ padding: '6px 5px' }}>{formatMetric(numericValue(field('precipitation_mm'), index), 1)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <small style={{ display: 'block', marginTop: 8, opacity: 0.65 }}>
        Kaynak kapsamı dışında kalan saatler “boş zaman” değildir.
      </small>
    </div>
  );
};
