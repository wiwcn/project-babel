# 安卓构建说明（巴别印刷所）

APK = 一个 WebView 壳 + 打包进 `assets/` 的自包含查看器（`index.html`，由确定性引擎导出）。
无需 Gradle：一条脚本完成 aapt2 link → javac → d8 → zipalign → apksigner。

## 本地构建

```bash
# 一次性准备工具链（JDK 17 + Android platform-34 + build-tools 34）
# 见仓库根 README「安卓 APK 构建」；或使用任意已装好的 Android SDK：
export JAVA_BIN=$HOME/jdk-17/bin
export BUILD_TOOLS=$HOME/android-sdk/build-tools/34.0.0
export PLATFORM_JAR=$HOME/android-sdk/platforms/android-34/android.jar
bash android/build_apk.sh            # 默认使用 android/assets（内置种子 8 档案）
# 或指定数据源：bash android/build_apk.sh artifacts/demo
```

产物：`android/out/project-babel-<version>.apk`（已签名，可直接安装）。

## CI 构建

`.github/workflows/android.yml` 在推送 `v*` 标签时自动构建同名 APK 并挂到 GitHub Release。

## 数据来源

- `android/assets/index.html`：仓库内置（种子 8 / 20000 年完整档案），保证离线可构建；
- 想换种子：`python3 -m babel --seed <n> --years <y> --out artifacts/demo`，再用
  `bash android/build_apk.sh artifacts/demo` 重新打包。
