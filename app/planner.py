"""일정 계산.

운영시간, 이동시간, 날씨, 예산을 모두 지키는 방문 순서 가운데 점수가 가장 높은 것을 빔 탐색으로 찾는다.
언어 모델은 여기에 관여하지 않는다. 같은 조건이면 언제나 같은 일정이 나온다.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .clock import ceil_grid
from .models import Conditions
from .store import Store

BEAM = 180
MAX_STOPS = 9
MAX_WAIT = 90  # 다음 장소가 문을 열기까지 기다리는 시간의 한도
FIRST_WAIT = 300  # 첫 장소는 늦게 나서면 되므로 훨씬 늦게 열어도 넣을 수 있다
MARGIN = {"relaxed": 20, "normal": 10, "packed": 5}  # 약속한 시각 앞에 남겨 두고 싶은 시간
EFFORT = {"relaxed": (9, 8), "normal": (7, 7), "packed": (2.5, 1)}  # 한 곳을 더 들르는 데 드는 품. 앞에 한 곳 들를 때마다 뒤의 값만큼 커진다
IDLE = {"relaxed": 0.3, "normal": 0.55, "packed": 0.7}  # 끝에 남는 시간 1분이 깎는 점수
TRAVEL = 1.2  # 이동 1분이 깎는 점수
LUNCH, DINNER = (660, 870), (1020, 1185)  # 식사를 시작할 수 있는 시간대
IDEAL = {"lunch": 750, "dinner": 1100}
GROUPS = {
    "museum": "culture", "gallery": "culture", "media-art": "culture", "heritage": "culture", "village": "culture",
    "beach": "sea", "coast": "sea", "island": "sea",
    "forest": "green", "garden": "green", "oreum": "green", "waterfall": "green",
}
Window = tuple[int, int, int]  # 여는 시각, 마지막 입장, 닫는 시각


@dataclass(frozen=True)
class Option:
    """일정에 넣을 수 있는 후보 하나."""

    id: str
    kind: str  # place | meal
    value: float  # 0~1. 조건에 얼마나 맞는가
    durations: tuple[int, ...]
    longest: int
    windows: tuple[Window, ...]
    cost: int
    usual: int = 60  # 보통 머무는 시간
    category: str = ""
    meal: str = ""
    must: bool = False
    tags: frozenset[str] = frozenset()
    show: tuple[int, int] | None = None  # (몇 분마다 시작하는지, 몇 분 먼저 들어가는지). 정각에 상영이나 해설이 있는 곳
    want: int = 0  # 머물고 싶다고 한 시간. 0이면 말하지 않았다
    second: int = 0  # 갈 수는 있지만 다른 데가 있으면 권하지 않을 곳. 클수록 더 뒤로 미룬다

    @property
    def node(self) -> str:
        """장소나 음식점의 id. 음식점은 끼니마다 후보가 따로 있어 id 뒤에 끼니가 붙는다."""
        return self.id.split("#")[0]


@dataclass(frozen=True)
class Stop:
    """시각이 정해진 방문."""

    opt: Option
    start: int
    end: int
    leg: int  # 앞 지점에서 오는 데 걸리는 시간(분)
    wait: int


@dataclass
class Problem:
    store: Store
    cond: Conditions
    start: int
    end: int
    node: str  # 출발 지점
    finish: str | None  # 끝나고 돌아갈 곳
    options: list[Option]
    meals: set[str]
    buffer: int
    limit: int | None = None  # 앞으로 쓸 수 있는 돈. 꼭 갈 곳만으로 예산을 넘으면 그 금액까지 늘려 잡는다
    begun: bool = False  # 이미 길을 나섰는가. 나서기 전이면 첫 장소가 문을 열 때에 맞춰 늦게 출발할 수 있다
    prior: dict[str, int] = field(default_factory=dict)  # 앞 일정의 방문별 시작 시각
    cover: dict[str, float] = field(default_factory=dict)  # 취향별로 처음 채울 때 얻는 점수
    table: dict[str, int] = field(default_factory=dict)  # 먹고 싶다고 한 시각. 말하지 않은 끼니는 IDEAL을 쓴다
    order: list[tuple[str, str]] = field(default_factory=list)  # 부탁한 차례 (먼저, 나중)


def in_order(order: list[tuple[str, str]], path: list[Option]) -> bool:
    """부탁한 차례를 지키는가. '*'는 다른 모든 방문, lunch와 dinner는 그 끼니다."""
    at = {name: i for i, o in enumerate(path) for name in (o.node, o.meal) if name}
    end = len(path) - 1
    return all(not (a == "*" and at.get(b, end) != end or b == "*" and at.get(a, 0) != 0 or a in at and b in at and at[a] > at[b]) for a, b in order)


def fit(opt: Option, arrive: int, dur: int, patience: int = MAX_WAIT) -> int | None:
    """도착한 뒤 가장 먼저 들어갈 수 있는 시각. 없거나 patience분보다 오래 기다려야 하면 None."""
    for o, last, c in opt.windows:
        s = ceil_grid(max(arrive, o))
        if opt.show and (s != o or o % opt.show[0]):  # 첫 회가 문 여는 시각과 같으면 그때 들어가도 된다
            every, early = opt.show
            s += -(s + early) % every
        if s <= last and s + dur <= c:
            return s if s - arrive <= patience else None
    return None


def visit_value(opt: Option, dur: int, effort: float) -> float:
    """들렀을 때 얻는 값. 보통 머무는 시간까지는 빠르게, 그 뒤로는 아주 더디게 는다."""
    if opt.kind == "meal":
        return 55 + 45 * opt.value
    r = dur / opt.usual
    stay = r**0.36 if r <= 1 else 1 + 0.15 * (r - 1)
    return 100 * opt.value * (opt.usual / 75) ** 0.35 * stay - effort


def solve(pb: Problem) -> list[Stop] | None:
    st, opts = pb.store, pb.options
    if not opts:
        return None
    n = len(opts)
    nodes = [o.node for o in opts]
    from_start = [st.minutes(pb.node, x) for x in nodes]
    between = [[st.minutes(a, b) for b in nodes] for a in nodes]
    home = [st.minutes(x, pb.finish) if pb.finish else 0 for x in nodes]
    idle, margin, (effort, more) = IDLE[pb.cond.pace], MARGIN[pb.cond.pace], EFFORT[pb.cond.pace]
    prior_rank = {k: i for i, k in enumerate(pb.prior)}
    wants = set(pb.cond.interests) - {"kids", "food"}
    ideal = {m: (pb.table[m], 0, 4.0) if m in pb.table else (IDEAL[m], 30, 0.4) for m in IDEAL}  # (알맞은 시각, 봐주는 폭, 벗어난 1분이 깎는 점수)
    owed = must_cost(opts)  # 꼭 갈 곳에 쓸 돈은 다른 곳을 고르기 전에 떼어 둔다

    # 상태: (점수, 시각, 마지막 후보 번호, 방문 비트, 한 식사, 비용, 경로). 비용에는 떼어 둔 돈이 처음부터 들어 있다
    beam = [(0.0, pb.start, -1, 0, frozenset(), owed, ())]
    best_score, best_path = float("-inf"), None
    for _ in range(MAX_STOPS):
        nxt: dict[tuple[int, int], tuple] = {}
        for score, t, last, mask, meals, cost, path in beam:
            row = from_start if last < 0 else between[last]
            seen_cat = [opts[i].category for i, _, _ in path if opts[i].kind == "place"]
            seen_group = [GROUPS.get(c, c) for c in seen_cat]
            seen_nodes = {nodes[i] for i, _, _ in path}
            seen_tags = {t for i, _, _ in path for t in opts[i].tags}
            tired = effort + more * len(seen_cat)
            patience = MAX_WAIT if last >= 0 or pb.begun else FIRST_WAIT
            for i in range(n):
                o = opts[i]
                if mask >> i & 1 or nodes[i] in seen_nodes:
                    continue
                if o.kind == "meal" and (o.meal in meals or o.meal not in pb.meals):
                    continue
                if pb.order and not in_order(pb.order, [*(opts[j] for j, _, _ in path), o]):
                    continue
                c2 = cost if o.must else cost + o.cost
                if pb.limit is not None and c2 > pb.limit:
                    continue
                leg = row[i]
                arrive = t + leg + (pb.buffer if leg else 0)
                for dur in o.durations:
                    s = fit(o, arrive, dur, patience)
                    if s is None:
                        continue
                    e = s + dur
                    if e + home[i] > pb.end:
                        continue
                    gain = visit_value(o, dur, tired) - TRAVEL * leg - 0.7 * (s - arrive)
                    if o.kind == "meal":
                        best, slack, cut = ideal[o.meal]
                        gain -= cut * max(0, abs(s - best) - slack)
                    else:
                        g = GROUPS.get(o.category, o.category)
                        alike = 18 * seen_cat.count(o.category) + 8 * seen_group.count(g)  # 비슷한 곳만 이어지지 않게
                        gain -= alike * 0.35 if wants & o.tags else alike  # 그 취향을 바랐다면 이어져도 괜찮다
                        gain += sum(v for t, v in pb.cover.items() if t in o.tags and t not in seen_tags)
                    if o.must:
                        gain += 1000
                    if o.want:
                        gain -= 1.5 * abs(dur - o.want)
                    if pb.cond.thrifty:
                        gain -= o.cost / 1000 * 0.6
                    if nodes[i] in pb.prior:
                        gain += 45 - 0.15 * min(120, abs(s - pb.prior[nodes[i]]))
                        rank = prior_rank[nodes[i]]
                        gain -= 15 * sum(prior_rank.get(nodes[j], -1) > rank for j, _, _ in path)
                    s2 = score + gain
                    m2 = meals | {o.meal} if o.meal else meals
                    p2 = (*path, (i, s, dur))
                    left = pb.end - (e + home[i])
                    final = s2 - TRAVEL * home[i] - idle * max(0, left - 20) - 2.5 * max(0, margin - left) - 80 * len(pb.meals - m2)
                    if final > best_score:
                        best_score, best_path = final, p2
                    key = (mask | 1 << i, i)
                    rank_score = s2 - 0.8 * e
                    old = nxt.get(key)
                    if old is None or rank_score > old[0]:
                        nxt[key] = (rank_score, (s2, e, i, mask | 1 << i, m2, c2, p2))
        if not nxt:
            break
        beam = [v for _, v in sorted(nxt.values(), key=lambda x: -x[0])[:BEAM]]
    if best_path is None:
        return None
    stops = simulate(pb, [(opts[i], dur) for i, _, dur in best_path])
    return stretch(pb, stops) if stops else None


def simulate(pb: Problem, seq: list[tuple[Option, int]]) -> list[Stop] | None:
    """순서와 머무는 시간이 정해졌을 때 시각을 매긴다. 하나라도 어긋나면 None."""
    if pb.order and not in_order(pb.order, [opt for opt, _ in seq]):
        return None
    t, node, out = pb.start, pb.node, []
    for opt, dur in seq:
        place = opt.node
        leg = pb.store.minutes(node, place)
        arrive = t + leg + (pb.buffer if leg else 0)
        s = fit(opt, arrive, dur, MAX_WAIT if out or pb.begun else FIRST_WAIT)
        if s is None:
            return None
        out.append(Stop(opt, s, s + dur, leg, s - arrive))
        t, node = s + dur, place
    home = pb.store.minutes(node, pb.finish) if pb.finish else 0
    return out if t + home <= pb.end else None


def must_cost(options: list[Option]) -> int:
    """꼭 갈 곳의 비용. 점심과 저녁 후보로 두 번 들어 있는 음식점은 한 번만 센다."""
    return sum({o.node: o.cost for o in options if o.must}.values())


def affordable(pb: Problem, stops: list[Stop]) -> bool:
    return pb.limit is None or sum(s.opt.cost for s in stops) <= pb.limit


def stretch(pb: Problem, stops: list[Stop]) -> list[Stop]:
    """끝에 시간이 남으면 마음에 드는 곳부터 조금씩 더 머문다."""
    keep = MARGIN[pb.cond.pace]
    seq = [(s.opt, s.end - s.start) for s in stops]
    order = sorted((i for i, s in enumerate(stops) if s.opt.kind == "place"), key=lambda i: -stops[i].opt.value)
    changed = True
    while changed:
        changed = False
        for i in order:
            opt, dur = seq[i]
            if dur + 10 > opt.longest:
                continue
            trial = seq[:i] + [(opt, dur + 10)] + seq[i + 1 :]
            done = simulate(pb, trial)
            if not done:
                continue
            node = done[-1].opt.node
            home = pb.store.minutes(node, pb.finish) if pb.finish else 0
            meals_ok = all(not s.opt.meal or abs(s.start - o.start) <= (0 if s.opt.meal in pb.table else 30) for s, o in zip(done, stops))
            if pb.end - (done[-1].end + home) >= keep and meals_ok:
                seq, changed = trial, True
    return simulate(pb, seq) or stops


def why_left(pb: Problem, stops: list[Stop], opt: Option) -> str:
    """후보에 있었는데 고르지 않은 까닭. 지금 일정을 그대로 둔 채 끼워 넣어 보고 시간과 돈 가운데 무엇이 모자란지 가린다."""
    base = [(s.opt, s.end - s.start) for s in stops]
    trials = [simulate(pb, base[:i] + [(opt, min(opt.durations))] + base[i:]) for i in range(len(base) + 1)]
    fits = [t for t in trials if t]
    return "no_room" if not fits else "less_fit" if any(affordable(pb, t) for t in fits) else "budget"


def alternates(pb: Problem, stops: list[Stop], limit: int = 3) -> dict[str, list[dict]]:
    """방문마다 그 자리에 바꿔 넣어도 일정이 어긋나지 않는 곳을 찾는다."""
    used = {s.opt.node for s in stops}
    base = [(s.opt, s.end - s.start) for s in stops]
    out: dict[str, list[dict]] = {}
    for i, cur in enumerate(stops):
        rows = []
        for o in pb.options:
            node = o.node
            if node in used or o.kind != cur.opt.kind or o.meal != cur.opt.meal:
                continue
            for dur in o.durations:
                trial = simulate(pb, base[:i] + [(o, dur)] + base[i + 1 :])
                if trial and affordable(pb, trial):
                    extra = sum(s.leg for s in trial) - sum(s.leg for s in stops)
                    rows.append((o.value * 100 - max(0, extra) - 1000 * o.second, {"id": node, "start": trial[i].start, "end": trial[i].end, "from_here": trial[i].leg, "cost": o.cost}))
                    break
        out[cur.opt.node] = [r for _, r in sorted(rows, key=lambda x: -x[0])[:limit]]
    return out
