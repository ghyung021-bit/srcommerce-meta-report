"""
샘플 데이터 생성기 — API 연결 전에 화면을 미리 보기 위한 가짜 데이터입니다.
실제 수집(fetch_meta.py)이 처음 돌면 meta.json의 sample 표시를 보고 샘플을 지웁니다.
"""
import datetime as dt
import json
import os
import random

random.seed(7)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
os.makedirs(OUT, exist_ok=True)
START, END = dt.date(2026, 9, 1), dt.date(2026, 12, 13)

CAMPAIGNS = {
    "c1": ("발열조끼_전환_ASC", "OUTCOME_SALES"),
    "c2": ("발열조끼_전환_리타겟팅", "OUTCOME_SALES"),
    "c3": ("블랙프라이데이_발열조끼_전환", "OUTCOME_SALES"),
    "c4": ("발열조끼_트래픽", "OUTCOME_TRAFFIC"),
}
ADSETS = {  # id: (campaign, name, goal, event, 예산 비중, ROAS 성향)
    "s1": ("c1", "#링크_보나쉬 발열조끼", "OFFSITE_CONVERSIONS", "PURCHASE", 0.50, 5.2),
    "s2": ("c1", "#링크_보나쉬 발열장갑", "OFFSITE_CONVERSIONS", "PURCHASE", 0.12, 3.6),
    "s3": ("c2", "#링크_보나쉬 발열조끼_리타겟", "OFFSITE_CONVERSIONS", "PURCHASE", 0.13, 8.0),
    "s4": ("c3", "#링크_보나쉬 발열조끼_BF", "OFFSITE_CONVERSIONS", "PURCHASE", 0.0, 6.0),
    "s5": ("c4", "#링크_보나쉬 발열조끼_트래픽", "LANDING_PAGE_VIEWS", None, 0.13, 0.9),
    "s6": ("c1", "#링크_보나쉬 발열조끼_장바구니", "OFFSITE_CONVERSIONS", "ADD_TO_CART", 0.12, 2.8),
}
ADS = {  # id: (adset, name, video, 시작일, 성과 계수)
    "a1": ("s1", "영상1_10초발열", True, "2026-09-01", 1.25),
    "a2": ("s1", "영상2_물세탁", True, "2026-09-01", 1.0),
    "a3": ("s1", "영상3_배터리", True, "2026-11-10", 0.8),
    "a4": ("s2", "이미지1_장갑", False, "2026-09-15", 1.0),
    "a5": ("s3", "배너1_리타겟", False, "2026-10-01", 1.1),
    "a6": ("s3", "배너2_리타겟", False, "2026-10-01", 0.9),
    "a7": ("s4", "영상4_BF특가", True, "2026-11-20", 1.0),
    "a8": ("s5", "이미지2_트래픽", False, "2026-09-01", 1.0),
    "a9": ("s6", "이미지3_장바구니", False, "2026-10-10", 1.0),
}
PRICE = 59000


def budget(d):
    base = 100000 if d < dt.date(2026, 10, 1) else 150000
    if d >= dt.date(2026, 11, 15):
        base = 250000
    return base * (1.25 if d.weekday() >= 5 else 1.0)


def season(d):
    """추워질수록 수요 증가, 증액 직후 효율 하락."""
    t = (d - START).days / (END - START).days
    s = 0.75 + 0.6 * t
    if d >= dt.date(2026, 11, 15):
        s *= 0.68
    if dt.date(2026, 11, 19) <= d <= dt.date(2026, 11, 25):
        s *= 1.35
    return s


daily = []
d = START
while d <= END:
    live = {k: v for k, v in ADS.items() if v[3] <= d.isoformat()}
    for sid, (cid, sname, goal, ev, share, roas) in ADSETS.items():
        if sid == "s4":
            share = 0.18 if dt.date(2026, 11, 20) <= d <= dt.date(2026, 11, 30) else 0
        if not share:
            continue
        ads = [(k, v) for k, v in live.items() if v[0] == sid]
        if not ads:
            continue
        weight = sum(v[4] for _, v in ads)
        for aid, (_, aname, video, start, power) in ads:
            fatigue = 1.0
            if aid == "a1" and d >= dt.date(2026, 12, 8):
                fatigue = 0.55  # 피로도 예시
            spend = budget(d) * share * power / weight * random.uniform(0.85, 1.15)
            cpm = random.uniform(6500, 9500) * (1.15 if d >= dt.date(2026, 11, 15) else 1)
            imp = int(spend / cpm * 1000)
            ctr = random.uniform(0.012, 0.022) * power * fatigue * (1.8 if sid == "s3" else 1)
            clicks = int(imp * ctr)
            lpv = int(clicks * random.uniform(0.7, 0.85))
            vc = int(lpv * random.uniform(0.85, 1.0))
            rev_target = spend * roas * season(d) * power * fatigue * random.uniform(0.5, 1.5)
            pur = max(0, round(rev_target / PRICE))
            atc = int(pur * random.uniform(2.5, 4) + vc * 0.03)
            co = int((atc + pur) / 2)
            v3 = int(imp * random.uniform(0.22, 0.35)) if video else 0
            daily.append({
                "date": d.isoformat(), "campaign_id": cid, "campaign": CAMPAIGNS[cid][0],
                "adset_id": sid, "adset": sname, "ad_id": aid, "ad": aname,
                "spend": round(spend), "impressions": imp, "clicks": clicks, "purchases": float(pur),
                "revenue": int(pur * PRICE * random.choice([1, 1, 1, 1.2])), "reach": int(imp * 0.8),
                "all_clicks": int(clicks * 1.6), "atc_value": atc * PRICE, "thruplay": int(v3 * 0.3),
                "add_to_cart": float(atc), "view_content": float(vc), "checkout": float(co), "lpv": float(lpv),
                "video_3s": float(v3), "reactions": float(int(imp * 0.002)), "comments": float(int(imp * 0.0003)),
                "saves": float(int(imp * 0.0002)), "shares": float(int(imp * 0.0002)),
            })
    d += dt.timedelta(days=1)

