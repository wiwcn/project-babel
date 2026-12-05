#!/usr/bin/env bash
# PROJECT BABEL · 手工构建 Android APK（无需 Gradle，仅用 build-tools + JDK）
#
# 用法：bash android/build_apk.sh [assets_dir]
#   assets_dir 默认 android/assets；若不存在则回退 artifacts/demo（需先运行模拟导出）
#
# 环境变量（CI 可覆盖）：
#   JAVA_BIN       JDK bin 目录（默认 ../.toolchain/jdk/bin）
#   BUILD_TOOLS    build-tools 目录（默认 ../.toolchain/sdk/build-tools/34.0.0）
#   PLATFORM_JAR   android.jar（默认 ../.toolchain/sdk/platforms/android-34/android.jar）
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJ="$(cd "$HERE/.." && pwd)"

JAVA_BIN="${JAVA_BIN:-$PROJ/.toolchain/jdk/bin}"
BUILD_TOOLS="${BUILD_TOOLS:-$PROJ/.toolchain/sdk/build-tools/34.0.0}"
PLATFORM_JAR="${PLATFORM_JAR:-$PROJ/.toolchain/sdk/platforms/android-34/android.jar}"
export PATH="$JAVA_BIN:$PATH"
VERSION_NAME="${VERSION_NAME:-1.0.0}"
VERSION_CODE="${VERSION_CODE:-1}"

ASSETS="${1:-$HERE/assets}"
if [ ! -f "$ASSETS/index.html" ]; then
  ASSETS="$PROJ/artifacts/demo"
fi
[ -f "$ASSETS/index.html" ] || { echo "缺少 assets/index.html，请先运行 python3 -m babel --seed 8 --years 20000 --out artifacts/demo" >&2; exit 1; }

for f in "$JAVA_BIN/java" "$BUILD_TOOLS/aapt2" "$BUILD_TOOLS/d8" "$BUILD_TOOLS/zipalign" "$BUILD_TOOLS/apksigner"; do
  [ -x "$f" ] || { echo "缺少工具：$f" >&2; exit 1; }
done
[ -f "$PLATFORM_JAR" ] || { echo "缺少 android.jar：$PLATFORM_JAR" >&2; exit 1; }

OUT="$HERE/out"
rm -rf "$OUT"; mkdir -p "$OUT/classes"

echo "[1/6] aapt2 link（manifest + assets）"
"$JAVA_BIN/java" -version 2>&1 | head -1
"$BUILD_TOOLS/aapt2" link \
  -I "$PLATFORM_JAR" \
  --manifest "$HERE/app/src/main/AndroidManifest.xml" \
  -A "$ASSETS" \
  --min-sdk-version 24 --target-sdk-version 34 \
  --version-code "$VERSION_CODE" --version-name "$VERSION_NAME" \
  -o "$OUT/base.apk"

echo "[2/6] javac 编译 MainActivity"
find "$HERE/app/src/main/java" -name '*.java' > "$OUT/sources.txt"
"$JAVA_BIN/javac" -source 11 -target 11 -classpath "$PLATFORM_JAR" -d "$OUT/classes" @"$OUT/sources.txt"

echo "[3/6] d8 → classes.dex"
"$BUILD_TOOLS/d8" --lib "$PLATFORM_JAR" --release --output "$OUT" $(find "$OUT/classes" -name '*.class')
(cd "$OUT" && "$JAVA_BIN/jar" uf base.apk classes.dex)

echo "[4/6] zipalign"
"$BUILD_TOOLS/zipalign" -f 4 "$OUT/base.apk" "$OUT/aligned.apk"

echo "[5/6] 生成签名密钥并签名"
if [ ! -f "$OUT/babel.keystore" ]; then
  "$JAVA_BIN/keytool" -genkeypair -v \
    -keystore "$OUT/babel.keystore" -storepass babel123 -alias babel -keypass babel123 \
    -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Project Babel, OU=Press, O=Babel, L=, S=, C=CN" >/dev/null 2>&1
fi
"$BUILD_TOOLS/apksigner" sign \
  --ks "$OUT/babel.keystore" --ks-pass pass:babel123 --key-pass pass:babel123 \
  --out "$OUT/project-babel-$VERSION_NAME.apk" "$OUT/aligned.apk"
"$BUILD_TOOLS/apksigner" verify "$OUT/project-babel-$VERSION_NAME.apk" >/dev/null && echo "签名验证通过"

echo "[6/6] 完成：$OUT/project-babel-$VERSION_NAME.apk"
ls -l "$OUT/project-babel-$VERSION_NAME.apk"
