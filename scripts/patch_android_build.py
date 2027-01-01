#!/usr/bin/env python3
"""Capacitor Android 프로젝트의 빌드 설정을 Google Play 출시 요건에 맞게 패치한다 (멱등).

패치 내용:
  1. android/variables.gradle 의 minSdkVersion → 24
     - Google Play 'Play 자동 보호'는 최소 SDK 24 이상만 허용한다.
     - Capacitor 7 `npx cap add android` 템플릿의 기본값은 23이라서 업로드가 거부된다.
  2. android/app/build.gradle 의 defaultConfig
     - versionCode → 2 (v4.1.6 첫 업로드가 검증 오류로 거부된 뒤 재업로드)
     - versionName → "4.1.6" (v4.1.6 출시본)

사용법:
    python3 scripts/patch_android_build.py [android 프로젝트 경로 (기본: android)]

검증:
    - 패치 후 파일을 다시 읽어 minSdkVersion 이 24 인지, versionCode 가 2 인지 확인한다.
    - 확인에 실패하면 0 이 아닌 코드로 종료한다.
"""
from __future__ import annotations

import pathlib
import re
import sys

DEFAULT_ANDROID_DIR = pathlib.Path("android")

MIN_SDK_VERSION = 24
VERSION_CODE = 2
VERSION_NAME = "4.1.6"

MIN_SDK_RE = re.compile(r"(minSdkVersion\s*=\s*)(\d+)")
VERSION_CODE_RE = re.compile(r"(versionCode\s+)(\d+)")
VERSION_NAME_RE = re.compile(r'(versionName\s+)"([^"]*)"')


def patch_variables_gradle(android_dir: pathlib.Path) -> None:
    path = android_dir / "variables.gradle"
    if not path.is_file():
        raise FileNotFoundError(f"variables.gradle 을 찾지 못했습니다: {path}")
    text = path.read_text(encoding="utf-8")
    new_text, count = MIN_SDK_RE.subn(rf"\g<1>{MIN_SDK_VERSION}", text)
    if count == 0:
        raise ValueError(f"variables.gradle 에서 minSdkVersion 을 찾지 못했습니다: {path}")
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
    # 다시 읽어 검증
    check = path.read_text(encoding="utf-8")
    if not re.search(rf"minSdkVersion\s*=\s*{MIN_SDK_VERSION}(?!\d)", check):
        raise ValueError(f"minSdkVersion {MIN_SDK_VERSION} 검증 실패: {path}")
    print(f"[patch_android_build] minSdkVersion → {MIN_SDK_VERSION} ({count}곳, {path})")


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
    if new_text != text:
        path.write_text(new_text, encoding="utf-8")
    # 다시 읽어 검증
    check = path.read_text(encoding="utf-8")
    if not re.search(rf"versionCode\s+{VERSION_CODE}(?!\d)", check):
        raise ValueError(f"versionCode {VERSION_CODE} 검증 실패: {path}")
    if name_count and not re.search(rf'versionName\s+"{re.escape(VERSION_NAME)}"', check):
        raise ValueError(f"versionName {VERSION_NAME} 검증 실패: {path}")
    print(
        f"[patch_android_build] versionCode → {VERSION_CODE}, "
        f"versionName → \"{VERSION_NAME}\" ({path})"
    )


def patch(android_dir: pathlib.Path = DEFAULT_ANDROID_DIR) -> None:
    patch_variables_gradle(android_dir)
    patch_build_gradle(android_dir)


def main(argv: list[str]) -> int:
    android_dir = pathlib.Path(argv[1]) if len(argv) > 1 else DEFAULT_ANDROID_DIR
    try:
        patch(android_dir)
    except (OSError, ValueError) as exc:
        print(f"[patch_android_build] 실패 — 파일을 수정하지 못했습니다: {exc}", file=sys.stderr)
        return 1
    print("[patch_android_build] OK · minSdkVersion = 24, versionCode = 2, versionName = 4.1.6")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
