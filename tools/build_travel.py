"""도로망을 따라 장소 사이 이동시간표(data/travel.json)와 경로선(data/legs.json)을 만든다.

사용법:
    python tools/build_travel.py <roads.json>

roads.json은 tools/build_map.py의 QUERIES에 적은 Overpass 응답이다. 출발 지점(hubs.json),
관광지(places.json), 음식점(restaurants.json)의 좌표를 가장 가까운 도로에 붙인 뒤
최단 시간 경로를 구한다. 시간은 도로 종류별 평균 주행 속도로 셈하며, 신호와 정체를 넣은
일반적인 낮 시간 소요와 맞도록 속도를 낮춰 잡았다.
"""

from __future__ import annotations

import heapq
import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_map import K, M_PER_DEG, simplify  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"

# 신호 대기와 정체를 넣은 평균 주행 속도(km/h)
FAST_REFS = {"1135": 66, "97": 58, "1132": 48, "1115": 52, "1117": 52, "1118": 54, "99": 52, "1119": 52, "1116": 50, "1112": 46, "1131": 44, "1139": 40, "1136": 47, "1124": 50}
CLASS_SPEED = {"motorway": 60, "trunk": 55, "primary": 50, "secondary": 43, "tertiary": 36, "unclassified": 27}
CITY = {"lat": (33.470, 33.525), "lng": (126.455, 126.590)}  # 제주시 도심. 신호가 많아 더 느리다
CITY_FACTOR = 0.62
SEOGWIPO = {"lat": (33.240, 33.268), "lng": (126.500, 126.600)}
SEOGWIPO_FACTOR = 0.72
SLOWER, START_STOP = 1.07, 1.5  # 공개 경로 안내의 소요 시간과 견주어 맞춘 배율과 출발, 도착에 드는 시간(분)


def dist_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot((a[0] - b[0]) * K, a[1] - b[1]) * M_PER_DEG


def inside(box: dict, p: tuple[float, float]) -> bool:
    return box["lat"][0] <= p[1] <= box["lat"][1] and box["lng"][0] <= p[0] <= box["lng"][1]


def load_graph(path: str):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    pos = {el["id"]: (el["lon"], el["lat"]) for el in raw["elements"] if el["type"] == "node"}
    graph: dict[int, list[tuple[int, float, float]]] = defaultdict(list)
    for el in raw["elements"]:
        if el["type"] != "way":
            continue
        tags = el["tags"]
        base = CLASS_SPEED[tags["highway"].replace("_link", "")]
        refs = [FAST_REFS[r] for r in tags.get("ref", "").split(";") if r in FAST_REFS]
        speed = max(refs) if refs and "_link" not in tags["highway"] else base
        ids = [n for n in el["nodes"] if n in pos]
        for a, b in zip(ids, ids[1:]):
            d = dist_m(pos[a], pos[b])
            v = speed
            if inside(CITY, pos[a]):
                v *= CITY_FACTOR
            elif inside(SEOGWIPO, pos[a]):
                v *= SEOGWIPO_FACTOR
            t = d / 1000 / v * 60
            graph[a].append((b, t, d))
            graph[b].append((a, t, d))
    return pos, dict(graph)


def largest_component(graph) -> set[int]:
    seen, best = set(), set()
    for s in graph:
        if s in seen:
            continue
        comp, stack = {s}, [s]
        while stack:
            for nxt, _, _ in graph[stack.pop()]:
                if nxt not in comp:
                    comp.add(nxt)
                    stack.append(nxt)
        seen |= comp
        if len(comp) > len(best):
            best = comp
    return best


def encode(points: list[tuple[float, float]]) -> str:
    """구글 폴리라인 부호화(소수 다섯째 자리)."""
    out, plat, plng = [], 0, 0
    for lng, lat in points:
        for value, prev in ((round(lat * 1e5), plat), (round(lng * 1e5), plng)):
            d = value - prev
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 0x20:
                out.append(chr((0x20 | (d & 0x1F)) + 63))
                d >>= 5
            out.append(chr(d + 63))
        plat, plng = round(lat * 1e5), round(lng * 1e5)
    return "".join(out)


