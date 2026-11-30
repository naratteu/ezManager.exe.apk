# ezManager.exe.apk

솔내시스템 ezTCP 장치 설정 프로그램 `ezManager.exe`(Windows 전용)를 Android 폰에서 그대로 돌리는 APK를 만든다.
비공식 프로젝트이며 솔내시스템과 관계없다.

## 어떻게 되어 있나

- [Winlator](https://github.com/brunodev85/winlator)(Wine + Box64)를 고정된 커밋으로 받아 `patch/ezboot.patch` 를 적용하고 `patch/ezify.py` 로 별도 앱으로 만든다.
  패치는 앱을 열면 컨테이너를 알아서 만들고 `ezManager.exe` 를 바로 띄우게 한다.
- `ezManager.exe` 는 이 저장소에 없다. 빌드할 때 솔내시스템 공식 다운로드 주소에서 받아 APK 에 넣는다.
- `bridge/bridge.c` 는 Wine 안에서 ezManager 의 컨트롤(버튼 · 입력칸 · 콤보박스)을 읽고 누르는 작은 Win32 프로그램이다.
  폰에 맞는 화면을 따로 얹기 위한 준비물이고, 지금은 APK 에 같이 들어가기만 한다.

## 다른 exe 를 감싸려면

`.github/workflows/build.yml` 맨 위의 `EXE_URL` · `EXE_NAME` · `EXE_SHA256` · `APP_ID`(12글자) · `APP_LABEL` 을 바꾼다.
앱은 `bridge.exe` 가 아닌 exe 하나를 찾아 띄우므로 코드를 고칠 필요는 없다. 화면 크기(960x720)는 `patch/ezboot.patch` 의 `EzBoot` 에 있다.

## 빌드

`main` 에 푸시하면 GitHub Actions 가 APK 를 만들어 artifact 로 올린다. `v*` 태그를 푸시하면 릴리즈에 붙인다.

## 알아둘 것

- 앱 ID 는 `exe.ezmanagr` 다. Winlator 는 소스와 Wine 환경의 바이너리에 `/data/data/com.winlator/...` 경로가 박혀 있어서,
  `patch/ezify.py` 가 그 경로를 전부 바꿔 쓴다. 그래서 원본 Winlator 와 한 폰에 같이 설치할 수 있다.
  바이너리 안의 자리가 고정이라 앱 ID 는 `com.winlator` 와 같은 12글자여야 한다.
- 폰을 세로로 들면 Wine 화면이 위쪽에 붙고 아래에 키보드가 뜬다. 가로로 돌리면 화면 전체를 쓴다.
- 앱 이름은 `ezManager`, 아이콘은 빌드할 때 `ezManager.exe` 에서 꺼내 쓴다.
- targetSdk 28 이라 Play 스토어에는 올릴 수 없고 APK 를 직접 설치한다.
- Android 에뮬레이터에서는 화면이 검게만 나온다(원본 Winlator 도 같다). 실제 기기에서 확인해야 한다.

## 라이선스

Winlator 와 Wine 은 LGPL-2.1 이다. 이 저장소의 패치와 브릿지도 같은 조건으로 둔다.
`ezManager.exe` 의 권리는 솔내시스템에 있다.
