import React from 'react';
import type { Field } from '@grafana/data';
import { buildHeatmap } from './heatmap';
import { IsoWeek, KIND_STYLE } from './IsoWeek';
import { MoodTile } from './MoodTile';
import { AiSummary } from './AiSummary';
import { buildFacts } from './insights';
import { useLiveMood } from './useLiveMood';
import {
  busiestHour,
  clockDistance,
  dailyTotals,
  formatClock,
  knownNumber,
  pickCallouts,
  sessions,
  sleepMidpoint,
  sumMetric,
  weatherContrast,
  type HourRow,
  type MoodEntry,
  type SessionKind,
  mergeMood,
} from './studio';

const TZ = 'Europe/Istanbul';
const FIELDS = [
  'github_events',
  'github_commits',
  'screen_seconds',
  'class_seconds',
  'spotify_play_count',
  'spotify_listened_seconds',
  'mac_sleep_seconds',
  'temperature_c',
  'precipitation_mm',
];

export const PALETTE = {
  paper: '#F1F0EC',
  ink: '#1E2324',
  ink2: '#5E6A6C',
  yanagi: '#C8D5BB',
  sabi: '#47585C',
  minato: '#80989B',
  usuku: '#D4DCDA',
  shiraUme: '#E5E4E6',
  nezuogusa: '#4D80E6',
  neon: '#E3F23A',
  neonDeep: '#CBDB1C',
  plum: '#E8A9CF',
  dusk: '#6E4F78',
};

export const CSS = `
@font-face{font-family:"DTP Cond";src:local("HelveticaNeue-CondensedBold"),local("Helvetica Neue Condensed Bold");}
.dtp{--hn:"Helvetica Neue",Helvetica,Arial,sans-serif;font-family:var(--hn);font-variant-numeric:tabular-nums;color:${PALETTE.ink};background:${PALETTE.paper};}
.dtp .dtp-label{font-family:"DTP Cond","Helvetica Neue",Helvetica,Arial,sans-serif;font-weight:700;letter-spacing:.06em;text-transform:uppercase;}
.dtp .dtp-num{font-family:var(--hn);font-variant-numeric:tabular-nums;}
.dtp h2,.dtp p,.dtp em,.dtp b{color:inherit;}
.dtp .dtp-big{font-weight:200;letter-spacing:-.045em;line-height:.9;}
.dtp .dtp-tile{position:relative;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between;padding:16px 18px;min-width:0;}
.dtp .dtp-note{font-size:12px;line-height:1.35;}
`;

function toRows(fields: Field[], timeField: Field | undefined): HourRow[] {
  const count = timeField?.values.length ?? 0;
  const byName = new Map(fields.map((field) => [field.name, field]));
  const rows: HourRow[] = [];
  for (let i = 0; i < count; i++) {
    const raw = timeField?.values[i];
    const time = raw instanceof Date ? raw : new Date(typeof raw === 'number' ? raw : String(raw ?? ''));
    if (Number.isNaN(time.getTime())) {
      continue;
    }
    const values: Record<string, number | null> = {};
    for (const name of FIELDS) {
      values[name] = knownNumber(byName.get(name)?.values[i]);
    }
    rows.push({ time, values });
  }
  return rows;
}

const nf = (digits: number) => new Intl.NumberFormat('tr-TR', { maximumFractionDigits: digits, minimumFractionDigits: digits });
const compact = new Intl.NumberFormat('tr-TR', { notation: 'compact', maximumFractionDigits: 1 });

function rangeLabel(days: string[]): string {
  if (days.length === 0) {
    return '';
  }
  const fmt = new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const first = fmt.format(new Date(`${days[0]}T12:00:00Z`));
  const last = fmt.format(new Date(`${days[days.length - 1]}T12:00:00Z`));
  return days.length === 1 ? first : `${first} – ${last}`;
}

export const Label: React.FC<{ children: React.ReactNode; color?: string }> = ({ children, color }) => (
  <div className="dtp-label" style={{ fontSize: 11, color: color ?? PALETTE.ink2 }}>
    {children}
  </div>
);

const Missing: React.FC<{ color?: string; text?: string }> = ({ color, text }) => (
  <div className="dtp-note" style={{ color: color ?? PALETTE.ink2 }}>{text ?? 'Bu aralıkta veri yok. Eksik veri sıfır sayılmaz.'}</div>
);

