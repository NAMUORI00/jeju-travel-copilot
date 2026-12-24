"""새 일정을 소개하는 문장. 무엇을 기준으로 짰고 언제 끝나는지, 무엇을 챙겨야 하는지처럼 틀리면 안 되는 말을 프로그램이 쓴다."""

from __future__ import annotations

from .clock import hhmm
from .facts import FULL, plan_regions, tip_fits
from .models import Conditions
from .sky import mood
from .store import Store
from .wording import INTEREST, MEAL, at, day_text, josa, left_out, listing, party, pick, region_text, span, won


def _new(s: dict) -> bool:
    """이번에 새로 들어온 방문인가. 앞 일정과 견주지 않은 일정이면 모두 새것으로 본다."""
    return (s.get("change") or {"kind": "new"})["kind"] == "new"


# 첫머리 ----------------------------------------------------------------------


def headline(store: Store, cond: Conditions, plan: dict, lang: str, dated: bool = True) -> list[str]:
    """일정의 첫머리. 무엇을 기준으로 짰고 언제 끝나는지. 오늘이 아니면 날짜부터 밝힌다(dated가 거짓이면 앞에서 이미 말했다)."""
    out = [_basis(store, cond, plan, lang)]
    if dated and cond.day != cond.today:
        d, t = day_text(plan["day"], lang), out[0]
        en = f"On {d}, this plan{t[9:]}" if t.startswith("This plan") else f"This is for {d}. {t}"
        out = [pick((f"{d}에 {t}", en, f"{d}，{t}"), lang)]
    places = [store.places[s["id"]] for s in plan["stops"] if s["kind"] == "place" and s["status"] == "todo"]
    if cond.easy_walk and places and all(p["walking"] == "easy" for p in places):
        out.append(pick(("걷기 힘든 곳은 뺐습니다.", "Places that are hard to walk around are left out.", "不好走的地方没有安排。"), lang))
    if plan["start"].get("since") is not None:
        t = at(plan["start"]["t"])
        out.append(pick((f"첫 장소 시간에 맞춰 {t}에 나서면 됩니다.", f"Leave at {t} to match the first stop.", f"按第一站的时间，{t}出发即可。"), lang))
    return [*out, finish_line(store, plan, lang)]


