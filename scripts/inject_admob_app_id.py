#!/usr/bin/env python3
"""Google AdMob APPLICATION_ID 메타데이터를 AndroidManifest.xml 에 주입한다 (멱등).

사용법:
    python3 scripts/inject_admob_app_id.py [AndroidManifest.xml 경로]
    (경로 생략 시 android/app/src/main/AndroidManifest.xml)

동작:
  1. <application> 안에 com.google.android.gms.ads.APPLICATION_ID meta-data 가 없으면 추가한다.
  2. 이미 있으면 android:value 를 실제 App ID 로 맞춘다 (중복 추가하지 않음 → 멱등).
  3. 결과를 xml.etree.ElementTree 로 파싱·검증한 뒤에만 파일에 쓴다 (XML 안전).
     검증에 실패하면 파일을 건드리지 않고 0 이 아닌 코드로 종료한다.
  4. android/app/src/main/AndroidManifest.xml 경로로 실행되면 이어서
     scripts/patch_android_build.py 를 호출해 Google Play 요건 + 실기기 패치를 적용한다
     (minSdkVersion 24 · compileSdkVersion 36 · targetSdkVersion 36 ·
     versionCode 10 · versionName 4.2.5 · rgcfaIncludeGoogle = true · google-services.json 복사 · screenOrientation portrait ·
     MainActivity 인셋 패딩 + AndroidAudio(벨소리 모드) 브리지 · 커스텀 런처 아이콘, 멱등).
     GitHub Actions 워크플로가 이 스크립트를 호출하므로, 별도 워크플로 수정 없이도
     `npx cap add android` 직후 생성된 variables.gradle 에 이 값들이 적용된다.
"""
from __future__ import annotations

import pathlib
import re
import sys
import xml.etree.ElementTree as ET

ADMOB_APP_ID = "ca-app-pub-2225173023145292~5204442676"
META_NAME = "com.google.android.gms.ads.APPLICATION_ID"
ANDROID_URI = "http://schemas.android.com/apk/res/android"
DEFAULT_MANIFEST = pathlib.Path("android/app/src/main/AndroidManifest.xml")

# 새로 넣을 때 쓰는 표준 태그 (한 줄)
META_LINE = (
    f'<meta-data android:name="{META_NAME}" '
    f'android:value="{ADMOB_APP_ID}" />'
)
INDENT = "        "  # Capacitor 템플릿 매니페스트의 <activity> 들여쓰기와 동일 (8칸)

EXISTING_META_RE = re.compile(
    r'<meta-data\b[^>]*android:name\s*=\s*"' + re.escape(META_NAME) + r'"[^>]*?/?>'
)
VALUE_RE = re.compile(r'android:value\s*=\s*"([^"]*)"')


def _validate(xml_text: str) -> None:
    """XML 파싱 + APPLICATION_ID meta-data 존재/값을 확인한다. 문제가 있으면 예외."""
    root = ET.fromstring(xml_text)
    app = root.find("application")
    if app is None:
        raise ValueError("<application> 요소를 찾지 못했습니다")
    found = []
    for meta in app.findall("meta-data"):
        if meta.get(f"{{{ANDROID_URI}}}name") == META_NAME:
            found.append(meta.get(f"{{{ANDROID_URI}}}value"))
    if not found:
        raise ValueError("주입 후에도 com.google.android.gms.ads.APPLICATION_ID meta-data 가 없습니다")
    if len(found) > 1:
        raise ValueError(f"APPLICATION_ID meta-data 가 중복({len(found)}개)입니다")
    if found[0] != ADMOB_APP_ID:
        raise ValueError(f"APPLICATION_ID 값이 다릅니다: {found[0]!r} != {ADMOB_APP_ID!r}")


