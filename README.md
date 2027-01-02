# 투자마블 v4.3.3 — 김사원 스튜디오

28칸 주식·코인 주사위 보드게임 **투자마블**(`com.investmarble.app`)의 Android 릴리스 빌드 소스와 공개 문서 저장소입니다.

- 앱 버전: **v4.3.3** (`www/index.html`) — 공포·탐욕 지수 실전 연동(극단적 공포 반등 기운 / 극단적 탐욕 조정 압력) · 뉴스 아카이브 게이지 하단 구간별 전략 힌트
- 패키지명: `com.investmarble.app`
- 개발자: **김사원 스튜디오**
- 문의: [fousin1986@gmail.com](mailto:fousin1986@gmail.com)
- 모든 돈은 가상의 게임 머니이며 실제 투자 자문이 아닙니다.

## 공개 문서 (GitHub Pages)

- 개인정보처리방침: <https://fousin-del.github.io/invest-marble-play/privacy-policy.html>
- 계정 및 랭킹 데이터 삭제 방법: <https://fousin-del.github.io/invest-marble-play/privacy-policy.html#delete-account>
- app-ads.txt: <https://fousin-del.github.io/invest-marble-play/app-ads.txt>
- 문서 안내 페이지: <https://fousin-del.github.io/invest-marble-play/>

## 저장소 구성

```
├── capacitor.config.json          Capacitor 설정 (appId / appName / webDir)
├── package.json                   Capacitor 7 · @capacitor-community/admob · @capacitor-firebase/authentication(네이티브 Google 로그인) · firebase 의존성
├── scripts/
│   ├── inject_admob_app_id.py     AndroidManifest.xml 에 AdMob APPLICATION_ID 를 멱등 주입
│   └── patch_android_build.py     minSdk 24 · compileSdk/targetSdk 36 · versionCode 16 · versionName 4.3.3 · rgcfaIncludeGoogle=true · google-services.json 복사 · portrait 고정 · MainActivity 인셋 패딩 + AndroidAudio(벨소리 모드) + AndroidApp(앱 versionCode) 브리지 · D안 커스텀 런처 아이콘 패치 (멱등)
├── assets/icons/                  김사원 스튜디오 커스텀 런처 아이콘 PNG (D안: 김사원 + 황금 주사위, mipmap-<density> × ic_launcher·ic_launcher_round·ic_launcher_foreground) + 원본 icon_kim_dice_D_ultra.png + generate_icons.py
├── assets/google-services.json    Firebase 프로젝트 investmarble Android 설정 (공개 클라이언트 ID · 패키지 com.investmarble.app · 네이티브 Google 로그인용). 빌드 시 android/app/google-services.json 으로 복사된다
├── www/                           정적 앱 번들 (index.html + 타일·사운드·스플래시)
├── docs/                          GitHub Pages 공개 문서 (main 브랜치 /docs)
│   ├── index.html                 문서 안내 페이지
│   ├── privacy-policy.html        개인정보처리방침 v1.2
│   └── app-ads.txt                AdMob app-ads.txt
└── .github/workflows/
    └── android-aab.yml            Push / 수동 실행 시 Android AAB·APK 빌드
```

## Android 빌드 (GitHub Actions)

- `main` 브랜치에 push 하거나 Actions 탭에서 **Android AAB Build (투자마블)** 워크플로를 수동 실행(`workflow_dispatch`)하면 `ubuntu-latest` 에서 Capacitor Android 프로젝트를 생성(`npx cap add android`)하고 빌드합니다.
- 업로드 키 Secrets(`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, `ANDROID_KEY_PASSWORD`)가 등록되어 있으면 **서명된 release AAB/APK**를, 없으면 **debug AAB/APK**를 빌드해 아티팩트(`invest-marble-build-<mode>-<run_number>`, 보관 30일)로 올립니다.
- debug AAB 는 Google Play 비공개 테스트 업로드용으로 쓸 수 없으므로, 실제 테스트 트랙 업로드 전에는 업로드 키 Secrets 를 등록해야 합니다.
- 업로드 키·비밀번호는 절대 이 저장소에 커밋하지 마세요.
- **Google Play SDK 요건 (minSdk 24 · targetSdk 36) + v4.3.3 패치**: 워크플로가 `npx cap add android` 직후 실행하는 `scripts/inject_admob_app_id.py` 가 이어서 `scripts/patch_android_build.py` 를 호출해 `android/variables.gradle` 의 `minSdkVersion` 을 `24`, `compileSdkVersion`·`targetSdkVersion` 을 `36`, `rgcfaIncludeGoogle = true` 로 올리고, `android/app/build.gradle` 을 `versionCode 16` · `versionName "4.3.3"` 으로 패치합니다(멱등). 같은 스크립트가 `assets/google-services.json` 을 `android/app/google-services.json` 으로 복사하고, `MainActivity.java` 에 `window.AndroidApp.getVersionCode()` 브리지(구버전 강제 업데이트 가드용)를 추가합니다. 같은 스크립트가 ① `AndroidManifest.xml` 의 `.MainActivity` 에 `android:screenOrientation="portrait"` ② `MainActivity.java` 에 Android 15/16 edge-to-edge 대응 `WindowInsetsCompat`(systemBars | displayCutout) 루트 패딩 + `window.AndroidAudio.getRingerMode()` 브리지·`RINGER_MODE_CHANGED` 수신 시 `window.__setAndroidRingerMuted(bool)` 푸시 ③ `assets/icons/` 의 D안 커스텀 런처 아이콘(mipmap 15개 PNG + `ic_launcher_background` #1b3237) 을 `android/app/src/main/res/` 로 복사합니다. Google Play ‘Play 자동 보호’는 최소 SDK 24 이상만 허용하며, API 수준 36 이상 타겟팅을 요구합니다. Capacitor 7 템플릿 기본값은 23 / 35 / 35 입니다. 워크플로 파일에도 같은 패치·`aapt2 dump badging` 검증 단계를 넣은 버전이 `play-launch-prep/app/.github/workflows/android-aab.yml` 에 있습니다(저장소 워크플로 반영은 `workflows` 권한이 있는 계정에서 수동 커밋 필요).

## 로컬 미리보기

```bash
cd www
python3 -m http.server 8000
# 브라우저에서 http://localhost:8000
```