def _basis(store: Store, cond: Conditions, plan: dict, lang: str) -> str:
    """무엇을 기준으로 골랐는지. 이미 다녀온 곳은 세지 않는다."""
    todo = [s for s in plan["stops"] if s["status"] == "todo"]
    places = [(s, store.places[s["id"]]) for s in todo if s["kind"] == "place"]
    region, n = region_text(plan_regions(store, cond, plan), lang), len(places)
    wet = [s for s in todo if s["weather"]["rain"] >= store.rain_mm]
    soaked = [p for s, p in places if s in wet and p["rain"] == "bad"]  # 비를 맞지만 부탁이라 넣은 곳
    sheltered = [p for s, p in places if s in wet and p["rain"] != "bad"]
    dry_first = len(wet) < len(todo) and any(p["setting"] == "outdoor" and s["end"] <= wet[0]["start"] for s, p in places if wet) and all(p["setting"] == "indoor" or p["rain"] == "fine" for s, p in places if s in wet)
    want = [t for t in cond.interests if t not in ("kids", "food")]
    likes = [pick(INTEREST[t], lang) for t in want if any(t in p["interests"] for _, p in places)][:3]
    met = sum(bool({*want} & {*p["interests"]}) for _, p in places)
    taste = listing(likes, lang)
    eat = " and ".join(pick(MEAL[s["meal"]], "en") for s in todo if s["meal"]) if lang == "en" else pick(("과 ", "", "和"), lang).join(pick(MEAL[s["meal"]], lang) for s in todo if s["meal"])
    see, sights = f"관광지 {n}곳을 둘러보" + (f"고 {eat}을 먹" if eat else ""), f"{n} sight{'s' if n > 1 else ''}"  # 끼니는 관광지 수에 들지 않으니 따로 말한다
    lunch_en, lunch_zh = f", with {eat} on the way" * bool(eat), f"，另安排{eat}" * bool(eat)
    if not todo:
        return pick(("남은 시간에 더 들를 만한 곳이 없습니다.", "Nothing more fits into the time left.", "剩下的时间没有更多可以安排的地方。"), lang)
    if not n:
        row = ("시간이 짧아 식사만 넣었습니다.", "There is only time for a meal.", "时间较短，只安排了用餐。")
    elif len(wet) == len(todo) and all(p["setting"] == "indoor" for _, p in places):
        row = (f"비가 와도 볼 수 있는 실내 관광지를 중심으로 {region} 일정을 구성했습니다.", f"Because of the rain, this plan for {region} is built around indoor places.", f"考虑到下雨，{region}行程以室内景点为主。")
    elif dry_first:
        row = (f"비가 오기 전에 야외를 먼저 보고 비가 오면 실내로 들어가도록 {region} 일정을 구성했습니다.", f"This plan for {region} puts the outdoor stops before the rain and moves indoors once it starts.", f"{region}行程先安排户外，下雨后转到室内。")
    elif sheltered and not soaked and len(wet) < len(todo):
        row = (f"비가 오는 시간에는 비가 와도 볼 수 있는 곳을 넣어 {region} 일정을 구성했습니다.", f"This plan for {region} keeps the hours of rain for places you can still enjoy when it is wet.", f"{region}行程在下雨的时段安排了雨天也能参观的地方。")
    elif sheltered and len(sheltered) >= len(soaked):
        row = (f"비가 와도 볼 수 있는 곳을 중심으로 {region} 일정을 구성했습니다.", f"Because of the rain, this plan for {region} is built around places you can still enjoy when it is wet.", f"考虑到下雨，{region}行程以雨天也能参观的地方为主。")
    elif mood(store, cond) == "wind" and not any(p["wind_sensitive"] for _, p in places):
        row = (f"바람이 강해 바닷가와 배편을 피해서 {region} 일정을 구성했습니다.", f"The wind is strong, so this plan for {region} stays away from the exposed coast and the ferry.", f"风大，{region}行程避开了海边和渡轮。")
    elif likes and met * 2 < n:
        row = (f"{region}에서 관광지 {n}곳을 둘러보며, 그 가운데 {met}곳은 {taste}에 맞춰 골랐습니다.", f"This plan for {region} has {sights}, {met} of them chosen for {taste}.", f"{region}行程共{n}处景点，其中{met}处按{taste}挑选。")
    elif likes:
        row = (f"{taste} 위주로 {region}에서 {see}는 일정입니다.", f"This plan for {region} has {sights} focused on {taste}{lunch_en}.", f"{region}行程以{taste}为主，共{n}处景点{lunch_zh}。")
    else:
        row = (f"{region}에서 {see}는 일정입니다.", f"This plan takes you to {sights} in {region}{lunch_en}.", f"为您安排了{region}的{n}处景点{lunch_zh}。")
    text = pick(row, lang)
    if len(todo) < len(plan["stops"]):  # 길을 나선 뒤에 다시 짰다
        text = pick(("남은 시간에는 ", "For the rest of the day: ", "剩下的时间里，"), lang) + text
    return text


def start_line(store: Store, plan: dict, lang: str) -> str:
    n, t = store.name(plan["start"]["id"], lang), at(plan["start"]["t"])
    return pick((f"{t}에 {n}에서 출발합니다.", f"You leave {n} at {t}.", f"{t}从{n}出发。"), lang)


def finish_line(store: Store, plan: dict, lang: str) -> str:
    """언제 끝나고 얼마나 여유가 있는지."""
    fin, slack = plan["finish"], plan["totals"]["slack"]
    t, dl, sl = at(fin["t"]), at(plan["deadline"]), span(max(0, slack), lang)
    if not fin["id"]:
        return pick((f"마지막 방문은 {t}에 끝납니다.", f"The last visit ends at {t}.", f"最后一站{t}结束。"), lang)
    n, back = store.name(fin["id"], lang), plan["start"]["id"] == fin["id"]
    if slack <= 0:  # 꼭 맞춰 닿거나 늦는다. 늦는다는 말은 limit_lines가 한다
        return pick((f"{t}에 {josa(n, '으로', '로')} 돌아옵니다." if back else f"{t}에 {n}에 도착합니다.", f"{'You are back at' if back else 'You reach'} {n} at {t}.", f"{t}{'回到' if back else '到达'}{n}。"), lang)
    return pick((
        f"{t}에 " + (f"{josa(n, '으로', '로')} 돌아와" if back else f"{n}에 도착해") + f" {dl}까지 {sl} 여유가 있습니다.",
        f"{'You are back at' if back else 'You reach'} {n} at {t}, {sl} before {dl}.",
        f"{t}{'回到' if back else '到达'}{n}，距离{dl}还有{sl}。",
    ), lang)


