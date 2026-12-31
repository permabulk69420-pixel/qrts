#!/usr/bin/env bash
# Sideload build. A local test key is created only if no signing key was provided.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}"
: "${JAVA_HOME:?Set JAVA_HOME to JDK 21}"
test -d addons/godotopenxrvendors || bash tools/vendors.sh
mkdir -p build
touch build/.gdignore
if [[ -z "${GODOT_ANDROID_KEYSTORE_RELEASE_PATH:-}" ]]; then
    dir="${XDG_DATA_HOME:-$HOME/.local/share}/still-hours"
    mkdir -p "$dir"
    export GODOT_ANDROID_KEYSTORE_RELEASE_PATH="$dir/quest-test.keystore"
    export GODOT_ANDROID_KEYSTORE_RELEASE_USER=androiddebugkey
    export GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD=android
    if [[ ! -f "$GODOT_ANDROID_KEYSTORE_RELEASE_PATH" ]]; then
        keytool -genkeypair -keystore "$GODOT_ANDROID_KEYSTORE_RELEASE_PATH" -storepass android \
            -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 \
            -dname "CN=Still Hours Sideload,O=Android,C=US"
    fi
fi
godot --headless --xr-mode off --import
godot --headless --xr-mode off --script tools/smoke.gd
apk=build/StillHours.apk
godot --headless --xr-mode off --install-android-build-template --export-release Quest "$apk"
tools="$ANDROID_HOME/build-tools/36.1.0"
"$tools/apksigner" verify --verbose "$apk"
"$tools/aapt" dump badging "$apk" > build/badging.txt
grep -F "package: name='com.permabulk.stillhours'" build/badging.txt
grep -F 'android.hardware.vr.headtracking' build/badging.txt
grep -F 'oculus.software.handtracking' build/badging.txt
grep -F "com.oculus.permission.HAND_TRACKING" build/badging.txt
if grep -qF "com.oculus.permission.EYE_TRACKING" build/badging.txt; then
    echo "Unexpected eye-tracking permission" >&2
    exit 1
fi
unzip -Z1 "$apk" > build/files.txt
grep -E '^lib/arm64-v8a/lib(godotopenxrvendors|godot_android)\.so$' build/files.txt
grep -q '^lib/arm64-v8a/libgodotopenxrvendors.so$' build/files.txt
grep -q '^lib/arm64-v8a/libopenxr_loader.so$' build/files.txt
grep -q '^lib/arm64-v8a/libgodot_android.so$' build/files.txt
sha256sum "$apk"
