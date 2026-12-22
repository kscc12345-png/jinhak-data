# -*- coding: utf-8 -*-
"""
guidecards.py — 2028 입시 안내 카드 고르기 (라이트)

글은 published/guide_cards.json 에 있다. 원본은 모바일 저장소의
jinhak_app/assets/guide_cards.json 한 곳이고 tools/sync_guide.py 가 옮긴다.

고르는 규칙은 모바일 lib/models/guide_card.dart 와 같다 — 한쪽을 고치면
반대쪽도 고칠 것. tools/test_guidecards.py 가 같은 답을 내는지 본다.

  · 출처나 다시 확인할 날(recheck)이 없는 카드는 읽지 않는다
  · 그날이 지난 카드는 저절로 숨는다
  · 한 자리에 한 장. 맞는 학생에게만
"""
import datetime
import json
import os

STATUSES = ("확정", "예고", "소문")


def _card(c):
    """쓸 수 있는 카드면 그대로, 아니면 None."""
    if not isinstance(c, dict) or c.get("status") not in STATUSES:
        return None
    if not all(isinstance(c.get(k), str) and c[k] for k in ("id", "title", "body")):
        return None
    try:
        day = datetime.date.fromisoformat(c.get("recheck") or "")
    except (TypeError, ValueError):
        return None
    raw = c.get("sources")
    src = [s for s in (raw if isinstance(raw, list) else [])
           if isinstance(s, dict) and isinstance(s.get("name"), str)
           and isinstance(s.get("date"), str)
           and str(s.get("url")).startswith("https://")]
    if not src:
        return None
    who = c.get("for") if isinstance(c.get("for"), dict) else {}
    return dict(c, recheck=day, sources=src, **{"for": who})


def parse(raw):
    """파일 내용 → {"version", "cards"}. 못 쓰는 파일이면 None."""
    if (not isinstance(raw, dict) or type(raw.get("version")) is not int
            or not isinstance(raw.get("cards"), list)):
        return None
    return {"version": raw["version"],
            "cards": [c for c in map(_card, raw["cards"]) if c]}


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return parse(json.load(f)) or {"version": 0, "cards": []}
    except (OSError, ValueError):
        return {"version": 0, "cards": []}


def store_if_newer(path, data):
    """받은 바이트가 지금 것보다 새것이면 바꿔 쓴다. 바꿨으면 True."""
    try:
        new = parse(json.loads(data.decode("utf-8")))
    except ValueError:
        return False
    if not new or new["version"] <= load(path)["version"]:
        return False
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    return True


def matches(card, curriculum, target):
    who = card["for"]
    cur, year = who.get("curriculum"), who.get("min_target_year")
    return ((not isinstance(cur, str) or cur == curriculum)
            and (type(year) is not int or target >= year))


def fresh(card, today=None):
    return (today or datetime.date.today()) <= card["recheck"]


def for_slot(deck, slot, curriculum, target, dismissed=(), today=None):
    for c in deck["cards"]:
        if (c.get("slot") == slot and fresh(c, today)
                and matches(c, curriculum, target) and c["id"] not in dismissed):
            return c
    return None


def list_for(deck, curriculum, target, today=None):
    """모아보기. 맞는 카드가 없으면(2027 지원자) 다 보여 준다."""
    now = [c for c in deck["cards"] if fresh(c, today)]
    return [c for c in now if matches(c, curriculum, target)] or now


def load_dismissed(path):
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return {x for x in v if isinstance(x, str)} if isinstance(v, list) else set()
    except (OSError, ValueError):
        return set()


def save_dismissed(path, ids):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(sorted(ids), f)
    except OSError:
        pass
