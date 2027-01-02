#!/usr/bin/env python3
"""Capacitor Android 프로젝트를 Google Play 출시 요건 + 실기기 QA(v4.2.9)에 맞게 패치한다 (멱등).

패치 내용:
  1. android/variables.gradle
     - minSdkVersion → 24 (Google Play 'Play 자동 보호' 최소 SDK 24 요건)
     - compileSdkVersion → 36 (API 수준 36 플랫폼으로 컴파일)
     - targetSdkVersion → 36 (Google Play 'API 수준 36 이상 타겟팅' 요건)
     - Capacitor 7 `npx cap add android` 템플릿의 기본값은 23 / 35 / 35 다.
     - rgcfaIncludeGoogle = true (@capacitor-firebase/authentication 네이티브 Google 로그인 의존성 포함)
  2. android/app/build.gradle 의 defaultConfig
     - versionCode → 13 (v4.2.9 — 종목 상세 인포 팝업(가치투자 PER·PBR·배당률/코인 고점·저점·변동성 3칸 + 섹터별 한줄 분위기)·공포탐욕 지수·뉴스 아카이브·QQQ 분위기 버그 수정 + 폰 인포 팝업 가격 1줄·보유 중 뉴스/분위기 첫 화면 노출 폴리시·D안 앱 아이콘)
     - versionName → "4.2.9"
  3. android/app/src/main/AndroidManifest.xml
     - MainActivity 에 android:screenOrientation="portrait" (세로 모드 고정 — 가로에서 게임 시작 버튼이 얼굴을 가리던 문제)
  4. android/app/src/main/java/<패키지>/MainActivity.java
     - targetSdk 36 edge-to-edge(Android 15/16): 루트 콘텐츠 뷰에 WindowInsetsCompat(systemBars | displayCutout) 패딩
       → 하단 키패드(초기화·취소·매수 주문)·푸터·플레이어 선택 버튼이 시스템 바/태스크바에 가리지 않는다.
     - AndroidAudio JS 브리지: AudioManager.getRingerMode() 노출 + onResume/BroadcastReceiver(RINGER_MODE_CHANGED)로
       무음/진동 모드 변경을 window.__setAndroidRingerMuted(bool) 로 푸시 → BGM·효과음 자동 음소거.
     - AndroidApp JS 브리지(v4.2.5): 패키지 매니저의 현재 versionCode/versionName 노출 → 구버전 강제 업데이트 가드가
       서버 app_config/version(minVersionCode)과 비교한다.
  5. android/app/src/main/res/
     - mipmap-*/ic_launcher.png · ic_launcher_round.png · ic_launcher_foreground.png 를
       assets/icons/ 의 커스텀 '김사원 스튜디오 D안(김사원 + 황금 주사위)' 아이콘으로 교체
     - values/ic_launcher_background.xml 색상을 #1b3237 로 변경 (v4.2.2 D안 아이콘 배경 톤)
  6. android/app/google-services.json (v4.2.5)
     - assets/google-services.json (Firebase 프로젝트 investmarble · 패키지 com.investmarble.app · 공개 클라이언트 ID)을
       android/app/google-services.json 으로 복사하고 project_id·패키지·웹 OAuth 클라이언트(client_type 3)를 검증한다.
     - android/app/build.gradle 이 com.google.gms.google-services 플러그인을 적용하는지 확인한다
       (Capacitor 7 템플릿은 google-services.json 이 있으면 자동 적용 — 없으면 여기서 적용).

사용법:
    python3 scripts/patch_android_build.py [android 프로젝트 경로 (기본: android)]

검증:
    - 패치 후 파일을 다시 읽어 모든 값을 확인한다. 확인에 실패하면 0 이 아닌 코드로 종료한다.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil
import sys
import xml.etree.ElementTree as ET

DEFAULT_ANDROID_DIR = pathlib.Path("android")
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
ICON_ROOT = REPO_ROOT / "assets" / "icons"
GOOGLE_SERVICES_SRC = REPO_ROOT / "assets" / "google-services.json"
GOOGLE_SERVICES_PROJECT = "investmarble"
GOOGLE_SERVICES_PACKAGE = "com.investmarble.app"

MIN_SDK_VERSION = 24
COMPILE_SDK_VERSION = 36
TARGET_SDK_VERSION = 36
VERSION_CODE = 13
VERSION_NAME = "4.2.9"

SCREEN_ORIENTATION = "portrait"
ANDROID_NS = "http://schemas.android.com/apk/res/android"

ICON_DENSITIES = ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi")
ICON_FILES = ("ic_launcher.png", "ic_launcher_round.png", "ic_launcher_foreground.png")
LAUNCHER_BG_COLOR = "#1b3237"

VERSION_CODE_RE = re.compile(r"(versionCode\s+)(\d+)")
VERSION_NAME_RE = re.compile(r'(versionName\s+)"([^"]*)"')
ACTIVITY_RE = re.compile(r'<activity\b[^>]*android:name\s*=\s*"\.MainActivity"[^>]*>', re.S)
PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.M)

# ─────────────────────────────────────────────────────────────────────────────
# MainActivity.java — Capacitor BridgeActivity 상속 (Java 8 호환 · 람다 미사용)
# ─────────────────────────────────────────────────────────────────────────────
MAIN_ACTIVITY_TEMPLATE = r"""package __PACKAGE__;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.media.AudioManager;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import androidx.core.graphics.Insets;
import androidx.core.view.OnApplyWindowInsetsListener;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;
import com.getcapacitor.BridgeActivity;

