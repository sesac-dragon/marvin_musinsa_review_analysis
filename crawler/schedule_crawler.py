import os
import time
import subprocess
import schedule

def run_crawler():
    print("[scheduler] starting crawl job…", flush=True)
    try:
        subprocess.run(["python", "-u", "backfill_top5_fullcrawl.py"], check=False)
    except Exception as e:
        print("[scheduler] crawl failed:", e, flush=True)

def main():
    if os.getenv("SKIP_CRAWL", "0") == "1":
        print("[scheduler] SKIP_CRAWL=1 → exit", flush=True)
        return
    times = os.getenv("CRAWL_DAILY_TIMES")
    interval_min = int(os.getenv("CRAWL_INTERVAL_MIN", "0"))
    if times:
        for t in [x.strip() for x in times.split(",") if x.strip()]:
            schedule.every().day.at(t).do(run_crawler)
        print(f"[scheduler] daily times: {times}", flush=True)
    elif interval_min > 0:
        schedule.every(interval_min).minutes.do(run_crawler)
        print(f"[scheduler] every {interval_min} minutes", flush=True)
    else:
        schedule.every().day.at("10:00").do(run_crawler)
        schedule.every().day.at("22:00").do(run_crawler)
        print("[scheduler] default daily 10:00, 22:00", flush=True)
    while True:
        schedule.run_pending()
        time.sleep(5)

if __name__ == "__main__":
    main()