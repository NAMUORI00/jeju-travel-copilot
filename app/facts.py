"""모델에게 줄 사실과, 모델이 쓴 문장을 견줄 기준."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from . import rules
from .clock import to_min
from .models import Conditions
from .store import Store
from .wording import SETTING, WALKING, at, day_text, fee_text, hours_text, party, pick, polite, region_text, span, weather_text, why, why_not, won


@dataclass
class Facts:
    """모델에게 줄 글과, 그 글에서 뽑은 대조 기준."""

    lines: list[str] = field(default_factory=list)
    ids: set[str] = field(default_factory=set)
    topic: set[str] = field(default_factory=set)  # 이번 답이 다루는 곳. 이름 없이 '비가 와도 괜찮다'고 하면 이곳들을 두고 한 말로 본다
    left: set[str] = field(default_factory=set)  # 일정에서 뺀 곳. 빠졌다는 말이 아니면 이름을 꺼내지 않게 한다
    times: set[int] = field(default_factory=set)
    spans: set[int] = field(default_factory=set)
    money: set[int] = field(default_factory=set)
    settings: set[str] = field(default_factory=set)  # 일정에 든 곳의 실내외 구분. 일정을 설명할 때만 채운다
    hours: dict[str, set[int]] = field(default_factory=dict)  # 장소마다 자료에 적힌 시각. 문 여는 시각을 말할 때 견준다
    desk: dict[str, tuple[int, int]] = field(default_factory=dict)  # 장소마다 (입장 마감, 문 닫는 시각)
    fees: dict[str, tuple[int, int]] = field(default_factory=dict)  # 장소마다 (어른, 어린이) 요금
    near: dict[str, set[str]] = field(default_factory=dict)  # 장소마다 자기 소개에 나오는 이웃 장소
    visit: dict[str, set[int]] = field(default_factory=dict)  # 장소마다 들르는 시각(시작, 끝)
    around: set[int] = field(default_factory=set)  # 일정 전체의 시각(출발, 끝, 마감)
    day: date | None = None
    cond: Conditions | None = None
    plan: dict | None = None  # 답이 다루는 일정
    asked: bool = False  # 일정을 알리는 말이 아니라 물음에 대한 답인가
    away: set[str] = field(default_factory=set)  # 자료에 없는 유명한 곳 가운데 사실에도 나오지 않는 것의 정규식

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def finish(self, store: Store | None = None, day: date | None = None) -> "Facts":
        t, self.day = self.text, day
        if store and day:
            self.hours = {i: desk_times(store, i, day) for i in self.ids}
            for i in self.ids & store.places.keys():
                h = store.season(store.places[i], day)
                if h and h["last_entry"]:
                    self.desk[i] = to_min(h["last_entry"]), to_min(h["close"])
        self.times |= {v for x in rules.read_times(NOT_TIME.sub(" ", t)) for v in readings(x)}
        for i in self.ids & (store.places.keys() if store else set()):
            p = store.places[i]
            if p["fee"]["adult"] is not None:
                self.fees[i] = p["fee"]["adult"], p["fee"]["child"] or 0
            own = " ".join([*p["summary"].values(), *p["tip"].values(), *p["rain_note"].values(), *p["kids_note"].values(), *p["walking_note"].values()])
            self.near[i] = {m["id"] for m in store.find_names(own, every=True)} - {i}
        if store:
            self.away = {a["match"] for a in store.absent if not re.search(a["match"], t, re.I)}
        self.money |= set(read_money(t))
        self.spans |= set(read_spans(t))
        return self


NOT_TIME = re.compile(r"\d[\d,.]*\s*(?:km|m|킬로미터|미터|公里|米)\b", re.I)  # 거리는 시각이 아니다
FULL = ("no_room", "less_fit", "clash")  # 자리가 없어서 빠진 까닭. 굳이 먼저 말하지 않는다


def readings(x: dict) -> set[int]:
    """시각 하나가 뜻할 수 있는 분. 오전과 오후를 밝히지 않았으면 둘 다 본다."""
    h, m = x["h"], x["m"]
    if x["ap"] == "24":
        return {h * 60 + m}
    am, pm = (h % 12) * 60 + m, (h % 12 + 12) * 60 + m
    return {am} if x["ap"] == "am" else {pm} if x["ap"] == "pm" else {am, pm}


SPAN_RX = re.compile(
    rf"(?:(?P<h>{rules.KO_N})\s*시간(?:\s*(?P<half>반))?(?:\s*(?P<m>\d{{1,2}})\s*분)?|(?P<m2>\d{{1,3}})\s*분"
    rf"|(?P<eh>\d{{1,2}}|an?|one|two|three|four|five|six)\s*(?:-\s*)?hours?(?:\s*(?:and\s*)?(?P<em>\d{{1,2}})\s*min(?:ute)?s?)?|(?P<em2>\d{{1,3}})\s*(?:-\s*)?min(?:ute)?s?"
    rf"|(?P<zh>{rules.ZH_N})\s*个?(?P<zhalf>半)?小时(?:\s*(?P<zm>\d{{1,2}})\s*分钟?)?|(?P<zm2>\d{{1,3}})\s*分钟)",
    re.I,
)


def read_spans(text: str) -> list[int]:
    out = []
    clean = re.sub(r"\d{1,2}:\d{2}", " ", text)
    for m in SPAN_RX.finditer(clean):
        g = m.groupdict()
        if g["h"] or g["eh"] or g["zh"]:
            h = rules.num(g["h"] or g["eh"] or g["zh"])
            half = 30 if g["half"] or g["zhalf"] else 0
            out.append(h * 60 + half + int(g["m"] or g["em"] or g["zm"] or 0))
        else:
            # '오후 3시 20분'의 20분은 길이가 아니라 시각이다
            if re.search(r"(?:시|[点點])\s*$", clean[: m.start()]):
                continue
            out.append(int(g["m2"] or g["em2"] or g["zm2"]))
    return out


def read_money(text: str) -> list[int]:
    """글에 나온 금액. '1만 5천 원', '₩15,000', 'KRW 15,000', '15,000元'도 읽는다."""
    out = []
    for m in re.finditer(r"(?<![\d십백천,])(?P<one>만)\s*원|(?:₩|KRW\s*)(?P<a>\d[\d,]*)|(?P<man>\d+)\s*만\s*(?:(?P<chun>\d+)\s*천\s*)?(?:(?P<rest>\d{1,4})\s*)?원|(?P<k>\d+)\s*천\s*원|(?P<n>\d[\d,]*)\s*(?:원|won\b|韩元|元)", text, re.I):
        g = m.groupdict()
        if g["one"]:
            out.append(10000)
        elif g["man"]:
            out.append(int(g["man"]) * 10000 + int(g["chun"] or 0) * 1000 + int(g["rest"] or 0))
        elif g["k"]:
            out.append(int(g["k"]) * 1000)
        else:
            out.append(int((g["a"] or g["n"]).replace(",", "")))
    return out


def desk_times(store: Store, pid: str, day: date) -> set[int]:
    """이 장소의 자료에 적힌 시각(운영시간, 입장 마감, 요령에 나온 시각)."""
    n = store.node(pid)
    if pid in store.restaurants:
        text = " ".join([n["open"], n["close"], *(n["break"] or [])])
    else:
        text = " ".join([hours_text(store, n, day, "ko"), *n["tip"].values(), n["rain_note"]["ko"], n["kids_note"]["ko"], (n["kids_care"] or {}).get("ko", ""), n["closed_note"]["ko"], (n["status_note"] or {}).get("ko", ""), *(x["ko"] for x in store.notices(n, day))])
    return {t for x in rules.read_times(text) for t in readings(x)}


def place_line(store: Store, pid: str, day: date, lang: str) -> str:
    """장소 하나를 한 줄로."""
    if pid in store.restaurants:
        r = store.restaurants[pid]
        rest = f", {r['break'][0]}-{r['break'][1]}" if r["break"] else ""
        label = {"ko": ("음식점", "대표 메뉴", "브레이크 타임"), "en": ("restaurant", "main dish", "closed between"), "zh": ("餐厅", "招牌菜", "中间休息")}[lang]
        return f"{r[lang]} ({label[0]}): {label[1]} {r['menu'][lang]} {won(r['adult'], lang)}, {r['open']}-{r['close']}" + (f", {label[2]}{rest[1:]}" if rest else "")
    p = store.places[pid]
    name = p["name"][lang] if lang == "ko" else f"{p['name'][lang]} ({p['name']['ko']})"
    k = {
        "ko": ("그날 운영", "요금", "보통 머무는 시간", "비", "아이", "요령", "유모차로", "휴무", "걷기"),
        "en": ("open that day", "admission", "usual visit", "rain", "children", "tip", "stroller", "closed days", "walking"),
        "zh": ("当天开放", "门票", "一般游览", "雨天", "孩子", "提示", "婴儿车", "休息日", "步行"),
    }[lang]
    stroller = {"ok": ("다닐 수 있음", "fine", "可以"), "partial": ("일부 구간만 다닐 수 있음", "only in part", "部分路段可以"), "no": ("다니기 어려움", "not suitable", "不方便"), "unknown": ("다닐 수 있는지 확인되지 않음", "not confirmed", "未确认")}[p["stroller"]][["ko", "en", "zh"].index(lang)]
    parts = [
        f"{name}: {SETTING[p['setting']][lang]}", p["summary"][lang],
        f"{k[0]} {hours_text(store, p, day, lang)}", f"{k[1]} {fee_text(p, lang, day)}", f"{k[2]} {span(p['minutes'][1], lang)}",
        f"{k[3]}: {p['rain_note'][lang]}", f"{k[4]}: {p['kids_note'][lang]}" + (f" {p['kids_care'][lang]}" if p["kids_care"] else ""), f"{k[6]} {stroller}", f"{k[8]}: {WALKING[p['walking']][lang]}. {p['walking_note'][lang]}", f"{k[7]}: {p['closed_note'][lang]}", f"{k[5]}: {p['tip'][lang]}",
    ]
    parts += [p[key][lang] for key in ("caution", "status_note") if p[key]] + [x[lang] for x in store.notices(p, day)]
    return polite(" | ".join(parts))


def plan_regions(store: Store, cond: Conditions, plan: dict) -> list[str]:
    """이 일정이 도는 지역. 남은 관광지가 있는 지역을 들르는 차례로 적고, 셋이 넘으면 제주 전체로 본다."""
    seen = list(dict.fromkeys(store.region_of(s["id"]) for s in plan["stops"] if s["kind"] == "place" and s["status"] == "todo"))
    return [] if len(seen) > 2 else seen or cond.regions


def condition_line(store: Store, cond: Conditions, plan: dict, lang: str) -> str:
    start = f"{at(plan['start']['t'])} {store.name(plan['start']['id'], lang)}"
    w, region = weather_text(store, cond, lang), region_text(plan_regions(store, cond, plan), lang)
    base = {
        "ko": f"조건: {day_text(plan['day'], 'ko')}, {party(cond.adults, cond.children, 'ko')}, 지역 {region}, 날씨 {w}, {start} 출발",
        "en": f"Conditions: {day_text(plan['day'], 'en')}, {party(cond.adults, cond.children, 'en')}, area {region}, weather {w}, leaving {start}",
        "zh": f"条件：{day_text(plan['day'], 'zh')}，{party(cond.adults, cond.children, 'zh')}，区域{region}，天气{w}，{start}出发",
    }[lang]
    if cond.easy_walk:
        base += {"ko": ", 걷기 힘든 곳은 피함", "en": ", avoiding places that are hard to walk around", "zh": "，避开不好走的地方"}[lang]
    if cond.budget is not None:
        base += {"ko": f", 예산 {won(cond.budget, 'ko')}", "en": f", budget {won(cond.budget, 'en')}", "zh": f"，预算{won(cond.budget, 'zh')}"}[lang]
    return base


def end_line(store: Store, cond: Conditions, plan: dict, lang: str) -> str:
    fin, slack = plan["finish"], max(0, plan["totals"]["slack"])
    t, dl, sl = at(fin["t"]), at(plan["deadline"]), span(slack, lang)
    if fin["id"]:
        place, back = store.name(fin["id"], lang), fin["id"] == plan["start"]["id"]
        return {
            "ko": f"마침: {t}에 {place} 도착, {dl}까지 {sl} 남음",
            "en": f"End: {'back at' if back else 'arrive at'} {place} at {t}, {sl} before {dl}",
            "zh": f"结束：{t}{'回到' if back else '到达'}{place}，距离{dl}还有{sl}",
        }[lang]
    return {"ko": f"마침: 마지막 방문이 {t}에 끝남, {dl}까지 {sl} 남음", "en": f"End: the last visit finishes at {t}, {sl} before {dl}", "zh": f"结束：最后一站{t}结束，距离{dl}还有{sl}"}[lang]


def reasons_text(s: dict, lang: str) -> str:
    """고른 까닭. 가깝다는 것은 시간표에 보이므로 모델에게 주지 않는다."""
    return {"ko": ", ", "en": ", ", "zh": "，"}[lang].join(why(c, lang) for c in s["why"] if c != "near")


def cost_facts(plan: dict, lang: str) -> list[str]:
    """비용을 입장료와 식비로 나눠 적은 줄."""
    names = {"cost": ("비용 합계", "Total cost", "费用合计"), "tickets": ("입장료", "Tickets", "门票"), "meals": ("식비", "Meals", "餐费")}
    return [", ".join(f"{pick(names[k], lang)}: {won(plan['totals'][k], lang)}" for k in names)]


def stop_line(store: Store, s: dict, i: int, lang: str) -> str:
    reasons = reasons_text(s, lang)
    head = f"{i}. {at(s['start'])}-{at(s['end'])} {store.name(s['id'], lang)}"
    if s["kind"] == "meal":
        menu = store.restaurants[s["id"]]["menu"][lang]
        head += {"ko": f" ({'점심' if s['meal'] == 'lunch' else '저녁'} 식사, {menu})", "en": f" ({s['meal']}, {menu})", "zh": f"（{'午餐' if s['meal'] == 'lunch' else '晚餐'}，{menu}）"}[lang]
    else:
        p = store.places[s["id"]]
        head += {"ko": f" ({SETTING[p['setting']]['ko']})", "en": f" ({SETTING[p['setting']]['en']})", "zh": f"（{SETTING[p['setting']]['zh']}）"}[lang]
    return head + (f": {reasons}" if reasons else "")


def about_line(store: Store, cond: Conditions, s: dict, lang: str) -> str:
    """고른 장소가 어떤 곳인지. 아이나 비처럼 이번 조건과 맞닿은 설명을 덧붙인다."""
    p = store.places[s["id"]]
    line = {"ko": f"{p['name']['ko']} 설명: ", "en": f"About {p['name']['en']}: ", "zh": f"{p['name']['zh']}介绍："}[lang] + p["summary"][lang]
    # 이 여행자에게 맞는 점
    fits = [p["walking_note"][lang]] * cond.easy_walk + [p["kids_note"][lang]] * bool(cond.children and p["kids_fit"] >= 2) + [p["rain_note"][lang]] * (s["weather"]["rain"] >= store.rain_mm)
    return polite(line + ({"ko": " 맞는 점: ", "en": " Why it fits: ", "zh": "适合的理由："}[lang] + " ".join(fits) if fits else ""))  # 모델은 읽은 말투를 따라 쓰므로 존댓말로 준다


def left_out_line(store: Store, row: dict, lang: str) -> str:
    return {"ko": "뺀 곳", "en": "Left out", "zh": "未安排"}[lang] + f": {store.name(row['id'], lang)} - {why_not(row['code'], lang)}"


def plan_facts(store: Store, cond: Conditions, plan: dict, lang: str) -> Facts:
    f = Facts(cond=cond, plan=plan)
    f.lines.append(condition_line(store, cond, plan, lang))
    for i, s in enumerate(plan["stops"], 1):
        f.lines.append(stop_line(store, s, i, lang))
        f.ids.add(s["id"])
        f.visit[s["id"]] = {s["start"], s["end"]}
        if s["kind"] == "place":
            f.settings.add(store.places[s["id"]]["setting"])
            f.topic.add(s["id"])
    f.lines += [about_line(store, cond, s, lang) for s in plan["stops"] if s["kind"] == "place"][:4]
    f.around |= {plan["start"]["t"], plan["finish"]["t"], plan["deadline"], cond.now}
    f.lines += [end_line(store, cond, plan, lang), *cost_facts(plan, lang)]
    for row in [r for r in plan["excluded"] if r["code"] not in FULL][:2]:
        f.lines.append(left_out_line(store, row, lang))
        f.ids.add(row["id"])
        f.left.add(row["id"])
    f.spans |= {s["end"] - s["start"] for s in plan["stops"]} | {s["leg"]["min"] for s in plan["stops"]} | {plan["totals"]["travel"], plan["totals"]["slack"]}
    return f.finish(store, cond.day)


def _timely(tip: str, stop: dict) -> bool:
    """요령에 시각이 나오면 방문하는 시간과 맞는 것만 쓴다. 낮에 들르는데 야시장 요령을 말하지 않게 한다."""
    times = [x["h"] * 60 + x["m"] for x in rules.read_times(tip)]
    times = [t + 720 if t < 420 else t for t in times]
    return not times or any(stop["start"] - 45 <= t <= stop["end"] + 30 for t in times)


def tip_fits(store: Store, cond: Conditions, p: dict, stop: dict) -> bool:
    """이 방문에 들어맞는 요령인가. 자료에 조건(tip_if)이 적혀 있으면 그것으로, 없으면 글에 나온 시각으로 본다."""
    rule, begin = p.get("tip_if"), at(stop["start"])
    if not rule:
        return _timely(p["tip"]["ko"], stop)
    return (
        rule.get("from", "") <= begin < rule.get("before", "99")
        and stop["end"] - stop["start"] >= rule.get("minutes", 0)
        and (cond.children > 0 or not rule.get("children"))
        and (stop["weather"]["rain"] < store.rain_mm or not rule.get("dry"))
    )


def change_facts(store: Store, cond: Conditions, plan: dict, lang: str) -> Facts:
    """새로 넣은 곳에 대한 사실. 무엇이 바뀌었는지는 change_lines가 말한다."""
    f = Facts(cond=cond, plan=plan)
    f.lines.append(condition_line(store, cond, plan, lang))
    f.ids |= {s["id"] for s in plan["stops"]} | set(plan["diff"]["removed"])
    f.left |= set(plan["diff"]["removed"])
    f.visit = {s["id"]: {s["start"], s["end"]} for s in plan["stops"]}
    f.around |= {plan["start"]["t"], plan["finish"]["t"], plan["deadline"], cond.now}
    f.topic |= set(plan["diff"]["added"])
    for s in [s for s in plan["stops"] if s["id"] in plan["diff"]["added"]][:3]:
        reasons = reasons_text(s, lang)
        f.lines.append({"ko": "새로 넣은 곳", "en": "New stop", "zh": "新安排"}[lang] + f": {at(s['start'])}-{at(s['end'])} {store.name(s['id'], lang)}" + (f" ({reasons})" if reasons else ""))
        if s["kind"] == "place":
            f.lines.append(about_line(store, cond, s, lang))
        else:
            r = store.restaurants[s["id"]]
            f.lines.append({"ko": f"대표 메뉴: {r['menu']['ko']}", "en": f"Main dish: {r['menu']['en']}", "zh": f"主打菜：{r['menu']['zh']}"}[lang])
    return f.finish(store, cond.day)


def ask_facts(store: Store, cond: Conditions, plan: dict | None, ids: list[str], extra: list[str], lang: str) -> Facts:
    f = Facts(topic=set(ids), cond=cond, plan=plan, asked=True)
    for pid in ids:
        f.lines.append(place_line(store, pid, cond.day, lang))
        f.ids.add(pid)
    f.lines += extra
    if plan:
        f.lines.append({"ko": "지금 일정", "en": "Current itinerary", "zh": "当前行程"}[lang] + ":")
        for i, s in enumerate(plan["stops"], 1):
            f.lines.append(stop_line(store, s, i, lang))
            f.ids.add(s["id"])
            f.visit[s["id"]] = {s["start"], s["end"]}
        f.around |= {plan["start"]["t"], plan["finish"]["t"], plan["deadline"], cond.now}
        f.lines += [end_line(store, cond, plan, lang), *cost_facts(plan, lang)]
        f.lines.append({"ko": "이동 시간 합계", "en": "Total travel time", "zh": "车程合计"}[lang] + ": " + span(plan["totals"]["travel"], lang))
        f.spans |= {s["end"] - s["start"] for s in plan["stops"]} | {s["leg"]["min"] for s in plan["stops"]} | {plan["totals"]["slack"]}
        for row in plan["excluded"][:7]:
            f.ids.add(row["id"])
            f.left |= {row["id"]} - f.topic
            f.lines.append(left_out_line(store, row, lang))
    f.lines.append({"ko": "날씨", "en": "Weather", "zh": "天气"}[lang] + f": {weather_text(store, cond, lang)}")
    return f.finish(store, cond.day)