/**
 * 투자마블 v4.2.5 — Capacitor BridgeActivity 를 상속한 메인 액티비티.
 *
 * 1) targetSdk 36 (Android 15/16 edge-to-edge): WebView 가 시스템 바·디스플레이 컷아웃 아래까지
 *    그려지며 하단 키패드·푸터가 가려지던 문제 → 루트 콘텐츠 뷰에 systemBars + displayCutout 인셋만큼 패딩.
 * 2) 벨소리 모드(무음/진동) 자동 연동 → JS 브리지(window.AndroidAudio) + BroadcastReceiver 로
 *    window.__setAndroidRingerMuted(bool) 를 호출해 BGM·효과음을 시스템 기준으로 음소거한다.
 * 3) v4.2.5: AndroidApp JS 브리지 — 현재 앱 versionCode/versionName 노출(구버전 강제 업데이트 가드용).
 */
public class MainActivity extends BridgeActivity {

    /** v4.2.5: 패키지 매니저에서 읽은 현재 앱 versionCode/versionName 을 JS 로 돌려주는 브리지. */
    public class AndroidAppBridge {
        @JavascriptInterface
        public int getVersionCode() {
            try {
                android.content.pm.PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
                if (Build.VERSION.SDK_INT >= 28) return (int) info.getLongVersionCode();
                return info.versionCode;
            } catch (Exception e) {
                return 0;
            }
        }

        @JavascriptInterface
        public String getVersionName() {
            try {
                android.content.pm.PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
                return info.versionName == null ? "" : info.versionName;
            } catch (Exception e) {
                return "";
            }
        }
    }

    /** AudioManager.RINGER_MODE_* 값(SILENT=0 · VIBRATE=1 · NORMAL=2)을 JS 로 돌려주는 브리지. */
    public class AndroidAudioBridge {
        @JavascriptInterface
        public int getRingerMode() {
            return readRingerMode();
        }

        @JavascriptInterface
        public boolean isMuted() {
            int mode = readRingerMode();
            return mode == AudioManager.RINGER_MODE_SILENT || mode == AudioManager.RINGER_MODE_VIBRATE;
        }
    }

