.PHONY: mood-writer ingest-writer install-plugin build-plugin typecheck-plugin up down status test test-js scan migrate import-calendar sync-github sync-wakatime sync-listenbrainz sync-google-calendar sync-activitywatch watch-mac-screen sync-macos-screentime build-macos-app run-macos-app weather-history spotify-auth sync-spotify import-spotify-history import-mac-power-log daily-refresh install-daily-refresh uninstall-daily-refresh

START_DATE ?= 2025-01-01
END_DATE ?= $(shell date +%F)

install-plugin:
	cd plugin && npm install
	cd datasource && npm install

build-plugin:
	cd plugin && npm run build
	cd datasource && npm run build

typecheck-plugin:
	cd plugin && npm run typecheck
	cd datasource && npm run typecheck

up: build-plugin
	docker compose up -d

down:
	docker compose down

mood-writer:
	@test -n "$(MOOD_WRITER_PASSWORD)" || (echo 'Set MOOD_WRITER_PASSWORD (same value as in .env).' && exit 2)
	@printf '%s\n' "SELECT 'CREATE ROLE mood_writer LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mood_writer') \\gexec" "ALTER ROLE mood_writer PASSWORD :'pw';" "GRANT SELECT, INSERT ON mood_entries TO mood_writer;" "GRANT SELECT ON hourly_activity, activity_events, music_plays, music_artists, music_artist_genres, app_categories TO mood_writer;" | docker compose exec -T db psql -U digital_time -d digital_time -v ON_ERROR_STOP=1 -v pw="$(MOOD_WRITER_PASSWORD)"

ingest-writer:
	@test -n "$(INGEST_WRITER_PASSWORD)" || (echo 'Set INGEST_WRITER_PASSWORD (same value as in .env).' && exit 2)
	@printf '%s\n' "SELECT 'CREATE ROLE ingest_writer LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ingest_writer') \\gexec" "ALTER ROLE ingest_writer PASSWORD :'pw';" "GRANT SELECT, INSERT, UPDATE ON activity_events, source_status TO ingest_writer;" | docker compose exec -T db psql -U digital_time -d digital_time -v ON_ERROR_STOP=1 -v pw="$(INGEST_WRITER_PASSWORD)"

status:
	docker compose ps

test:
	python3 -m unittest discover -s tests -v
	$(MAKE) test-js

test-js:
	cd plugin && npm test
	cd datasource && npm test
	cd extensions/browser-focus && node --test tests/*.test.mjs

scan:
	python3 scripts/secret_scan.py

migrate:
	docker compose exec -T db psql -U digital_time -d digital_time -v ON_ERROR_STOP=1 < database/init/10-schema.sql
	docker compose exec -T db psql -U digital_time -d digital_time -v ON_ERROR_STOP=1 < database/init/20-synthetic-demo.sql

import-calendar:
	@test -n "$(CALENDAR_ICS_PATH)" || (echo 'Set CALENDAR_ICS_PATH to the ICS file path.' && exit 2)
	docker compose --profile tools run --build --rm -v "$(CALENDAR_ICS_PATH):/input/calendar.ics:ro" collector import-calendar /input/calendar.ics --start-date "$(START_DATE)" --end-date "$(END_DATE)"

sync-github:
	docker compose --profile tools run --build --rm collector sync-github --start-date "$(START_DATE)" --end-date "$(END_DATE)"

sync-wakatime:
	docker compose --profile tools run --build --rm collector sync-wakatime --start-date "$(START_DATE)" --end-date "$(END_DATE)"

sync-listenbrainz:
	docker compose --profile tools run --build --rm collector sync-listenbrainz --start-date "$(START_DATE)" --end-date "$(END_DATE)"

sync-google-calendar:
	docker compose --profile tools run --build --rm collector sync-google-calendar --start-date "$(START_DATE)" --end-date "$(END_DATE)"

sync-activitywatch:
	docker compose --profile tools run --build --rm collector sync-activitywatch --start-date "$(START_DATE)" --end-date "$(END_DATE)"

watch-mac-screen:
	python3 -m collector watch-mac-screen

sync-macos-screentime:
	python3 -m collector sync-macos-screentime

build-macos-app:
	bash scripts/package-macos-app.sh

run-macos-app: build-macos-app
	open "$${TMPDIR:-/tmp}/digital-time-widget-app/DigitalTimeBar.app"

weather-history:
	docker compose --profile tools run --build --rm collector weather-history --start-date "$(START_DATE)" --end-date "$(END_DATE)"

spotify-auth:
	python3 -m collector spotify-auth

sync-spotify:
	docker compose --profile tools run --build --rm collector sync-spotify

import-spotify-history:
	@test -n "$(SPOTIFY_HISTORY_ZIP)" || (echo 'Set SPOTIFY_HISTORY_ZIP to the Spotify export ZIP.' && exit 2)
	docker compose --profile tools run --build --rm -v "$(SPOTIFY_HISTORY_ZIP):/input/spotify-history.zip:ro" collector import-spotify-history /input/spotify-history.zip --start-date "$(START_DATE)"

import-mac-power-log:
	@command -v pmset >/dev/null 2>&1 || (echo 'pmset is available only on macOS.' && exit 2)
	pmset -g log | docker compose --profile tools run --build --rm -T collector import-mac-power-log -

daily-refresh:
	./scripts/daily-refresh.sh

install-daily-refresh:
	./scripts/manage-daily-refresh-launchd.sh install

uninstall-daily-refresh:
	./scripts/manage-daily-refresh-launchd.sh uninstall
