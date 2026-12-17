INSERT INTO activity_events
    (dataset_kind, source, source_record_id, event_type, occurred_at_utc, timestamp_precision,
     source_timezone, repository, provider, model, input_tokens, output_tokens, total_tokens,
     cost_amount, cost_currency, application_name, app_category, operating_system,
     course_label, start_utc, end_utc, duration_seconds, quantity, unit, location_id,
     location_label, temperature_c, precipitation_probability, precipitation_mm, weather_code,
     data_kind, source_model, source_method)
VALUES
    ('synthetic','github','demo:commit-1','commit_push','2026-12-01 07:20:00+00','second','UTC','demo/sample-repo',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,2,'commit',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','github','demo:pr-1','pull_request','2026-12-01 08:12:00+00','second','UTC','demo/sample-repo',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,1,'event',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','screen_time','demo:screen-1','app_usage','2026-12-01 09:00:00+00','interval','Europe/Istanbul',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'Demo social app','social_media','Android',NULL,'2026-12-01 09:00:00+03','2026-12-01 09:30:00+03',1800,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','calendar_ics','demo:class-1','class','2026-12-01 10:00:00+00','interval','Europe/Istanbul',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'Course A','2026-12-01 10:00:00+03','2026-12-01 11:30:00+03',5400,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','weather','demo:weather-1','weather_hourly','2026-12-01 08:00:00+00','hour','UTC',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'demo-location','Demo Area',11.5,10,0.0,2,'historical_reanalysis','ERA5-Land','api'),
    ('synthetic','github','demo:review-1','code_review','2026-12-02 12:10:00+00','second','UTC','demo/sample-repo',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,1,'event',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','screen_time','demo:screen-2','app_usage','2026-12-02 15:00:00+00','interval','Europe/Istanbul',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'Demo learning app','education','macOS',NULL,'2026-12-02 15:00:00+03','2026-12-02 15:45:00+03',2700,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','calendar_ics','demo:class-2','class','2026-12-02 08:00:00+00','interval','Europe/Istanbul',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'Course B','2026-12-02 11:00:00+03','2026-12-02 12:00:00+03',3600,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'synthetic'),
    ('synthetic','weather','demo:weather-2','weather_hourly','2026-12-02 12:00:00+00','hour','UTC',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'demo-location','Demo Area',13.0,NULL,0.0,1,'forecast','Open-Meteo forecast','api'),
    ('synthetic','mac_power','demo:mac-sleep-1','system_sleep','2026-12-07 20:30:00+00','interval','+0300',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'macOS',NULL,'2026-12-07 20:30:00+00','2026-12-08 04:00:00+00',27000,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'local_log'),
    ('synthetic','mac_power','demo:mac-sleep-2','system_sleep','2026-12-08 21:15:00+00','interval','+0300',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'macOS',NULL,'2026-12-08 21:15:00+00','2026-12-09 04:15:00+00',25200,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,'local_log')
ON CONFLICT (dataset_kind, source, source_record_id) DO NOTHING;

INSERT INTO music_plays
    (dataset_kind, source_record_id, played_at_utc, source_timezone, source_method,
     track_id, track_name, artist_key, artist_id, artist_name, listened_ms, start_utc, end_utc)
VALUES
    ('synthetic','demo:spotify-play-1','2026-12-07 06:30:00+00','UTC','export','spotify:track:demo-1','Demo track one','demo:artist-one',NULL,'Demo Artist One',180000,'2026-12-07 06:27:00+00','2026-12-07 06:30:00+00'),
    ('synthetic','demo:spotify-play-2','2026-12-08 16:00:00+00','UTC','export','spotify:track:demo-2','Demo track two','demo:artist-two',NULL,'Demo Artist Two',210000,'2026-12-08 15:56:30+00','2026-12-08 16:00:00+00')
ON CONFLICT (dataset_kind, source_record_id) DO NOTHING;

INSERT INTO music_artists
    (dataset_kind, artist_key, artist_name, musicbrainz_artist_id, match_status)
VALUES
    ('synthetic','demo:artist-one','Demo Artist One','demo-mbid-one','matched'),
    ('synthetic','demo:artist-two','Demo Artist Two','demo-mbid-two','matched')
ON CONFLICT (dataset_kind, artist_key) DO NOTHING;

INSERT INTO music_artist_genres (dataset_kind, artist_key, genre_name)
VALUES
    ('synthetic','demo:artist-one','indie rock'),
    ('synthetic','demo:artist-two','ambient')
ON CONFLICT DO NOTHING;

UPDATE source_status SET
    coverage_start_utc = '2026-12-01 00:00:00+00',
    coverage_end_utc = '2026-12-10 00:00:00+00',
    attempted_at_utc = now(),
    last_success_at_utc = now()
WHERE dataset_kind = 'synthetic';

UPDATE source_status SET
    coverage_start_utc = '2026-12-07 00:00:00+00',
    coverage_end_utc = '2026-12-10 00:00:00+00',
    attempted_at_utc = now(),
    last_success_at_utc = now()
WHERE dataset_kind = 'synthetic' AND source IN ('spotify', 'mac_power', 'musicbrainz_genres');

GRANT SELECT ON ALL TABLES IN SCHEMA public TO grafana_reader;
