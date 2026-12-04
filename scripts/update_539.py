import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

API_URL = "https://api.taiwanlottery.com/TLCAPIWeB/Lottery/Daily539Result"
TAIPEI = timezone(timedelta(hours=8))


def fetch_all():
    today = datetime.now(TAIPEI).date()
    start = today - timedelta(days=730)

    headers = {
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.taiwanlottery.com/",
    }

    all_rows = []
    page = 1
    page_size = 200
    total_size = None

    while True:
        params = {
            "出款日期": "",
            "開獎日期": "",
            "期別": "",
            "開獎日期起": start.strftime("%Y-%m-%d"),
            "開獎日期迄": today.strftime("%Y-%m-%d"),
            "pageNum": page,
            "pageSize": page_size,
        }

        response = requests.get(
            API_URL,
            params=params,
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()

        payload = response.json()

        if str(payload.get("rtCode")) != "0":
            raise RuntimeError(f"API 回傳錯誤：{payload}")

        content = payload.get("content") or {}
        rows = content.get("daily539Res") or []
        total_size = content.get("totalSize", total_size)

        if not isinstance(rows, list):
            raise RuntimeError("daily539Res 格式錯誤")

        all_rows.extend(rows)

        if not rows or len(all_rows) >= int(total_size or 0):
            break

        page += 1
        time.sleep(0.3)

    if not all_rows:
        raise RuntimeError("官方 API 沒有回傳任何開獎資料")

    seen = {}
    for row in all_rows:
        period = str(row.get("period", "")).strip()
        draw_date = str(row.get("lotteryDate", "")).strip()
        numbers = row.get("drawNumberSize")

        if not period or not draw_date:
            raise RuntimeError(f"期別或日期缺漏：{row}")

        if not isinstance(numbers, list) or len(numbers) != 5:
            raise RuntimeError(f"開獎號碼格式錯誤：{row}")

        nums = [int(n) for n in numbers]
        if len(set(nums)) != 5 or any(n < 1 or n > 39 for n in nums):
            raise RuntimeError(f"開獎號碼不合法：{row}")

        if period in seen and seen[period] != row:
            raise RuntimeError(f"同一期資料不一致：{period}")

        seen[period] = row

    result = {
        "rtCode": 0,
        "content": {
            "totalSize": len(seen),
            "daily539Res": list(seen.values()),
        },
        "range": {
            "start": start.isoformat(),
            "end": today.isoformat(),
        },
        "fetchedAt": datetime.now(TAIPEI).isoformat(),
        "source": API_URL,
    }

    os.makedirs("data", exist_ok=True)
    with open("data/daily539.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"成功取得並驗證 {len(seen)} 期資料")


if __name__ == "__main__":
    try:
        fetch_all()
    except Exception as exc:
        print(f"同步失敗：{exc}", file=sys.stderr)
        raise
