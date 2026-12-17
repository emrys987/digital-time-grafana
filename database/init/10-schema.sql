SET TIME ZONE 'UTC';

CREATE TABLE IF NOT EXISTS source_status (
    dataset_kind text NOT NULL CHECK (dataset_kind IN ('personal', 'synthetic')),
    source text NOT NULL,
    coverage_key text NOT NULL DEFAULT 'default',
    status text NOT NULL CHECK (status IN ('pending', 'complete', 'partial', 'error', 'not_available')),
    attempted_at_utc timestamptz,
    coverage_start_utc timestamptz,
    coverage_end_utc timestamptz,
    last_success_at_utc timestamptz,
    detail text,
    PRIMARY KEY (dataset_kind, source, coverage_key),
    CHECK (coverage_start_utc IS NULL OR coverage_end_utc IS NULL OR coverage_start_utc < coverage_end_utc)
);

CREATE TABLE IF NOT EXISTS activity_events (
    dataset_kind text NOT NULL CHECK (dataset_kind IN ('personal', 'synthetic')),
    source text NOT NULL,
    source_record_id text NOT NULL,
    event_type text NOT NULL,
    occurred_at_utc timestamptz NOT NULL,
    timestamp_precision text NOT NULL CHECK (timestamp_precision IN ('day', 'hour', 'minute', 'second', 'interval')),
    source_timezone text NOT NULL DEFAULT 'UTC',
    source_method text,
    repository text,
    course_label text,
    provider text,
    model text,
    input_tokens bigint CHECK (input_tokens IS NULL OR input_tokens >= 0),
    output_tokens bigint CHECK (output_tokens IS NULL OR output_tokens >= 0),
    total_tokens bigint CHECK (total_tokens IS NULL OR total_tokens >= 0),
    cost_amount numeric(16, 6) CHECK (cost_amount IS NULL OR cost_amount >= 0),
    cost_currency text,
    credits_used numeric(16, 6) CHECK (credits_used IS NULL OR credits_used >= 0),
    credit_unit text,
    application_name text,
    app_category text,
    operating_system text,
    start_utc timestamptz,
    end_utc timestamptz,
    duration_seconds bigint CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
    quantity numeric(16, 4) CHECK (quantity IS NULL OR quantity >= 0),
    unit text,
    location_id text,
    location_label text,
    temperature_c numeric(6, 2),
    precipitation_probability numeric(5, 2) CHECK (precipitation_probability IS NULL OR precipitation_probability BETWEEN 0 AND 100),
    precipitation_mm numeric(8, 3) CHECK (precipitation_mm IS NULL OR precipitation_mm >= 0),
    weather_code integer,
    data_kind text,
    source_model text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    collected_at_utc timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (dataset_kind, source, source_record_id),
    CHECK (start_utc IS NULL OR end_utc IS NULL OR start_utc < end_utc)
);

CREATE INDEX IF NOT EXISTS activity_events_time_idx ON activity_events (dataset_kind, occurred_at_utc);
CREATE INDEX IF NOT EXISTS activity_events_source_time_idx ON activity_events (dataset_kind, source, occurred_at_utc);

CREATE TABLE IF NOT EXISTS music_plays (
    dataset_kind text NOT NULL CHECK (dataset_kind IN ('personal', 'synthetic')),
    source_record_id text NOT NULL,
    played_at_utc timestamptz NOT NULL,
    source_timezone text NOT NULL DEFAULT 'UTC',
    source_method text NOT NULL CHECK (source_method IN ('api', 'export')),
    track_id text,
    track_name text NOT NULL,
    artist_key text NOT NULL,
    artist_id text,
    artist_name text NOT NULL,
    listened_ms bigint CHECK (listened_ms IS NULL OR listened_ms >= 0),
    track_duration_ms bigint CHECK (track_duration_ms IS NULL OR track_duration_ms >= 0),
    start_utc timestamptz,
    end_utc timestamptz,
    collected_at_utc timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (dataset_kind, source_record_id),
    CHECK ((start_utc IS NULL) = (end_utc IS NULL)),
    CHECK (start_utc IS NULL OR start_utc < end_utc)
);

