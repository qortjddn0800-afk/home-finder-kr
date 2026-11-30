# 집자리 운영 가이드

## 실행

Python 3.12와 Node.js 22 이상을 권장한다. 웹은 빌드 없는 정적 파일이므로 브라우저에 데이터베이스 키, 수집 키, 로그인 정보가 전달되지 않는다. Supabase와 Vercel은 별도 개설하지 않았다. 서버 측 개인 계정 동기화가 필요하면 별도 설계가 필요하다.

프로젝트 최상위에서 실행한다.

```sh
python -m pip install -r collector/lh-requirements.txt
python collector/lh.py
python collector/others.py
python tests/validate.py
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

브라우저에서 [로컬 사이트](http://127.0.0.1:8000)를 연다. 아이폰은 HTTPS 배포 주소를 Safari로 열고 공유 메뉴에서 ‘홈 화면에 추가’를 누른다. 관심, 설정, 알림은 사용한 브라우저의 로컬 저장소에 보관되며 사이트 데이터 삭제 시 함께 지워진다.

## 프로젝트 구조

- `dist/`에 화면, PWA 서비스 워커, 아이콘, 공개 가능한 기관별 수집 결과가 있다.
- `collector/`에 수집기, 검증된 PDF 전사 자료, PDF 검수 도구가 있다.
- `tests/`에 공개 스냅샷 검증과 브라우저 동작 검사가 있다.
- `.github/workflows/collect.yml`이 기관 수집, 검증, Git 이력 보존, GitHub Pages 배포를 담당한다. 배포 전 검증이 실패하면 이전 게시물을 유지한다.
- `.openai/hosting.json`은 소유자 전용 Sites 배포용이다. Sites는 배포 당시의 데이터이고 GitHub Actions는 별도 GitHub Pages 주소를 갱신한다.

## GitHub에서 30분 수집 시작

1. [새 저장소](https://github.com/new)에서 본인 계정을 선택하고 새 공개 저장소를 만든다. 기존 프로젝트를 지정하지 않는다. 소득, 자산, 비밀키, 개인 문서를 업로드하지 않는다.
2. Git으로 프로젝트 파일을 새 저장소의 기본 브랜치에 올린다. `.github/workflows/collect.yml`도 포함해야 한다. 기존 Sites용 Git 기록을 새 저장소로 강제 푸시하는 작업은 필요하지 않다.
3. 저장소 **Settings → Pages → Build and deployment → Source → GitHub Actions**를 선택한다.
4. 필요한 경우 **Settings → Secrets and variables → Actions → New repository secret**에서 `MYHOME_SERVICE_KEY`에 활용승인된 공공데이터포털 일반 인증키(Decoding)를 입력한다. 키를 채팅·소스·웹 설정창에 붙여 넣지 않는다.
5. **Actions → Collect official housing notices → Run workflow**를 누른다. 수집과 Pages 배포 결과를 모두 확인한다. 저장소 **Settings → Pages**에서 실제 사이트 주소를 확인한다.
6. 기본 브랜치에서 매시 13분과 43분(한국도 같은 분)에 실행을 요청한다. 지연·누락 및 공개 저장소 60일 비활동 시 중지 가능성이 있다. 실행이 멈추면 **Actions**에서 workflow 활성화 여부와 실패 로그를 확인한다. [공식 예약 실행 정책](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
7. GitHub 개인 **Settings → Notifications → Actions**에서 실패 알림 수신 설정을 확인한다. 사이트의 **수집 현황**에서 기관별 마지막 성공 시각을 비교한다.

무료 공개 저장소의 표준 Linux 실행기와 무료 Pages 범위 내 예상 고정비는 월 0원이다. 유료 실행기·사설 저장소의 초과 과금·유료 지도·유료 AI는 구성하지 않았다. [Actions 요금](https://docs.github.com/en/billing/concepts/product-billing/github-actions) · [Pages 제공 범위](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)

## 공고 변경과 PDF 검수

기관별 오류, 원문 변경, 연결된 정정·취소 게시물을 먼저 확인한다. 모집 호수는 동일 모집 묶음 안에서만 해석하고 계층별 가격 선택지를 더하지 않는다. 전세임대 지원한도와 실제 계약 보증금은 별도 값이다. 정정 파일이 교체되면 가격·호수·일정·자격·신청 주소를 새 파일 페이지와 대조하고 갱신한다. 원본과 정정본의 관계가 불명확하면 검수 대기 상태로 둔다.

권한 있는 운영자가 공식 PDF를 직접 내려받은 후 다음 명령으로 페이지별 텍스트, SHA-256, 페이지 링크를 저장할 수 있다. `--ocr`는 텍스트가 없는 페이지에 사용하며 Poppler와 한국어·영어 데이터가 설치된 Tesseract가 필요하다. OCR 결과도 사람이 표의 병합 셀과 금액 단위를 확인해야 한다.

```sh
python collector/review_pdf.py downloaded.pdf "https://공식기관/개별파일" review.json
```

## 검증

`python tests/validate.py`는 기관 내 ID 중복, 원 단위 금액, 음수 호수, 좌표 범위, 상세 URL을 검사한다. `node --check dist/app.js`는 문법 검사다. Playwright와 Chromium이 있는 환경에서는 `node tests/browser.cjs`가 임시 HTTP 서버에서 390px와 1280px 화면을 검사한다. 시스템 Chrome을 이용할 때는 `CHROME_BIN`에 실행 파일 경로를 지정한다. 자유 입력 JavaScript 기반이므로 TypeScript 타입 검사 및 프레임워크 빌드는 사용하지 않는다.

## 아이폰 알림과 App Store

GitHub Actions가 가동된 뒤 아이폰에 ntfy 앱을 설치하고 알림을 허용한다. 앱에서 추측하기 어려운 임의의 영문·숫자 주제 이름(8~64자)을 구독한다. 저장소 Settings → Secrets and variables → Actions → New repository secret에서 같은 이름을 NTFY_TOPIC 값으로 입력한다. 주제를 아는 사람이 구독·발송할 수 있으므로 개인 정보는 보내지 않는다. 이제 매 수집 때 처음 발견한 공고마다 한 건씩 발송한다. 첫 배포 데이터는 기준 목록으로 제외한다. 서버 응답 뒤 Git 저장 전 작업이 끊기면 일부 중복 발송될 수 있다.

ios/에는 SwiftUI 공고 목록·검색·관심 저장·당겨서 갱신 앱 소스가 있다. 공개 GitHub Pages 주소가 동작해야 한다. macOS에서 XcodeGen을 설치하고 ios 폴더에서 xcodegen generate 실행 후 Jipjari.xcodeproj를 Xcode로 연다. Signing & Capabilities에서 본인 Team과 고유 Bundle ID를 지정한다. 앱 아이콘, 개인정보 처리방침, 지원 URL, 스크린샷, 연령등급, App Privacy 응답을 준비한 뒤 실기기·TestFlight에서 검증한다. App Store Connect → Apps → + → New App에서 앱을 만들고 Xcode → Product → Archive → Distribute App으로 빌드를 올린 뒤 심사를 요청한다. 현재 알림은 별도 ntfy 앱이 수신한다. 집자리 자체의 APNs 푸시는 별도 구현 대상이다.
