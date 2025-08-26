Musinsa Top5 Review Analysis
무신사 상의 Top5 제품 리뷰를 자동으로 수집하고, OpenAI 기반 분석을 통해 인사이트를 도출한 뒤 Streamlit 대시보드로 시각화하는 프로젝트입니다.
Docker Compose 기반으로 구성되어 있으며, MariaDB를 중심으로 크롤러·분석기·대시보드가 각각 독립된 서비스로 동작합니다.
스케줄러가 포함되어 있어, 도커 실행 시 매일 오전 10시와 오후 10시에 자동으로 크롤링이 이루어집니다.

프로젝트 개요

크롤러 (crawler)
무신사 상의 카테고리 Top5 제품을 주기적으로 크롤링하여 상품 및 리뷰 데이터를 수집합니다.
schedule_crawler.py 를 통해 매일 10시 / 22시 자동 실행되며, DB에 적재됩니다.
분석기 (analyzer)
OpenAI API를 활용하여 리뷰 데이터를 분석합니다.
긍정/부정 요약, 키워드 추출, Pros/Cons 요약 결과가 DB에 저장됩니다.
환경 변수(DRY_RUN_ANALYSIS=1)를 통해 비용이 발생하지 않도록 분석 단계를 건너뛸 수도 있습니다.
대시보드 (dashboard)
Streamlit 기반의 웹 대시보드로, 수집 및 분석된 데이터를 시각화합니다.
상품별 리뷰 현황, 긍정·부정 추세, 키워드 클라우드 등을 제공합니다.
http://localhost:8501 에서 접속 가능합니다.
데이터베이스 (db)
MariaDB 11 버전을 사용하며, review_analysis 데이터베이스에 다음과 같은 주요 테이블이 생성됩니다:

goods: 수집된 상품 정보
reviews: 원본 리뷰 데이터
review_ai: 리뷰별 LLM 분석 결과
review_keywords: 리뷰 키워드 추출 결과
ai_goods_window_summary: 상품별 최근 기간 요약




실행 방법
1. 환경 변수 설정
.env.example 파일을 복사하여 .env 로 이름을 변경한 뒤 필요한 값을 채워 넣습니다:
bashcp .env.example .env
필수 항목:

MYSQL_ROOT_PASSWORD, MYSQL_USER, MYSQL_PASSWORD
OPENAI_API_KEY (분석 기능을 사용할 경우)

2. Docker Compose 실행
bashdocker compose build --no-cache
docker compose up -d
실행 후 다음 서비스가 구동됩니다:

musinsa-db (MariaDB)
musinsa-crawler (크롤링)
musinsa-dashboard (Streamlit 대시보드)

3. 대시보드 접속
브라우저에서 다음 주소로 접속합니다:
http://localhost:8501
4. 초기 상품 데이터 추가 (필요시)
bash# DB 접속
docker compose exec db mariadb -u appuser -p review_analysis

# 샘플 상품 추가
INSERT INTO goods (goodsNo, goodsName, brand) VALUES 
(1234567, '샘플 상품', '샘플 브랜드')
ON DUPLICATE KEY UPDATE goodsName = VALUES(goodsName);

수동 실행
크롤링 수동 실행
bashdocker compose run --rm --profile tools crawler-manual python crawler/backfill_top5_fullcrawl.py
분석 수동 실행
bashdocker compose run --rm --profile tools analyzer python analyzer/analyze_reviews.py

스케줄러 자동 실행

crawler/schedule_crawler.py 를 통해 매일 오전 10시, 오후 10시 자동 크롤링이 실행됩니다.
크롤링된 데이터는 DB(reviews, goods 테이블)에 저장됩니다.
분석기는 수동 실행하거나 별도 스케줄러를 구성할 수 있습니다.


기술 스택

Python 3.11 (slim 기반)
MariaDB 11
Docker Compose
Streamlit
OpenAI API


활용 예시

무신사 Top5 제품 리뷰에 대한 긍정/부정 분석
최근 30일 리뷰 추세 및 키워드 추출
판매량 및 리뷰 패턴 기반 인사이트 도출
매일 자동 크롤링 및 DB 적재 → 실시간 대시보드 확인 가능


주의 사항

OpenAI API를 통한 분석 단계에서 비용이 발생할 수 있으므로 필요 시 .env에서 DRY_RUN_ANALYSIS=1로 설정하여 비활성화할 수 있습니다.
DB 초기화 시 데이터가 삭제될 수 있으므로, 덤프 백업(mysqldump)을 권장합니다.
무신사 사이트의 정책 변경이나 API 변경 시 크롤러 수정이 필요할 수 있습니다.