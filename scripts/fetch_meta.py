"""
에스알커머스 메타 광고 데이터 수집기 (Meta Marketing API → data/*.json)

GitHub Actions가 매일 실행합니다. 로컬에서도 같은 환경변수로 실행할 수 있습니다.

환경변수
  META_ACCESS_TOKEN   시스템 사용자 토큰 (ads_read 권한) — 저장소 Secret
  META_AD_ACCOUNT_ID  광고계정 ID (숫자만, act_ 없이). 비우면 토큰으로 접근 가능한 첫 계정 사용
  FETCH_DAYS          다시 불러올 최근 일수 (기본 30, 첫 실행은 180 권장)
  META_API_VERSION    Graph API 버전 (기본 v23.0)

만드는 파일 (data/)
  daily.json        광고 단위 × 일자 성과
  age_gender.json   광고세트 × 일자 × 연령 × 성별
  placement.json    일자 × 플랫폼 × 노출 위치
  ads.json          광고(소재) 정보: 이름·상태·생성일·썸네일
  adsets.json       광고세트 정보: 최적화 목표·전환 이벤트·상태
  campaigns.json    캠페인 정보: 목표·상태
  meta.json         계정명·통화·갱신 시각
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

VERSION = os.environ.get("META_API_VERSION", "v23.0")
TOKEN = os.environ.get("META_ACCESS_TOKEN", "").strip()
ACCOUNT = os.environ.get("META_AD_ACCOUNT_ID", "").strip().removeprefix("act_")
DAYS = max(1, int(os.environ.get("FETCH_DAYS") or 30))
GRAPH = f"https://graph.facebook.com/{VERSION}"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
KST = ZoneInfo("Asia/Seoul")

# 액션 유형 우선순위 — 통합(omni) 값이 있으면 그것을, 없으면 픽셀 값을 씁니다.
ACTION_KEYS = {
    "purchases": ["omni_purchase", "offsite_conversion.fb_pixel_purchase", "purchase"],
    "add_to_cart": ["omni_add_to_cart", "offsite_conversion.fb_pixel_add_to_cart", "add_to_cart"],
    "view_content": ["omni_view_content", "offsite_conversion.fb_pixel_view_content", "view_content"],
    "checkout": ["omni_initiated_checkout", "offsite_conversion.fb_pixel_initiate_checkout", "initiate_checkout"],
    "lpv": ["omni_landing_page_view", "landing_page_view"],
    "video_3s": ["video_view"],
    "reactions": ["post_reaction"],
    "comments": ["comment"],
    "saves": ["onsite_conversion.post_save", "post_save"],
    "shares": ["post"],
}
VALUE_KEYS = {"revenue": ACTION_KEYS["purchases"], "atc_value": ACTION_KEYS["add_to_cart"]}

METRIC_FIELDS = ["impressions", "reach", "inline_link_clicks", "clicks", "spend",
                 "actions", "action_values", "video_thruplay_watched_actions"]


class TooBig(Exception):
    pass


def die(msg):
    print(f"::error::{msg}")
    sys.exit(1)


def get(url, params=None):
    """GET 요청. 호출 한도·서버 오류는 기다렸다가 재시도하고, 데이터 과다는 TooBig으로 알립니다."""
    if params is not None:
        url = url + "?" + urllib.parse.urlencode({**params, "access_token": TOKEN})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "ignore")
            try:
                err = json.loads(raw).get("error", {})
            except ValueError:
                err = {}
            code, sub, msg = err.get("code"), err.get("error_subcode"), err.get("message", raw[:200])
            print(f"  [Meta {e.code}] code={code} sub={sub} {msg}")
            if sub == 1487534 or "reduce the amount of data" in msg.lower():
                raise TooBig(msg)
            if code == 190:
                die("토큰이 만료됐거나 잘못됐습니다. Secret META_ACCESS_TOKEN을 다시 등록하세요.")
            if code in (10, 200, 294):
                die(f"권한이 없습니다: {msg} — 시스템 사용자에 광고계정을 할당하고 ads_read 권한으로 토큰을 만드세요.")
            if code in (1, 2, 4, 17, 32, 613, 80000, 80004) or e.code >= 500:
                if code == 1 and attempt >= 1:
                    raise TooBig(msg)
                wait = min(300, 60 * (attempt + 1))
                print(f"  호출 한도/일시 오류 → {wait}초 뒤 재시도")
                time.sleep(wait)
                continue
            die(f"Meta API 오류: {msg}")
        except urllib.error.URLError as e:
            time.sleep(20 * (attempt + 1))
            print(f"  네트워크 오류 {e.reason} → 재시도")
    die("재시도 한도를 넘었습니다.")


def get_all(url, params):
    page = get(url, params)
    rows = list(page.get("data", []))
    while page.get("paging", {}).get("next"):
        page = get(page["paging"]["next"])
        rows += page.get("data", [])
    return rows


def first_value(items, keys):
    if not items:
        return 0.0
    found = {a.get("action_type"): a.get("value") for a in items}
    for k in keys:
        if k in found:
            return float(found[k] or 0)
    return 0.0


def to_metrics(r, slim=False):
    acts, vals = r.get("actions"), r.get("action_values")
    m = {
        "spend": round(float(r.get("spend") or 0)),
        "impressions": int(r.get("impressions") or 0),
        "clicks": int(r.get("inline_link_clicks") or 0),   # 링크 클릭
        "purchases": first_value(acts, ACTION_KEYS["purchases"]),
        "revenue": round(first_value(vals, VALUE_KEYS["revenue"])),
    }
    if slim:
        return m
    m.update({
        "reach": int(r.get("reach") or 0),
        "all_clicks": int(r.get("clicks") or 0),
        "atc_value": round(first_value(vals, VALUE_KEYS["atc_value"])),
        "thruplay": first_value(r.get("video_thruplay_watched_actions"), ["video_view"]),
    })
    for k in ("add_to_cart", "view_content", "checkout", "lpv", "video_3s", "reactions", "comments", "saves", "shares"):
        m[k] = first_value(acts, ACTION_KEYS[k])
    return m


def date_chunks(since, until, size):
    s = since
    while s <= until:
        e = min(until, s + dt.timedelta(days=size - 1))
        yield s, e
        s = e + dt.timedelta(days=1)


def fetch_insights(s, e, level, fields, breakdowns=None):
    params = {"level": level, "fields": ",".join(fields), "time_increment": 1, "limit": 250,
              "time_range": json.dumps({"since": s.isoformat(), "until": e.isoformat()})}
    if breakdowns:
        params["breakdowns"] = breakdowns
    try:
        rows = get_all(f"{GRAPH}/act_{ACCOUNT}/insights", params)
    except TooBig:
        n = (e - s).days + 1
        if n == 1:
            die(f"{s} 하루치 요청도 거절됐습니다. 잠시 뒤 다시 실행하세요.")
        mid = s + dt.timedelta(days=n // 2 - 1)
        print(f"  요청이 커서 둘로 나눔: {s}~{mid}, {mid + dt.timedelta(days=1)}~{e}")
        return fetch_insights(s, mid, level, fields, breakdowns) + \
            fetch_insights(mid + dt.timedelta(days=1), e, level, fields, breakdowns)
    print(f"  {level} {breakdowns or ''} {s}~{e}: {len(rows)}행")
    return rows


def insights(since, until, level, fields, breakdowns=None, chunk=30):
    out = []
    for s, e in date_chunks(since, until, chunk):
        out += fetch_insights(s, e, level, fields, breakdowns)
    return out


def read(name, default):
    p = os.path.join(OUT, name)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return default


def write(name, obj):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def replace_window(old, new, since, until, sort_key):
    """다시 받은 기간은 통째로 교체합니다 (늦게 잡히는 전환을 반영하기 위해)."""
    a, b = since.isoformat(), until.isoformat()
    rows = [r for r in old if not (a <= r["date"] <= b)] + new
    return sorted(rows, key=sort_key)


def lookup(edge, ids, fields):
    """id 목록으로 캠페인·광고세트·광고 정보를 묶어서 조회."""
    found, ids, size = [], list(ids), 50
    i = 0
    while i < len(ids):
        part = ids[i:i + size]
        try:
            found += get_all(f"{GRAPH}/act_{ACCOUNT}/{edge}", {
                "fields": fields, "limit": size,
                "filtering": json.dumps([{"field": "id", "operator": "IN", "value": part}])})
            i += len(part)
        except TooBig:
            if size == 1:
                i += 1
                continue
            size = max(1, size // 5)
    return found


def thumbnail(creative, image_map):
    spec = creative.get("object_story_spec") or {}
    link = spec.get("link_data") or {}
    for h in [creative.get("image_hash"), link.get("image_hash")]:
        if h and image_map.get(h):
            return image_map[h]
    return (creative.get("image_url") or link.get("picture")
            or (spec.get("video_data") or {}).get("image_url")
            or creative.get("thumbnail_url"))


def main():
    global ACCOUNT
    if not TOKEN:
        die("META_ACCESS_TOKEN이 없습니다. Settings › Secrets and variables › Actions에 등록하세요.")
    if not ACCOUNT:
        accounts = get_all(f"{GRAPH}/me/adaccounts", {"fields": "account_id,name,account_status", "limit": 100})
        for a in accounts:
            print(f"  접근 가능 계정: {a.get('name')} ({a.get('account_id')})")
        live = [a for a in accounts if a.get("account_status") == 1] or accounts
        if not live:
            die("이 토큰으로 볼 수 있는 광고계정이 없습니다.")
        ACCOUNT = str(live[0]["account_id"])
        print(f"광고계정 자동 선택: {live[0].get('name')} ({ACCOUNT})")
    os.makedirs(OUT, exist_ok=True)
    if read("meta.json", {}).get("sample"):
        print("샘플 데이터를 지우고 실제 데이터로 새로 채웁니다.")
        for f in ("daily.json", "age_gender.json", "placement.json", "ads.json", "adsets.json", "campaigns.json"):
            p = os.path.join(OUT, f)
            if os.path.exists(p):
                os.remove(p)

    acct = get(f"{GRAPH}/act_{ACCOUNT}", {"fields": "name,currency,timezone_name"})
    today = dt.datetime.now(ZoneInfo(acct.get("timezone_name") or "Asia/Seoul")).date()
    since, until = today - dt.timedelta(days=DAYS - 1), today
    print(f"{acct.get('name')} ({ACCOUNT}) · {since} ~ {until}")

    # 1) 광고 × 일자
    ids = ["campaign_id", "campaign_name", "adset_id", "adset_name", "ad_id", "ad_name"]
    rows = []
    for r in insights(since, until, "ad", ids + METRIC_FIELDS, chunk=14):
        rows.append({"date": r["date_start"], "campaign_id": r.get("campaign_id"), "campaign": r.get("campaign_name", ""),
                     "adset_id": r.get("adset_id"), "adset": r.get("adset_name", ""),
                     "ad_id": r.get("ad_id"), "ad": r.get("ad_name", ""), **to_metrics(r)})
    daily = replace_window(read("daily.json", []), rows, since, until, lambda x: (x["date"], x["ad_id"] or ""))
    write("daily.json", daily)

    # 2) 광고세트 × 연령 × 성별 (제품별로 거를 수 있게 광고세트 단위)
    rows = []
    for r in insights(since, until, "adset", ["adset_id"] + METRIC_FIELDS, "age,gender"):
        m = to_metrics(r, slim=True)
        if m["spend"] or m["impressions"]:
            rows.append({"date": r["date_start"], "adset_id": r.get("adset_id"),
                         "age": r.get("age"), "gender": r.get("gender"), **m})
    write("age_gender.json", replace_window(read("age_gender.json", []), rows, since, until,
                                            lambda x: (x["date"], x["adset_id"] or "", x["age"] or "", x["gender"] or "")))

    # 3) 노출 위치 (계정 단위)
    rows = []
    for r in insights(since, until, "account", METRIC_FIELDS, "publisher_platform,platform_position"):
        m = to_metrics(r, slim=True)
        if m["spend"] or m["impressions"]:
            rows.append({"date": r["date_start"], "platform": r.get("publisher_platform"),
                         "position": r.get("platform_position"), **m})
    write("placement.json", replace_window(read("placement.json", []), rows, since, until,
                                           lambda x: (x["date"], x["platform"] or "", x["position"] or "")))

    # 4) 캠페인·광고세트·광고 정보
    campaigns = read("campaigns.json", {})
    for c in lookup("campaigns", {r["campaign_id"] for r in daily if r.get("campaign_id")},
                    "id,name,objective,effective_status"):
        campaigns[c["id"]] = {"name": c.get("name"), "objective": c.get("objective"), "status": c.get("effective_status")}
    write("campaigns.json", campaigns)

    adsets = read("adsets.json", {})
    for a in lookup("adsets", {r["adset_id"] for r in daily if r.get("adset_id")},
                    "id,name,campaign_id,optimization_goal,promoted_object,effective_status"):
        adsets[a["id"]] = {"name": a.get("name"), "campaign_id": a.get("campaign_id"),
                           "goal": a.get("optimization_goal"),
                           "event": (a.get("promoted_object") or {}).get("custom_event_type"),
                           "status": a.get("effective_status")}
    write("adsets.json", adsets)

    ads = read("ads.json", {})
    recent = {r["ad_id"] for r in rows_in(daily, since) if r.get("ad_id")} | (
        {r["ad_id"] for r in daily if r.get("ad_id")} - set(ads))
    listed = lookup("ads", recent, "id,name,effective_status,created_time,"
                    "creative.thumbnail_width(600).thumbnail_height(600)"
                    "{thumbnail_url,image_url,image_hash,video_id,object_story_spec}")
    hashes = set()
    for a in listed:
        c = a.get("creative") or {}
        hashes |= {h for h in [c.get("image_hash"), ((c.get("object_story_spec") or {}).get("link_data") or {}).get("image_hash")] if h}
    image_map = {}
    hashes = sorted(hashes)
    for i in range(0, len(hashes), 25):
        try:
            for img in get_all(f"{GRAPH}/act_{ACCOUNT}/adimages", {"hashes": json.dumps(hashes[i:i + 25]), "fields": "hash,url"}):
                image_map[img.get("hash")] = img.get("url")
        except TooBig:
            pass
    for a in listed:
        c = a.get("creative") or {}
        ads[a["id"]] = {"name": a.get("name"), "status": a.get("effective_status"),
                        "created": (a.get("created_time") or "")[:10],
                        "video": bool(c.get("video_id") or (c.get("object_story_spec") or {}).get("video_data")),
                        "thumb": thumbnail(c, image_map)}
    write("ads.json", ads)

    write("meta.json", {"account_id": ACCOUNT, "account_name": acct.get("name"), "currency": acct.get("currency"),
                        "updated_at": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
                        "first_date": daily[0]["date"] if daily else None,
                        "last_date": daily[-1]["date"] if daily else None, "sample": False})
    print(f"완료 — 일별 {len(daily)}행, 소재 {len(ads)}개")


def rows_in(rows, since):
    s = since.isoformat()
    return [r for r in rows if r["date"] >= s]


if __name__ == "__main__":
    main()
