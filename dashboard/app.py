import os, json, base64, pymysql, pandas as pd
import streamlit as st
import plotly.express as px
from dotenv import load_dotenv
load_dotenv()

st.set_page_config(page_title="무신사 상의 TOP5 리뷰 분석", layout="wide")

DAYS = int(os.getenv("DASHBOARD_DAYS", "30"))

COLOR_MAP = {
    "positive": "#1f77b4", "긍정": "#1f77b4",
    "neutral":  "#aec7e8", "중립": "#aec7e8",
    "negative": "#d62728", "부정": "#d62728",
    "부정": "#d62728",
}

def init_state():
    if "sel_goods" not in st.session_state:
        st.session_state["sel_goods"] = None
init_state()

conn = pymysql.connect(
    host=os.getenv("MYSQL_HOST","127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT","3306")),
    user=os.getenv("MYSQL_USER","root"),
    password=os.getenv("MYSQL_PASSWORD",""),
    database=os.getenv("MYSQL_DB","review_analysis"),
    charset="utf8mb4", autocommit=True,
)
cur = conn.cursor()

LOGO_PATH = os.getenv("DASHBOARD_LOGO", "dashboard/assets/somsomi.jpg")

def image_to_base64(path: str) -> str | None:
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception:
        return None

def render_round_logo(path: str, size_px: int = 180, caption: str | None = None):
    b64 = image_to_base64(path)
    if b64:
        html = f"""
        <div style="display:flex;justify-content:center;margin:8px 0 16px;">
          <img src="data:image/jpeg;base64,{b64}" alt="logo" style="
            width:{size_px}px;height:{size_px}px;border-radius:50%;object-fit:cover;
            box-shadow:0 4px 14px rgba(0,0,0,.25);border:2px solid rgba(255,255,255,.35);
          ">
        </div>
        """
        st.sidebar.markdown(html, unsafe_allow_html=True)
    else:
        st.sidebar.warning("로고 이미지를 찾을 수 없습니다.")
    if caption:
        st.sidebar.caption(caption)

render_round_logo(LOGO_PATH, size_px=180, caption=None)
st.sidebar.markdown(
    """
    <div style="text-align:center; font-size:18px; font-weight:bold; line-height:1.6;">
        무신사 상의 TOP5 리뷰 분석<br>
        <span style="font-size:14px; color:gray;">제작: 성현준</span>
    </div>
    """,
    unsafe_allow_html=True
)

cur.execute("SELECT goodsNo, goodsName FROM goods ORDER BY goodsNo")
goods_list = cur.fetchall()
goods_map = {f"{name} ({no})": no for no, name in goods_list}

sel = st.sidebar.selectbox("상품", list(goods_map.keys()), key="sel_goods") if goods_map else None
goodsNo = goods_map[sel] if sel else None

st.sidebar.caption(f"최근 {DAYS}일 기준")

if not goodsNo:
    st.info("좌측에서 상품을 선택하세요.")
    st.stop()

name_part = sel.rsplit(" (", 1)[0] if sel else ""
st.subheader(f"{name_part} ({goodsNo})")

cur.execute("SELECT reviewCount FROM goods WHERE goodsNo=%s", (goodsNo,))
row = cur.fetchone()
site_reviews = (row[0] if row and row[0] is not None else 0)

cur.execute("SELECT COUNT(*) FROM reviews WHERE goodsNo=%s", (goodsNo,))
db_all = cur.fetchone()[0] or 0

tab_recent, tab_trend = st.tabs([f"최근 {DAYS}일", "전체 추세 분석"])

