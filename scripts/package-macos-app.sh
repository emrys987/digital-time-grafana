#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR="${ROOT_DIR}/macos-app"
PROJECT="${APP_DIR}/DigitalTimeBar.xcodeproj"
DERIVED_DIR="${TMPDIR:-/tmp}/digital-time-widget-derived"
BUILT_APP="${DERIVED_DIR}/Build/Products/Release/DigitalTimeBar.app"
APP_OUTPUT_DIR="${TMPDIR:-/tmp}/digital-time-widget-app"
OUTPUT_APP="${APP_OUTPUT_DIR}/DigitalTimeBar.app"
STAGED_APP="${APP_OUTPUT_DIR}/DigitalTimeBar.app.next"

if ! command -v xcodebuild >/dev/null 2>&1; then
    echo "Full Xcode is required to build the macOS app and WidgetKit extension." >&2
    echo "Install Xcode from the Mac App Store, then rerun this command." >&2
    exit 127
fi

if ! xcodebuild -version >/dev/null 2>&1; then
    for developer_dir in "/Applications/Xcode.app/Contents/Developer" "$HOME/Applications/Xcode.app/Contents/Developer"; do
        if [[ -x "${developer_dir}/usr/bin/xcodebuild" ]]; then
            export DEVELOPER_DIR="${developer_dir}"
            break
        fi
    done
fi

if ! xcodebuild -version >/dev/null 2>&1; then
    echo "Full Xcode is installed but not selected. Set DEVELOPER_DIR to its Contents/Developer folder." >&2
    exit 127
fi

xcodebuild \
    -project "${PROJECT}" \
    -scheme DigitalTimeBar \
    -configuration Release \
    -destination "platform=macOS" \
    -derivedDataPath "${DERIVED_DIR}" \
    CODE_SIGNING_ALLOWED=YES \
    build

if [[ ! -d "${BUILT_APP}" ]]; then
    echo "Xcode completed without producing ${BUILT_APP}" >&2
    exit 1
fi

mkdir -p "${APP_OUTPUT_DIR}"
rm -rf "${STAGED_APP}"
ditto "${BUILT_APP}" "${STAGED_APP}"
xattr -cr "${STAGED_APP}"
xattr -dr com.apple.FinderInfo "${STAGED_APP}" 2>/dev/null || true
xattr -dr 'com.apple.fileprovider.fpfs#P' "${STAGED_APP}" 2>/dev/null || true
codesign --verify --deep --strict "${STAGED_APP}"
rm -rf "${OUTPUT_APP}"
mv "${STAGED_APP}" "${OUTPUT_APP}"
echo "Built ${OUTPUT_APP}"
