"""data/ 폴더의 자료를 읽어 둔다. 실행 중에는 바뀌지 않는다."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from difflib import SequenceMatcher
from functools import cached_property
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from .clock import is_holiday, is_lunar_holiday, nth_weekday, sun_times, to_min
from .config import DATA, PHOTOS

REGIONS = {
    "jeju-si": {"ko": "제주시", "en": "Jeju City", "zh": "济州市", "hub": "jeju-city"},
    "east": {"ko": "동부", "en": "the east", "zh": "东部", "hub": "seongsan"},
    "south": {"ko": "서귀포와 중문", "en": "Seogwipo and Jungmun", "zh": "西归浦和中文旅游区", "hub": "seogwipo"},
    "west": {"ko": "서부", "en": "the west", "zh": "西部", "hub": "hyeopjae"},
}


SHORT = {True: 3, False: 2}  # 이보다 길지 않은 이름은 다른 낱말의 일부로 나오기 쉬워 더 따져 본다
LEAD = r"(?:제주|성산|서귀포|중문|협재|애월|오늘|내일|모레|그럼|혹시|우리|저희|다음|동쪽|서쪽|남쪽|북쪽|근처|에서|부터|까지|으로|하고|이랑|처럼|보다|말고|대신|그리고|은|는|이|가|을|를|에|로|와|과|랑|도|만|의|고|서)$"
TAIL = r"(?:쪽|엔|서|행|발|역|읍|면|리|동|시|요|이고|이야|이에요|예요|인데|이라|라서|이요|입니|이니|니|앞|옆|뒤|시내|근처|로|으로|에|에서|에는|은|는|이|가|을|를|도|만|랑|이랑|하고|와|과|까지|부터|말고|대신|보다|처럼|의|나|이나|또|가\s*[고자보]|갈|들|구경|여행|투어|관광|섬|배|봉|오름|폭포|미술관|휴양림|해변|해수욕장|박물관|파크|항|빼|넣|추가|어때|좋|싫|별로|그대로|한\s*바퀴|먼저|꼭|안|못|왜|몇|얼마|$|[^가-힣])"


def stands_alone(text: str, a: int, b: int, alias: str) -> bool:
    """짧은 이름이 그 이름으로 쓰였는가. '새우도 먹고 싶어'의 우도, '일정 방문지'의 정방을 거른다."""
    if re.search(r"\s", text[a:b]):
        return False  # '일정 방문'처럼 두 낱말에 걸쳐 있다
    if alias.isascii():
        return not (alias.isdigit() and re.search(r"[\d.,]$", text[:a]))
    if not re.match(r"[가-힣]", alias):
        return True
    if alias == "한담" and re.match(r"\s*(?:을|를)?\s*(?:나누|하)", text[b:]):
        return False  # '한담 나누기 좋은 카페'의 한담은 동네 이름이 아니다
    return (not re.search(r"[가-힣]$", text[:a]) or bool(re.search(LEAD, text[:a]))) and bool(re.match(TAIL, text[b:]))


def photo_file(pid: str, photo: dict, size: str) -> str:
    """tools/fetch_photos.py로 내려받은 사진의 파일 이름. 큰 것과 작은 것이 같은 주소면 한 파일만 둔다."""
    kind = "large" if photo["small"] == photo["large"] else size
    return f"{pid}-{kind}{PurePosixPath(urlsplit(photo[size]).path).suffix.lower()}"


def norm(text: str) -> str:
    """이름 비교용: 소문자로 바꾸고 글자와 숫자만 남긴다."""
    return re.sub(r"[^0-9a-z가-힣一-鿿]", "", text.lower())


class Store:
    def __init__(self, other: Path | None = None) -> None:
        """other에 같은 이름의 자료가 있으면 그것을 쓴다. 시험에서 음식점과 이동시간표를 고정할 때 쓴다."""
        _read = lambda name: json.loads((other / name if other and (other / name).is_file() else DATA / name).read_text(encoding="utf-8"))  # noqa: E731
        self.places: dict[str, dict] = {p["id"]: p for p in _read("places.json")}
        food = _read("restaurants.json")
        self.restaurants: dict[str, dict] = {r["id"]: r for r in food["items"]}
        self.hubs: dict[str, dict] = {h["id"]: h for h in _read("hubs.json")}
        self.examples: dict[str, list[list[str]]] = _read("examples.json")  # 첫 화면의 예시. 언어마다 [이름, 말]
        weather = _read("weather.json")
        self.weather: dict[str, dict] = {w["id"]: w for w in weather["items"]}
        self.rain_mm: float = weather["rain_mm"]
        self.wind_ms: float = weather["wind_ms"]
        self.forecast: dict[tuple[str, date], dict] = {}  # (지역, 날짜)의 시간별 예보. forecast.py가 채운다
        self.forecast_at = 0.0
        travel = _read("travel.json")
        self._ix = {k: i for i, k in enumerate(travel["ids"])}
        self.nodes = set(self._ix)  # 이동시간을 아는 모든 지점
        self._min, self._km = travel["minutes"], travel["km"]
        self.legs: dict[str, str] = _read("legs.json")
        self.map = _read("map.json")
        self.absent: list[dict] = _read("absent.json")  # 자료에 없는 이름난 곳. 물어보면 없다고 답한다
        photos = DATA / "photos.json"
        self.photos: dict[str, dict] = json.loads(photos.read_text(encoding="utf-8")) if photos.exists() else {}
        for pid, p in self.photos.items():
            files = {size: photo_file(pid, p, size) for size in ("small", "large")}
            p.update({size: f"/photos/{f}" for size, f in files.items() if (PHOTOS / f).is_file()})

    # 이름 ----------------------------------------------------------------
    def node(self, nid: str) -> dict:
        return self.places.get(nid) or self.restaurants.get(nid) or self.hubs[nid]

    def name(self, nid: str, lang: str = "ko") -> str:
        n = self.node(nid)
        return n["name"][lang] if "name" in n else n[lang]

    def region_of(self, nid: str) -> str:
        return self.node(nid)["region"]

    def lit_at_night(self, pid: str) -> bool:
        """해가 진 뒤에 불을 밝히거나 야시장이 선다고 자료에 적힌 곳인가."""
        return bool(re.search(r"\blit at night\b|\bnight market in the evening\b", self.places[pid]["summary"]["en"]))

    @cached_property
    def aliases(self) -> list[tuple[str, str, str]]:
        """(정규화한 이름, 종류, id). 긴 이름이 먼저 온다."""
        rows: set[tuple[str, str, str]] = set()
        for p in self.places.values():
            for a in [*p["name"].values(), *p["aliases"]]:
                rows.add((norm(a), "place", p["id"]))
        for r in self.restaurants.values():
            for lang in ("ko", "en", "zh"):
                rows.add((norm(r[lang]), "restaurant", r["id"]))
            rows.add((norm(re.sub(r"\s+(?:본점|\S+점)$", "", r["ko"])), "restaurant", r["id"]))  # '은희네해장국 본점'을 '은희네해장국'이라고 부른다
        for h in self.hubs.values():
            for a in [h["ko"], h["en"], h["zh"], *h["aliases"]]:
                rows.add((norm(a), "hub", h["id"]))
        rows = {r for r in rows if len(r[0]) >= (3 if r[0].isascii() else 2)}
        return sorted(rows, key=lambda r: (-len(r[0]), r))

    def find_names(self, text: str, every: bool = False) -> list[dict]:
        """글에 나온 장소를 찾는다. 겹치면 긴 이름이 이긴다. a와 b는 원문에서의 위치다.

        한글과 한자는 띄어쓰기를 무시하고 찾고, 영어는 낱말 단위로만 맞춘다. every가 아니면 장소마다 처음 나온 자리만 준다.
        """
        flat, at, words = "", [], []
        for m in re.finditer(r"[a-z0-9]+|[가-힣一-鿿]", text.lower()):
            if m.group().isascii():
                words.append((len(flat), m.group()))
            flat += m.group()
            at += range(m.start(), m.end())
        spans: dict[str, list[int]] = {}
        for i in range(len(words)):
            joined = ""
            for pos, w in words[i : i + 6]:
                if pos != words[i][0] + len(joined):
                    break
                joined += w
                spans.setdefault(joined, []).append(words[i][0])
        taken = [False] * len(flat)
        found = []
        low = text.lower()
        for alias, kind, pid in self.aliases:
            if alias.isascii():
                starts = spans.get(alias, [])
            else:
                starts = [m.start() for m in re.finditer(re.escape(alias), flat)]
            for s in starts:
                e = s + len(alias)
                if len(alias) <= SHORT[alias.isascii()] and not stands_alone(low, at[s], at[e - 1] + 1, alias):
                    continue
                if not any(taken[s:e]):
                    taken[s:e] = [True] * len(alias)
                    found.append({"a": at[s], "b": at[e - 1] + 1, "kind": kind, "id": pid})
        out, seen = [], set()
        for f in sorted(found, key=lambda f: f["a"]):
            if every or f["id"] not in seen:
                seen.add(f["id"])
                out.append(f)
        return out

    def closest(self, name: str) -> str | None:
        """모델이 조금 다르게 적은 이름을 가장 가까운 장소에 붙인다."""
        hit = self.find_names(name)
        if hit:
            return hit[0]["id"]
        key = norm(name)
        if len(key) < 3:
            return None
        best = max(self.aliases, key=lambda a: SequenceMatcher(None, key, a[0]).ratio())
        return best[2] if SequenceMatcher(None, key, best[0]).ratio() >= 0.8 else None

    @staticmethod
    def notices(p: dict, day: date) -> list[dict]:
        """그날에 걸리는 공지."""
        return [n for n in p.get("notices") or [] if n.get("from", "") <= day.isoformat() <= n.get("to", "9999")]

    def of_kind(self, kind: str) -> list[str]:
        """rules.KIND의 이름에 드는 장소. 장소의 종류가 같거나, 그 취향에 맞는 곳이다."""
        taste = {"heritage": "history"}.get(kind, kind)
        if kind == "cafe":  # 다른 볼거리 곁에 카페가 있을 뿐인 곳은 뺀다. 차나 커피가 첫째인 곳만 카페라고 부른다
            return [i for i, p in self.places.items() if p["interests"][0] == "cafe"]
        group = {kind, "coast"} if kind == "beach" else {kind}  # 해변을 말하면 바닷가도 된다
        exact = [i for i, p in self.places.items() if p["category"] in group]
        return exact if exact and kind != "heritage" else [i for i, p in self.places.items() if p["category"] == kind or taste in p["interests"]]

    def around(self, hub: str) -> list[str]:
        """그 동네에서 가장 가까운 장소와 음식점."""
        towns = [h for h in self.hubs if h != "airport"]
        near = lambda i: min(towns, key=lambda h: self.minutes(h, i))  # noqa: E731
        return [i for i in (*self.places, *self.restaurants) if near(i) == hub]

    # 날씨 ----------------------------------------------------------------
    def sky(self, wid: str, day: date, region: str) -> dict:
        """그날 그 지역의 시간별 강수량과 바람. 여행자가 말한 날씨가 있으면 그것을 따르고, 기온은 예보가 있을 때만 있다."""
        cast = self.forecast.get((region, day))
        if wid == "forecast" and cast:
            return cast
        said = self.weather["clear" if wid == "forecast" else wid]
        return {"rain": said["rain"], "wind": said["wind"], "temp": cast and cast["temp"]}

    # 이동 ----------------------------------------------------------------
    def minutes(self, a: str, b: str) -> int:
        return 0 if a == b else self._min[self._ix[a]][self._ix[b]]

    def km(self, a: str, b: str) -> float:
        return 0.0 if a == b else self._km[self._ix[a]][self._ix[b]]

    def leg_line(self, a: str, b: str) -> dict | None:
        if a == b:
            return None
        if f"{a}|{b}" in self.legs:
            return {"line": self.legs[f"{a}|{b}"], "reverse": False}
        if f"{b}|{a}" in self.legs:
            return {"line": self.legs[f"{b}|{a}"], "reverse": True}
        return None

    # 영업 ----------------------------------------------------------------
    def season(self, place: dict, day: date) -> dict | None:
        """그날의 운영시간. 기간은 해마다 되풀이되는 월일이거나, 그해에만 맞는 연월일이다. 먼저 맞는 줄을 쓴다."""
        for h in place["hours"]:
            a, b = h["from"], h["to"]
            d = day.isoformat()[-len(a) :]
            if (a <= d <= b) if a <= b else (d >= a or d <= b):
                return h
        return None

    def closed_reason(self, node: dict, day: date) -> str | None:
        """쉬는 날이면 이유 부호를, 아니면 None을 돌려준다."""
        if node.get("status") in ("closed_temporarily", "closed_permanently"):
            return "closed_now"
        rule, regular = node.get("holiday_rule"), self._regular(node, day)
        if regular and not (rule in ("next", "open") and is_holiday(day)):
            return regular
        if rule in ("next", "both") and not is_holiday(day):
            before = day - timedelta(1)
            while is_holiday(before):  # 쉬는 요일이 공휴일이었으면 그 뒤 첫 비공휴일에 쉰다
                if self._regular(node, before):
                    return "closed_weekday"
                before -= timedelta(1)
        for a, b in node.get("closed_ranges", []):
            if a <= day.isoformat() <= b:
                return "closed_now"
        for d in node.get("closed_dates", []):
            if d == day.strftime("%m-%d") or (d in ("seollal", "chuseok") and is_lunar_holiday(day, d)):
                return "closed_holiday"
        return None

    @staticmethod
    def _regular(node: dict, day: date) -> str | None:
        """매주나 매월 정해 놓고 쉬는 날인가."""
        if day.isoweekday() in [*node.get("closed_weekdays", []), *node.get("ask_weekdays", [])]:  # 쉰다는 말이 엇갈리는 요일에는 권하지 않는다
            return "closed_weekday"
        if any(day.isoweekday() == m["weekday"] and nth_weekday(day) == m["nth"] for m in node.get("closed_monthly", [])):
            return "closed_monthly"
        return None

    def open_windows(self, nid: str, day: date, lit: bool = True) -> list[tuple[int, int, int]]:
        """(여는 시각, 마지막 입장, 닫는 시각) 목록. 쉬는 날이면 빈 목록. lit이면 어두워서 못 보는 시간을 덜어 낸다."""
        n = self.node(nid)
        if self.closed_reason(n, day):
            return []
        if nid in self.restaurants:
            o, c = map(to_min, n.get("hours_on", {}).get(str(day.isoweekday()), (n["open"], n["close"])))  # 주말에 일찍 닫는 곳
            last = min(c - 40, to_min(n["last_order"]) if n.get("last_order") else c)
            if n["break"] and day.isoweekday() not in n.get("break_off", []):
                b1, b2 = to_min(n["break"][0]), to_min(n["break"][1])
                return [w for w in ((o, min(b1 - 30, to_min(n.get("lunch_last") or n["break"][0])), b1), (b2, last, c)) if w[1] >= w[0]]
            return [(o, last, c)]
        h = self.season(n, day)
        if not h:
            return []
        o, c = to_min(h["open"]), to_min(h["close"])
        last = to_min(h["last_entry"]) if h["last_entry"] else c
        if lit and n["daylight_only"]:
            rise, sset = sun_times(day, n["lat"], n["lng"])
            o, c, last = max(o, rise), min(c, sset), min(last, sset)
        return [(o, last, c)] if c > o else []

    # 비용 ----------------------------------------------------------------
    def cost(self, nid: str, adults: int, children: int, day: date) -> int:
        """그날 일행이 낼 돈. 관광지는 입장료, 음식점은 식비다."""
        n = self.node(nid)
        if nid in self.restaurants:
            return n["adult"] * adults + (n["adult"] if n["child"] is None else n["child"]) * children  # 어린이 값을 모르면 어른 값으로 넉넉히 잡는다
        if self.free_day(n, day):
            return 0
        return (n["fee"]["adult"] or 0) * adults + (n["fee"]["child"] or 0) * children

    @staticmethod
    def free_day(place: dict, day: date) -> bool:
        """누구나 무료인 요일인가."""
        return day.isoweekday() in place["fee"].get("free_weekdays", [])