def _norm_sent(val) -> str | None:
    if isinstance(val, dict):
        for key in ("label", "sentiment", "value", "tag"):
            if key in val and val[key]:
                return _norm_sent(val[key])
        return None
    if isinstance(val, (list, tuple)):
        for item in val:
            s = _norm_sent(item)
            if s:
                return s
        return None
    if val is None:
        return None
    s = str(val).strip().lower()
    if s in ("positive", "pos", "+", "긍정", "좋음", "좋아요", "만족", "추천", "최고"): return "positive"
    if s in ("negative", "neg", "-", "부정", "나쁨", "별로", "실망", "불만", "문제"):  return "negative"
    if s in ("neutral",  "neu", "0", "중립", "보통"):                               return "neutral"
    if any(tok in s for tok in ("부정","불만","나쁨","별로","실망","문제","환불","느림","늦음","비싸","자극","트러블","따가","안맞","불편")):
        return "negative"
    if any(tok in s for tok in ("긍정","좋","만족","추천","최고","재구매","또살","괜찮","편안","가성비 좋")):
        return "positive"
    if "중립" in s or "보통" in s:
        return "neutral"
    return None

def render_star_rating(rating: float, label: str = "", size_px: int = 22):
    try:
        r = max(0.0, min(5.0, float(rating)))
    except:
        r = 0.0
    pct = (r / 5.0) * 100.0
    html = f"""
    <div style="display:flex;align-items:center;gap:10px;margin:2px 0 8px;">
      <div style="position:relative;display:inline-block;line-height:1;">
        <div style="color:#e0e0e0;font-size:{size_px}px;letter-spacing:2px;">★★★★★</div>
        <div style="color:#f5c518;font-size:{size_px}px;letter-spacing:2px;position:absolute;left:0;top:0;white-space:nowrap;overflow:hidden;width:{pct:.2f}%;">★★★★★</div>
      </div>
      <div style="font-size:{max(14,int(size_px*0.7))}px;">{label} {r:.2f}/5</div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)

with tab_recent:
    cur.execute(f"""
        SELECT COUNT(*) FROM reviews
        WHERE goodsNo=%s AND createDate >= NOW() - INTERVAL {DAYS} DAY
    """, (goodsNo,))
    recent_cnt = cur.fetchone()[0] or 0

    cur.execute(f"""
        SELECT AVG(NULLIF(grade, '')) FROM reviews
        WHERE goodsNo=%s AND createDate >= NOW() - INTERVAL {DAYS} DAY
    """, (goodsNo,))
    avg_grade = cur.fetchone()[0]
    try:
        avg_grade = float(avg_grade) if avg_grade is not None else None
    except:
        avg_grade = None

    cur.execute("""
        SELECT COUNT(*) FROM reviews
        WHERE goodsNo=%s AND createDate >= NOW() - INTERVAL 1 DAY
    """, (goodsNo,))
    yday_cnt = cur.fetchone()[0] or 0

    cur.execute(f"""
        SELECT
          SUM(CASE WHEN LOWER(TRIM(a.sentiment))='positive' THEN 1 ELSE 0 END) AS pos_cnt,
          SUM(CASE WHEN LOWER(TRIM(a.sentiment))='negative' THEN 1 ELSE 0 END) AS neg_cnt,
          SUM(CASE WHEN LOWER(TRIM(a.sentiment))='neutral'  THEN 1 ELSE 0 END) AS neu_cnt
        FROM review_ai a
        JOIN reviews r ON r.reviewNo = a.reviewNo
        WHERE a.goodsNo=%s
          AND r.createDate >= NOW() - INTERVAL {DAYS} DAY
    """, (goodsNo,))
    _pos, _neg, _neu = cur.fetchone()
    pos = int(_pos or 0); neg = int(_neg or 0); neu = int(_neu or 0)

    cur.execute(f"""
        SELECT a.aspects FROM review_ai a
        JOIN reviews r ON r.reviewNo = a.reviewNo
        WHERE a.goodsNo=%s AND r.createDate >= NOW() - INTERVAL {DAYS} DAY
    """, (goodsNo,))
    aspect_rows = cur.fetchall()
    aspects = ["가성비","효과","자극도","배송","사용감"]
    agg = {a: {"positive":0,"negative":0,"neutral":0} for a in aspects}
    for (a_json,) in aspect_rows:
        try:
            parsed = json.loads(a_json) if a_json else {}
        except Exception:
            parsed = {}
        for k in aspects:
            lab = _norm_sent(parsed.get(k)) if isinstance(parsed, dict) else None
            if lab in ("positive","negative","neutral"):
                agg[k][lab] += 1

    cur.execute(f"""
        SELECT k.keyword, SUM(k.cnt) AS c
        FROM review_keywords k
        JOIN reviews r ON r.reviewNo = k.reviewNo
        WHERE k.goodsNo=%s AND r.createDate >= NOW() - INTERVAL {DAYS} DAY
        GROUP BY k.keyword
        ORDER BY c DESC
        LIMIT 15
    """, (goodsNo,))
    kw_df = pd.DataFrame(cur.fetchall(), columns=["keyword","count"])

    cur.execute(f"""
        SELECT a.pros, a.cons
        FROM review_ai a
        JOIN reviews r ON r.reviewNo = a.reviewNo
        WHERE a.goodsNo=%s AND r.createDate >= NOW() - INTERVAL {DAYS} DAY
        ORDER BY a.analyzed_at DESC
        LIMIT 20
    """, (goodsNo,))
    pc_rows = cur.fetchall()
    pros_list, cons_list = [], []
    if pc_rows:
        for pros_txt, cons_txt in pc_rows[:10]:
            if pros_txt and str(pros_txt).strip():
                pros_list.append(str(pros_txt).strip())
            if cons_txt and str(cons_txt).strip():
                cons_list.append(str(cons_txt).strip())
    if not pros_list and not cons_list:
        try:
            cur.execute(
                "SELECT pros, cons FROM ai_goods_window_summary WHERE goodsNo=%s AND window_days=%s",
                (goodsNo, DAYS),
            )
            row = cur.fetchone()
            if row:
                try:
                    _p = json.loads(row[0]) if row[0] else []
                except Exception:
                    _p = [x.strip() for x in str(row[0]).splitlines() if x.strip()] if row[0] else []
                try:
                    _c = json.loads(row[1]) if row[1] else []
                except Exception:
                    _c = [x.strip() for x in str(row[1]).splitlines() if x.strip()] if row[1] else []
                pros_list = [str(x).strip() for x in _p if str(x).strip()]
                cons_list = [str(x).strip() for x in _c if str(x).strip()]
        except Exception:
            pass

    colL, colM, colR = st.columns([1.2,2.4,1.4])
    with colL:
        st.markdown("### 요약")
        if avg_grade is not None:
            render_star_rating(avg_grade, label="평점", size_px=24)
        st.metric(f"최근 {DAYS}일 리뷰 수", f"{recent_cnt:,}")
        st.metric("긍정 리뷰", f"{pos:,}")
        st.metric("부정 리뷰", f"{neg:,}")
        st.metric("어제 작성", f"{yday_cnt:,}")

    with colM:
        st.markdown("### 감성 분석")
        c1, c2, c3 = st.columns(3)
        def pie_for(aspect_name):
            d = agg[aspect_name]
            df = pd.DataFrame([
                {"label":"긍정","value":d["positive"]},
                {"label":"부정","value":d["negative"]},
                {"label":"중립","value":d["neutral"]}
            ])
            fig = px.pie(
                df, names="label", values="value", title=aspect_name, hole=0.3,
                color="label", color_discrete_map=COLOR_MAP
            )
            fig.update_layout(height=260, margin=dict(l=10,r=10,t=40,b=10))
            return fig
        c1.plotly_chart(pie_for("가성비"), use_container_width=True)
        c2.plotly_chart(pie_for("효과"),   use_container_width=True)
        c3.plotly_chart(pie_for("자극도"), use_container_width=True)

        bar_df = pd.DataFrame([
            {"aspect":a,"긍정":agg[a]["positive"],"부정":agg[a]["negative"]}
            for a in aspects
        ])
        fig_bar = px.bar(
            bar_df, x="aspect", y=["긍정","부정"], barmode="group",
            title="요소별 긍/부정",
            color_discrete_map=COLOR_MAP
        )
        fig_bar.update_layout(height=280, margin=dict(l=10,r=10,t=40,b=10))
        st.plotly_chart(fig_bar, use_container_width=True)

    with colR:
        st.markdown("### 키워드")
        if not kw_df.empty:
            fig_kw = px.bar(kw_df, x="count", y="keyword", orientation="h", height=400)
            fig_kw.update_layout(margin=dict(l=10,r=10,t=10,b=10), yaxis={"categoryorder":"total ascending"})
            st.plotly_chart(fig_kw, use_container_width=True)
        else:
            st.caption("데이터 없음")

    st.divider()
    st.markdown("### 장점 / 단점 요약")
    pcol, ccol = st.columns(2)
    with pcol:
        if pros_list:
            for p in pros_list[:10]:
                st.markdown(f"- {p}")
        else:
            st.caption("없음")
    with ccol:
        if cons_list:
            for c in cons_list[:10]:
                st.markdown(f"- {c}")
        else:
            st.caption("없음")

with tab_trend:
    st.markdown("### 개요")
    cur.execute("SELECT COUNT(*), MIN(createDate), MAX(createDate) FROM reviews WHERE goodsNo=%s", (goodsNo,))
    total_cnt, first_dt, last_dt = cur.fetchone()
    cur.execute("SELECT AVG(NULLIF(grade,'')) FROM reviews WHERE goodsNo=%s", (goodsNo,))
    avg_all = cur.fetchone()[0]
    try:
        avg_all_value = float(avg_all)
        avg_all_fmt = f"{avg_all_value:.2f}"
    except:
        avg_all_value = None
        avg_all_fmt = "-"

    col1, col2, col3 = st.columns(3)
    col1.metric("전체 리뷰 수", f"{(total_cnt or 0):,}")
    col2.metric("평균 평점", avg_all_fmt)
    if first_dt and last_dt:
        col3.metric("기간", f"{str(first_dt)[:10]} ~ {str(last_dt)[:10]}")
    else:
        col3.metric("기간", "-")
    if avg_all_value is not None:
        with col2:
            render_star_rating(avg_all_value, label="", size_px=22)

    cur.execute("""
        SELECT DATE(createDate) AS d, COUNT(*) AS c
        FROM reviews
        WHERE goodsNo=%s
        GROUP BY DATE(createDate)
        ORDER BY d
    """, (goodsNo,))
    trend_df = pd.DataFrame(cur.fetchall(), columns=["date","count"])
    if not trend_df.empty:
        fig_trend = px.line(trend_df, x="date", y="count", title="일자별 리뷰 수")
        st.plotly_chart(fig_trend, use_container_width=True)

    cur.execute("""
        SELECT DATE(createDate) AS d, AVG(NULLIF(grade,'')) AS avg_grade
        FROM reviews
        WHERE goodsNo=%s
        GROUP BY DATE(createDate)
        ORDER BY d
    """, (goodsNo,))
    grade_df = pd.DataFrame(cur.fetchall(), columns=["date","avg_grade"])
    if not grade_df.empty:
        fig_grade = px.line(grade_df, x="date", y="avg_grade", title="일자별 평균 평점")
        st.plotly_chart(fig_grade, use_container_width=True)

    cur.execute("""
        SELECT d, s, cnt FROM (
            SELECT DATE(r.createDate) AS d,
                   LOWER(TRIM(a.sentiment)) AS s,
                   COUNT(*) AS cnt
            FROM review_ai a
            JOIN reviews r ON r.reviewNo=a.reviewNo
            WHERE a.goodsNo=%s
            GROUP BY DATE(r.createDate), LOWER(TRIM(a.sentiment))
        ) t
        ORDER BY d
    """, (goodsNo,))
    rows = cur.fetchall()
    emo_df = pd.DataFrame(rows, columns=["date","sentiment","count"])
    if not emo_df.empty:
        fig_emo = px.area(
            emo_df, x="date", y="count", color="sentiment",
            title="일자별 감성 비율", groupnorm="fraction",
            color_discrete_map=COLOR_MAP
        )
        st.plotly_chart(fig_emo, use_container_width=True)

cur.close(); conn.close()