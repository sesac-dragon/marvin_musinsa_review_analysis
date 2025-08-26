import os, json, pymysql, hashlib, re, datetime as dt
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

DRY_RUN = os.getenv("DRY_RUN_ANALYSIS","0") in ("1","true","True","yes","Y")

DB = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DB", "review_analysis"),
    "charset": "utf8mb4",
    "autocommit": True,
}

WINDOW_DAYS = int(os.getenv("ANALYSIS_WINDOW_DAYS", "30"))
MAX_REVIEWS  = int(os.getenv("ANALYSIS_MAX_REVIEWS", "400"))
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

client = OpenAI(api_key=OPENAI_API_KEY)

def ensure_tables(cur):
    """필수 테이블들이 존재하는지 확인하고 생성"""
    # review_ai 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS review_ai (
        reviewNo BIGINT PRIMARY KEY,
        goodsNo BIGINT NOT NULL,
        sentiment VARCHAR(8),
        aspects LONGTEXT,
        keywords LONGTEXT,
        pros TEXT,
        cons TEXT,
        analyzed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        INDEX idx_goodsNo_sentiment (goodsNo, sentiment),
        INDEX idx_analyzed_at (analyzed_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """)
    
    # review_keywords 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS review_keywords (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        goodsNo BIGINT NOT NULL,
        reviewNo BIGINT NOT NULL,
        keyword VARCHAR(64) NOT NULL,
        cnt INT(11) DEFAULT 1,
        INDEX idx_goodsNo_keyword (goodsNo, keyword),
        INDEX idx_keyword_cnt (keyword, cnt)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """)
    
    # ai_goods_window_summary 테이블
    cur.execute("""
    CREATE TABLE IF NOT EXISTS ai_goods_window_summary (
      goodsNo BIGINT NOT NULL,
      window_days INT NOT NULL,
      pros TEXT NOT NULL,
      cons TEXT NOT NULL,
      content_hash CHAR(64) DEFAULT NULL,
      updated_at DATETIME NOT NULL,
      PRIMARY KEY (goodsNo, window_days)
    ) CHARSET=utf8mb4;
    """)

def fetch_goods(cur):
    cur.execute("SELECT goodsNo, goodsName FROM goods ORDER BY goodsNo;")
    return cur.fetchall()

def fetch_last_window_reviews(cur, gid, days, limit):
    cur.execute(
        """
        SELECT reviewNo, content, likeCount, created_at
        FROM reviews
        WHERE goodsNo=%s AND createDate >= (NOW() - INTERVAL %s DAY)
          AND content IS NOT NULL AND content <> ''
        ORDER BY likeCount DESC, createDate DESC
        LIMIT %s;
        """,
        (gid, days, limit),
    )
    return cur.fetchall()

def get_prev_hash(cur, gid, days):
    cur.execute(
        "SELECT content_hash FROM ai_goods_window_summary WHERE goodsNo=%s AND window_days=%s;",
        (gid, days),
    )
    row = cur.fetchone()
    return row[0] if row else None

def upsert_summary(cur, gid, days, pros, cons, content_hash):
    cur.execute(
        """
        INSERT INTO ai_goods_window_summary
        (goodsNo, window_days, pros, cons, content_hash, updated_at)
        VALUES (%s, %s, %s, %s, %s, NOW())
        ON DUPLICATE KEY UPDATE
          pros=VALUES(pros),
          cons=VALUES(cons),
          content_hash=VALUES(content_hash),
          updated_at=VALUES(updated_at);
        """,
        (gid, days, json.dumps(pros, ensure_ascii=False), json.dumps(cons, ensure_ascii=False), content_hash),
    )

def summarize_with_llm(reviews_text):
    sys_prompt = (
        "너는 리뷰 요약가야. 한국어로 간결하게 정리해.\n"
        "아래 입력 리뷰(여러 줄)를 바탕으로 최근 한 달간의 상위 Pros/Cons를 뽑아 JSON으로만 응답해.\n"
        '형식: {"pros": ["...","..."], "cons": ["...","..."]}\n'
        "각 항목은 3~6개, 한 항목당 6~14자 내로 짧게."
    )
    user_prompt = "리뷰들:\n" + "\n".join(f"- {t}" for t in reviews_text)

    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0.2,
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    out = resp.choices[0].message.content.strip()

    m = re.search(r"\{.*\}", out, flags=re.S)
    if not m:
        return ["요약 실패"], ["요약 실패"]
    try:
        obj = json.loads(m.group(0))
        pros = obj.get("pros", []) or ["(없음)"]
        cons = obj.get("cons", []) or ["(없음)"]
        pros = [str(x).strip() for x in pros if str(x).strip()]
        cons = [str(x).strip() for x in cons if str(x).strip()]
        return pros[:6], cons[:6]
    except Exception:
        return ["요약 실패"], ["요약 실패"]

def main():
    if DRY_RUN:
        print('[SKIP] DRY_RUN_ANALYSIS=1 → analyzer will not call LLM.'); return
    conn = pymysql.connect(**DB)
    try:
        with conn.cursor() as cur:
            ensure_tables(cur)
            goods = fetch_goods(cur)
            print(f"[INFO] goods count: {len(goods)} (window={WINDOW_DAYS}d, max_reviews={MAX_REVIEWS})")

            for gid, gname in goods:
                rows = fetch_last_window_reviews(cur, gid, WINDOW_DAYS, MAX_REVIEWS)
                if not rows:
                    print(f"[{gid}] last {WINDOW_DAYS}d reviews=0 → skip")
                    continue

                hasher = hashlib.sha256()
                for rno, content, like_cnt, created_at in rows:
                    hasher.update(str(rno).encode("utf-8"))
                    hasher.update(b"\t")
                    hasher.update((content or "").encode("utf-8"))
                    hasher.update(b"\n")
                h = hasher.hexdigest()

                prev = get_prev_hash(cur, gid, WINDOW_DAYS)
                if prev and prev == h:
                    print(f"[{gid}] unchanged (hash match) → skip LLM")
                    continue

                texts = [c for _, c, _, _ in rows]
                pros, cons = summarize_with_llm(texts)
                upsert_summary(cur, gid, WINDOW_DAYS, pros, cons, h)
                print(f"[{gid}] summarized {len(rows)} reviews → upserted pros/cons")
    finally:
        conn.close()

if __name__ == "__main__":
    main()