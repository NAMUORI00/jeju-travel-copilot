"""관광지 문서 검색(RAG의 R).

글자 단위 BM25와 문장 임베딩을 함께 쓴다. 임베딩 모델이 없으면 BM25만으로 돌아간다.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter

from . import mentions, rules
from .config import CACHE
from .llm import LLMError, Ollama
from .store import REGIONS, Store

LABELS = {
    "indoor": "실내 비 오는 날 우천 indoor rainy day 室内 雨天", "outdoor": "야외 바깥 outdoor 户外 室外", "mixed": "실내와 야외 indoor and outdoor 室内外",
    "kids": "아이 어린이 가족 아이들 kids children family 孩子 儿童 亲子", "nature": "자연 풍경 nature scenery 自然 风景", "sea": "바다 해변 sea ocean beach 海 海边",
    "walk": "산책 걷기 walk stroll 散步", "hiking": "오름 등산 hiking 登山 徒步", "history": "역사 유적 history 历史", "culture": "문화 전통 culture tradition 文化 传统",
    "art": "미술 예술 전시 art exhibition 艺术 美术 展览", "media-art": "미디어아트 영상 전시 media art immersive projection 媒体艺术 光影 投影", "science": "과학 우주 로켓 로봇 science space planes rockets robots 科学 太空 火箭 机器人",
    "animals": "동물 물고기 수족관 animals aquarium 动物 水族馆", "plants": "식물 꽃 정원 plants flowers garden 植物 花 花园", "food": "먹거리 food 美食", "cafe": "카페 차 커피 cafe tea coffee 咖啡 茶",
    "shopping": "쇼핑 시장 기념품 shopping market souvenir 购物 市场", "photo": "사진 풍경 photo 拍照", "activity": "체험 놀이 activity experience ride 体验 游乐",
    "healing": "힐링 조용한 휴식 quiet rest healing 安静 休息", "local-life": "현지 생활 local life 当地 生活",
}
# 검색에 도움이 되지 않는 부탁과 시각 표현
FILLER = re.compile(
    r"추천|부탁\S*|여행|코스|일정|계획|오늘|내일|모레|하루|종일|오전|오후|저녁|(?:월|화|수|목|금|토|일)요일|\d+\s*[시분월일]|까지|부터|있어|있는|있을|하고|해서|다녀올?|수\s*있|(?:좀\s*)?(?:해|짜|만들어|알려|골라)\s*(?:줘|주세요|줄래)|주세요|싶어요?|싶은데|(?:갈|볼|둘러볼)\s*만한|둘러\S*|구경\S*|곳|제주도?|명과|처음|"
    r"왔(?:어요?|는데요?|습니다)|에서|에는?(?![가-힣])|인데요?|는데요?|지금|아직|그때|거기|여기|정말|너무|하나|꼭|보러|보고|타고|먹고|가고|가요|돌(?:고|다|아)\S*|다니\S*|놀(?:고|다|러|기|면)\S*|궁금\S*|좋(?:아|을까|겠)\S*|싶(?:어|습|음|네|다)\S*|숙소\S*|호텔\S*|점심\S*|아침\S*|비행기\S*|(?:도착|출발)\S*|(?:셋|넷)이|\d*만?\s*원\S*|다\s*해서|"
    r"\b(?:please|recommend|suggest|trip|travel(?:ing)?|plan|itinerary|course|day|today|tomorrow|until|with|we|i|my|the|a|an|to|in|on|at|of|for|and|is|are|can|want|would|like|go|see|first|time|jeju|pm|am|\d+|has|have|had|some|any|good|nice|best|places?|spots?|things?|somewhere|us|me|our|you|your|that|this|be|do|does|could|should|there|it|its|by|not|too|so|very|bit|also|but|or|if|from|he|she|they|them|her|his|their|really|just|get|take|show|give|need|looking|visit(?:ing)?|around|about|what|where|which|love|enjoy|prefer|into|mostly|only|all|more|please|thanks|one|two|three|both|other|another|something|anything|morning|afternoon|evening|night|start(?:ing)?|end|finish|leav(?:e|ing)|stay(?:ing)?|hotel|guesthouse|back|home|then|than|rather|year|old|bring(?:ing)?|adults?|proper|way|through)\b|'(?:s|re|ll|ve|d|m|t)\b|"
    r"推荐|行程|安排|旅行|旅游|路线|计划|今天|明天|后天|一天|上午|下午|之前|第一次|我们?|想要?|可以|帮忙?|请|一下|济州岛?|\d+[点号月]|结束|地方|现在|一个|两个|个?人|那种|那些|喜欢|[的了吧吗呢就都也很和跟在住去给说看玩逛]",
    re.I,
)
# 지역, 날씨, 인원, 속도, 걷기, 예산은 일정 계산이 따로 지키는 조건이라 낱말 검색에서는 뺀다.
# '서귀포'로 서귀포감귤박물관이 앞서거나, '무릎이 안 좋아'로 무릎에 나쁘다고 적힌 오름이 앞서지 않게 한다
KIN = [rx for rows in (rules.KIN_KO, rules.KIN_EN, rules.KIN_ZH) for rx, _ in rows]
HANDLED = re.compile("|".join([
    *mentions.AREAS.values(), rules.RAIN_KO, rules.RAIN_EN, rules.RAIN_ZH,
    rf"(?:{rules.RELAXED}|{rules.PACKED}|{rules.EASY_WALK}|{rules.THRIFTY})[가-힣]*", *(rf"(?<![가-힣A-Za-z])(?:{rx})(?![A-Za-z])(?:님|네|들)?(?:께서|가|이|는|은|도|를|을|랑|이랑|와|과|하고)?(?![가-힣])" for rx in KIN),
    r"오는데|날씨\S*|예산\S*|위주\S*|\S*\s*명(?:과|이랑|이서|이|하고)?|우리|저희|혼자|둘이서?|가족\S*|친구\S*|데이트|모시고|데리고|(?:안|못)\s*(?:좋|편하|걸|걷)[가-힣]*|불편[가-힣]*|아프[가-힣]*|아파[가-힣]*",
    r"\bfriends?\b|\bfamily\b|\bcouple\b|(?:bad|sore|weak) (?:knees?|legs?|back)|朋友们?|家人|一家|带着?|不(?:太)?(?:好|方便|舒服)",
    # 아이, 시각, 예산은 일정 계산이 따로 지킨다. 남겨 두면 소개 글에 '아이'가 우연히 들어 있는 곳이 앞선다
    r"아이(?:들|랑|와|하고|가|는|도|를)?(?![가-힣])|애들|\b(?:kids?|child|children|toddlers?|baby|gets?|getting|back)\b|孩子们?|小孩|小朋友",
    r"[0-9][0-9:,.]*\s*(?:만\s*)?(?:원|시|분|명|곳|개|pm|am|p\.m\.|a\.m\.|点半?|万?韩元|万|元|人|个|位)|不想去|不要去|换(?:一?个|成)?(?:别的|其他)?(?:地方|景点)?|(?:早上|上午|中午|下午|晚上)(?=\s*[0-9一二三四五六七八九十]+\s*点)|[到至]晚上|总?预算|韩元|[一二两三四五六七八九十几](?:个|位|名|点|人)(?:人|大人)?",
]), re.I)
ONE = set("숲귤꽃섬산차말배海花茶山岛船鱼")  # 한 글자로도 뜻이 있는 낱말
MEANING = 0.4  # 뜻으로 견준 점수의 몫. 나머지는 낱말로 견준 점수다
CLEAR = 0.3  # 가장 가까운 곳의 유사도가 평균보다 이만큼 높으면 뚜렷한 부탁으로 본다
QUERY_TASK = "Instruct: Given a traveler's request, retrieve Jeju attractions that suit it\nQuery: "


def tokens(text: str) -> list[str]:
    """한글과 한자는 두 글자씩, 영어는 낱말로 자른다."""
    out = []
    for run in re.findall(r"[a-z0-9]+|[가-힣]+|[一-鿿]+", text.lower()):
        if run.isascii():
            if len(run) > 1:
                out.append(run[:-1] if len(run) > 4 and run.endswith("s") else run)
        elif len(run) == 1:
            out += [run] if run in ONE else []
        else:
            out += [run[i : i + 2] for i in range(len(run) - 1)]
            if run[0] > "\u4e00" and run[0] < "\ua000":
                out += [c for c in run if c in ONE]  # 중국어는 '看海'의 海처럼 한 글자도 낱말이다
    return out


def leftover(text: str) -> str:
    """일정 계산이 지키는 조건의 말과 군말을 걷어 낸 나머지."""
    return FILLER.sub(" ", HANDLED.sub(" ", text))


def document(p: dict) -> str:
    """임베딩에 넣는 글."""
    return "\n".join([
        f"{p['name']['ko']} ({p['name']['en']}, {p['name']['zh']})",
        f"{REGIONS[p['region']]['ko']} {p['area']['ko']}. {p['summary']['ko']} {p['detail_ko']}",
        " ".join([p["rain_note"]["ko"], p["kids_note"]["ko"], (p["kids_care"] or {}).get("ko", "")]).strip(),
        p["summary"]["en"] + " " + p["summary"]["zh"],
        " ".join(LABELS[t] for t in [p["setting"], *p["interests"]]),
    ])


class Search:
    def __init__(self, store: Store, llm: Ollama) -> None:
        self.store, self.llm = store, llm
        self.ids = list(store.places)
        self.docs = {pid: document(p) for pid, p in store.places.items()}
        self.vectors: dict[str, list[list[float]]] = {}
        self._build_bm25()

    # BM25 ----------------------------------------------------------------
    def _build_bm25(self) -> None:
        bags = []
        for pid in self.ids:
            p = self.store.places[pid]
            bag: Counter = Counter()
            fields = [
                (4, " ".join([*p["name"].values(), *p["aliases"]])),
                (2, " ".join(LABELS[t] for t in [p["setting"], *p["interests"]])),
                (2, " ".join(p["summary"].values())),
                (1, p["detail_ko"] + " " + " ".join(p["tip"].values()) + " " + p["rain_note"]["ko"] + " " + p["kids_note"]["ko"] + " " + (p["kids_care"] or {}).get("ko", "")),
            ]
            for w, text in fields:
                for t in tokens(text):
                    bag[t] += w
            bags.append(bag)
        self.bags = bags
        self.lengths = [sum(b.values()) for b in bags]
        self.average = sum(self.lengths) / len(bags)
        df = Counter(t for b in bags for t in b)
        n = len(bags)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def lexical(self, terms: set[str]) -> dict[str, float]:
        """낱말 점수. 0과 1 사이로 맞추고, 질의의 낱말이 조금만 맞았으면 가운데 값 0.5 쪽으로 당긴다."""
        out = {}
        for pid, bag, length in zip(self.ids, self.bags, self.lengths):
            s = 0.0
            for t in terms:
                tf = bag.get(t, 0)
                if tf:
                    s += self.idf[t] * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / self.average))
            out[pid] = s
        best = max(range(len(self.ids)), key=lambda i: out[self.ids[i]])
        rare = max(self.idf.values())
        cover = sum(self.idf[t] for t in terms if t in self.bags[best]) / (sum(self.idf.get(t, rare) for t in terms) or 1)
        cover = min(1.0, cover * 1.5)
        return {pid: 0.5 * (1 - cover) + cover * v for pid, v in _scale(out).items()}

    # 임베딩 --------------------------------------------------------------
    async def load_vectors(self, model: str) -> bool:
        """문서 임베딩을 만들어 둔다. 한 번 만든 것은 .cache에 남겨 다시 쓴다."""
        if model in self.vectors:
            return True
        texts = [self.docs[i] for i in self.ids]
        key = hashlib.sha256((model + "\n\n".join(texts)).encode()).hexdigest()[:16]
        path = CACHE / f"vectors-{key}.json"
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(kept, list) and len(kept) == len(texts):
                self.vectors[model] = kept
                return True
        except (OSError, ValueError):
            pass  # 아직 없거나, 쓰다가 끊긴 파일이면 새로 만든다
        try:
            vectors = await self.llm.embed(model, texts)
        except LLMError:
            return False
        self.vectors[model] = [[round(x, 5) for x in v] for v in vectors]
        try:
            CACHE.mkdir(exist_ok=True)
            part = path.with_suffix(".part")
            part.write_text(json.dumps(self.vectors[model], separators=(",", ":")), encoding="utf-8")
            part.replace(path)
        except OSError:
            pass  # 쓸 수 없는 폴더면 켤 때마다 새로 만든다
        return True

    async def rank(self, query: str, embed_model: str | None) -> tuple[list[dict], str]:
        """점수순 목록과 쓴 방법(hybrid, lexical, none). none은 취향을 말하지 않아 견줄 것이 없다는 뜻이다."""
        plain = query
        for m in self.store.find_names(query, every=True):
            if m["kind"] == "hub":  # '서귀포'로 서귀포감귤박물관이 앞서지 않게 한다
                plain = plain[: m["a"]] + " " * (m["b"] - m["a"]) + plain[m["b"] :]
        terms = set(tokens(leftover(plain)))
        if not terms:
            return [{"id": pid, "score": 0.5, "lexical": 0.0, "dense": None} for pid in self.ids], "none"
        a = self.lexical(terms)
        dense: dict[str, float] = {}
        if embed_model and embed_model in self.vectors:
            try:
                task = QUERY_TASK if "qwen3-embedding" in embed_model else ""
                q = (await self.llm.embed(embed_model, [task + query]))[0]
                dense = {pid: sum(a * b for a, b in zip(q, v)) for pid, v in zip(self.ids, self.vectors[embed_model])}
            except LLMError:
                dense = {}
        b = _meaning(dense)
        rows = [
            {"id": pid, "score": round((1 - MEANING) * a[pid] + MEANING * b[pid] if dense else a[pid], 3), "lexical": round(a[pid], 3), "dense": round(b[pid], 3) if dense else None}
            for pid in self.ids
        ]
        rows.sort(key=lambda r: (-r["score"], r["id"]))
        return rows, "hybrid" if dense else "lexical"


def _meaning(near: dict[str, float]) -> dict[str, float]:
    """뜻이 가까운 정도. 유난히 가까운 곳이 없는 부탁이면('5시까지 돌아올게요') 가운데 값 0.5 쪽으로 당겨 순서를 흔들지 않게 한다."""
    if not near:
        return {}
    clear = min(1.0, (max(near.values()) - sum(near.values()) / len(near)) / CLEAR)
    return {pid: 0.5 * (1 - clear) + clear * v for pid, v in _scale(near).items()}


def _scale(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    lo, hi = min(scores.values()), max(scores.values())
    return {k: (v - lo) / (hi - lo) if hi > lo else 0.0 for k, v in scores.items()}
