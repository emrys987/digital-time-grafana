import React from 'react';
import type { Field } from '@grafana/data';
import { CSS, Label, PALETTE } from './StudioView';
import { splitCourseLabel } from './viewHelpers';

export { splitCourseLabel };

const TZ = 'Europe/Istanbul';
const WEEKDAYS = [
  { key: 1, name: 'Pazartesi', short: 'Pzt' },
  { key: 2, name: 'Salı', short: 'Sal' },
  { key: 3, name: 'Çarşamba', short: 'Çar' },
  { key: 4, name: 'Perşembe', short: 'Per' },
  { key: 5, name: 'Cuma', short: 'Cum' },
];

const COURSE_PALETTE = [
  { bg: '#DCE8FA', border: '#4D80E6', ink: '#172B4D' },
  { bg: '#DFEAD6', border: '#6A994E', ink: '#1E3518' },
  { bg: '#F2DFEC', border: '#B5628F', ink: '#3B1C32' },
  { bg: '#FBF0C9', border: '#D99B26', ink: '#422B05' },
  { bg: '#DAE9EA', border: '#4D8B91', ink: '#153438' },
  { bg: '#E8E2F4', border: '#7C5CBF', ink: '#281B47' },
];

export interface ParsedCourseSlot {
  code: string;
  title: string;
  weekday: number; // 1 = Mon .. 5 = Fri
  dateIso: string;
  startHour: number;
  endHour: number;
  timeText: string;
}

function localParts(date: Date): { dateIso: string; weekday: number; hourFloat: number; hhmm: string } {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: TZ,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(date);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? '';
  const wdMap: Record<string, number> = { Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6, Sun: 7 };
  const h = Number(get('hour')) % 24;
  const m = Number(get('minute'));
  return {
    dateIso: `${get('year')}-${get('month')}-${get('day')}`,
    weekday: wdMap[get('weekday')] ?? 1,
    hourFloat: h + m / 60,
    hhmm: `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`,
  };
}

function mondayOf(dateIso: string): string {
  const d = new Date(`${dateIso}T12:00:00Z`);
  const day = d.getUTCDay() || 7;
  const monday = new Date(d.getTime() - (day - 1) * 86_400_000);
  return monday.toISOString().slice(0, 10);
}

