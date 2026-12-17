import React from 'react';
import { formatClock, type Session, type SessionKind } from './studio';

export const KIND_STYLE: Record<SessionKind, { label: string; stops: string[] }> = {
  sleep: { label: 'Mac uykuda', stops: ['#A9BBBD', '#80989B', '#47585C'] },
  class: { label: 'Ders', stops: ['#E4ECDA', '#C8D5BB', '#A9BC97'] },
  screen: { label: 'Ekran', stops: ['#F7FBC9', '#E3F23A', '#C2D118'] },
  music: { label: 'Spotify', stops: ['#F7C9E2', '#E8A9CF', '#FFFFFF', '#6E4F78'] },
  code: { label: 'GitHub', stops: ['#C9D8F7', '#7FA7EE', '#4D80E6'] },
  ai: { label: 'AI', stops: ['#EBDDF8', '#C9A3E6', '#8E6BB8'] },
};

const C = Math.cos(Math.PI / 6);
const S = 21;
const TRACK = 1.25;
const GAP = 2.35;
const DEPTH = 11;
const INK = '#1E2324';

type Pt = [number, number];

function capsule(a: number, b: number, y: number, h: number, project: (x: number, y: number) => Pt): Pt[] {
  const r = h / 2;
  const pts: Pt[] = [];
  for (let t = 0; t <= 16; t++) {
    const an = -Math.PI / 2 - (Math.PI * t) / 16;
    pts.push(project(a + r + r * Math.cos(an), y + r + r * Math.sin(an)));
  }
  for (let t = 0; t <= 16; t++) {
    const an = Math.PI / 2 - (Math.PI * t) / 16;
    pts.push(project(b - r + r * Math.cos(an), y + r + r * Math.sin(an)));
  }
  return pts;
}

function pathOf(pts: Pt[], dy = 0): string {
  return 'M' + pts.map(([x, y]) => `${x.toFixed(1)},${(y + dy).toFixed(1)}`).join('L') + 'Z';
}

function dayLabel(day: string): string {
  return new Intl.DateTimeFormat('tr-TR', { weekday: 'short', timeZone: 'UTC' })
    .format(new Date(`${day}T12:00:00Z`))
    .toLocaleUpperCase('tr-TR');
}

/** A week drawn as isometric capsules: one track per day, one coloured capsule per session. */
export const IsoWeek: React.FC<{ days: string[]; sessions: Session[]; callouts: Session[] }> = ({ days, sessions, callouts }) => {
  const uid = React.useId().replace(/[^a-zA-Z0-9]/g, '');
  const rows = Math.max(days.length, 1);
  const depthSpan = (rows - 1) * GAP + TRACK;
  const ox = depthSpan * C * S + 62;
  const oy = 84;
  const width = ox + 24.4 * C * S + 24;
  const height = oy + (24.4 + depthSpan) * 0.5 * S + DEPTH + 34;
  const project = (x: number, y: number): Pt => [ox + (x - y) * C * S, oy + (x + y) * 0.5 * S];
  const rowOf = new Map(days.map((day, index) => [day, index]));

  const tracks: React.ReactNode[] = [];
  const defs: React.ReactNode[] = [];
  let gradientIndex = 0;

  days.forEach((day, index) => {
    const y = index * GAP;
    const track = capsule(-0.3, 24.3, y, TRACK, project);
    const [lx, ly] = project(-0.9, y + TRACK / 2);
    tracks.push(
      <g key={`track-${day}`}>
        <path d={pathOf(track, DEPTH)} fill="#E6E5E0" stroke={INK} strokeWidth={1.1} />
        <path d={pathOf(track)} fill="#FBFBF9" stroke={INK} strokeWidth={1.1} />
        {[6, 12, 18].map((hour) => {
          const [x1, y1] = project(hour, y + 0.15);
          const [x2, y2] = project(hour, y + TRACK - 0.15);
          return <line key={hour} x1={x1} y1={y1} x2={x2} y2={y2} stroke="#D5D4CF" />;
        })}
        <text x={lx} y={ly + 4} textAnchor="end" className="dtp-label" fontSize={11} fill="#5E6A6C">
          {dayLabel(day)}
        </text>
      </g>
    );
    for (const session of sessions.filter((item) => item.day === day)) {
      const stops = KIND_STYLE[session.kind].stops;
      const end = Math.max(session.end, session.start + 0.45);
      const cap = capsule(session.start, end, y + 0.08, TRACK - 0.16, project);
      const id = `${uid}g${gradientIndex++}`;
      const [x1, y1] = project(session.start, y + TRACK / 2);
      const [x2, y2] = project(end, y + TRACK / 2);
      defs.push(
        <linearGradient key={id} id={id} gradientUnits="userSpaceOnUse" x1={x1} y1={y1} x2={x2} y2={y2}>
          {stops.map((color, i) => (
            <stop key={i} offset={i / (stops.length - 1)} stopColor={color} />
          ))}
        </linearGradient>,
        <clipPath key={`${id}c`} id={`${id}c`}>
          <path d={pathOf(cap)} />
        </clipPath>
      );
      tracks.push(
        <g key={`${id}s`}>
          <title>{`${KIND_STYLE[session.kind].label} · ${formatClock(session.start)}–${formatClock(session.end)}`}</title>
          <path d={pathOf(cap, DEPTH - 3)} fill={stops[stops.length - 1]} opacity={0.85} />
          <g clipPath={`url(#${id}c)`}>
            <path d={pathOf(cap)} fill={`url(#${id})`} filter={`url(#${uid}soft)`} />
          </g>
          <path d={pathOf(cap)} fill="none" stroke="rgba(30,35,36,.25)" />
        </g>
      );
    }
  });

  const axis = [0, 6, 12, 18, 24].map((hour) => {
    const [x, y] = project(hour, depthSpan);
    return (
      <text key={hour} x={x - 6} y={y + DEPTH + 22} className="dtp-label" fontSize={10} fill="#5E6A6C">
        {`${String(hour).padStart(2, '0')}:00`}
      </text>
    );
  });

  const labels = callouts
    .filter((session) => rowOf.has(session.day))
    .map((session, index) => {
      const [x, y] = project((session.start + session.end) / 2, (rowOf.get(session.day) as number) * GAP);
      const text = `${formatClock(session.start)}–${formatClock(session.end)}`;
      const top = y - (index % 2 === 0 ? 50 : 72);
      const w = text.length * 7 + 18;
      return (
        <g key={`label-${index}`}>
          <line x1={x} y1={y} x2={x} y2={top + 24} stroke={INK} strokeWidth={1.3} />
          <rect x={x - w / 2} y={top} width={w} height={24} rx={8} fill="#fff" stroke={INK} strokeWidth={1.3} />
          <text x={x} y={top + 16} textAnchor="middle" fontSize={12} fontWeight={500} fill={INK} className="dtp-num">
            {text}
          </text>
        </g>
      );
    });

  return (
    <svg viewBox={`0 0 ${width.toFixed(0)} ${height.toFixed(0)}`} style={{ width: '100%', height: '100%', display: 'block' }} role="img" aria-label="Haftanın saat saat oturumları">
      <defs>
        <filter id={`${uid}soft`} x="-5%" y="-20%" width="110%" height="140%">
          <feGaussianBlur stdDeviation={2.2} />
        </filter>
        {defs}
      </defs>
      {tracks}
      {axis}
      {labels}
    </svg>
  );
};
