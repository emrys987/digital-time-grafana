import React from 'react';
import type { Field } from '@grafana/data';
import { CSS, Label } from './StudioView';
import { buildYearGrid, type CalendarCell } from './viewHelpers';

export { buildYearGrid, type CalendarCell };

const GH_LEVELS = ['#161B22', '#0E4429', '#006D32', '#26A641', '#39D353'];

function levelColor(count: number, maxCount: number): string {
  if (count <= 0) return GH_LEVELS[0];
  if (maxCount <= 1) return GH_LEVELS[4];
  const ratio = count / maxCount;
  if (ratio <= 0.25) return GH_LEVELS[1];
  if (ratio <= 0.5) return GH_LEVELS[2];
  if (ratio <= 0.75) return GH_LEVELS[3];
  return GH_LEVELS[4];
}

export const GitHubCalendarView: React.FC<{
  fields: Field[];
  developer: string;
  width: number;
  height: number;
}> = ({ fields, developer, width, height }) => {
  const dayField = fields.find((f) => f.name === 'day');
  const countField = fields.find((f) => f.name === 'contributions');

  const { weeks, monthHeaders, total, maxCount } = React.useMemo(() => {
    const map = new Map<string, number>();
    let max = 0;
    const len = dayField?.values.length ?? 0;
    for (let i = 0; i < len; i++) {
      const rawDay = String(dayField?.values[i] ?? '').slice(0, 10);
      const val = Number(countField?.values[i] ?? 0);
      if (rawDay && Number.isFinite(val)) {
        map.set(rawDay, val);
        if (val > max) max = val;
      }
    }
    const built = buildYearGrid(map);
    return { ...built, maxCount: max };
  }, [dayField, countField]);

  const cellSize = width >= 900 ? 12 : 10;
  const gap = 3;

  return (
    <div
      className="dtp"
      lang="tr"
      style={{
        width,
        height,
        overflow: 'auto',
        boxSizing: 'border-box',
        background: '#0D1117',
        color: '#E6EDF3',
        padding: '16px 20px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
      }}
    >
      <style>{CSS}</style>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <Label color="#8B949E">GitHub · Yıllık katkı ısı haritası</Label>
          <div style={{ fontSize: 20, fontWeight: 500, marginTop: 2, color: '#E6EDF3' }}>
            Son 1 yılda <span style={{ color: '#39D353', fontWeight: 600 }}>{total}</span> katkı
          </div>
        </div>
        <span className="dtp-label" style={{ fontSize: 10, color: '#8B949E' }}>Developed by {developer}</span>
      </header>

      <div style={{ overflowX: 'auto', padding: '10px 0 4px' }}>
        <div style={{ display: 'inline-block' }}>
          <div style={{ position: 'relative', height: 16, marginLeft: 34, marginBottom: 4 }}>
            {monthHeaders.map((m) => (
              <span
                key={`${m.label}-${m.col}`}
                style={{
                  position: 'absolute',
                  left: m.col * (cellSize + gap),
                  fontSize: 11,
                  color: '#8B949E',
                }}
              >
                {m.label}
              </span>
            ))}
          </div>

          <div style={{ display: 'flex', gap: 6 }}>
            <div
              style={{
                display: 'grid',
                gridTemplateRows: `repeat(7, ${cellSize}px)`,
                gap,
                width: 28,
                fontSize: 10,
                color: '#8B949E',
                alignItems: 'center',
              }}
            >
              <span />
              <span>Mon</span>
              <span />
              <span>Wed</span>
              <span />
              <span>Fri</span>
              <span />
            </div>

            <div style={{ display: 'flex', gap }} role="grid" aria-label="GitHub yıllık katkı takvimi">
              {weeks.map((week, wIdx) => (
                <div key={`w-${wIdx}`} style={{ display: 'grid', gridTemplateRows: `repeat(7, ${cellSize}px)`, gap }}>
                  {week.map((cell, dIdx) =>
                    cell === null ? (
                      <div key={`empty-${wIdx}-${dIdx}`} style={{ width: cellSize, height: cellSize }} />
                    ) : (
                      <div
                        key={cell.date}
                        role="gridcell"
                        title={`${cell.date} — ${cell.count} katkı`}
                        aria-label={`${cell.date} — ${cell.count} katkı`}
                        style={{
                          width: cellSize,
                          height: cellSize,
                          borderRadius: 2.5,
                          background: levelColor(cell.count, maxCount),
                          outline: '1px solid rgba(255,255,255,0.04)',
                        }}
                      />
                    ),
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      <footer style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11, color: '#8B949E' }}>
        <span>GitHub GraphQL + Events birleşimi</span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          <span>Less</span>
          {GH_LEVELS.map((bg) => (
            <span key={bg} style={{ width: 11, height: 11, borderRadius: 2, background: bg, display: 'inline-block' }} />
          ))}
          <span>More</span>
        </div>
      </footer>
    </div>
  );
};