export const ScheduleView: React.FC<{
  fields: Field[];
  developer: string;
  width: number;
  height: number;
}> = ({ fields, developer, width, height }) => {
  const courseField = fields.find((f) => f.name === 'course_label' || f.name === 'ders');
  const startField = fields.find((f) => f.name === 'start_utc');
  const endField = fields.find((f) => f.name === 'end_utc');

  const { slots, weekLabel, totalHours, colorMap } = React.useMemo(() => {
    const byWeek = new Map<string, ParsedCourseSlot[]>();
    const len = courseField?.values.length ?? 0;
    for (let i = 0; i < len; i++) {
      const label = String(courseField?.values[i] ?? '').trim();
      const sRaw = startField?.values[i];
      const eRaw = endField?.values[i];
      const sDate = sRaw instanceof Date ? sRaw : new Date(typeof sRaw === 'number' ? sRaw : String(sRaw ?? ''));
      const eDate = eRaw instanceof Date ? eRaw : new Date(typeof eRaw === 'number' ? eRaw : String(eRaw ?? ''));
      if (!label || Number.isNaN(sDate.getTime()) || Number.isNaN(eDate.getTime()) || eDate <= sDate) {
        continue;
      }
      const sLocal = localParts(sDate);
      const eLocal = localParts(eDate);
      if (sLocal.weekday < 1 || sLocal.weekday > 5) {
        continue;
      }
      const { code, title } = splitCourseLabel(label);
      const wk = mondayOf(sLocal.dateIso);
      const list = byWeek.get(wk) ?? [];
      list.push({
        code,
        title,
        weekday: sLocal.weekday,
        dateIso: sLocal.dateIso,
        startHour: sLocal.hourFloat,
        endHour: Math.max(sLocal.hourFloat + 0.5, eLocal.hourFloat),
        timeText: `${sLocal.hhmm} – ${eLocal.hhmm}`,
      });
      byWeek.set(wk, list);
    }

    const weeks = [...byWeek.keys()].sort();
    const chosenWeek = weeks[weeks.length - 1] ?? '';
    const active = chosenWeek ? byWeek.get(chosenWeek) ?? [] : [];
    const codes = [...new Set(active.map((s) => s.code))].sort();
    const cMap = new Map(codes.map((code, idx) => [code, COURSE_PALETTE[idx % COURSE_PALETTE.length]]));
    const hours = active.reduce((acc, s) => acc + (s.endHour - s.startHour), 0);

    let wLabel = 'Seçili hafta';
    if (chosenWeek) {
      const mon = new Date(`${chosenWeek}T12:00:00Z`);
      const fri = new Date(mon.getTime() + 4 * 86_400_000);
      const fmt = new Intl.DateTimeFormat('tr-TR', { day: 'numeric', month: 'short', timeZone: 'UTC' });
      wLabel = `${fmt.format(mon)} – ${fmt.format(fri)}`;
    }
    return { slots: active, weekLabel: wLabel, totalHours: hours, colorMap: cMap };
  }, [courseField, startField, endField]);

  const minHour = 8;
  const maxHour = 19;
  const span = maxHour - minHour;
  const hours = Array.from({ length: span + 1 }, (_, idx) => minHour + idx);
  const gridHeight = Math.max(260, height - 110);

  return (
    <div className="dtp" lang="tr" style={{ width, height, overflow: 'auto', boxSizing: 'border-box', padding: '18px 22px' }}>
      <style>{CSS}</style>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 12, flexWrap: 'wrap', borderBottom: '1px solid #CFCFCA', paddingBottom: 10, marginBottom: 14 }}>
        <div>
          <Label>{`Ders programı · ${weekLabel} · Europe/Istanbul`}</Label>
          <h2 style={{ margin: '3px 0 0', fontSize: 26, fontWeight: 500, letterSpacing: '-.03em' }}>
            Haftalık <em style={{ fontWeight: 200, fontStyle: 'italic' }}>ders takvimi</em>
            {totalHours > 0 && (
              <span style={{ fontSize: 13, fontWeight: 400, color: PALETTE.ink2, marginLeft: 12 }}>
                toplam {totalHours.toFixed(0)} saat
              </span>
            )}
          </h2>
        </div>
        <span className="dtp-label" style={{ fontSize: 10, color: PALETTE.ink2 }}>Developed by {developer}</span>
      </header>

      {slots.length === 0 ? (
        <div className="dtp-note" style={{ color: PALETTE.ink2, padding: '20px 0' }}>
          Bu dönem için içe aktarılmış ders aralığı bulunamadı.
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '48px repeat(5, minmax(130px, 1fr))', gap: 8, minWidth: 720 }}>
          <div />
          {WEEKDAYS.map((day) => (
            <div key={day.key} className="dtp-label" style={{ fontSize: 11, color: PALETTE.ink, paddingBottom: 4, borderBottom: '2px solid #1E2324' }}>
              {width >= 900 ? day.name : day.short}
            </div>
          ))}

          <div style={{ position: 'relative', height: gridHeight }}>
            {hours.map((h) => (
              <div
                key={h}
                className="dtp-num"
                style={{
                  position: 'absolute',
                  top: `${((h - minHour) / span) * 100}%`,
                  transform: 'translateY(-50%)',
                  fontSize: 10,
                  color: PALETTE.ink2,
                }}
              >
                {`${String(h).padStart(2, '0')}:00`}
              </div>
            ))}
          </div>

          {WEEKDAYS.map((day) => {
            const daySlots = slots.filter((s) => s.weekday === day.key);
            return (
              <div
                key={`col-${day.key}`}
                style={{
                  position: 'relative',
                  height: gridHeight,
                  background: '#FAFAF8',
                  boxShadow: 'inset 0 0 0 1px #E2E1DC',
                }}
              >
                {hours.slice(1, -1).map((h) => (
                  <div
                    key={`line-${h}`}
                    style={{
                      position: 'absolute',
                      left: 0,
                      right: 0,
                      top: `${((h - minHour) / span) * 100}%`,
                      borderTop: '1px dashed #E6E5E0',
                    }}
                  />
                ))}
                {daySlots.map((slot, idx) => {
                  const topPct = Math.max(0, ((slot.startHour - minHour) / span) * 100);
                  const heightPct = Math.min(100 - topPct, ((slot.endHour - slot.startHour) / span) * 100);
                  const styleColor = colorMap.get(slot.code) ?? COURSE_PALETTE[0];
                  return (
                    <div
                      key={`${slot.code}-${idx}`}
                      title={`${slot.code} ${slot.title} (${slot.timeText})`}
                      style={{
                        position: 'absolute',
                        left: 4,
                        right: 4,
                        top: `calc(${topPct}% + 1px)`,
                        height: `calc(${heightPct}% - 2px)`,
                        background: styleColor.bg,
                        borderLeft: `3px solid ${styleColor.border}`,
                        color: styleColor.ink,
                        padding: '5px 7px',
                        boxSizing: 'border-box',
                        overflow: 'hidden',
                        display: 'flex',
                        flexDirection: 'column',
                        justifyContent: 'space-between',
                      }}
                    >
                      <div>
                        <div className="dtp-label" style={{ fontSize: 11, letterSpacing: '.03em' }}>{slot.code}</div>
                        {slot.title && heightPct >= 14 && (
                          <div style={{ fontSize: 10.5, lineHeight: 1.2, marginTop: 2, opacity: 0.88 }}>{slot.title}</div>
                        )}
                      </div>
                      <div className="dtp-num" style={{ fontSize: 10, fontWeight: 600, opacity: 0.82 }}>{slot.timeText}</div>
                    </div>
                  );
                })}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
