
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import requests

API_URL = "https://api.taiwanlottery.com/TLCAPIWeB/Lottery/Daily539Result"
TAIPEI = timezone(timedelta(hours=8))


def month_range(start, end):
    current = start.replace(day=1)
    last = end.replace(day=1)

    while current <= last:
        yield current.strftime("%Y-%m")

        if current.month == 12:
            current = current.replace(
                year=current.year + 1, month=1
            )
        else:
            current = current.replace(month=current.month + 1)


def fetch_month(session, month):
    page = 1
    page_size = 100
    rows = []
    total_size = None

    while True:
        params = {
            "period": "",
            "month": month,
            "pageNum": page,
            "pageSize": page_size,
        }

        response = session.get(
            API_URL,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        payload = response.json()

        if str(payload.get("rtCode")) != "0":
            raise RuntimeError(
                f"{month} API錯誤：{payload}"
            )

        content = payload.get("content") or {}
        month_rows = content.get("daily539Res") or []
        total_size = content.get("totalSize", 0)

        if not isinstance(month_rows, list):
            raise RuntimeError(f"{month} 資料格式錯誤")

        rows.extend(month_rows)

        if not month_rows or len(rows) >= int(total_size or 0):
            break

        page += 1
        time.sleep(0.2)

    print(f"{month}：取得 {len(rows)} 期")
    return rows


def fetch_all():
    today = datetime.now(TAIPEI).date()
    start = today - timedelta(days=730)

    session = requests.Session()
    session.headers.update({
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.taiwanlottery.com/",
    })

    all_rows = {}

    for month in month_range(start, today):
        rows = fetch_month(session, month)

        for row in rows:
            period = str(row.get("period", "")).strip()
            draw_date = row.get("lotteryDate")
            numbers = row.get("drawNumberSize")

            if not period or not draw_date:
                raise RuntimeError(f"期別或日期缺漏：{row}")

            if not isinstance(numbers, list) or len(numbers) != 5:
                raise RuntimeError(f"號碼格式錯誤：{period}")

            nums = [int(n) for n in numbers]

            if len(set(nums)) != 5 or any(
                n < 1 or n > 39 for n in nums
            ):
                raise RuntimeError(f"開獎號碼不合法：{period}")

            if period in all_rows and all_rows[period] != row:
                raise RuntimeError(f"重複期別資料不一致：{period}")

            all_rows[period] = row

    if not all_rows:
        raise RuntimeError("沒有取得任何官方開獎資料")

    sorted_rows = sorted(
        all_rows.values(),
        key=lambda r: int(r["period"]),
        reverse=True,
    )

    result = {
        "rtCode": 0,
        "content": {
            "totalSize": len(sorted_rows),
            "daily539Res": sorted_rows,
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

    print(f"同步完成，共取得 {len(sorted_rows)} 期官方資料")


if __name__ == "__main__":
    try:
        fetch_all()
    except Exception as exc:
        print(f"同步失敗：{exc}", file=sys.stderr)
        raise
