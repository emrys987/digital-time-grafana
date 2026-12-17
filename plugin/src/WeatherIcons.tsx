import React from 'react';
import { describeWmoWeather, type WeatherDescriptor, type WeatherVisualKind } from './viewHelpers';

export { describeWmoWeather, type WeatherDescriptor, type WeatherVisualKind };

export const WeatherGlyph: React.FC<{ kind: WeatherVisualKind; size?: number }> = ({ kind, size = 16 }) => {
  switch (kind) {
    case 'sun':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <circle cx="12" cy="12" r="5" fill="#F59E0B" />
          <g stroke="#D97706" strokeWidth="2" strokeLinecap="round">
            <line x1="12" y1="2" x2="12" y2="4.5" />
            <line x1="12" y1="19.5" x2="12" y2="22" />
            <line x1="2" y1="12" x2="4.5" y2="12" />
            <line x1="19.5" y1="12" x2="22" y2="12" />
            <line x1="4.9" y1="4.9" x2="6.7" y2="6.7" />
            <line x1="17.3" y1="17.3" x2="19.1" y2="19.1" />
            <line x1="19.1" y1="4.9" x2="17.3" y2="6.7" />
            <line x1="6.7" y1="17.3" x2="4.9" y2="19.1" />
          </g>
        </svg>
      );
    case 'moon':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M19.5 14.5A7.5 7.5 0 0 1 9.5 4.5a7.5 7.5 0 1 0 10 10Z" fill="#FDE047" />
        </svg>
      );
    case 'partly_night':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M17 10.5A5 5 0 0 1 10.5 4a5 5 0 1 0 6.5 6.5Z" fill="#FDE047" />
          <path d="M7.5 19h9a3.5 3.5 0 0 0 .4-6.97A4.5 4.5 0 0 0 8.2 11a3.5 3.5 0 0 0-.7 8Z" fill="#CBD5E1" />
        </svg>
      );
    case 'mostly_sunny':
    case 'partly_cloudy':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <circle cx="9" cy="9" r="4" fill="#F59E0B" />
          <path d="M7.5 19h9.5a3.5 3.5 0 0 0 .3-6.98A4.8 4.8 0 0 0 8.1 10.8 3.6 3.6 0 0 0 7.5 19Z" fill="#94A3B8" />
        </svg>
      );
    case 'cloudy':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M6.5 18.5h11a4 4 0 0 0 .5-7.97A5.5 5.5 0 0 0 7.3 9.3a4 4 0 0 0-.8 9.2Z" fill="#64748B" />
        </svg>
      );
    case 'fog':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <g stroke="#64748B" strokeWidth="2.2" strokeLinecap="round">
            <line x1="4" y1="8" x2="20" y2="8" />
            <line x1="6" y1="12.5" x2="18" y2="12.5" />
            <line x1="4" y1="17" x2="19" y2="17" />
          </g>
        </svg>
      );
    case 'drizzle':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M6.5 15h10.5a3.5 3.5 0 0 0 .3-6.98A4.8 4.8 0 0 0 8 6.8 3.5 3.5 0 0 0 6.5 15Z" fill="#64748B" />
          <g stroke="#0284C7" strokeWidth="2" strokeLinecap="round">
            <line x1="9" y1="17.5" x2="8.2" y2="20" />
            <line x1="14.5" y1="17.5" x2="13.7" y2="20" />
          </g>
        </svg>
      );
    case 'rain':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M6.5 14.5h10.5a3.5 3.5 0 0 0 .3-6.98A4.8 4.8 0 0 0 8 6.3a3.5 3.5 0 0 0-1.5 8.2Z" fill="#475569" />
          <g stroke="#2563EB" strokeWidth="2" strokeLinecap="round">
            <line x1="8" y1="17" x2="7" y2="20.5" />
            <line x1="12" y1="17" x2="11" y2="20.5" />
            <line x1="16" y1="17" x2="15" y2="20.5" />
          </g>
        </svg>
      );
    case 'snow':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <g stroke="#0284C7" strokeWidth="2" strokeLinecap="round">
            <line x1="12" y1="3" x2="12" y2="21" />
            <line x1="4.2" y1="7.5" x2="19.8" y2="16.5" />
            <line x1="19.8" y1="7.5" x2="4.2" y2="16.5" />
          </g>
        </svg>
      );
    case 'storm':
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path d="M6.5 14h10.5a3.5 3.5 0 0 0 .3-6.98A4.8 4.8 0 0 0 8 5.8 3.5 3.5 0 0 0 6.5 14Z" fill="#475569" />
          <path d="M13 13.5 9.5 18h3l-1 4 4.5-5h-3l1-3.5Z" fill="#EAB308" />
        </svg>
      );
  }
};