# 연령×성별 / 노출 위치 — 광고세트 일별 합계를 비율로 나눔
AGES = {"18-24": 0.05, "25-34": 0.17, "35-44": 0.30, "45-54": 0.28, "55-64": 0.15, "65+": 0.05}
AGE_ROAS = {"18-24": 0.4, "25-34": 0.8, "35-44": 1.1, "45-54": 1.25, "55-64": 1.0, "65+": 0.6}
GEN = {"female": 0.62, "male": 0.38}
PLACES = {("instagram", "feed"): (0.3, 1.2), ("instagram", "instagram_reels"): (0.25, 0.9),
          ("instagram", "instagram_stories"): (0.12, 0.8), ("facebook", "feed"): (0.18, 1.1),
          ("facebook", "facebook_reels"): (0.07, 0.7), ("audience_network", "classic"): (0.04, 0.2),
          ("messenger", "messenger_inbox"): (0.04, 0.3)}

agg = {}
for r in daily:
    k = (r["date"], r["adset_id"])
    a = agg.setdefault(k, {"spend": 0, "impressions": 0, "clicks": 0, "purchases": 0, "revenue": 0})
    for m in a:
        a[m] += r[m]
age_gender, day_tot = [], {}
for (date, sid), a in agg.items():
    for age, ap in AGES.items():
        for g, gp in GEN.items():
            p = ap * gp
            f = AGE_ROAS[age] * (1.1 if g == "female" else 0.85)
            age_gender.append({"date": date, "adset_id": sid, "age": age, "gender": g,
                               "spend": round(a["spend"] * p), "impressions": round(a["impressions"] * p),
                               "clicks": round(a["clicks"] * p * f ** 0.5), "purchases": round(a["purchases"] * p * f, 2),
                               "revenue": round(a["revenue"] * p * f)})
    t = day_tot.setdefault(date, {"spend": 0, "impressions": 0, "clicks": 0, "purchases": 0, "revenue": 0})
    for m in t:
        t[m] += a[m]
placement = []
for date, t in day_tot.items():
    for (pf, pos), (p, f) in PLACES.items():
        placement.append({"date": date, "platform": pf, "position": pos, "spend": round(t["spend"] * p),
                          "impressions": round(t["impressions"] * p * (1.6 if pf == "audience_network" else 1)),
                          "clicks": round(t["clicks"] * p * f ** 0.5), "purchases": round(t["purchases"] * p * f, 2),
                          "revenue": round(t["revenue"] * p * f)})


def svg_thumb(label, hue):
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'>"
           f"<rect width='300' height='300' fill='hsl({hue},45%,88%)'/>"
           f"<text x='150' y='160' font-size='22' text-anchor='middle' fill='hsl({hue},40%,30%)' "
           f"font-family='sans-serif'>{label}</text></svg>")
    import urllib.parse
    return "data:image/svg+xml;charset=utf-8," + urllib.parse.quote(svg)


ads_info = {}
for i, (aid, (sid, name, video, start, _)) in enumerate(ADS.items()):
    status = "PAUSED" if aid in ("a7", "a8") else "ACTIVE"
    ads_info[aid] = {"name": name, "status": status, "created": start, "video": video,
                     "thumb": svg_thumb(("▶ " if video else "") + name.split("_")[0], (i * 47) % 360)}

files = {
    "daily.json": daily, "age_gender.json": age_gender, "placement.json": placement, "ads.json": ads_info,
    "adsets.json": {k: {"name": v[1], "campaign_id": v[0], "goal": v[2], "event": v[3], "status": "ACTIVE"}
                    for k, v in ADSETS.items()},
    "campaigns.json": {k: {"name": v[0], "objective": v[1], "status": "ACTIVE"} for k, v in CAMPAIGNS.items()},
    "meta.json": {"account_id": "000000000000000", "account_name": "에스알커머스 (샘플)", "currency": "KRW",
                  "updated_at": "샘플 데이터", "first_date": START.isoformat(), "last_date": END.isoformat(),
                  "sample": True},
}
for name, obj in files.items():
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
print(f"샘플 생성: 일별 {len(daily)}행")
