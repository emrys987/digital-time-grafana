import React from 'react';
import type { DataSourcePluginOptionsEditorProps, QueryEditorProps } from '@grafana/data';
import type { MoodDataSource, MoodOptions, MoodQuery } from './datasource';
import { DEFAULT_URL } from './mood';

const row: React.CSSProperties = { display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', padding: '4px 0' };
const label: React.CSSProperties = { fontSize: 12, fontWeight: 500, minWidth: 110 };
const input: React.CSSProperties = { padding: '4px 8px', fontSize: 13, minWidth: 260 };

export const ConfigEditor: React.FC<DataSourcePluginOptionsEditorProps<MoodOptions>> = ({ options, onOptionsChange }) => (
  <div>
    <div style={row}>
      <label style={label} htmlFor="mood-url">Duygu servisi URL</label>
      <input
        id="mood-url"
        style={input}
        value={options.jsonData.moodUrl ?? ''}
        placeholder={DEFAULT_URL}
        onChange={(event) => onOptionsChange({ ...options, jsonData: { ...options.jsonData, moodUrl: event.currentTarget.value } })}
      />
    </div>
    <p style={{ fontSize: 12, opacity: 0.75, margin: '6px 0 0' }}>
      Tarayıcı servise doğrudan bağlanır; Grafana adresi servisin MOOD_ALLOWED_ORIGINS listesinde olmalı. Servis yalnızca 127.0.0.1'de dinler.
    </p>
  </div>
);

export const QueryEditor: React.FC<QueryEditorProps<MoodDataSource, MoodQuery, MoodOptions>> = ({ query, onChange, onRunQuery }) => {
  const set = (patch: Partial<MoodQuery>) => {
    onChange({ ...query, ...patch });
    onRunQuery();
  };
  return (
    <div style={row}>
      <label style={label} htmlFor={`kind-${query.refId}`}>Veri seti</label>
      <select id={`kind-${query.refId}`} value={query.datasetKind ?? 'personal'} onChange={(e) => set({ datasetKind: e.currentTarget.value as MoodQuery['datasetKind'] })}>
        <option value="personal">Kişisel</option>
        <option value="synthetic">Sentetik (demo)</option>
      </select>
      <label style={label} htmlFor={`agg-${query.refId}`}>Gösterim</label>
      <select id={`agg-${query.refId}`} value={query.aggregate ?? 'raw'} onChange={(e) => set({ aggregate: e.currentTarget.value as MoodQuery['aggregate'] })}>
        <option value="raw">Her kayıt</option>
        <option value="daily">Günlük ortalama (boş gün = bilinmiyor)</option>
      </select>
    </div>
  );
};