ALTER TABLE music_plays ADD COLUMN IF NOT EXISTS track_duration_ms bigint CHECK (track_duration_ms IS NULL OR track_duration_ms >= 0);

CREATE INDEX IF NOT EXISTS music_plays_time_idx ON music_plays (dataset_kind, played_at_utc);
CREATE INDEX IF NOT EXISTS music_plays_artist_idx ON music_plays (dataset_kind, artist_key);

CREATE TABLE IF NOT EXISTS music_artists (
    dataset_kind text NOT NULL CHECK (dataset_kind IN ('personal', 'synthetic')),
    artist_key text NOT NULL,
    artist_name text NOT NULL,
    musicbrainz_artist_id text,
    match_status text NOT NULL CHECK (match_status IN ('matched', 'ambiguous', 'unmatched')),
    updated_at_utc timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (dataset_kind, artist_key),
    CHECK ((match_status = 'matched') = (musicbrainz_artist_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS music_artist_genres (
    dataset_kind text NOT NULL,
    artist_key text NOT NULL,
    genre_name text NOT NULL CHECK (length(trim(genre_name)) > 0),
    PRIMARY KEY (dataset_kind, artist_key, genre_name),
    FOREIGN KEY (dataset_kind, artist_key)
        REFERENCES music_artists(dataset_kind, artist_key) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS app_categories (
    category_id text PRIMARY KEY,
    display_name text NOT NULL
);

INSERT INTO app_categories (category_id, display_name) VALUES
    ('development', 'Development'),
    ('education', 'Education'),
    ('communication', 'Communication'),
    ('social_media', 'Social media'),
    ('entertainment', 'Entertainment'),
    ('productivity', 'Productivity'),
    ('utilities', 'Utilities'),
    ('uncategorized', 'Uncategorized')
ON CONFLICT (category_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS locations (
    location_id text PRIMARY KEY,
    label text NOT NULL,
    latitude numeric(8, 5),
    longitude numeric(8, 5),
    timezone text NOT NULL DEFAULT 'Europe/Istanbul',
    CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)
);

CREATE TABLE IF NOT EXISTS location_periods (
    period_id bigserial PRIMARY KEY,
    location_id text NOT NULL REFERENCES locations(location_id),
    starts_at_utc timestamptz NOT NULL,
    ends_at_utc timestamptz,
    UNIQUE (location_id, starts_at_utc),
    CHECK (ends_at_utc IS NULL OR starts_at_utc < ends_at_utc)
);

CREATE TABLE IF NOT EXISTS mood_entries (
    dataset_kind text NOT NULL CHECK (dataset_kind IN ('personal', 'synthetic')),
    entry_id uuid NOT NULL,
    logged_at_utc timestamptz NOT NULL DEFAULT now(),
    score smallint NOT NULL CHECK (score BETWEEN 1 AND 5),
    PRIMARY KEY (dataset_kind, entry_id)
);

CREATE INDEX IF NOT EXISTS mood_entries_time_idx ON mood_entries (dataset_kind, logged_at_utc);

-- Recreate the derived view so legacy AI usage columns disappear without deleting stored rows.
DROP VIEW IF EXISTS hourly_activity;
CREATE VIEW hourly_activity AS
WITH activity_raw AS (
    SELECT
        dataset_kind,
        date_trunc('hour', occurred_at_utc AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS bucket_utc,
        count(*) FILTER (WHERE source = 'github' AND timestamp_precision <> 'day')::integer AS github_events_raw,
        sum(quantity) FILTER (WHERE source = 'github' AND event_type = 'commit_push' AND timestamp_precision <> 'day') AS github_commits_raw,
        count(*) FILTER (WHERE source = 'github' AND event_type = 'commit_push' AND timestamp_precision <> 'day' AND quantity IS NULL)::integer AS github_commits_missing_raw,
        count(*) FILTER (WHERE source = 'github' AND event_type = 'pull_request' AND timestamp_precision <> 'day')::integer AS pull_requests_raw,
        count(*) FILTER (WHERE source = 'github' AND event_type = 'issue' AND timestamp_precision <> 'day')::integer AS issues_raw,
        count(*) FILTER (WHERE source = 'github' AND event_type LIKE 'code_review%' AND timestamp_precision <> 'day')::integer AS code_reviews_raw,
        avg(temperature_c) FILTER (WHERE source = 'weather') AS temperature_c,
        avg(precipitation_probability) FILTER (WHERE source = 'weather') AS precipitation_probability,
        sum(precipitation_mm) FILTER (WHERE source = 'weather') AS precipitation_mm,
        (max(weather_code) FILTER (WHERE source = 'weather'))::integer AS weather_code,
        count(*) FILTER (WHERE source = 'local_git')::integer AS local_git_commits_raw
    FROM activity_events
    WHERE source NOT IN ('ai_usage', 'screen_time', 'screen_time_web', 'calendar_ics', 'google_calendar', 'wakatime', 'browser_focus')
    GROUP BY dataset_kind,
             date_trunc('hour', occurred_at_utc AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
), duration_raw AS (
    SELECT
        e.dataset_kind,
        buckets.bucket_utc,
        sum(extract(epoch FROM least(e.end_utc, buckets.bucket_utc + interval '1 hour')
                            - greatest(e.start_utc, buckets.bucket_utc)))
            FILTER (WHERE e.source = 'screen_time') AS screen_seconds_raw,
        sum(extract(epoch FROM least(e.end_utc, buckets.bucket_utc + interval '1 hour')
                            - greatest(e.start_utc, buckets.bucket_utc)))
            FILTER (WHERE e.source IN ('calendar_ics', 'google_calendar')) AS class_seconds_raw,
        sum(extract(epoch FROM least(e.end_utc, buckets.bucket_utc + interval '1 hour')
                            - greatest(e.start_utc, buckets.bucket_utc)))
            FILTER (WHERE e.source = 'mac_power' AND e.event_type = 'system_sleep'
                      AND e.source_method = 'local_log_explicit_duration') AS mac_sleep_seconds_raw,
        sum(extract(epoch FROM least(e.end_utc, buckets.bucket_utc + interval '1 hour')
                            - greatest(e.start_utc, buckets.bucket_utc)))
            FILTER (WHERE e.source = 'wakatime') AS coding_seconds_raw,
        sum(extract(epoch FROM least(e.end_utc, buckets.bucket_utc + interval '1 hour')
                            - greatest(e.start_utc, buckets.bucket_utc)))
            FILTER (WHERE e.source = 'browser_focus') AS browser_focus_seconds_raw
    FROM activity_events e
    CROSS JOIN LATERAL generate_series(
        date_trunc('hour', e.start_utc AT TIME ZONE 'UTC') AT TIME ZONE 'UTC',
        date_trunc('hour', (e.end_utc - interval '1 microsecond') AT TIME ZONE 'UTC') AT TIME ZONE 'UTC',
        interval '1 hour'
    ) AS buckets(bucket_utc)
    WHERE (e.source IN ('screen_time', 'calendar_ics', 'google_calendar', 'wakatime', 'browser_focus')
       OR (e.source = 'mac_power' AND e.event_type = 'system_sleep'
           AND e.source_method = 'local_log_explicit_duration'))
      AND e.start_utc IS NOT NULL
      AND e.end_utc IS NOT NULL
    GROUP BY e.dataset_kind, buckets.bucket_utc
), music_raw AS (
    SELECT
        dataset_kind,
        date_trunc('hour', played_at_utc AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS bucket_utc,
        count(*)::integer AS spotify_play_count_raw,
        sum(COALESCE(listened_ms, track_duration_ms)) FILTER (WHERE COALESCE(listened_ms, track_duration_ms) IS NOT NULL) AS spotify_listened_ms_raw,
        count(*) FILTER (WHERE COALESCE(listened_ms, track_duration_ms) IS NULL)::integer AS spotify_duration_missing_raw
    FROM music_plays
    GROUP BY dataset_kind,
             date_trunc('hour', played_at_utc AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'
), coverage_raw AS (
    SELECT s.dataset_kind, buckets.bucket_utc
    FROM source_status s
    CROSS JOIN LATERAL generate_series(
        date_trunc('hour', s.coverage_start_utc AT TIME ZONE 'UTC') AT TIME ZONE 'UTC',
        date_trunc('hour', (s.coverage_end_utc - interval '1 microsecond') AT TIME ZONE 'UTC') AT TIME ZONE 'UTC',
        interval '1 hour'
    ) AS buckets(bucket_utc)
    WHERE s.status IN ('complete', 'partial')
      AND s.coverage_start_utc IS NOT NULL
      AND s.coverage_end_utc IS NOT NULL
      AND s.coverage_start_utc < s.coverage_end_utc
), bucket_keys AS (
    SELECT dataset_kind, bucket_utc FROM activity_raw
    UNION
    SELECT dataset_kind, bucket_utc FROM duration_raw
    UNION
    SELECT dataset_kind, bucket_utc FROM music_raw
    UNION
    SELECT dataset_kind, bucket_utc FROM coverage_raw
), raw AS (
    SELECT
        bucket_keys.dataset_kind,
        bucket_keys.bucket_utc,
        activity_raw.github_events_raw,
        activity_raw.github_commits_raw,
        activity_raw.github_commits_missing_raw,
        activity_raw.pull_requests_raw,
        activity_raw.issues_raw,
        activity_raw.code_reviews_raw,
        duration_raw.screen_seconds_raw,
        duration_raw.class_seconds_raw,
        duration_raw.mac_sleep_seconds_raw,
        duration_raw.coding_seconds_raw,
        duration_raw.browser_focus_seconds_raw,
        music_raw.spotify_play_count_raw,
        music_raw.spotify_listened_ms_raw,
        music_raw.spotify_duration_missing_raw,
        activity_raw.temperature_c,
        activity_raw.precipitation_probability,
        activity_raw.precipitation_mm,
        activity_raw.weather_code,
        activity_raw.local_git_commits_raw
    FROM bucket_keys
    LEFT JOIN activity_raw USING (dataset_kind, bucket_utc)
    LEFT JOIN duration_raw USING (dataset_kind, bucket_utc)
    LEFT JOIN music_raw USING (dataset_kind, bucket_utc)
)
SELECT
    raw.dataset_kind,
    raw.bucket_utc,
    CASE WHEN github_events_raw > 0 THEN github_events_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'github'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS github_events,
    CASE WHEN github_commits_raw IS NOT NULL OR github_commits_missing_raw > 0
         THEN CASE WHEN github_commits_missing_raw > 0 THEN NULL ELSE github_commits_raw END
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'github'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS github_commits,
    CASE WHEN pull_requests_raw > 0 THEN pull_requests_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'github'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS pull_requests,
    CASE WHEN issues_raw > 0 THEN issues_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'github'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS issues,
    CASE WHEN code_reviews_raw > 0 THEN code_reviews_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'github'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS code_reviews,
    CASE WHEN screen_seconds_raw IS NOT NULL THEN screen_seconds_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'screen_time'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS screen_seconds,
    CASE WHEN class_seconds_raw IS NOT NULL THEN class_seconds_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source IN ('calendar_ics', 'google_calendar')
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS class_seconds,
    temperature_c,
    precipitation_probability,
    precipitation_mm,
    CASE WHEN spotify_play_count_raw > 0 THEN spotify_play_count_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source IN ('spotify', 'listenbrainz')
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS spotify_play_count,
    CASE WHEN spotify_play_count_raw > 0
         THEN CASE WHEN spotify_duration_missing_raw > 0 THEN NULL ELSE COALESCE(spotify_listened_ms_raw, 0) / 1000.0 END
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'spotify'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS spotify_listened_seconds,
    CASE WHEN mac_sleep_seconds_raw IS NOT NULL THEN mac_sleep_seconds_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'mac_power'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS mac_sleep_seconds,
    CASE WHEN coding_seconds_raw IS NOT NULL THEN coding_seconds_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'wakatime'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS coding_seconds,
    CASE WHEN browser_focus_seconds_raw IS NOT NULL THEN browser_focus_seconds_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'browser_focus'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS browser_focus_seconds,
    CASE WHEN local_git_commits_raw > 0 THEN local_git_commits_raw
         WHEN EXISTS (SELECT 1 FROM source_status s WHERE s.dataset_kind = raw.dataset_kind AND s.source = 'local_git'
                      AND s.status IN ('complete', 'partial') AND s.coverage_start_utc <= raw.bucket_utc
                      AND s.coverage_end_utc >= raw.bucket_utc + interval '1 hour') THEN 0 ELSE NULL END AS local_git_commits,
    weather_code
FROM raw;

INSERT INTO source_status (dataset_kind, source, status, detail) VALUES
    ('personal', 'github', 'pending', 'Configure a read-only GitHub token to start collection.'),
    ('personal', 'screen_time', 'pending', 'Run the local macOS foreground app watcher, ActivityWatch sync, or CSV importer.'),
    ('personal', 'calendar_ics', 'pending', 'Import the ICS file to populate class intervals.'),
    ('personal', 'google_calendar', 'pending', 'Configure read-only Google Calendar OAuth credentials to sync live schedule intervals.'),
    ('personal', 'weather', 'pending', 'Configure a coarse location and date range.'),
    ('personal', 'spotify', 'pending', 'Connect read-only Spotify recently-played access or import an Extended Streaming History export.'),
    ('personal', 'listenbrainz', 'pending', 'Configure a ListenBrainz username for paginated listen history.'),
    ('personal', 'musicbrainz_genres', 'pending', 'MusicBrainz genre metadata has not been looked up.'),
    ('personal', 'mac_power', 'pending', 'Run the host-side macOS pmset importer to capture machine sleep intervals.'),
    ('personal', 'wakatime', 'pending', 'Configure a WakaTime or local Wakapi API key for IDE coding intervals.'),
    ('personal', 'browser_focus', 'pending', 'Connect the local browser focus extension to ingest-api (domain-only).'),
    ('personal', 'local_git', 'pending', 'Scan local git repositories for authored commit timestamps.'),
    ('synthetic', 'github', 'complete', 'Synthetic demonstration data only.'),
    ('synthetic', 'screen_time', 'complete', 'Synthetic demonstration data only.'),
    ('synthetic', 'calendar_ics', 'complete', 'Synthetic demonstration data only.'),
    ('synthetic', 'weather', 'complete', 'Synthetic demonstration data only.'),
    ('synthetic', 'spotify', 'complete', 'Synthetic demonstration data only.'),
    ('synthetic', 'musicbrainz_genres', 'complete', 'Synthetic demonstration genre labels only.'),
    ('synthetic', 'mac_power', 'complete', 'Synthetic demonstration data only.')
ON CONFLICT (dataset_kind, source, coverage_key) DO NOTHING;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO grafana_reader;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mood_writer') THEN
        GRANT SELECT, INSERT ON mood_entries TO mood_writer;
        GRANT SELECT ON hourly_activity, activity_events, music_plays, music_artists, music_artist_genres, app_categories TO mood_writer;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ingest_writer') THEN
        GRANT SELECT, INSERT, UPDATE ON activity_events, source_status TO ingest_writer;
    END IF;
END
$$;
