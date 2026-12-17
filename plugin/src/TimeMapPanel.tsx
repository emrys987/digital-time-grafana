import React from 'react';
import type { Field, PanelProps } from '@grafana/data';
import { findTimeField } from './findTimeField';
import { GitHubCalendarView } from './GitHubCalendarView';
import { buildHeatmap } from './heatmap';
import { ScheduleView } from './ScheduleView';
import { CSS, Label, PALETTE, StudioView } from './StudioView';
import type { MoodEntry } from './studio';
import { describeWmoWeather, WeatherGlyph } from './WeatherIcons';

export const DEFAULT_DEVELOPER = 'Deniz Karasakal & Tunahan Taçkın';

export interface TimeMapOptions {
  title?: string;
  developerName?: string;
  showWeather?: boolean;
  rowsToShow?: number;
  viewMode?: 'studio' | 'heatmap' | 'github_calendar' | 'schedule' | 'table';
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

interface HeatmapMetricDef {
  label: string;
  short: string;
  unit: string;
  divisor: number;
  field: string;
  lang?: string;
}

const HEATMAP_METRICS: Record<string, HeatmapMetricDef> = {
  github_events: { label: 'GitHub etkinliği', short: 'GitHub', unit: 'olay', divisor: 1, field: 'github_events', lang: 'en' },
  spotify: { label: 'Spotify müzik & tür', short: 'Spotify', unit: 'dk', divisor: 60, field: 'spotify_listened_seconds', lang: 'en' },
  screen_seconds: { label: 'Ekran süresi (macOS)', short: 'Ekran', unit: 'dk', divisor: 60, field: 'screen_seconds' },
  class_seconds: { label: 'Ders süresi', short: 'Ders', unit: 'dk', divisor: 60, field: 'class_seconds' },
  mac_sleep_seconds: { label: 'Mac uykuda', short: 'Uyku', unit: 'dk', divisor: 60, field: 'mac_sleep_seconds' },
  weather: { label: 'Saatlik hava durumu', short: 'Hava', unit: '°C', divisor: 1, field: 'weather_code' },
};

function normalizeMetricKey(raw?: string): string {
  if (!raw) return 'github_events';
  if (raw === 'spotify_play_count' || raw === 'spotify_listened_seconds') return 'spotify';
  return HEATMAP_METRICS[raw] ? raw : 'github_events';
}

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

const RAMP: Array<[number, [number, number, number]]> = [
  [0, [244, 248, 196]],
  [0.3, [227, 242, 58]],
  [0.65, [111, 180, 99]],
  [1, [77, 128, 230]],
];

const GITHUB_GREEN_RAMP = ['#9BE9A8', '#40C463', '#30A14E', '#216E39'];
const EMPTY = '#E6E5E0';

function rampColor(share: number, isGitHub = false): string {
  const t = Math.max(0, Math.min(1, share));
  if (isGitHub) {
    if (t <= 0.25) return GITHUB_GREEN_RAMP[0];
    if (t <= 0.5) return GITHUB_GREEN_RAMP[1];
    if (t <= 0.75) return GITHUB_GREEN_RAMP[2];
    return GITHUB_GREEN_RAMP[3];
  }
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
  topGenres: string[];
}> = ({ fields, timeField, options, width, height, from, to, topGenres }) => {
  const [metric, setMetric] = React.useState(() => normalizeMetricKey(options.defaultMetric));
  const selected = HEATMAP_METRICS[metric] ?? HEATMAP_METRICS.github_events;

  const pointsOf = (fieldName: string) => {
    const f = fields.find((item) => item.name === fieldName);
    return Array.from({ length: timeField?.values.length ?? 0 }, (_, row) => ({
      time: timeField?.values[row],
      value: f?.values[row],
    }));
  };

  const isWeather = metric === 'weather';
  const isSpotify = metric === 'spotify';
  const isGitHub = metric === 'github_events';

  // For Spotify, prefer duration seconds; if duration is missing on a row where plays > 0, fall back to plays.
  const spotifySecField = fields.find((f) => f.name === 'spotify_listened_seconds');
  const spotifyPlayField = fields.find((f) => f.name === 'spotify_play_count');
  const hasAnyDuration = Array.from({ length: spotifySecField?.values.length ?? 0 }, (_, i) => spotifySecField?.values[i]).some(
    (v) => typeof v === 'number' && v > 0,
  );
  const activeField = isSpotify && !hasAnyDuration ? 'spotify_play_count' : selected.field;
  const activeDivisor = isSpotify && !hasAnyDuration ? 1 : selected.divisor;
  const activeUnit = isSpotify && !hasAnyDuration ? 'parça' : selected.unit;

  const grid = buildHeatmap(pointsOf(activeField), from, to);
  const playGrid = isSpotify ? buildHeatmap(pointsOf('spotify_play_count'), from, to) : null;
  const tempGrid = isWeather ? buildHeatmap(pointsOf('temperature_c'), from, to) : null;
  const rainGrid = isWeather ? buildHeatmap(pointsOf('precipitation_mm'), from, to) : null;

  const numericValues = grid.days.flatMap((day) => day.cells).filter((value): value is number => value !== null);
  const maximum = Math.max(0, ...numericValues);
  const developer = options.developerName || DEFAULT_DEVELOPER;
  const wide = width >= 1000;

  return (
    <div className="dtp" lang="tr" style={{ width, height, overflow: 'auto', boxSizing: 'border-box', padding: wide ? '22px 26px' : '16px' }}>
      <style>{CSS}</style>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16, flexWrap: 'wrap', borderBottom: '1px solid #CFCFCA', paddingBottom: 12, marginBottom: 14 }}>
        <div>
          <Label>
            Isı haritası · <span lang={selected.lang ?? 'tr'}>{selected.label}</span> · {activeUnit} · Europe/Istanbul
          </Label>
          <h2 style={{ margin: '4px 0 0', fontSize: wide ? 34 : 26, fontWeight: 500, letterSpacing: '-.03em', lineHeight: 1.02 }}>
            Haftanın <em style={{ fontWeight: 200, fontStyle: 'italic', color: 'inherit' }}>ritmi</em>
          </h2>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div className="dtp-label" style={{ fontSize: 11, color: PALETTE.ink2 }}>Developed by {developer}</div>
          {isSpotify && topGenres.length > 0 && (
            <div style={{ fontSize: 12, color: PALETTE.dusk, marginTop: 4, fontWeight: 500 }}>
              En çok çalan tür: <strong>{topGenres.slice(0, 3).join(' · ')}</strong>
            </div>
          )}
        </div>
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
          style={{ display: 'grid', gridTemplateColumns: '78px repeat(24, minmax(26px, 1fr))', gap: 2, minWidth: 780 }}
        >
          <div role="columnheader" />
          {grid.hours.map((hour) => (
            <div key={`hour-${hour}`} role="columnheader" className="dtp-label" style={{ fontSize: 10, color: PALETTE.ink2, padding: '0 0 4px 2px' }}>
              {hour % 3 === 0 ? String(hour).padStart(2, '0') : ''}
            </div>
          ))}
          {grid.days.flatMap((day, dayIdx) => [
            <div key={`${day.date}-label`} role="rowheader" className="dtp-label" style={{ alignSelf: 'center', fontSize: 11, color: PALETTE.ink2, whiteSpace: 'nowrap' }}>
              {formatDay(day.date)}
            </div>,
            ...day.cells.map((value, hour) => {
              if (isWeather) {
                const temp = tempGrid?.days[dayIdx]?.cells[hour] ?? null;
                const rain = rainGrid?.days[dayIdx]?.cells[hour] ?? null;
                const wx = describeWmoWeather(value !== null ? value : temp !== null ? 2 : null, hour);
                const wxTitle =
                  wx === null
                    ? `${day.date} ${String(hour).padStart(2, '0')}:00 — Hava verisi yok`
                    : `${day.date} ${String(hour).padStart(2, '0')}:00 — ${wx.label}${temp !== null ? ` · ${temp.toFixed(1)} °C` : ''}${rain !== null && rain > 0 ? ` · ${rain.toFixed(1)} mm` : ''}`;
                return (
                  <div
                    key={`${day.date}-${hour}`}
                    role="gridcell"
                    aria-label={wxTitle}
                    title={wxTitle}
                    className="dtp-num"
                    style={{
                      height: wide ? 38 : 32,
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 1,
                      fontSize: 9,
                      background: wx ? wx.bg : 'transparent',
                      color: wx ? wx.fg : PALETTE.ink2,
                      boxShadow: wx ? 'none' : 'inset 0 0 0 1px #DEDDD8',
                    }}
                  >
                    {wx && <WeatherGlyph kind={wx.kind} size={wide ? 15 : 13} />}
                    {temp !== null && <span style={{ lineHeight: 1, fontWeight: 600 }}>{`${Math.round(temp)}°`}</span>}
                  </div>
                );
              }

              const display = formatCell(value, activeDivisor);
              const share = value === null || value <= 0 || maximum <= 0 ? 0 : Math.sqrt(value / maximum);
              const playExtra =
                isSpotify && playGrid
                  ? playGrid.days[dayIdx]?.cells[hour]
                  : spotifyPlayField
                    ? null
                    : null;
              const extraText =
                isSpotify && hasAnyDuration && typeof playExtra === 'number' && playExtra > 0
                  ? ` · ${playExtra} parça`
                  : '';
              const label = value === null
                ? `${day.date} ${String(hour).padStart(2, '0')}:00 — Veri yok`
                : `${day.date} ${String(hour).padStart(2, '0')}:00 — ${display || '0'} ${activeUnit}${extraText}`;
              const cellBg = value === null ? 'transparent' : share === 0 ? EMPTY : rampColor(share, isGitHub);
              const darkText = value === null || share === 0 || (!isGitHub && share <= 0.8) || (isGitHub && share <= 0.25);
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
                    background: cellBg,
                    boxShadow: value === null ? 'inset 0 0 0 1px #DEDDD8' : 'none',
                    color: darkText ? PALETTE.ink : '#fff',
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
        {isWeather ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap', fontSize: 11, color: PALETTE.ink2 }}>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><WeatherGlyph kind="sun" size={14} /> Güneşli</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><WeatherGlyph kind="partly_cloudy" size={14} /> Parçalı bulutlu</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><WeatherGlyph kind="cloudy" size={14} /> Bulutlu</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><WeatherGlyph kind="rain" size={14} /> Yağmurlu</span>
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}><WeatherGlyph kind="moon" size={14} /> Açık gece</span>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
            <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <Label>Az</Label>
              <span
                style={{
                  width: 120,
                  height: 10,
                  background: isGitHub
                    ? `linear-gradient(90deg, ${GITHUB_GREEN_RAMP.join(', ')})`
                    : `linear-gradient(90deg, ${RAMP.map(([p, c]) => `rgb(${c.join(',')}) ${p * 100}%`).join(', ')})`,
                }}
              />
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
        )}
        {metric === 'mac_sleep_seconds' && <Label>Mac uykusu gerçek uykuyu kanıtlamaz</Label>}
      </footer>
    </div>
  );
};

const MOOD_FIELD = 'mood_score';
const GENRE_FIELD = 'top_genre';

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

function extractTopGenres(fields: Field[] | undefined): string[] {
  if (!fields) return [];
  const genreField = fields.find((f) => f.name === GENRE_FIELD);
  if (!genreField) return [];
  const out: string[] = [];
  for (let i = 0; i < genreField.values.length; i++) {
    const g = String(genreField.values[i] ?? '').trim();
    if (g && g.toLowerCase() !== 'bilinmiyor') {
      out.push(g);
    }
  }
  return out;
}

export const TimeMapPanel: React.FC<Props> = ({ options, data, width, height, timeRange, replaceVariables }) => {
  const developer = options.developerName || DEFAULT_DEVELOPER;

  if (options.viewMode === 'github_calendar') {
    return <GitHubCalendarView fields={data.series[0]?.fields ?? []} developer={developer} width={width} height={height} />;
  }
  if (options.viewMode === 'schedule') {
    return <ScheduleView fields={data.series[0]?.fields ?? []} developer={developer} width={width} height={height} />;
  }

  const hasMood = (item: { fields: Field[] }) => item.fields.some((field) => field.name === MOOD_FIELD);
  const hasGenre = (item: { fields: Field[] }) => item.fields.some((field) => field.name === GENRE_FIELD);
  const frame = data.series.find((item) => !hasMood(item) && !hasGenre(item));
  const moodFrame = data.series.find(hasMood);
  const genreFrame = data.series.find(hasGenre);
  const topGenres = extractTopGenres(genreFrame?.fields);
  const fields = frame?.fields ?? [];
  const field = (name: string) => fields.find((item) => item.name === name);
  const timeField = findTimeField(fields);

  if (options.viewMode === 'studio') {
    return (
      <StudioView
        fields={fields}
        timeField={timeField}
        developer={developer}
        width={width}
        height={height}
        from={timeRange.from.toDate()}
        to={timeRange.to.toDate()}
        topGenres={topGenres}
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
        topGenres={topGenres}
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
        <span style={{ fontSize: 11, opacity: 0.7 }}>Developed by {developer}</span>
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
