import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# ===== 1. TQL 服务器与频道配置 =====
SERVER_ID = "1004255036450291773"
TEST_CHANNEL_ID = "1585464886186741830"  # #forever-自动化测试（仅 Admin 可见）

# 团长与副团长（可按需互换）
LEADER_ID = "635348092580790292"          # 大饼无有不允
CO_LEADERS = ["409595055968354314"]       # Five

# Raid-Helper 模板 ID：
# "wowforever"  = WoW: Forever (R)（按职责：Tank / Melee / Ranged / Healer）
# "wowforever2" = WoW: Forever (C)（按职业）
TEMPLATE_ID = "wowforever"

# 服务器时区（美中时间，自动适配冬令时 CST / 夏令时 CDT）
SERVER_TZ = ZoneInfo("America/Chicago")

# ===== 2. 每周固定活动配置（weekday: 0=周一 ... 2=周三, 4=周五, 5=周六, 6=周日）=====
RAIDS = [
    {
        "key": "onyxia_40",
        "prod_channel_id": "1580438926420611216",  # #forever-40黑龙
        "title": "Forever 40人黑龙报名",
        "description": "40人黑龙每周例行团，请提前报名并备注可切天赋。",
        "weekday": 2,   # 周三（如平时是周五可改为 4）
        "hour": 20,
        "minute": 0,
        "duration_minutes": 180,
    },
    {
        "key": "hyjal_20",
        "prod_channel_id": "1564821636241170553",  # #forever-20海山
        "title": "Forever 20人海山报名",
        "description": "20人海山每周例行团，请周三晚排班前完成报名，如本周缺席请及时更新状态。",
        "weekday": 4,   # 周五
        "hour": 20,
        "minute": 0,
        "duration_minutes": 180,
    },
    {
        "key": "barrow_10",
        "prod_channel_id": "1578765149945335919",  # #forever-10深穴
        "title": "Forever 10人深穴报名",
        "description": "10人深穴每周例行团，请提前报名。",
        "weekday": 5,   # 周六
        "hour": 20,
        "minute": 0,
        "duration_minutes": 180,
    },
]


def next_raid_datetime(now: datetime, target_weekday: int, hour: int, minute: int) -> datetime:
    """计算下一次目标星期几的服务器时间（周六晚运行会精确落在下周三/五/六）。"""
    days_ahead = (target_weekday - now.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    target_date = (now + timedelta(days=days_ahead)).date()
    return datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        hour,
        minute,
        tzinfo=SERVER_TZ,
    )


def create_event(api_key: str, channel_id: str, payload: dict) -> dict:
    url = f"https://raid-helper.xyz/api/v4/servers/{SERVER_ID}/channels/{channel_id}/event"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": api_key,
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "Forever-Weekly-Signup/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {"status": resp.status}
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        print(f"[ERROR] HTTP {e.code} calling {url}\nResponse: {err_body}", file=sys.stderr)
        raise


def main() -> None:
    api_key = os.environ.get("RH_API_KEY", "").strip()
    target_mode = os.environ.get("TARGET_MODE", "test").strip().lower()
    dry_run = os.environ.get("DRY_RUN", "true").strip().lower() == "true"
    raid_filter = os.environ.get("RAID_FILTER", "all").strip().lower()

    if not dry_run and not api_key:
        print("[ERROR] Missing RH_API_KEY secret.", file=sys.stderr)
        sys.exit(1)

    now = datetime.now(SERVER_TZ)
    print(f"Current server time (America/Chicago): {now.isoformat()}")
    print(f"Mode: target_mode={target_mode}, dry_run={dry_run}, raid_filter={raid_filter}\n")

    selected = [r for r in RAIDS if raid_filter == "all" or r["key"] == raid_filter]
    if not selected:
        print(f"[ERROR] Unknown RAID_FILTER: {raid_filter}", file=sys.stderr)
        sys.exit(1)

    for raid in selected:
        start_dt = next_raid_datetime(now, raid["weekday"], raid["hour"], raid["minute"])
        unix_ts = str(int(start_dt.timestamp()))

        channel_id = TEST_CHANNEL_ID if target_mode == "test" else raid["prod_channel_id"]
        title = f"[测试] {raid['title']}" if target_mode == "test" else raid["title"]

        payload = {
            "leaderId": LEADER_ID,
            "coLeaders": CO_LEADERS,
            "templateId": TEMPLATE_ID,
            "date": unix_ts,
            "time": unix_ts,
            "title": title,
            "description": raid["description"],
            "advancedSettings": {
                "duration": raid["duration_minutes"],
                "show_countdown": True,
                "notes_enabled": True,
            },
        }

        print(f"=== {raid['key']} ===")
        print(f"Target Channel: {channel_id} ({'TEST' if target_mode == 'test' else 'PROD'})")
        print(f"Scheduled Start: {start_dt.strftime('%Y-%m-%d %H:%M %Z')} (unix={unix_ts})")
        print(f"Payload:\n{json.dumps(payload, ensure_ascii=False, indent=2)}")

        if dry_run:
            print("-> DRY RUN: skipped API call.\n")
            continue

        result = create_event(api_key, channel_id, payload)
        print(f"-> CREATED! Response: {json.dumps(result, ensure_ascii=False)}\n")


if __name__ == "__main__":
    main()
