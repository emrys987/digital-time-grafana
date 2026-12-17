import { DataSourcePlugin } from '@grafana/data';
import { MoodDataSource, type MoodOptions, type MoodQuery } from './datasource';
import { ConfigEditor, QueryEditor } from './editors';

export const plugin = new DataSourcePlugin<MoodDataSource, MoodQuery, MoodOptions>(MoodDataSource)
  .setConfigEditor(ConfigEditor)
  .setQueryEditor(QueryEditor);
