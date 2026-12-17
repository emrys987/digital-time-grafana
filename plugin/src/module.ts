import { PanelPlugin } from '@grafana/data';
import { DEFAULT_DEVELOPER, TimeMapPanel, type TimeMapOptions } from './TimeMapPanel';

export const plugin = new PanelPlugin<TimeMapOptions>(TimeMapPanel).setPanelOptions((builder) =>
  builder
    .addTextInput({
      path: 'title',
      name: 'Panel title',
      defaultValue: 'Saatlik zaman dağılımı',
    })
    .addTextInput({
      path: 'developerName',
      name: 'Developer name',
      defaultValue: DEFAULT_DEVELOPER,
    })
    .addSelect({
      path: 'viewMode',
      name: 'Display mode',
      defaultValue: 'studio',
      settings: {
        options: [
          { label: 'Studio (blocks + 3D week)', value: 'studio' },
          { label: 'Weekly rhythm heatmap (+ weather icons)', value: 'heatmap' },
          { label: 'GitHub annual contribution calendar', value: 'github_calendar' },
          { label: 'Weekly course schedule timetable', value: 'schedule' },
          { label: 'Hourly table', value: 'table' },
        ],
      },
    })
    .addSelect({
      path: 'defaultMetric',
      name: 'Default heatmap metric',
      defaultValue: 'github_events',
      settings: {
        options: [
          { label: 'GitHub events', value: 'github_events' },
          { label: 'Spotify music', value: 'spotify' },
          { label: 'Screen time', value: 'screen_seconds' },
          { label: 'Class duration', value: 'class_seconds' },
          { label: 'Mac sleep minutes', value: 'mac_sleep_seconds' },
          { label: 'Weather icons', value: 'weather' },
        ],
      },
    })
    .addBooleanSwitch({
      path: 'showMood',
      name: 'Show mood buttons (studio)',
      description: 'Flat neon 1–5 blocks. Clicks go to the local mood service, because Grafana only reads the database.',
      defaultValue: true,
    })
    .addTextInput({
      path: 'moodApiUrl',
      name: 'Mood service URL',
      defaultValue: 'http://127.0.0.1:8091',
      showIf: (options) => options.showMood !== false,
    })
    .addBooleanSwitch({
      path: 'showWeather',
      name: 'Show weather context',
      defaultValue: true,
    })
    .addNumberInput({
      path: 'rowsToShow',
      name: 'Rows to show',
      defaultValue: 24,
      settings: { min: 5, max: 168, step: 1 },
    })
);
