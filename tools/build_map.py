"""OpenStreetMap 원본에서 화면용 제주 지도(data/map.json)를 만든다.

사용법:
    python tools/build_map.py <coast.json> <roads.json>

두 파일은 Overpass API 응답이다. 질의문은 이 파일 아래쪽 QUERIES에 있다.
지도 데이터 (c) OpenStreetMap contributors, ODbL.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

QUERIES = {
    "coast.json": '[out:json][timeout:90];way["natural"="coastline"](33.08,126.05,33.62,127.02);out geom;',
    "roads.json": (
        '[out:json][timeout:100];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|trunk_link|'
        'primary_link|secondary_link|tertiary_link|unclassified)$"](33.10,126.08,33.60,127.00);'
        "out body;>;out skel qt;"
    ),
}

MAIN = {"1132", "1135", "97", "1131", "1139"}  # 굵게 그릴 큰길: 일주도로, 평화로, 번영로, 516로, 1100로
K = math.cos(math.radians(33.38))  # 경도 1도의 가로 길이 비율
M_PER_DEG = 111_320.0

# 화면에 이름을 적는 읍내와 항구
TOWNS = [
    {"id": "jeju", "ko": "제주시", "en": "Jeju City", "zh": "济州市", "lat": 33.4996, "lng": 126.5312, "major": True},
    {"id": "seogwipo", "ko": "서귀포", "en": "Seogwipo", "zh": "西归浦", "lat": 33.2541, "lng": 126.5601, "major": True},
    {"id": "jungmun", "ko": "중문", "en": "Jungmun", "zh": "中文", "lat": 33.2530, "lng": 126.4230, "major": False},
    {"id": "seongsan", "ko": "성산", "en": "Seongsan", "zh": "城山", "lat": 33.4420, "lng": 126.9130, "major": False},
    {"id": "sehwa", "ko": "세화", "en": "Sehwa", "zh": "细花", "lat": 33.5215, "lng": 126.8560, "major": False},
    {"id": "hamdeok", "ko": "함덕", "en": "Hamdeok", "zh": "咸德", "lat": 33.5410, "lng": 126.6690, "major": False},
    {"id": "pyoseon", "ko": "표선", "en": "Pyoseon", "zh": "表善", "lat": 33.3260, "lng": 126.8320, "major": False},
    {"id": "namwon", "ko": "남원", "en": "Namwon", "zh": "南元", "lat": 33.2800, "lng": 126.7190, "major": False},
    {"id": "aewol", "ko": "애월", "en": "Aewol", "zh": "涯月", "lat": 33.4620, "lng": 126.3110, "major": False},
    {"id": "hallim", "ko": "한림", "en": "Hallim", "zh": "翰林", "lat": 33.4110, "lng": 126.2680, "major": False},
    {"id": "moseulpo", "ko": "모슬포", "en": "Moseulpo", "zh": "摹瑟浦", "lat": 33.2180, "lng": 126.2510, "major": False},
]
PEAK = {"ko": "한라산", "en": "Hallasan", "zh": "汉拿山", "lat": 33.3617, "lng": 126.5292}
AIRPORT = {"ko": "제주공항", "en": "Jeju Airport", "zh": "济州机场", "lat": 33.5070, "lng": 126.4930}


def simplify(points: list[tuple[float, float]], tol_m: float) -> list[tuple[float, float]]:
    """Douglas-Peucker. points는 (lng, lat)."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a][0] * K, points[a][1]
        bx, by = points[b][0] * K, points[b][1]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy)
        best, best_i = 0.0, -1
        for i in range(a + 1, b):
            px, py = points[i][0] * K - ax, points[i][1] - ay
            d = abs(px * dy - py * dx) / norm if norm else math.hypot(px, py)
            if d > best:
                best, best_i = d, i
        if best * M_PER_DEG > tol_m:
            keep[best_i] = True
            stack.append((a, best_i))
            stack.append((best_i, b))
    return [p for p, k in zip(points, keep) if k]