def inject(text: str) -> tuple[str, str]:
    """매니페스트 텍스트에 APPLICATION_ID meta-data 를 주입한다.

    반환: (새 텍스트, 상태 문자열) — 상태는 'added' | 'updated' | 'unchanged'
    """
    m = EXISTING_META_RE.search(text)
    if m:
        tag = m.group(0)
        vm = VALUE_RE.search(tag)
        if vm and vm.group(1) == ADMOB_APP_ID and not tag.endswith("/>"):
            # 값은 맞는데 self-closing 이 아니면 그대로 둔다 (드문 형태)
            _validate(text)
            return text, "unchanged"
        if vm and vm.group(1) == ADMOB_APP_ID:
            _validate(text)
            return text, "unchanged"
        # 값이 다른 경우: 기존 태그를 표준 태그로 교체
        new_tag = META_LINE if tag.rstrip().endswith("/>") else META_LINE[:-2].rstrip() + "></meta-data>"
        new_text = text[: m.start()] + new_tag + text[m.end():]
        _validate(new_text)
        return new_text, "updated"

    open_m = re.search(r"<application\b[^>]*>", text)
    if not open_m:
        raise ValueError("<application> 시작 태그를 찾지 못했습니다")
    open_tag = open_m.group(0)

    if open_tag.endswith("/>"):
        # <application ... /> 자기완결 태그 → 열고 닫는 형태로 펼치고 그 안에 넣는다
        new_open = open_tag[:-2].rstrip() + ">"
        replacement = f"{new_open}\n{INDENT}{META_LINE}\n    </application>"
        new_text = text[: open_m.start()] + replacement + text[open_m.end():]
    else:
        # <application ...> 바로 다음 줄에 추가 (기존 속성/서식 그대로 유지)
        new_text = text[: open_m.end()] + f"\n{INDENT}{META_LINE}" + text[open_m.end():]

    _validate(new_text)
    return new_text, "added"


def main(argv: list[str]) -> int:
    manifest = pathlib.Path(argv[1]) if len(argv) > 1 else DEFAULT_MANIFEST
    if not manifest.is_file():
        print(f"[AdMob] AndroidManifest.xml 을 찾지 못했습니다: {manifest}", file=sys.stderr)
        return 1
    original = manifest.read_text(encoding="utf-8")
    try:
        new_text, status = inject(original)
    except (ET.ParseError, ValueError) as exc:
        print(f"[AdMob] 매니페스트 검증 실패 — 파일을 수정하지 않았습니다: {exc}", file=sys.stderr)
        return 1

    if status == "unchanged":
        print(f"[AdMob] APPLICATION_ID 이미 주입됨 (변경 없음): {manifest}")
    else:
        manifest.write_text(new_text, encoding="utf-8")
        label = "추가" if status == "added" else "값 갱신"
        print(f"[AdMob] APPLICATION_ID {label} 완료: {manifest} ({ADMOB_APP_ID})")
    # 최종 파일을 다시 읽어 검증 (쓰기 결과 확인)
    try:
        _validate(manifest.read_text(encoding="utf-8"))
    except (ET.ParseError, ValueError) as exc:
        print(f"[AdMob] 최종 검증 실패: {exc}", file=sys.stderr)
        return 1
    print(f"[AdMob] OK · {META_NAME} = {ADMOB_APP_ID}")

    # Android 빌드 설정 패치 (minSdkVersion 24 · compileSdkVersion/targetSdkVersion 36 ·
    # versionCode 10 · versionName 4.2.5 · portrait 고정 · MainActivity 인셋/오디오/앱버전 브리지 · 커스텀 아이콘 · google-services.json).
    # 워크플로는 이 스크립트 실행 직후 `npx cap sync android` → `./gradlew bundleRelease` 로 이어진다.
    resolved = manifest.resolve()
    if resolved.parts[-4:] == ("app", "src", "main", "AndroidManifest.xml"):
        android_root = resolved.parents[3]
        if (android_root / "variables.gradle").is_file():
            sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
            try:
                import patch_android_build
                patch_android_build.patch(android_root)
            except (ImportError, OSError, ValueError) as exc:
                print(f"[patch_android_build] 실패: {exc}", file=sys.stderr)
                return 1
        else:
            print("[patch_android_build] variables.gradle 이 없어 빌드 설정 패치는 생략합니다")
    else:
        print("[patch_android_build] Capacitor Android 프로젝트 경로가 아니어서 빌드 설정 패치는 생략합니다")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