_G = {}


def _init(path: str) -> None:
    pos, graph = load_graph(path)
    _G["pos"], _G["graph"] = pos, graph


def _run(args):
    """한 출발점에서 모든 도착점까지의 분, km, 경로."""
    src, targets = args
    graph, pos = _G["graph"], _G["pos"]
    best = {src: 0.0}
    prev: dict[int, tuple[int, float]] = {}
    heap = [(0.0, src)]
    want = {t for _, t in targets}
    done = set()
    while heap and want:
        t, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        want.discard(u)
        for v, dt, d in graph[u]:
            nt = t + dt
            if nt < best.get(v, 1e18):
                best[v] = nt
                prev[v] = (u, d)
                heapq.heappush(heap, (nt, v))
    out = {}
    for name, node in targets:
        path, meters, cur = [node], 0.0, node
        while cur != src:
            cur, d = prev[cur]
            meters += d
            path.append(cur)
        path.reverse()
        out[name] = (best[node], meters / 1000, encode(simplify([pos[n] for n in path], 18)))
    return out


def main(roads_path: str) -> None:
    pos, graph = load_graph(roads_path)
    comp = largest_component(graph)
    grid = defaultdict(list)
    for n in comp:
        lng, lat = pos[n]
        grid[(int(lat * 100), int(lng * 100))].append(n)

    points = []
    for name in ("hubs", "places", "restaurants"):
        f = DATA / f"{name}.json"
        if f.exists():
            rows = json.loads(f.read_text(encoding="utf-8"))
            rows = rows["items"] if isinstance(rows, dict) else rows
            points += [(r["id"], (r["lng"], r["lat"])) for r in rows]

    snapped, access = {}, {}
    for pid, p in points:
        cell, best = (int(p[1] * 100), int(p[0] * 100)), None
        for r in range(1, 6):
            near = [n for dy in range(-r, r + 1) for dx in range(-r, r + 1) for n in grid.get((cell[0] + dy, cell[1] + dx), [])]
            if near:
                best = min(near, key=lambda n: dist_m(p, pos[n]))
                break
        snapped[pid], access[pid] = best, dist_m(p, pos[best])
        if access[pid] > 900:
            print(f"  도로에서 {access[pid]:.0f}m 떨어짐: {pid}")

    ids = [pid for pid, _ in points]
    jobs = []
    for i, a in enumerate(ids):
        targets = [(b, snapped[b]) for b in ids[i + 1 :]]
        if targets:
            jobs.append((snapped[a], targets))
    with ProcessPoolExecutor(max_workers=8, initializer=_init, initargs=(roads_path,)) as ex:
        results = list(ex.map(_run, jobs, chunksize=4))

    n = len(ids)
    minutes = [[0] * n for _ in range(n)]
    km = [[0.0] * n for _ in range(n)]
    legs = {}
    for i, res in enumerate(results):
        for j in range(i + 1, n):
            t, d, line = res[ids[j]]
            extra = (access[ids[i]] + access[ids[j]]) / 1000 * 1.3
            t = (t + extra / 18 * 60) * SLOWER + START_STOP
            minutes[i][j] = minutes[j][i] = max(1, round(t))
            km[i][j] = km[j][i] = round(d + extra, 1)
            legs[f"{ids[i]}|{ids[j]}"] = line

    (DATA / "travel.json").write_text(json.dumps({"ids": ids, "minutes": minutes, "km": km}, separators=(",", ":")), encoding="utf-8")
    text = json.dumps(legs, separators=(",", ":"))
    (DATA / "legs.json").write_text(text, encoding="utf-8")
    print(f"지점 {n}곳, 구간 {len(legs)}개, 경로 파일 {len(text) / 1024:.0f}KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        raise SystemExit(1)
    main(sys.argv[1])
