#!/usr/bin/env python3
"""刪除 index.html 中已過期的內容。

有兩種內容會被刪除（時間都以台灣時間為準）：

1. 月份區塊（該月公告 + 聖工安排表圖片）
   從「下個月的最後一天」起刪除。
   例：十一月份區塊 → 12/31 起刪除；十二月份區塊 → 隔年 1/31 起刪除。

2. 「報名與招生」區塊裡的報名型公告
   報名截止日（data-until）過後 7 天刪除。截止日之後到刪除之前，網頁會把它移到「過期的公告」。
   例：截止日 2027-01-08 → 2027-01-15 起刪除。
   如果「報名與招生」區塊裡一則都不剩，整個區塊（含標題）一起刪除。

網頁會將尚未刪除的過期公告收在頁面底部，這個程式的作用是把內容真的從檔案中移除。

用法：
  python3 prune_months.py                       # 處理目前資料夾的 index.html
  python3 prune_months.py index.html --dry-run  # 只顯示會刪除什麼，不修改檔案
  python3 prune_months.py index.html --today 2027-01-15   # 模擬指定日期（測試用）
"""
import argparse
import calendar
import re
import sys
from datetime import date, datetime, timedelta, timezone

# 台灣沒有日光節約時間，直接用 UTC+8
TAIPEI = timezone(timedelta(hours=8))

# 報名型公告在截止日過後，再保留幾天才刪除
SIGNUP_GRACE_DAYS = 7

# 一個月份區塊：<section class="month" data-month="YYYY-MM"> ... </section>
# （區塊裡面不可以再包含其他 <section>）
SECTION = re.compile(
    r'[ \t]*<section class="month" data-month="(\d{4})-(\d{2})">.*?</section>[ \t]*\n?',
    re.DOTALL,
)
# 一則報名型公告：<article class="notice signup" data-until="YYYY-MM-DD"> ... </article>
# （裡面不可以再包含其他 <article>）
SIGNUP_ITEM = re.compile(
    r'[ \t]*<article class="notice signup" data-until="(\d{4})-(\d{2})-(\d{2})">.*?</article>[ \t]*\n?',
    re.DOTALL,
)
# 整個「報名與招生」區塊
SIGNUP_SECTION = re.compile(
    r'[ \t]*<section class="signup-section">.*?</section>[ \t]*\n?',
    re.DOTALL,
)
# 頁首的「最後更新　2026.10.24 18:25」（中間是全形空白）
STAMP = re.compile(r"(最後更新\u3000)\d{4}\.\d{2}\.\d{2} \d{2}:\d{2}")


def removal_date(year: int, month: int) -> date:
    """月份區塊開始刪除的日期 = 下個月的最後一天。"""
    ny, nm = (year + 1, 1) if month == 12 else (year, month + 1)
    return date(ny, nm, calendar.monthrange(ny, nm)[1])


def prune(html: str, today: date):
    """回傳 (刪除後的 html, 被刪除的項目清單)。"""
    removed = []

    def repl_month(m):
        year, month = int(m.group(1)), int(m.group(2))
        if today >= removal_date(year, month):
            removed.append(f"月份 {year}-{month:02d}")
            return ""
        return m.group(0)

    def repl_signup(m):
        until = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if today >= until + timedelta(days=SIGNUP_GRACE_DAYS):
            removed.append(f"報名公告（截止 {until.isoformat()}）")
            return ""
        return m.group(0)

    new_html = SECTION.sub(repl_month, html)
    new_html = SIGNUP_ITEM.sub(repl_signup, new_html)

    # 「報名與招生」區塊裡已經沒有任何公告 → 整個區塊一起刪除
    def repl_empty_section(m):
        if "<article" in m.group(0):
            return m.group(0)
        removed.append("「報名與招生」區塊（已無公告）")
        return ""

    new_html = SIGNUP_SECTION.sub(repl_empty_section, new_html)

    if removed:
        # 清掉刪除後留下的多餘空行
        new_html = re.sub(r"\n{3,}", "\n\n", new_html)
    return new_html, removed


def main() -> int:
    ap = argparse.ArgumentParser(description="刪除 index.html 中已過期的內容")
    ap.add_argument("file", nargs="?", default="index.html")
    ap.add_argument("--today", help="模擬今天的日期 YYYY-MM-DD（測試用）")
    ap.add_argument("--dry-run", action="store_true", help="只顯示結果，不修改檔案")
    args = ap.parse_args()

    now = datetime.now(TAIPEI)
    today = date.fromisoformat(args.today) if args.today else now.date()

    with open(args.file, encoding="utf-8") as f:
        html = f.read()

    new_html, removed = prune(html, today)
    if not removed:
        print(f"{today}：沒有需要刪除的內容。")
        return 0

    print(f"{today}：刪除 " + "、".join(removed))
    if args.dry_run:
        return 0

    # 同步更新頁首的「最後更新」時間
    stamp = now.strftime("%Y.%m.%d %H:%M")
    new_html = STAMP.sub(lambda m: m.group(1) + stamp, new_html)

    with open(args.file, "w", encoding="utf-8") as f:
        f.write(new_html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