const Sparkline: React.FC<{ values: Array<number | null>; color: string }> = ({ values, color }) => {
  const known = values.filter((value): value is number => value !== null);
  if (known.length < 2) {
    return null;
  }
  const max = Math.max(...known, 1e-9);
  const mean = known.reduce((a, b) => a + b, 0) / known.length;
  const step = 200 / Math.max(values.length - 1, 1);
  const y = (value: number) => 42 - (value / max) * 36;
  let d = '';
  values.forEach((value, index) => {
    if (value === null) {
      return;
    }
    d += `${d === '' || values[index - 1] === null ? 'M' : 'L'}${(index * step).toFixed(1)} ${y(value).toFixed(1)}`;
  });
  return (
    <svg viewBox="0 0 200 46" preserveAspectRatio="none" style={{ width: '100%', height: 46 }} aria-hidden="true">
      <path d={`M0 ${y(mean)} H200`} stroke={color} strokeDasharray="6 4" opacity={0.5} />
      <path d={d} fill="none" stroke={color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
};

interface HeroChoice {
  field: string;
  label: string;
}

const HERO_CHOICES: HeroChoice[] = [
  { field: 'screen_seconds', label: 'Günlük ekran süresi' },
  { field: 'spotify_listened_seconds', label: 'Günlük dinlenen müzik' },
  { field: 'class_seconds', label: 'Günlük ders süresi' },
  { field: 'mac_sleep_seconds', label: 'Günlük Mac uyku süresi' },
];

const BAR_SOURCES: Array<{ field: string; label: string; detail: string }> = [
  { field: 'mac_sleep_seconds', label: 'Mac uykuda', detail: 'pmset güç kaydı' },
  { field: 'screen_seconds', label: 'Ekran', detail: 'aralığı bilinen kullanım' },
  { field: 'class_seconds', label: 'Ders', detail: 'ICS takvimi' },
  { field: 'spotify_listened_seconds', label: 'Müzik', detail: 'Spotify geçmişi' },
];

export const StudioView: React.FC<{
  fields: Field[];
  timeField: Field | undefined;
  developer: string;
  width: number;
  height: number;
  from: Date;
  to: Date;
  mood?: { entries: MoodEntry[]; apiUrl: string; datasetKind: string } | null;
  topGenres?: string[];
}> = ({ fields, timeField, developer, width, height, from, to, mood, topGenres = [] }) => {
  const rows = React.useMemo(() => toRows(fields, timeField), [fields, timeField]);
  const live = useLiveMood(mood?.apiUrl ?? null, mood?.datasetKind ?? 'personal');
  const moodEntries = React.useMemo(() => mergeMood(mood?.entries ?? [], live.entries), [mood, live.entries]);
  const allDays = React.useMemo(() => buildHeatmap([], from, to, TZ).days.map((day) => day.date), [from, to]);
  const weekDays = allDays.slice(-7);
  const rangeHours = Math.max(1, (to.getTime() - from.getTime()) / 3_600_000);

  const hero = HERO_CHOICES.find((choice) => sumMetric(rows, choice.field) !== null) ?? HERO_CHOICES[0];
  const heroDaily = dailyTotals(rows, hero.field, allDays, TZ);
  const heroKnown = heroDaily.filter((value): value is number => value !== null);
  const heroMean = heroKnown.length ? heroKnown.reduce((a, b) => a + b, 0) / heroKnown.length / 3600 : null;
  const heroLast = heroDaily[heroDaily.length - 1];

  const sleep = sleepMidpoint(rows, TZ);
  const github = sumMetric(rows, 'github_events');
  const commits = sumMetric(rows, 'github_commits');
  const music = sumMetric(rows, 'spotify_listened_seconds');
  const plays = sumMetric(rows, 'spotify_play_count');
  const codeHour = busiestHour(rows, 'github_events', TZ);

  const weekSet = new Set(weekDays);
  const weekSessions = sessions(rows, TZ, ['sleep', 'class', 'screen', 'music', 'code']).filter((session) => weekSet.has(session.day));
  const callouts = pickCallouts(weekSessions, 4);
  const presentKinds = [...new Set(weekSessions.map((session) => session.kind))] as SessionKind[];

  const bars = BAR_SOURCES.map((source) => ({ ...source, hours: (sumMetric(rows, source.field) ?? NaN) / 3600 })).filter(
    (bar) => Number.isFinite(bar.hours) && bar.hours > 0
  );
  const barMax = Math.max(1, ...bars.map((bar) => bar.hours));

  const contrast =
    weatherContrast(rows, 'github_events') ?? weatherContrast(rows, 'spotify_listened_seconds') ?? weatherContrast(rows, 'screen_seconds');
  const contrastLabel: Record<string, { name: string; unit: string; scale: number; digits: number }> = {
    github_events: { name: 'GitHub olayı', unit: 'olay/sa', scale: 1, digits: 2 },
    spotify_listened_seconds: { name: 'dinlenen müzik', unit: 'dk/sa', scale: 1 / 60, digits: 1 },
    screen_seconds: { name: 'ekran süresi', unit: 'dk/sa', scale: 1 / 60, digits: 1 },
  };

  const facts = React.useMemo(() => buildFacts(rows, moodEntries, allDays, TZ), [rows, moodEntries, allDays]);
  const wide = width >= 1000;
  const columns = wide ? 'minmax(0,1.05fr) minmax(0,1fr) minmax(0,1fr) minmax(0,1.05fr)' : 'minmax(0,1fr) minmax(0,1fr)';
  const big = (size: number) => ({ fontSize: wide ? size : size * 0.75 });

  return (
    <div className="dtp" lang="tr" style={{ width, height, overflow: 'auto', boxSizing: 'border-box', padding: wide ? '22px 26px' : '16px' }}>
      <style>{CSS}</style>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 16, borderBottom: '1px solid #CFCFCA', paddingBottom: 12, marginBottom: 18 }}>
        <div>
          <Label>{`Kişisel dijital zaman · ${rangeLabel(allDays)} · Europe/Istanbul`}</Label>
          <h2 style={{ margin: '4px 0 0', fontSize: wide ? 38 : 28, fontWeight: 500, letterSpacing: '-.03em', lineHeight: 1.02, color: PALETTE.ink }}>
            Günün <em style={{ fontWeight: 200, fontStyle: 'italic', color: 'inherit' }}>nereye</em> gitti?
          </h2>
        </div>
        <div className="dtp-label" data-testid="dtp-developer" style={{ fontSize: 11, color: PALETTE.ink2, textAlign: 'right' }}>
          Developed by {developer}
        </div>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: columns, gridAutoRows: 'minmax(150px,auto)' }}>
        {mood && <MoodTile entries={moodEntries} live={live.state} days={weekDays} timeZone={TZ} apiUrl={mood.apiUrl} datasetKind={mood.datasetKind} wide={wide} />}
        <section className="dtp-tile" style={{ background: PALETTE.yanagi, gridRow: wide ? 'span 2' : 'auto', gridColumn: wide ? 'auto' : 'span 2', minHeight: wide ? 320 : 240 }}>
          <Label color="#3E4A36">{`${hero.label} · ortalama`}</Label>
          {heroMean === null ? (
            <Missing color="#3E4A36" />
          ) : (
            <div>
              <div className="dtp-big" style={big(104)}>
                {nf(1).format(heroMean)}
                <span style={{ fontSize: 26, letterSpacing: 0, marginLeft: 6 }}>sa</span>
              </div>
              <div className="dtp-note" style={{ marginTop: 10, color: '#3E4A36' }}>
                {heroKnown.length} günün ortalaması
                {heroLast !== null && heroLast !== undefined ? ` · son gün ${nf(1).format(heroLast / 3600)} sa` : ''}
              </div>
            </div>
          )}
          <Sparkline values={heroDaily} color={PALETTE.sabi} />
        </section>

        <section className="dtp-tile" style={{ gridColumn: wide ? 'span 3' : 'span 2', gridRow: wide ? 'span 2' : 'auto', background: '#FAFAF8', border: '1px solid #DEDDD8', padding: '14px 16px 10px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
            <Label>Bir hafta, saat saat</Label>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
              {presentKinds.map((kind) => (
                <span key={kind} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 11, color: PALETTE.ink2 }}>
                  <span style={{ width: 18, height: 9, borderRadius: 5, border: '1px solid rgba(30,35,36,.2)', background: `linear-gradient(90deg,${KIND_STYLE[kind].stops.join(',')})` }} />
                  {KIND_STYLE[kind].label}
                </span>
              ))}
            </div>
          </div>
          {weekSessions.length === 0 ? (
            <Missing text="Son 7 günde gösterilecek oturum yok." />
          ) : (
            <div style={{ flex: 1, minHeight: 260 }}>
              <IsoWeek days={weekDays} sessions={weekSessions} callouts={callouts} />
            </div>
          )}
        </section>

        <section className="dtp-tile" style={{ background: PALETTE.sabi, color: '#EEF1F0' }}>
          <Label color="#B9C6C7">Uyku ortası (Mac)</Label>
          {sleep.all === null ? (
            <Missing color="#B9C6C7" />
          ) : (
            <>
              <div className="dtp-big" style={big(64)}>{formatClock(sleep.all)}</div>
              <div className="dtp-note" style={{ color: '#B9C6C7' }}>
                {sleep.weekday !== null && sleep.weekend !== null
                  ? `Hafta içi ${formatClock(sleep.weekday)} · hafta sonu ${formatClock(sleep.weekend)} · fark ${nf(1).format(clockDistance(sleep.weekday, sleep.weekend))} sa`
                  : 'Mac’in uykuda olduğu saatler; gerçek uykuyu kanıtlamaz.'}
              </div>
            </>
          )}
        </section>

        <section className="dtp-tile" style={{ background: PALETTE.nezuogusa, color: '#fff' }}>
          <Label color="#D8E3FA"><span lang="en">GitHub</span> · aralık</Label>
          <span aria-hidden="true" style={{ position: 'absolute', top: 14, right: 16, fontSize: 20 }}>↗</span>
          {github === null ? (
            <Missing color="#D8E3FA" />
          ) : (
            <>
              <div className="dtp-big" style={big(72)}>{compact.format(github)}</div>
              <div className="dtp-note" style={{ color: '#D8E3FA' }}>
                olay{commits !== null ? ` · ${compact.format(commits)} commit` : ''}
                {codeHour !== null ? ` · en yoğun ${String(codeHour).padStart(2, '0')}:00` : ''}
              </div>
            </>
          )}
        </section>

        <section className="dtp-tile" style={{ background: `linear-gradient(180deg, ${PALETTE.shiraUme} 0%, ${PALETTE.plum} 60%, ${PALETTE.dusk} 150%)` }}>
          <Label color="#3B2B40">Spotify · müzik & tür</Label>
          {music === null && (plays === null || plays === 0) ? (
            <Missing color="#3B2B40" />
          ) : (
            <>
              {music !== null && music > 0 ? (
                <div className="dtp-big" style={{ ...big(60), color: '#2E2233' }}>
                  {music >= 3600 ? nf(1).format(music / 3600) : nf(0).format(music / 60)}
                  <span style={{ fontSize: 22, letterSpacing: 0, marginLeft: 4 }}>{music >= 3600 ? 'sa' : 'dk'}</span>
                </div>
              ) : (
                <div className="dtp-big" style={{ ...big(60), color: '#2E2233' }}>
                  {compact.format(plays ?? 0)}
                  <span style={{ fontSize: 20, letterSpacing: 0, marginLeft: 5 }}>parça</span>
                </div>
              )}
              <div className="dtp-note" style={{ color: '#2E2233' }}>
                {music !== null && music > 0 && plays !== null ? `${compact.format(plays)} parça` : ''}
                {topGenres.length > 0
                  ? `${music !== null && music > 0 && plays !== null ? ' · ' : ''}En çok: ${topGenres.slice(0, 2).join(', ')}`
                  : ''}
              </div>
            </>
          )}
        </section>

        <section className="dtp-tile" style={{ gridColumn: 'span 2', background: '#FAFAF8', borderTop: '1px solid #DEDDD8', justifyContent: 'flex-start', gap: 12 }}>
          <Label>Zaman en çok nereye · aralığın yüzdesi</Label>
          {bars.length === 0 ? (
            <Missing text="Süre bilgisi olan kaynak yok." />
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'minmax(90px,150px) 56px 1fr', rowGap: 8, alignItems: 'center' }}>
              {bars.map((bar) => {
                const share = (bar.hours / rangeHours) * 100;
                const w = Math.max(4, (bar.hours / barMax) * 58);
                return (
                  <React.Fragment key={bar.field}>
                    <div style={{ fontSize: wide ? 22 : 17, fontWeight: 300, letterSpacing: '-.02em' }}>{bar.label}</div>
                    <div className="dtp-num" style={{ fontSize: 18, fontWeight: 300, textAlign: 'right', paddingRight: 12 }}>
                      {nf(0).format(share)}
                      <sup style={{ fontSize: 10 }}>%</sup>
                    </div>
                    <div style={{ position: 'relative', height: 34 }} title={`${nf(1).format(bar.hours)} saat`}>
                      <span
                        style={{
                          position: 'absolute',
                          inset: 0,
                          width: `${w}%`,
                          borderRadius: 2,
                          background: `linear-gradient(90deg, rgba(227,242,58,.3) 0%, ${PALETTE.neon} 18%, ${PALETTE.neonDeep} 62%, rgba(227,242,58,.6) 82%, rgba(227,242,58,0) 100%)`,
                        }}
                      />
                      <span style={{ position: 'absolute', left: `calc(${w}% + 10px)`, top: '50%', transform: 'translateY(-50%)', fontSize: 11, color: PALETTE.ink2, whiteSpace: 'nowrap' }}>
                        {nf(1).format(bar.hours)} sa · {bar.detail}
                      </span>
                    </div>
                  </React.Fragment>
                );
              })}
            </div>
          )}
          <Label>Kaynaklar üst üste binebilir</Label>
        </section>

        {contrast === null ? (
          <section className="dtp-tile" style={{ gridColumn: 'span 2', background: PALETTE.shiraUme }}>
            <Label>Hava ve etkinlik</Label>
            <Missing text="Karşılaştırma için yağışlı ve kuru saatlerin her birinden en az 6 bilinen saat gerekir." />
          </section>
        ) : (
          (() => {
            const meta = contrastLabel[contrast.field];
            const wet = contrast.wet * meta.scale;
            const dry = contrast.dry * meta.scale;
            const change = dry > 0 ? ((wet - dry) / dry) * 100 : null;
            const unit = <span style={{ fontSize: 20, letterSpacing: 0, marginLeft: 6 }}>{meta.unit}</span>;
            return (
              <>
                <section className="dtp-tile" style={{ background: `linear-gradient(180deg, ${PALETTE.usuku} 0%, ${PALETTE.minato} 130%)` }}>
                  <Label color="#2F3D40">{`Yağışlı saatler · ${contrast.wetHours} sa`}</Label>
                  {change !== null && (
                    <span aria-hidden="true" style={{ position: 'absolute', top: 14, right: 16, fontSize: 20 }}>{change >= 0 ? '↗' : '↘'}</span>
                  )}
                  <div className="dtp-big" style={big(64)}>
                    {nf(meta.digits).format(wet)}
                    {unit}
                  </div>
                  <div className="dtp-note" style={{ color: '#2F3D40' }}>
                    {meta.name}{change !== null ? ` · kuruya göre ${change >= 0 ? '+' : '−'}%${nf(0).format(Math.abs(change))}` : ''}
                  </div>
                </section>
                <section className="dtp-tile" style={{ background: PALETTE.shiraUme }}>
                  <Label>{`Kuru saatler · ${contrast.dryHours} sa`}</Label>
                  <div className="dtp-big" style={big(64)}>
                    {nf(meta.digits).format(dry)}
                    {unit}
                  </div>
                  <div className="dtp-note" style={{ color: PALETTE.ink2 }}>ilişki, neden değil · yağış ≥ 0,1 mm</div>
                </section>
              </>
            );
          })()
        )}
        <AiSummary facts={facts} wide={wide} />
      </div>

      <footer style={{ display: 'flex', justifyContent: 'space-between', gap: 12, borderTop: '1px solid #CFCFCA', marginTop: 18, paddingTop: 10 }}>
        <Label>Boş kutu veri yok demektir; 0 bilinen sıfırdır</Label>
        <Label>{`Developed by ${developer} · MIS 233 · Boğaziçi University`}</Label>
      </footer>
    </div>
  );
};
