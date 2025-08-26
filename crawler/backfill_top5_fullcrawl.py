# backfill_top5_fullcrawl.py
import os, re, json, time, requests, pymysql
from dotenv import load_dotenv
load_dotenv()

if os.getenv("SKIP_CRAWL","0") in ("1","true","True","yes","Y"):
    print("[SKIP] SKIP_CRAWL=1 → crawler will not run.")
    raise SystemExit(0)

DB = dict(
    host=os.getenv("MYSQL_HOST","127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT","3306")),
    user=os.getenv("MYSQL_USER","root"),
    password=os.getenv("MYSQL_PASSWORD",""),
    database=os.getenv("MYSQL_DB","review_analysis"),
)

PAGE_SIZE = int(os.getenv("PAGE_SIZE","50"))
SLEEP_SEC  = float(os.getenv("REQ_SLEEP","0.15"))

BASE = "https://goods.musinsa.com/api2/review/v1/view/list"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.musinsa.com",
    "Referer": "https://www.musinsa.com/",
}
cookie = os.getenv("MUSINSA_COOKIE")
if cookie: HEADERS["Cookie"] = cookie

def ensure_tables(cur):
    """필수 테이블들이 존재하는지 확인하고 생성"""
    # goods 테이블 생성
    cur.execute("""
    CREATE TABLE IF NOT EXISTS goods (
        goodsNo BIGINT PRIMARY KEY,
        goodsName VARCHAR(255) NOT NULL,
        goodsLinkUrl TEXT,
        thumbnail TEXT,
        displayGenderText VARCHAR(20),
        isSoldOut TINYINT(1) DEFAULT 0,
        normalPrice INT(11),
        price INT(11),
        saleRate INT(11),
        brand VARCHAR(100),
        brandName VARCHAR(100),
        brandLinkUrl TEXT,
        reviewCount INT(11) DEFAULT 0,
        reviewScore INT(11) DEFAULT 0,
        isPlusDelivery TINYINT(1) DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        INDEX idx_brand (brand),
        INDEX idx_review_count (reviewCount),
        INDEX idx_created_at (created_at)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """)
    
    # reviews 테이블 생성
    cur.execute("""
    CREATE TABLE IF NOT EXISTS reviews (
        reviewNo BIGINT PRIMARY KEY,
        goodsNo BIGINT NOT NULL,
        type VARCHAR(20),
        typeName VARCHAR(50),
        content MEDIUMTEXT,
        commentCount INT(11) DEFAULT 0,
        grade VARCHAR(8),
        goodsOption VARCHAR(255),
        likeCount INT(11) DEFAULT 0,
        createDate DATETIME,
        encryptedUserId VARCHAR(64),
        userNickName VARCHAR(100),
        userLevel INT(11),
        reviewSex VARCHAR(10),
        userWeight INT(11),
        userHeight INT(11),
        channelSource VARCHAR(50),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        images TEXT,
        INDEX idx_goodsNo_createDate (goodsNo, createDate),
        INDEX idx_createDate (createDate),
        INDEX idx_likeCount (likeCount),
        INDEX idx_grade (grade)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """)

def clean_text(t: str | None) -> str | None:
    if t is None: return None
    t = re.sub(r"&lt;","<",t); t = re.sub(r"&gt;",">",t)
    t = re.sub(r"&amp;","&",t); t = re.sub(r"&quot;","\"",t)
    t = re.sub(r"&#39;","'",t); t = re.sub(r"&nbsp;"," ",t)
    t = re.sub(r"<br\s*/?>","\n",t, flags=re.I)
    t = re.sub(r"<[^>]+>","",t)
    return t.strip()

def upsert_review(cur, gid: int, it: dict):
    rno   = int(it.get("no"))
    cont  = clean_text(it.get("content"))
    grade = it.get("grade")
    cdt   = it.get("createDate")  # "YYYY-MM-DDTHH:MM:SS.000+09:00"
    dt    = cdt[:19].replace("T"," ") if cdt else None

    gopt  = it.get("goodsOption")
    likec = int(it.get("likeCount") or 0)

    up    = it.get("userProfileInfo") or {}
    nick  = up.get("userNickName")
    sex   = up.get("reviewSex")
    hgt   = up.get("userHeight")
    wgt   = up.get("userWeight")

    imgs  = json.dumps([im.get("imageUrl") for im in (it.get("images") or [])], ensure_ascii=False)

    cur.execute("""
    INSERT INTO reviews
    (reviewNo, goodsNo, content, grade, goodsOption, likeCount, createDate,
     userNickName, reviewSex, userHeight, userWeight, images)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON DUPLICATE KEY UPDATE
      content=VALUES(content),
      grade=VALUES(grade),
      goodsOption=VALUES(goodsOption),
      likeCount=GREATEST(likeCount, VALUES(likeCount)),
      createDate=VALUES(createDate),
      userNickName=VALUES(userNickName),
      reviewSex=VALUES(reviewSex),
      userHeight=VALUES(userHeight),
      userWeight=VALUES(userWeight),
      images=VALUES(images)
    """, (rno, gid, cont, grade, gopt, likec, dt, nick, sex, hgt, wgt, imgs))

def fetch_page(gid: int, page: int):
    params = {
        "page": page,
        "pageSize": PAGE_SIZE,
        "goodsNo": gid,
        "sort": os.getenv("REVIEW_SORT","reg_dt_desc"),
        "selectedSimilarNo": gid,
        "myFilter": "false",
        "hasPhoto": "false",
        "isExperience": "false",
    }
    r = requests.get(BASE, params=params, headers=HEADERS, timeout=25)
    r.raise_for_status()
    j = r.json()
    lst = j.get("data",{}).get("list", j.get("list", []))
    return lst if isinstance(lst, list) else []

def main():
    conn = pymysql.connect(charset="utf8mb4", autocommit=True, **DB)
    cur = conn.cursor()
    
    # 테이블 생성
    ensure_tables(cur)
    
    cur.execute("SELECT goodsNo FROM goods ORDER BY goodsNo LIMIT 5")
    goods_ids = [row[0] for row in cur.fetchall()]
    print("[INFO] 대상 goods:", goods_ids)

    for gid in goods_ids:
        total_up = 0
        for page in range(0, 10000):
            lst = fetch_page(gid, page)
            if not lst:
                print(f"[{gid}] page {page}: empty -> stop")
                break
            up_cnt = 0
            for it in lst:
                try:
                    upsert_review(cur, gid, it)
                    up_cnt += 1
                except Exception as e:
                    print(f"[WARN] upsert fail gid={gid} rno={it.get('no')}: {e}")
            total_up += up_cnt
            print(f"[{gid}] page {page}: fetched={len(lst)}, upserted={up_cnt}")
            time.sleep(SLEEP_SEC)
        print(f"[{gid}] done. upsert total={total_up}")

    cur.close(); conn.close()

if __name__ == "__main__":
    main()