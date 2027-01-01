#!/usr/bin/env python3
"""Capacitor Android 프로젝트의 빌드 설정을 Google Play 출시 요건에 맞게 패치한다 (멱등).

패치 내용:
  1. android/variables.gradle
     - minSdkVersion → 24 (Google Play 'Play 자동 보호' 최소 SDK 24 요건)
     - compileSdkVersion → 36 (API 수준 36 플랫폼으로 컴파일)
     - targetSdkVersion → 36 (Google Play 'API 수준 36 이상 타겟팅' 요건)
     - Capacitor 7 `npx cap add android` 템플릿의 기본값은 23 / 35 / 35 다.
  2. android/app/build.gradle 의 defaultConfig
     - versionCode → 3 (v4.1.6 첫 업로드 거부 → minSdk 24 업로드 거부에 이은 3번째 빌드)
     - versionName → "4.1.6" (v4.1.6 출시본)

사용법:
    python3 scripts/patch_android_build.py [android 프로젝트 경로 (기본: android)]

검증:
    - 패치 후 파일을 다시 읽어 minSdkVersion 24, compileSdkVersion 36,
      targetSdkVersion 36, versionCode 3, versionName "4.1.6" 을 모두 확인한다.
    - 확인에 실패하면 0 이 아닌 코드로 종료한다.
"""
from __future__ import annotations

import pathlib
import re
import sys

DEFAULT_ANDROID_DIR = pathlib.Path("android")

MIN_SDK_VERSION = 24
COMPILE_SDK_VERSION = 36
TARGET_SDK_VERSION = 36
VERSION_CODE = 3
VERSION_NAME = "4.1.6"

VERSION_CODE_RE = re.compile(r"(versionCode\s+)(\d+)")
VERSION_NAME_RE = re.compile(r'(versionName\s+)"([^"]*)"')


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

    # 다시 읽어 전부 검증
    check = path.read_text(encoding="utf-8")
    for key, value in targets:
        if not re.search(rf"\b{key}\s*=\s*{value}(?!\d)", check):
            raise ValueError(f"{key} {value} 검증 실패: {path}")
        print(f"[patch_android_build] {key} → {value} ({counts[key]}곳, {path})")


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
    print(
        "[patch_android_build] OK · "
        f"minSdkVersion = {MIN_SDK_VERSION}, compileSdkVersion = {COMPILE_SDK_VERSION}, "
        f"targetSdkVersion = {TARGET_SDK_VERSION}, versionCode = {VERSION_CODE}, "
        f"versionName = {VERSION_NAME}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
