#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
APP="$PWD/dist/StudyTutor.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/vscode"
SOURCE_TMP=$(mktemp -d)
trap 'rm -rf "$SOURCE_TMP"' EXIT
cp macos/StudyTutor.swift "$SOURCE_TMP/main.swift"
swiftc -swift-version 5 -O -target arm64-apple-macos13.0 -framework AppKit -framework WebKit macos/DesktopSession.swift "$SOURCE_TMP/main.swift" -o "$APP/Contents/MacOS/StudyTutor"
/usr/bin/clang -O2 -Wall -Wextra macos/StudyTutorControl.c -o "$APP/Contents/Resources/studytutor-control"
cp macos/Control.plist "$APP/Contents/Resources/Control.plist"
cp macos/Install-Control.sh "$APP/Contents/Resources/Install-Control.sh"
codesign --force --sign - "$APP/Contents/Resources/studytutor-control"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>StudyTutor</string>
<key>CFBundleIdentifier</key><string>tech.studytutor.app</string>
<key>CFBundleName</key><string>StudyTutor</string>
<key>CFBundleDisplayName</key><string>StudyTutor</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.8.12</string>
<key>CFBundleVersion</key><string>24</string>
<key>LSMinimumSystemVersion</key><string>13.0</string>
<key>CFBundleDevelopmentRegion</key><string>ru</string>
<key>CFBundleLocalizations</key><array><string>ru</string><string>en</string></array>
<key>NSHighResolutionCapable</key><true/>
<key>NSMicrophoneUsageDescription</key><string>StudyTutor uses the microphone for local speech recognition.</string>
</dict></plist>
PLIST
for f in Install.command Install-OpenWebUI.command Install-Backend.command Install-Preflight.command Install-VSCode.command download_model.py llama_runtime.py component_registry.py components.json embedding_model.py speech_model.py neural_ocr.py image_analysis.py school_answers.py tutor.py gateway.py webui_start.py index.html README.md; do cp "$f" "$APP/Contents/Resources/"; done
cp portable/release_update.py macos/Update.command "$APP/Contents/Resources/"
cp vscode/package.json vscode/extension.js "$APP/Contents/Resources/vscode/"
chmod +x "$APP"/Contents/Resources/*.command
plutil -lint "$APP/Contents/Info.plist"
codesign --force --sign - "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"
"$APP/Contents/MacOS/StudyTutor" --self-test-install-policy
ditto -c -k --sequesterRsrc --keepParent "$APP" dist/StudyTutor-macOS-arm64.zip
(cd dist && shasum -a 256 StudyTutor-macOS-arm64.zip > SHA256SUMS.txt)