    private AudioManager audioManager;
    private BroadcastReceiver ringerReceiver;
    private boolean ringerReceiverRegistered = false;
    private boolean lastRingerMuted = false;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        applySystemBarInsets();
        audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        WebView webView = getWebViewSafe();
        if (webView != null) {
            try {
                webView.addJavascriptInterface(new AndroidAudioBridge(), "AndroidAudio");
            } catch (Exception ignored) {}
            try {
                webView.addJavascriptInterface(new AndroidAppBridge(), "AndroidApp");
            } catch (Exception ignored) {}
        }
        ringerReceiver = new BroadcastReceiver() {
            @Override
            public void onReceive(Context context, Intent intent) {
                pushRingerStateToWeb(true);
            }
        };
        pushRingerStateToWeb(false);
    }

    /** 루트 콘텐츠 뷰에 시스템 바 + 컷아웃 인셋만큼 패딩 (Android 15+ edge-to-edge 전용). */
    private void applySystemBarInsets() {
        try {
            if (Build.VERSION.SDK_INT < 35) return;
            final View root = findViewById(android.R.id.content);
            if (root == null) return;
            root.setBackgroundColor(0xFF072F1C);
            ViewCompat.setOnApplyWindowInsetsListener(root, new OnApplyWindowInsetsListener() {
                @Override
                public WindowInsetsCompat onApplyWindowInsets(View view, WindowInsetsCompat windowInsets) {
                    Insets bars = windowInsets.getInsets(
                        WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout()
                    );
                    view.setPadding(bars.left, bars.top, bars.right, bars.bottom);
                    return windowInsets;
                }
            });
            ViewCompat.requestApplyInsets(root);
        } catch (Exception ignored) {}
    }

    private WebView getWebViewSafe() {
        try {
            return getBridge() != null ? getBridge().getWebView() : null;
        } catch (Exception e) {
            return null;
        }
    }

    private int readRingerMode() {
        try {
            AudioManager am = audioManager != null
                ? audioManager
                : (AudioManager) getSystemService(Context.AUDIO_SERVICE);
            if (am == null) return AudioManager.RINGER_MODE_NORMAL;
            return am.getRingerMode();
        } catch (Exception e) {
            return AudioManager.RINGER_MODE_NORMAL;
        }
    }

    private void pushRingerStateToWeb(boolean force) {
        int mode = readRingerMode();
        boolean muted = (mode == AudioManager.RINGER_MODE_SILENT || mode == AudioManager.RINGER_MODE_VIBRATE);
        if (!force && muted == lastRingerMuted) return;
        lastRingerMuted = muted;
        final WebView webView = getWebViewSafe();
        if (webView == null) return;
        final String js = "window.__setAndroidRingerMuted && window.__setAndroidRingerMuted("
            + (muted ? "true" : "false") + ");";
        webView.post(new Runnable() {
            @Override
            public void run() {
                try {
                    webView.evaluateJavascript(js, null);
                } catch (Exception ignored) {}
            }
        });
    }

    private void registerRingerReceiver() {
        if (ringerReceiverRegistered || ringerReceiver == null) return;
        try {
            IntentFilter filter = new IntentFilter(AudioManager.RINGER_MODE_CHANGED_ACTION);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                registerReceiver(ringerReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
            } else {
                registerReceiver(ringerReceiver, filter);
            }
            ringerReceiverRegistered = true;
        } catch (Exception ignored) {}
    }

    private void unregisterRingerReceiver() {
        if (!ringerReceiverRegistered || ringerReceiver == null) return;
        try {
            unregisterReceiver(ringerReceiver);
        } catch (Exception ignored) {}
        ringerReceiverRegistered = false;
    }

    @Override
    public void onResume() {
        super.onResume();
        registerRingerReceiver();
        pushRingerStateToWeb(true);
    }

    @Override
    public void onPause() {
        unregisterRingerReceiver();
        super.onPause();
    }
}
"""


def _patch_gradle_int(text: str, key: str, value: int, path: pathlib.Path) -> tuple[str, int]:
    """`key = N` 형태의 정수 값을 value 로 바꾸고 (새 텍스트, 치환 수)를 돌려준다."""
    pattern = re.compile(rf"({re.escape(key)}\s*=\s*)(\d+)")
    new_text, count = pattern.subn(rf"\g<1>{value}", text)
    if count == 0:
        raise ValueError(f"{path.name} 에서 {key} 를 찾지 못했습니다: {path}")
    return new_text, count


def patch_variables_gradle(android_dir: pathlib.Path) -> None:
    path = android_dir / "variables.gradle"
    if not path.is_file():
        raise FileNotFoundError(f"variables.gradle 을 찾지 못했습니다: {path}")

    text = path.read_text(encoding="utf-8")
    new_text = text
    targets = (
        ("minSdkVersion", MIN_SDK_VERSION),
        ("compileSdkVersion", COMPILE_SDK_VERSION),
        ("targetSdkVersion", TARGET_SDK_VERSION),
    )
    counts: dict[str, int] = {}
    for key, value in targets:
        new_text, count = _patch_gradle_int(new_text, key, value, path)
        counts[key] = count

    if new_text != text:
        path.write_text(new_text, encoding="utf-8")

    # v4.2.5: @capacitor-firebase/authentication 네이티브 Google 로그인 의존성 포함 플래그
    if re.search(r"\brgcfaIncludeGoogle\s*=\s*(true|false)", new_text):
        new_text = re.sub(r"(\brgcfaIncludeGoogle\s*=\s*)(true|false)", r"\g<1>true", new_text)
    else:
        m = re.search(r"ext\s*\{", new_text)
        if not m:
            raise ValueError(f"variables.gradle 에서 ext {{ 블록을 찾지 못했습니다: {path}")
        new_text = new_text[:m.end()] + "\n    rgcfaIncludeGoogle = true" + new_text[m.end():]
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")

    # 다시 읽어 전부 검증
    check = path.read_text(encoding="utf-8")
    for key, value in targets:
        if not re.search(rf"\b{key}\s*=\s*{value}(?!\d)", check):
            raise ValueError(f"{key} {value} 검증 실패: {path}")
        print(f"[patch_android_build] {key} → {value} ({counts[key]}곳, {path})")
    if not re.search(r"\brgcfaIncludeGoogle\s*=\s*true\b", check):
        raise ValueError(f"rgcfaIncludeGoogle = true 검증 실패: {path}")
    print(f"[patch_android_build] rgcfaIncludeGoogle → true ({path})")


def patch_build_gradle(android_dir: pathlib.Path) -> None:
    path = android_dir / "app" / "build.gradle"
    if not path.is_file():
        raise FileNotFoundError(f"app/build.gradle 을 찾지 못했습니다: {path}")

    text = path.read_text(encoding="utf-8")
    new_text, count = VERSION_CODE_RE.subn(rf"\g<1>{VERSION_CODE}", text, count=1)
    if count == 0:
        raise ValueError(f"app/build.gradle 에서 versionCode 를 찾지 못했습니다: {path}")
    new_text, name_count = VERSION_NAME_RE.subn(
        rf'\g<1>"{VERSION_NAME}"', new_text, count=1
    )
    if name_count == 0:
        raise ValueError(f"app/build.gradle 에서 versionName 을 찾지 못했습니다: {path}")
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")

    # 다시 읽어 검증
    check = path.read_text(encoding="utf-8")
    if not re.search(rf"\bversionCode\s+{VERSION_CODE}(?!\d)", check):
        raise ValueError(f"versionCode {VERSION_CODE} 검증 실패: {path}")
    if not re.search(rf'\bversionName\s+"{re.escape(VERSION_NAME)}"', check):
        raise ValueError(f"versionName {VERSION_NAME} 검증 실패: {path}")
    print(
        f"[patch_android_build] versionCode → {VERSION_CODE}, "
        f'versionName → "{VERSION_NAME}" ({path})'
    )


def patch_manifest_orientation(android_dir: pathlib.Path) -> None:
    """AndroidManifest.xml 의 .MainActivity <activity> 에 android:screenOrientation="portrait" 추가."""
    path = android_dir / "app" / "src" / "main" / "AndroidManifest.xml"
    if not path.is_file():
        raise FileNotFoundError(f"AndroidManifest.xml 을 찾지 못했습니다: {path}")

    text = path.read_text(encoding="utf-8")
    m = ACTIVITY_RE.search(text)
    if not m:
        raise ValueError(f"AndroidManifest.xml 에서 .MainActivity <activity> 를 찾지 못했습니다: {path}")
    tag = m.group(0)
    if re.search(r'android:screenOrientation\s*=', tag):
        new_tag = re.sub(
            r'android:screenOrientation\s*=\s*"[^"]*"',
            f'android:screenOrientation="{SCREEN_ORIENTATION}"',
            tag,
        )
    elif tag.rstrip().endswith("/>"):
        new_tag = tag.rstrip()[:-2].rstrip() + f'\n            android:screenOrientation="{SCREEN_ORIENTATION}" />'
    else:
        new_tag = tag.rstrip()[:-1].rstrip() + f'\n            android:screenOrientation="{SCREEN_ORIENTATION}">'
    new_text = text[: m.start()] + new_tag + text[m.end():]

    # XML 유효성 + 속성값 검증 후에만 기록
    root = ET.fromstring(new_text)
    activities = [
        el for el in root.iter("activity")
        if el.get(f"{{{ANDROID_NS}}}name") == ".MainActivity"
    ]
    if len(activities) != 1:
        raise ValueError(f".MainActivity <activity> 가 {len(activities)}개입니다: {path}")
    if activities[0].get(f"{{{ANDROID_NS}}}screenOrientation") != SCREEN_ORIENTATION:
        raise ValueError(f"screenOrientation={SCREEN_ORIENTATION} 검증 실패: {path}")
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
    print(f'[patch_android_build] MainActivity screenOrientation → "{SCREEN_ORIENTATION}" ({path})')


def patch_main_activity(android_dir: pathlib.Path) -> None:
    """MainActivity.java 를 인셋 패딩 + AndroidAudio(벨소리 모드) 브리지 버전으로 교체한다."""
    java_root = android_dir / "app" / "src" / "main" / "java"
    if not java_root.is_dir():
        raise FileNotFoundError(f"java 소스 폴더를 찾지 못했습니다: {java_root}")
    candidates = sorted(java_root.rglob("MainActivity.java"))
    if len(candidates) != 1:
        raise ValueError(f"MainActivity.java 가 {len(candidates)}개입니다: {candidates}")
    path = candidates[0]
    text = path.read_text(encoding="utf-8")
    if "extends BridgeActivity" not in text:
        raise ValueError(f"MainActivity.java 가 BridgeActivity 를 상속하지 않습니다: {path}")
    pm = PACKAGE_RE.search(text)
    if not pm:
        raise ValueError(f"MainActivity.java 에서 package 선언을 찾지 못했습니다: {path}")
    package = pm.group(1)
    new_text = MAIN_ACTIVITY_TEMPLATE.replace("__PACKAGE__", package)

    # 기록 전에 핵심 마커 검증
    for marker in (
        "extends BridgeActivity",
        'addJavascriptInterface(new AndroidAudioBridge(), "AndroidAudio")',
        'addJavascriptInterface(new AndroidAppBridge(), "AndroidApp")',
        "getLongVersionCode()",
        "WindowInsetsCompat.Type.systemBars()",
        "RINGER_MODE_CHANGED_ACTION",
        "__setAndroidRingerMuted",
    ):
        if marker not in new_text:
            raise ValueError(f"MainActivity.java 템플릿에 {marker!r} 가 없습니다")
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
    check = path.read_text(encoding="utf-8")
    if "addJavascriptInterface(new AndroidAudioBridge()" not in check:
        raise ValueError(f"MainActivity.java 기록 검증 실패: {path}")
    print(f"[patch_android_build] MainActivity.java → 인셋 패딩 + AndroidAudio 브리지 ({package}, {path})")


def patch_launcher_icons(android_dir: pathlib.Path) -> None:
    """커스텀 런처 아이콘(assets/icons/mipmap-<density>/*.png)을 android res 로 복사하고 배경색을 바꾼다."""
    res = android_dir / "app" / "src" / "main" / "res"
    if not res.is_dir():
        raise FileNotFoundError(f"res 폴더를 찾지 못했습니다: {res}")
    if not ICON_ROOT.is_dir():
        raise FileNotFoundError(f"아이콘 소스 폴더를 찾지 못했습니다: {ICON_ROOT}")

    copied = 0
    for density in ICON_DENSITIES:
        dst_dir = res / f"mipmap-{density}"
        if not dst_dir.is_dir():
            raise FileNotFoundError(f"mipmap-{density} 폴더가 없습니다: {dst_dir}")
        for name in ICON_FILES:
            src = ICON_ROOT / f"mipmap-{density}" / name
            dst = dst_dir / name
            if not src.is_file():
                raise FileNotFoundError(f"아이콘 소스가 없습니다: {src}")
            shutil.copyfile(src, dst)
            if dst.read_bytes() != src.read_bytes():
                raise ValueError(f"아이콘 복사 검증 실패: {dst}")
            copied += 1
    print(f"[patch_android_build] 런처 아이콘 {copied}개 교체 ({ICON_ROOT} → {res})")

    bg_path = res / "values" / "ic_launcher_background.xml"
    if not bg_path.is_file():
        raise FileNotFoundError(f"ic_launcher_background.xml 을 찾지 못했습니다: {bg_path}")
    bg_text = bg_path.read_text(encoding="utf-8")
    bg_new = re.sub(
        r'(<color\s+name="ic_launcher_background">)#[0-9A-Fa-f]+(</color>)',
        rf"\g<1>{LAUNCHER_BG_COLOR}\g<2>",
        bg_text,
    )
    if LAUNCHER_BG_COLOR not in bg_new:
        raise ValueError(f"ic_launcher_background 색상 패치 실패: {bg_path}")
    if bg_new != bg_text:
        bg_path.write_text(bg_new, encoding="utf-8")
    print(f"[patch_android_build] 어댑티브 아이콘 배경색 → {LAUNCHER_BG_COLOR} ({bg_path})")


def patch_google_services(android_dir: pathlib.Path) -> None:
    """v4.2.5: assets/google-services.json → android/app/google-services.json 복사 + 검증 + google-services 플러그인 확인."""
    if not GOOGLE_SERVICES_SRC.is_file():
        raise FileNotFoundError(f"google-services.json 소스가 없습니다: {GOOGLE_SERVICES_SRC}")
    try:
        data = json.loads(GOOGLE_SERVICES_SRC.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"google-services.json 파싱 실패: {exc}")
    project = (data.get("project_info") or {}).get("project_id")
    clients = data.get("client") or []
    pkg_ok = any(
        ((c.get("client_info") or {}).get("android_client_info") or {}).get("package_name") == GOOGLE_SERVICES_PACKAGE
        for c in clients
    )
    web_client = any(o.get("client_type") == 3 for c in clients for o in (c.get("oauth_client") or []))
    if project != GOOGLE_SERVICES_PROJECT or not pkg_ok or not web_client:
        raise ValueError(
            f"google-services.json 검증 실패: project={project!r}, package_ok={pkg_ok}, web_client={web_client}"
        )

    dst = android_dir / "app" / "google-services.json"
    if not dst.parent.is_dir():
        raise FileNotFoundError(f"android/app 폴더가 없습니다: {dst.parent}")
    shutil.copyfile(GOOGLE_SERVICES_SRC, dst)
    if dst.read_bytes() != GOOGLE_SERVICES_SRC.read_bytes():
        raise ValueError(f"google-services.json 복사 검증 실패: {dst}")
    print(f"[patch_android_build] google-services.json 복사 ({GOOGLE_SERVICES_SRC} → {dst})")

    # Capacitor 7 템플릿의 app/build.gradle 은 google-services.json 이 있으면 자동 적용한다.
    # 혹시 조건부 블록이 없는 템플릿이면 여기서 직접 적용한다.
    gradle = android_dir / "app" / "build.gradle"
    if not gradle.is_file():
        raise FileNotFoundError(f"app/build.gradle 을 찾지 못했습니다: {gradle}")
    gtext = gradle.read_text(encoding="utf-8")
    if "com.google.gms.google-services" not in gtext:
        gtext = gtext.rstrip() + "\n\napply plugin: 'com.google.gms.google-services'\n"
        gradle.write_text(gtext, encoding="utf-8")
        print(f"[patch_android_build] app/build.gradle 에 com.google.gms.google-services 플러그인 적용 ({gradle})")
    else:
        print(f"[patch_android_build] app/build.gradle google-services 플러그인 확인 ({gradle})")


def patch(android_dir: pathlib.Path = DEFAULT_ANDROID_DIR) -> None:
    patch_variables_gradle(android_dir)
    patch_build_gradle(android_dir)
    patch_manifest_orientation(android_dir)
    patch_main_activity(android_dir)
    patch_launcher_icons(android_dir)
    patch_google_services(android_dir)


def main(argv: list[str]) -> int:
    android_dir = pathlib.Path(argv[1]) if len(argv) > 1 else DEFAULT_ANDROID_DIR
    try:
        patch(android_dir)
    except (OSError, ValueError, ET.ParseError) as exc:
        print(f"[patch_android_build] 실패 — 파일을 수정하지 못했습니다: {exc}", file=sys.stderr)
        return 1
    print(
        "[patch_android_build] OK · "
        f"minSdkVersion = {MIN_SDK_VERSION}, compileSdkVersion = {COMPILE_SDK_VERSION}, "
        f"targetSdkVersion = {TARGET_SDK_VERSION}, versionCode = {VERSION_CODE}, "
        f"versionName = {VERSION_NAME}, screenOrientation = {SCREEN_ORIENTATION}, "
        "launcher icon = Kim Sawon Studio, rgcfaIncludeGoogle = true, google-services.json = assets/google-services.json"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
