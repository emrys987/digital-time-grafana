import React from 'react';
import type { MoodEntry } from './studio';

export type LiveState = 'off' | 'connecting' | 'live' | 'retrying';

/** ws:// URL of the mood service's live stream. */
export function streamUrl(apiUrl: string): string {
  return `${apiUrl.replace(/\/+$/, '').replace(/^http/, 'ws')}/mood/stream`;
}

/** New mood entries pushed by the mood service over a WebSocket, with reconnect backoff. */
export function useLiveMood(apiUrl: string | null, datasetKind: string): { entries: MoodEntry[]; state: LiveState } {
  const [entries, setEntries] = React.useState<MoodEntry[]>([]);
  const [state, setState] = React.useState<LiveState>(apiUrl ? 'connecting' : 'off');

  React.useEffect(() => {
    if (!apiUrl || typeof WebSocket === 'undefined') {
      setState('off');
      return;
    }
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let attempt = 0;
    let stopped = false;

    const connect = () => {
      setState(attempt === 0 ? 'connecting' : 'retrying');
      socket = new WebSocket(streamUrl(apiUrl));
      socket.onopen = () => {
        attempt = 0;
        setState('live');
      };
      socket.onmessage = (event) => {
        try {
          const data = JSON.parse(String(event.data)) as { type?: string; score?: number; logged_at_utc?: string; dataset_kind?: string };
          if (data.type !== 'mood_entry' || data.dataset_kind !== datasetKind || !data.logged_at_utc) return;
          const time = new Date(data.logged_at_utc);
          const score = Number(data.score);
          if (Number.isNaN(time.getTime()) || !Number.isInteger(score)) return;
          setEntries((list) => [...list, { time, score }]);
        } catch {
          /* ignore malformed frames */
        }
      };
      socket.onclose = () => {
        if (stopped) return;
        attempt += 1;
        setState('retrying');
        timer = setTimeout(connect, Math.min(30_000, 1000 * 2 ** Math.min(attempt, 5)));
      };
    };
    connect();
    return () => {
      stopped = true;
      if (timer) clearTimeout(timer);
      socket?.close();
    };
  }, [apiUrl, datasetKind]);

  return { entries, state };
}
