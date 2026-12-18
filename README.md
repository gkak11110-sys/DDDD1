# Semi & AI Trader — PC·스마트폰 매일 자동 갱신 배포 패키지

국장(16종목)과 미장(21종목)의 반도체·AI·램/메모리 주가를 **평일 장 마감 후 자동으로 갱신**하고, **PC와 스마트폰 어디서나 무료 웹 주소로 접속**할 수 있는 패키지입니다.

## 포함된 파일
- `index.html` — Semi & AI Trader 대시보드 (자동으로 최신 `data.json`을 불러옴)
- `data.json` — 국장 16 + 미장 21 (총 37종목) 실거래 주가 데이터
- `update_data.py` — `yfinance`로 최신 종가·환율을 자동 수집해 `data.json`을 갱신하는 스크립트
- `requirements.txt` — Python 패키지 목록
- `.github/workflows/update_stocks.yml` — 평일 국장 마감(15:50 KST) · 미장 마감(06:40 KST) 자동 실행 스케줄

---

## 5분 무료 설정 방법 (GitHub Pages + GitHub Actions)

### 1단계. GitHub 저장소 만들기
1. [GitHub](https://github.com)에 로그인 후 우측 상단 **+** → **New repository** 클릭
2. Repository name에 `semi-ai-trader` 입력, **Public** 선택 후 **Create repository** 클릭

### 2단계. 파일 업로드하기
1. 압축을 푼 폴더 안의 모든 파일(`index.html`, `data.json`, `update_data.py`, `requirements.txt`, 그리고 숨김 폴더 `.github/workflows/update_stocks.yml`)을 저장소에 업로드합니다.
   - 웹 브라우저에서 업로드 시 `.github` 폴더가 숨겨져 보일 수 있으므로, Windows 탐색기에서 **보기 → 숨긴 항목**을 체크하거나 Mac에서 `Cmd + Shift + .`을 눌러 `.github` 폴더까지 함께 올려주세요.

### 3단계. 무료 웹 주소(GitHub Pages) 켜기
1. 저장소 상단 **Settings** → 왼쪽 메뉴 **Pages** 클릭
2. **Build and deployment → Branch**에서 `main` / `/ (root)` 선택 후 **Save** 클릭
3. 1~2분 뒤 상단에 생성되는 주소(`https://내아이디.github.io/semi-ai-trader/`)로 **PC와 스마트폰 모두 접속**할 수 있습니다.

### 4단계. 매일 자동 갱신(GitHub Actions) 확인하기
1. 저장소 상단 **Actions** 탭 클릭 → **Update Stock Prices (KR & US Close)** 선택
2. **Run workflow** 버튼을 눌러 바로 한 번 테스트해 보세요.
3. 이후부터는 PC를 꺼둬도 **평일 오후 3시 50분(국장 마감 후)**과 **오전 6시 40분(미장 마감 후)**에 자동으로 `data.json`이 최신 주가로 갱신됩니다.

---

## 스마트폰에서 앱처럼 쓰기 (홈 화면 추가)
- **아이폰 (Safari)**: 생성된 주소 접속 → 하단 **공유(□↑)** 버튼 → **홈 화면에 추가**
- **안드로이드 (Chrome)**: 생성된 주소 접속 → 우측 상단 **⋮ 메뉴** → **홈 화면에 추가 / 앱 설치**
