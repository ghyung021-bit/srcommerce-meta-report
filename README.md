# 에스알커머스 메타 광고 리포트

Meta Marketing API로 광고 성과를 매일 자동 수집하고, GitHub Pages 대시보드로 보여줍니다.
지금 `data/` 폴더에는 **샘플 데이터**가 들어 있습니다. 첫 수집이 끝나면 실제 데이터로 자동으로 바뀝니다.

## 화면 구성
| 탭 | 내용 |
|---|---|
| 요약 | KPI 12개(이전 같은 길이 기간 대비 변화), 광고비·매출 추이, ROAS 추이, 트래픽 추이, 전환 퍼널, 주간·요일별 성과, 광고 반응, 일별 표 |
| 캠페인 · 광고세트 | 목표별 성과(구매 전환 / 기타 전환 / 트래픽), 캠페인 표(누르면 광고세트가 걸러짐), 광고세트 표 |
| 제품 · 행사 | 광고세트명에서 뽑은 제품별 성과, 제품별 일별 매출, 캠페인명 키워드로 묶은 행사별 성과 |
| 소재 | ROAS·CTR TOP 5, 소재 갤러리(썸네일, 피로도 감지, Hook·Hold rate) |
| 타겟 · 노출 지면 | 연령×성별, 제품×연령 히트맵, 노출 위치별 성과 |

상단에서 기간(어제 ~ 전체, 직접 선택)과 제품을 고를 수 있고, CSV로 내려받을 수 있습니다.

## 처음 설정 (약 20분)

### 1. 메타 토큰 만들기
1. [비즈니스 설정](https://business.facebook.com/settings) › 사용자 › **시스템 사용자** › 추가 (역할: 일반 사용자도 가능)
2. 시스템 사용자 선택 › **자산 할당** › 광고 계정 › 에스알커머스 광고계정 › "성과 보기" 권한
3. **새 토큰 생성** › 앱 선택(없으면 developers.facebook.com에서 '비즈니스' 유형 앱 생성) › 만료: **사용 안 함** › 권한 `ads_read` 체크 › 토큰 복사

### 2. GitHub 저장소 만들기
1. GitHub에서 새 저장소 생성 (예: `srcommerce-meta-report`)
2. 이 폴더의 파일을 전부 올리기 (`.github` 폴더 포함 — 숨김 폴더라 빠지기 쉬움)

### 3. 저장소 설정
- Settings › Secrets and variables › Actions › **Secrets** › New repository secret
  - 이름 `META_ACCESS_TOKEN`, 값: 1단계에서 복사한 토큰
- 같은 화면 **Variables** 탭 › New repository variable (선택)
  - 이름 `META_AD_ACCOUNT_ID`, 값: 광고계정 ID 숫자 (비우면 토큰으로 볼 수 있는 첫 계정을 자동 사용)
- Settings › Actions › General › Workflow permissions › **Read and write permissions** 선택 › Save
- Settings › Pages › Source: **Deploy from a branch**, Branch: `main` / `(root)` › Save

### 4. 첫 수집
Actions › **메타 데이터 업데이트** › Run workflow › 일수 `180` › 실행.
5~10분 뒤 `https://<깃허브아이디>.github.io/<저장소이름>/` 에서 확인합니다.
이후 매일 06:13(한국 시간)에 최근 30일을 다시 받아 갱신합니다 (늦게 잡히는 전환 반영).

## 꼭 알아둘 점
- **GitHub Pages 주소는 누구나 열 수 있습니다.** 무료 계정에서는 저장소도 공개여야 하므로 광고비·매출 데이터(`data/*.json`)가 공개됩니다. 주소를 아는 사람만 본다고 해도 검색·유출 가능성이 있으니, 광고주 동의를 받거나 비공개 운영이 필요하면 다른 배포 방식을 쓰세요.
- 토큰은 반드시 Secret에만 넣고, 파일에 직접 적지 마세요.
- 구매·매출은 메타 전환 기준(통합 액션 `omni_purchase` 우선, 없으면 픽셀)이며 광고계정 기본 기여 설정을 따릅니다.

## 설정 바꾸기 — `config.js`
- `product`: 광고세트명에서 제품명을 뽑는 규칙. 기본은 `_`로 나눈 두 번째 칸 (`#링크_보나쉬 발열조끼` → `보나쉬 발열조끼`)
- `event.keywords`: 캠페인명에 이 단어가 있으면 행사로 묶음 (없으면 '상시')
- `weekStart`: 주간 성과 시작 요일 (1=월 … 5=금)
- `creative`: TOP 5 기준(광고비 1만 원, 노출 1,000회), 피로도 기준(CTR 25% 하락)

## 파일
```
index.html, config.js, assets/      대시보드
scripts/fetch_meta.py               메타 API 수집 (GitHub Actions에서 실행)
scripts/make_sample.py              샘플 데이터 생성
.github/workflows/update-meta.yml   매일 자동 실행
data/                               수집된 데이터(JSON)
```

## 문제 해결
- Actions 로그에 "토큰이 만료" → 토큰을 다시 만들어 Secret 교체
- "권한이 없습니다" → 시스템 사용자에 광고계정이 할당됐는지, 토큰에 `ads_read`가 있는지 확인
- 커밋 단계에서 403 → Workflow permissions를 Read and write로
- 소재 썸네일이 안 보임 → 메타 이미지 주소는 시간이 지나면 만료됩니다. 다음 수집 때 최근 소재는 새 주소로 바뀝니다.