def cost_line(cond: Conditions, plan: dict, lang: str) -> str:
    """비용 합계와 그 내역."""
    t = plan["totals"]
    if not t["cost"]:
        return pick(("이 일정은 비용이 들지 않습니다.", "This itinerary costs nothing.", "当前行程不需要花费。"), lang)
    who, total, tickets, meals = party(cond.adults, cond.children, lang), won(t["cost"], lang), won(t["tickets"], lang), won(t["meals"], lang)
    if t["tickets"] and t["meals"]:
        part = (f"입장료가 {tickets}, 식비가 {meals}입니다.", f"Tickets are {tickets} and meals {meals}.", f"其中门票{tickets}，餐费{meals}。")
    elif t["tickets"]:
        part = ("모두 입장료입니다.", "All of it is for tickets.", "全部是门票。")
    else:
        part = ("입장료는 없고 모두 식비입니다.", "All of it is for meals; there are no tickets to buy.", "全部是餐费，没有门票。")
    text = pick((f"{who}의 비용은 모두 {total}입니다. {part[0]}", f"For {who}, the total is {total}. {part[1]}", f"{who}一共{total}。{part[2]}"), lang)
    if cond.budget is not None and cond.budget > t["cost"]:
        b, left = won(cond.budget, lang), won(cond.budget - t["cost"], lang)
        text += pick((f" 예산 {b}에서 {left} 남습니다.", f" That leaves {left} of your {b} budget.", f"预算{b}还剩{left}。"), lang)
    return text


def template_plan(store: Store, cond: Conditions, plan: dict, lang: str) -> list[str]:
    """모델이 고른 까닭을 쓰지 못했을 때 첫머리에 이을 말. 갈 수 없어서 뺀 곳 하나를 그 까닭과 함께 알린다."""
    told, regions = {u["id"] for u in plan["unmet"]}, plan_regions(store, cond, plan)
    skip = (*FULL, "steps") if cond.easy_walk else FULL  # 걷기 힘든 곳을 뺐다는 말은 첫머리에 있다
    gone = next((r for r in plan["excluded"] if r["code"] not in skip and r["id"] not in told and (not regions or store.region_of(r["id"]) in regions)), None)
    return [left_out(store.name(gone["id"], lang), gone["code"], lang, today=cond.day == cond.today)] if gone else []


# 부탁한 곳 --------------------------------------------------------------------


def request_lines(store: Store, cond: Conditions, plan: dict, lang: str, before: dict | None = None, asked=()) -> list[str]:
    """넣어 달라고 했지만 넣지 못한 곳. 앞에서 이미 말한 것은 이번에 다시 부탁했을 때만 되풀이한다."""
    told = {(u["id"], u["code"]) for u in before["unmet"]} if before else set()
    return [left_out(store.name(u["id"], lang), u["code"], lang, "wanted", cond.day == cond.today) for u in plan["unmet"] if u["id"] in asked or (u["id"], u["code"]) not in told]


def asked_lines(store: Store, cond: Conditions, plan: dict, lang: str, every: bool = False) -> list[str]:
    """비를 맞거나 걷기 힘들지만 부탁이라 넣은 곳. 이미 알린 곳은 every일 때만 다시 말한다."""
    out = []
    for s in plan["stops"]:
        if not (every or _new(s)) or "asked" not in s["why"] or s["kind"] != "place" or s["status"] == "done":
            continue
        p, n = store.places[s["id"]], store.name(s["id"], lang)
        if cond.easy_walk and p["walking"] == "hard":
            out.append(pick((f"{josa(n, '은', '는')} 걷기 힘든 곳이니 쉬어 가며 천천히 다니세요.", f"{n} is hard to walk around, so take it slowly.", f"{n}不好走，请慢慢走。"), lang))
        if cond.children and p["kids_fit"] == 0:
            out.append(pick((f"{josa(n, '은', '는')} 어린아이에게 맞지 않을 수 있습니다.", f"{n} may not suit small children.", f"{n}可能不适合小孩。"), lang))
        if s["weather"]["rain"] >= store.rain_mm and p["rain"] == "bad":
            out.append(pick((f"{josa(n, '은', '는')} 비를 맞는 야외이니 우산이나 비옷을 챙기세요.", f"{n} is outdoors, so bring an umbrella or a raincoat.", f"{n}在户外，请带好雨伞或雨衣。"), lang))
    return out


def uneven_lines(store: Store, cond: Conditions, plan: dict, lang: str) -> list[str]:
    """걷기 불편하다고 했는데 걷기 힘든 구간이 있는 곳을 새로 넣었으면, 길이 어떤지 자료에 적힌 대로 알린다."""
    if not cond.easy_walk:
        return []
    rows = [store.places[s["id"]] for s in plan["stops"] if s["kind"] == "place" and s["status"] == "todo" and _new(s)]
    return [pick((f"{p['name']['ko']}에는 걷기 힘든 구간이 조금 있습니다. ", f"{p['name']['en']} has a few harder stretches. ", f"{p['name']['zh']}有少量不好走的路段。"), lang) + p["walking_note"][lang] for p in rows if p["walking"] == "some"][:2]