def join_ways(ways: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """끝점이 맞닿는 해안선 조각을 이어 닫힌 고리로 만든다."""
    by_start = defaultdict(list)
    for i, w in enumerate(ways):
        by_start[w[0]].append(i)
    used, rings = set(), []
    for i in range(len(ways)):
        if i in used:
            continue
        used.add(i)
        ring = list(ways[i])
        while ring[0] != ring[-1]:
            nxt = next((j for j in by_start.get(ring[-1], []) if j not in used), None)
            if nxt is None:
                break
            used.add(nxt)
            ring.extend(ways[nxt][1:])
        rings.append(ring)
    return rings


def area_km2(ring: list[tuple[float, float]]) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += x1 * K * y2 - x2 * K * y1
    return abs(s) / 2 * (M_PER_DEG / 1000) ** 2


def main(coast_path: str, roads_path: str) -> None:
    coast = json.loads(Path(coast_path).read_text(encoding="utf-8"))
    ways = [
        [(round(p["lon"], 7), round(p["lat"], 7)) for p in el["geometry"]]
        for el in coast["elements"]
        if el["type"] == "way" and len(el.get("geometry", [])) > 1
    ]
    rings = [r for r in join_ways(ways) if r[0] == r[-1]]
    rings = sorted(((area_km2(r), r) for r in rings), key=lambda t: -t[0])
    islands = []
    for area, ring in rings:
        if area < 0.05:
            continue
        pts = simplify(ring, 40 if area > 100 else 25)
        if len(pts) >= 4:
            islands.append({"km2": round(area, 2), "pts": [[round(x, 4), round(y, 4)] for x, y in pts]})

    roads_raw = json.loads(Path(roads_path).read_text(encoding="utf-8"))
    nodes = {el["id"]: (el["lon"], el["lat"]) for el in roads_raw["elements"] if el["type"] == "node"}
    segs = defaultdict(list)
    for el in roads_raw["elements"]:
        if el["type"] != "way":
            continue
        hw = el["tags"]["highway"].replace("_link", "")
        if hw not in ("motorway", "trunk", "primary", "secondary") or "_link" in el["tags"]["highway"]:
            continue
        cls = 1 if set(el["tags"].get("ref", "").split(";")) & MAIN else 2
        segs[cls].append([nodes[n] for n in el["nodes"] if n in nodes])

    roads = []
    for cls, lines in segs.items():
        for line in chain(lines):
            pts = simplify(line, 35)
            length = sum(math.hypot((a[0] - b[0]) * K, a[1] - b[1]) for a, b in zip(pts, pts[1:])) * M_PER_DEG
            if length > (250 if cls == 1 else 700):
                roads.append({"c": cls, "pts": [[round(x, 4), round(y, 4)] for x, y in pts]})

    out = {
        "attribution": "© OpenStreetMap contributors",
        "islands": islands,
        "roads": roads,
        "towns": TOWNS,
        "peak": PEAK,
        "airport": AIRPORT,
    }
    DATA.mkdir(exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    (DATA / "map.json").write_text(text, encoding="utf-8")
    print(f"섬 {len(islands)}개(본섬 {islands[0]['km2']}km2, 점 {len(islands[0]['pts'])}개), 도로 {len(roads)}줄, {len(text) / 1024:.0f}KB")


def chain(lines: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """끝점을 공유하는 도로 조각을 이어 붙여 줄 수를 줄인다."""
    ends = defaultdict(list)
    for i, l in enumerate(lines):
        ends[l[0]].append(i)
        ends[l[-1]].append(i)
    used, out = set(), []
    for i in range(len(lines)):
        if i in used:
            continue
        used.add(i)
        cur = list(lines[i])
        for _ in range(2):
            while True:
                cand = [j for j in ends[cur[-1]] if j not in used]
                if len(cand) != 1:
                    break
                j = cand[0]
                used.add(j)
                nxt = lines[j] if lines[j][0] == cur[-1] else lines[j][::-1]
                cur.extend(nxt[1:])
            cur.reverse()
        out.append(cur)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        for name, q in QUERIES.items():
            print(f"\n{name}:\n  {q}")
        raise SystemExit(1)
    main(sys.argv[1], sys.argv[2])
