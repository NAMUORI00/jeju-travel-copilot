"""이어서 해 볼 만한 말. 시험 삼아 일정을 짜 보고 정말 바뀌는 것만 권한다."""

from __future__ import annotations

from .models import Conditions
from .sky import mood
from .store import Store
from .trip import Change, make_plan, spoiled, touched
from .wording import josa, listing, pick

FIRST = [  # 아직 일정이 없을 때의 예시
    ("아이 두 명과 제주 동부를 여행하고 있어. 오늘 비가 오는데 오후 5시까지 다녀올 수 있는 여행 코스를 추천해 줘.", "We're a couple in Seogwipo and love gardens. Plan a relaxed afternoon until 6 pm.", "我们两个人想在济州西部看海和喝茶，下午6点前结束，请帮忙安排。"),
    ("내일 부모님과 서귀포를 천천히 둘러보고 싶어. 어머니가 무릎이 안 좋으셔.", "It's raining. Where can I go with a 5-year-old in the east until 5 pm?", "明天带孩子去东部玩一天，不要太赶。"),
]


def opened(old: dict | None, new: dict, a: Conditions, b: Conditions) -> list[str]:
    """날씨가 풀려 새로 갈 수 있게 된 곳. 일정은 그대로 두고 알려만 준다."""
    if not old or a.weather == b.weather or not new["diff"]:
        return []
    shut = {r["id"] for r in old["excluded"] if r["code"] in ("rain", "wind")}
    return [i for i in dict.fromkeys(alt["id"] for s in new["stops"] for alt in s["alts"]) if i in shut][:2]


def if_rain(store: Store, cond: Conditions, plan: dict, rel: dict[str, float], lang: str) -> list[str]:
    """'비가 오면 어떡해?'에 시험 삼아 다시 짜 본 결과로 답한다. 지금 일정은 바꾸지 않는다."""
    if mood(store, cond) in ("rain", "rain-pm"):
        return [pick(("지금 일정은 이미 비가 온다고 보고 짰습니다.", "This itinerary is already planned for rain.", "当前行程已经按下雨安排。"), lang)]
    must = [m for m in cond.must if m not in store.places or not spoiled(store, "rain", cond.day, store.places[m])]
    new = make_plan(store, cond.model_copy(update={"weather": "rain", "must": must}), rel, Change(old=plan, keep=True)).plan
    name = lambda i: store.name(i, lang)  # noqa: E731
    if not new:
        return [pick(("비가 오면 이 시간과 지역에서는 갈 만한 곳이 없습니다.", "If it rains, nothing works well in this time and area.", "如果下雨，这个时间和区域内没有合适的地方。"), lang)]
    d = new["diff"]
    pairs = [(x["instead_of"], i) for i in d["added"] if (x := d["by_id"][i])["instead_of"]]
    gone = [i for i in d["removed"] if i not in {a for a, _ in pairs}]
    if not pairs and not gone:
        return [pick(("비가 와도 지금 일정 그대로 다닐 수 있습니다.", "The itinerary works as it is even if it rains.", "即使下雨，当前行程也可以照常进行。"), lang)]
    out = []
    if pairs:
        out.append(pick((
            f"비가 오면 {josa(', '.join(f'{name(a)} 대신 {name(b)}' for a, b in pairs), '으로', '로')} 바꾸는 편이 좋습니다.",
            f"If it rains, it is better to replace {listing((f'{name(a)} with {name(b)}' for a, b in pairs), 'en')}.",
            f"如果下雨，建议{'，'.join(f'把{name(a)}换成{name(b)}' for a, b in pairs)}。",
        ), lang))
    if gone:
        n = listing(map(name, gone), lang)
        out.append(pick((f"비가 오면 {josa(n, '은', '는')} 빼는 편이 좋습니다.", f"If it rains, it is better to leave out {n}.", f"如果下雨，建议去掉{n}。"), lang))
    return [*out, pick(("비가 오기 시작하면 말씀해 주세요. 그렇게 바꿔 드리겠습니다.", "Tell me when it starts to rain and I will change the plan.", "开始下雨时请告诉我，我会这样调整。"), lang)]


def suggestions(store: Store, cond: Conditions, plan: dict | None, rel: dict[str, float], lang: str) -> list[str]:
    """지금 일정에서 실제로 통하는 말. rel은 바로 앞 검색의 점수다."""
    if not plan:
        return [pick(row, lang) for row in FIRST]

    def trial(new: Conditions, **how) -> dict | None:
        """그 말을 했을 때의 일정. 달라지는 것이 없으면 None."""
        out = make_plan(store, new, rel, Change(old=plan, keep=True, **how)).plan
        return out if out and (touched(out) or opened(plan, out, cond, new)) else None

    out = []
    sky = mood(store, cond)
    dry = sky in ("clear", "cloudy")
    if trial(cond.model_copy(update={"weather": "rain" if dry else "clear"})):
        out.append(("갑자기 비가 와", "It just started raining", "突然下雨了") if dry else ("바람이 잦아들었어", "The wind has died down", "风停了") if sky == "wind" else ("비가 그쳤어", "The rain has stopped", "雨停了"))

    left = [s for s in plan["stops"] if s["status"] == "todo" and s["kind"] == "place"]
    if plan.get("opened"):
        n = plan["opened"][0]
        out.append((f"{josa(store.name(n, 'ko'), '을', '를')} 넣어 줘", f"Add {store.name(n, 'en')}", f"加上{store.name(n, 'zh')}"))
    else:
        for s in reversed(left):
            to = next((a["id"] for a in s["alts"]), None)
            if s["id"] in cond.must or not to:
                continue
            new = trial(cond.model_copy(update={"exclude": [*cond.exclude, s["id"]]}), swaps={to: s["id"]}, swap_only=True)
            if new and new["diff"]["added"]:
                n = s["id"]
                out.append((f"{josa(store.name(n, 'ko'), '은', '는')} 빼고 다른 곳으로 바꿔 줘", f"Replace {store.name(n, 'en')} with somewhere else", f"把{store.name(n, 'zh')}换成别的地方"))
                break
    if cond.end <= 1200 and trial(cond.model_copy(update={"end": cond.end + 60})):
        out.append(("한 시간 더 놀 수 있어", "We can stay one hour longer", "可以多玩一个小时"))
    if left:
        n = next((s["id"] for s in left if s["cost"]), left[0]["id"])
        fee, ko, en, zh = store.places[n]["fee"], *(store.name(n, x) for x in ("ko", "en", "zh"))
        if fee["adult"]:
            what = "요금은" if fee.get("label") else "입장료는"
            out.append((f"{ko} {what} 얼마야?", f"How much is {en}?", f"{zh}门票多少钱？"))
        else:
            out.append((f"{josa(ko, '은', '는')} 어떤 곳이야?", f"What is {en} like?", f"{zh}是什么样的地方？"))
    return [pick(row, lang) for row in out]
