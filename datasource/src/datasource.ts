import {
  createDataFrame,
  DataSourceApi,
  FieldType,
  type DataQuery,
  type DataQueryRequest,
  type DataQueryResponse,
  type DataSourceInstanceSettings,
  type DataSourceJsonData,
  type TestDataSourceResponse,
} from '@grafana/data';
import { baseUrl, dailyMeans, daysFor, describeFailure, entriesUrl, parseEntries, type Aggregate, type DatasetKind } from './mood';

export interface MoodQuery extends DataQuery {
  datasetKind?: DatasetKind;
  aggregate?: Aggregate;
}

export interface MoodOptions extends DataSourceJsonData {
  moodUrl?: string;
}

export const DEFAULT_QUERY: Partial<MoodQuery> = { datasetKind: 'personal', aggregate: 'raw' };

export class MoodDataSource extends DataSourceApi<MoodQuery, MoodOptions> {
  readonly moodUrl: string;

  constructor(settings: DataSourceInstanceSettings<MoodOptions>) {
    super(settings);
    this.moodUrl = baseUrl(settings.jsonData?.moodUrl);
  }

  getDefaultQuery(): Partial<MoodQuery> {
    return DEFAULT_QUERY;
  }

  private async getJson(url: string): Promise<unknown> {
    let response: Response;
    try {
      response = await fetch(url, { headers: { Accept: 'application/json' } });
    } catch {
      throw new Error(describeFailure(this.moodUrl, null));
    }
    const body = await response.json().catch(() => undefined);
    if (!response.ok) throw new Error(describeFailure(this.moodUrl, response.status, body));
    return body;
  }

  async query(request: DataQueryRequest<MoodQuery>): Promise<DataQueryResponse> {
    const from = request.range.from.valueOf();
    const to = request.range.to.valueOf();
    const days = daysFor(from, to);
    const data = await Promise.all(
      request.targets
        .filter((target) => !target.hide)
        .map(async (target) => {
          const kind = target.datasetKind ?? 'personal';
          const rows = parseEntries(await this.getJson(entriesUrl(this.moodUrl, days, kind))).filter((row) => row.time >= from && row.time <= to);
          const series = target.aggregate === 'daily' ? dailyMeans(rows, from, to, request.timezone && request.timezone !== 'browser' ? request.timezone : 'Europe/Istanbul') : rows;
          return createDataFrame({
            refId: target.refId,
            name: kind === 'synthetic' ? 'mood (synthetic)' : 'mood',
            fields: [
              { name: 'time', type: FieldType.time, values: series.map((row) => row.time) },
              { name: 'mood_score', type: FieldType.number, values: series.map((row) => row.score), config: { min: 1, max: 5, displayName: 'Duygu (1–5)' } },
            ],
          });
        })
    );
    return { data };
  }

  async testDatasource(): Promise<TestDataSourceResponse> {
    try {
      await this.getJson(`${this.moodUrl}/health`);
      const body = (await this.getJson(entriesUrl(this.moodUrl, 7, 'personal'))) as { entries?: unknown[] };
      return { status: 'success', message: `Duygu servisi çalışıyor · son 7 günde ${body.entries?.length ?? 0} kayıt.` };
    } catch (error) {
      return { status: 'error', message: error instanceof Error ? error.message : String(error) };
    }
  }
}