# 챙길 것 ----------------------------------------------------------------------


def care_lines(store: Store, cond: Conditions, plan: dict, lang: str) -> tuple[list[str], str | None]:
    """아이와 갈 때 주의할 점 하나와 그 장소. 좋은 점은 모델이, 주의할 점은 자료에 적힌 대로 프로그램이 말한다."""
    for s in plan["stops"] if cond.children else []:
        care = (store.places.get(s["id"]) or {}).get("kids_care")
        if not care or not _new(s) or s["status"] != "todo" or int(plan["day"][5:7]) not in care.get("months", range(1, 13)) or at(s["end"]) < care.get("after", ""):
            continue
        n, text = store.name(s["id"], lang), care[lang]
        return [pick((text, f"A note for families at {n}: {text[0].lower()}{text[1:]}", f"带孩子去{n}请注意：{text}"), lang)], s["id"]
    return [], None


def tip_lines(store: Store, cond: Conditions, plan: dict, lang: str, skip: str | None = None) -> list[str]:
    """가서 바로 쓸 요령 하나. 시각과 조건이 든 말이라 모델에 맡기지 않고 자료에 적힌 대로 말한다."""
    for s in plan["stops"]:
        p = store.places.get(s["id"])
        if p and p["tip_there"] and s["id"] != skip and s["status"] != "done" and tip_fits(store, cond, p, s):
            n, tip = p["name"][lang], p["tip"][lang]
            return [pick((tip, f"A tip for {n}: {tip[0].lower()}{tip[1:]}", f"{n}小贴士：{tip}"), lang)]
    return []


def notice_lines(store: Store, cond: Conditions, plan: dict, lang: str) -> list[str]:
    """가기 전에 알아야 할 공지와, 배편이나 예약처럼 떠나기 전에 확인할 것. 이번에 새로 넣은 곳만 말한다."""
    out = []
    for s in plan["stops"]:
        p = store.places.get(s["id"])
        if not p or s["status"] != "todo" or not _new(s):
            continue
        if p["caution"]:
            n, text = p["name"][lang], p["caution"][lang]
            out.append(pick((f"{josa(n, '은', '는')} {text}", f"Before you go to {n}: {text[0].lower()}{text[1:]}", f"去{n}之前请注意：{text}"), lang))
        for x in store.notices(p, cond.day):
            late = "after" in x and at(s["end"]) > x["after"]
            if late or "after" not in x and "from" in x and "to" in x:
                out.append(x[lang])
    return out[:2]


# 짤 수 없을 때 -------------------------------------------------------------------


def template_failed(cond: Conditions, code: str, lang: str) -> list[str]:
    now, end, clock = hhmm(max(cond.now if cond.day == cond.today else 0, cond.start)), hhmm(cond.end), hhmm(cond.now)
    if code == "none" and cond.end <= 420:
        return [pick((f"{now}부터 {end}까지는 이른 시간이라 들를 수 있는 곳이 없습니다. 아침 이후의 시간으로 다시 말씀해 주세요.", f"Nothing I can plan is open between {now} and {end}. Please give me a time after the morning opens up.", f"{now}到{end}时间太早，没有可以安排的地方，请换成早上以后的时间。"), lang)]
    return [pick({
        "past": (f"마치는 시각({end})이 지금 시각({clock})보다 이릅니다. 마치는 시각이나 날짜를 다시 알려 주세요.", f"It is already {clock}, so there is no time left before {end}. Please give me another finishing time or day.", f"现在是{clock}，到{end}已经没有时间了，请重新告诉我结束时间或日期。"),
        "order": (f"끝나는 시각은 출발 시각 {now}보다 늦어야 합니다. 시각을 다시 알려 주세요.", f"The end time must be later than the start time {now}. Please give me another time.", f"结束时间需要晚于出发时间{now}，请重新告诉我时间。"),
        "none": (f"{now}부터 {end}까지 이 조건으로 들를 수 있는 곳이 없습니다. 시간을 늘리거나 지역을 넓혀 보세요.", f"No place fits these conditions between {now} and {end}. Try a longer time or a wider area.", f"{now}到{end}之间没有符合条件的地方，请延长时间或扩大区域。"),
    }[code], lang)]
