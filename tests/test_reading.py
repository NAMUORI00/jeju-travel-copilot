"""평가 문장 368개를 규칙만으로 읽은 결과가 뒷걸음치지 않는지 본다. 모델은 쓰지 않는다."""

import json
import sys

import pytest

from app import understand
from app.config import ROOT
from app.models import Conditions

sys.path.insert(0, str(ROOT / "eval"))
import reading  # noqa: E402

ITEMS = json.loads((ROOT / "eval" / "utterances.json").read_text(encoding="utf-8"))


def read(store, it):
    cond, plan = reading.example(store) if it["context"] == "plan" else (Conditions(today=reading.TODAY, day=reading.TODAY, now=reading.NOW), None)
    end = cond.end if plan else None
    p = understand.by_rules(it["text"], store, cond, plan, it["lang"])
    p = understand.merge(p, None, store, cond, plan)
    return p, reading.ours(p, end), reading.gold(store, it["expect"], end), reading.gold(store, it["allow"], end)


@pytest.mark.parametrize("lang", ["ko", "en", "zh"])
def test_reading_does_not_slip(real, lang):
    hit = want = right = said = meant = n = 0
    for it in (x for x in ITEMS if x["lang"] == lang):
        p, got, gold, allow = read(real, it)
        n += 1
        meant += p.intent == it["intent"]
        hit, want = hit + len(got & gold), want + len(gold)
        right, said = right + len(got & (gold | allow)), said + len(got)
    assert meant == n
    assert hit / want >= 0.985 and right / said >= 0.985, (hit, want, right, said)
