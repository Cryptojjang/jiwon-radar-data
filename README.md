# 지원사업 레이더 데이터

기업마당(bizinfo.go.kr) 지원사업정보 API의 진행 중 공고를 매일 모아 `data/programs.json`으로 저장합니다. 에너지·탄소, 수소·신재생, 제조·스마트공장, R&D, 수출 관점 태그와 관련도 점수를 붙입니다.

- 수집: `scripts/build_programs.py` (비밀값 BIZINFO_KEY)
- 알림: `scripts/notify.py` → 텔레그램 채널 @jiwon_radar (새 에너지·제조 공고, 월요일 주간 요약)
- 실행: GitHub Actions `지원사업 자동 갱신` 매일 07:20, 13:20 (KST)
- 웹: https://jiwon-radar.pages.dev
- 운영: 케이제이에너지파트너스 · skyjin48108@naver.com

공고 원문은 기업마당과 각 기관 공고가 기준입니다.