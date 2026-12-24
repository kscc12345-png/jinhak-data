"""
engine.py — 학생 프로필 × 대학 데이터 → 전형별 평가 결과.

학생 프로필(student.json) 구조:
{
  "name": "홍길동",
  "gyeyeol": "자연",              # 인문 | 자연 (지원 계열)
  "naesin": {"국어":2.3,"영어":1.8,"수학":2.0,"사회":2.4,"과학":2.2,"한국사":3.0},
  "suneung": {"국어":3,"수학":2,"영어":2,"탐구1":3,"탐구2":4,"한국사":4,
              "수학선택":"미적분","탐구과목":["생명과학","지구과학"]},
  "categories": ["교과","종합"]    # 관심 전형유형(비우면 전체)
}
"""
import os
import re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model, suneung, gyogwa, assemble, features
from math import exp as _exp, sqrt as _sqrt

_SQRT2 = _sqrt(2.0)


def _erf(x):
    """Abramowitz–Stegun 7.1.26 오차함수 근사 (|오차| < 1.5e-7).

    math.erf 가 있는데 왜 이걸 쓰나 — Dart 쪽(engine.dart)에는 erf 가
    없다. 두 엔진이 **같은 수를 내야** 대조 시험이 성립하므로 같은 식을
    쓴다.
    """
    sign = -1.0 if x < 0 else 1.0
    ax = abs(x)
    a1, a2, a3 = 0.254829592, -0.284496736, 1.421413741
    a4, a5, p = -1.453152027, 1.061405429, 0.3275911
    t = 1.0 / (1.0 + p * ax)
    y = 1.0 - ((((a5 * t + a4) * t + a3) * t + a2) * t + a1) * t * _exp(-ax * ax)
    return sign * y

# 5등급제(2025 고1~) → 9등급제 근사 환산(백분위 중앙값 기준). 참고용.
_5TO9 = {1: 1.8, 2: 3.0, 3: 5.0, 4: 7.0, 5: 8.3}

# 성취도(A/B/C) → 석차등급 근사 환산 (대학별 상이, 기본 참고값)
ACHIEVEMENT_TO_GRADE = {"A": 1.5, "B": 3.5, "C": 5.5}

#  **성취도 참고값을 백분위로 적어 둔다.** 위의 1.5/3.5/5.5 는 9등급
#  자리의 값이라, 학생이 5등급제면 쓸 수 없다. 백분위로 적어 두면
#  어느 체계로든 펴진다 — 9등급으로 되돌리면 정확히 1.5/3.5/5.5 다.
#
#  D·E 는 2022 개정의 5단계 성취평가에만 나온다. 분포 없이 D·E 를
#  빼 버리면 **나쁜 과목이 평균에서 빠져 학생이 좋아 보인다** — 위험한
#  쪽이다. 그래서 넉넉히 나쁘게 잡아 둔다. 어차피 '참고값' 이라고
#  적히고, 성취도 비율이나 원점수를 넣으면 이 값은 안 쓰인다.
ACH_PCT = {"A": 4.75, "B": 24.25, "C": 59.25, "D": 80.0, "E": 93.0}


def achievement_grade(level, scale=9):
    """성취도 → 그 **등급 체계**의 등급(참고값)."""
    p = ACH_PCT.get((level or "").strip().upper())
    return grade_from_pct(p, scale) if p is not None else None

def convert_achievement(level):
    """성취도(A/B/C)를 석차등급으로 근사 환산."""
    if isinstance(level, str):
        return ACHIEVEMENT_TO_GRADE.get(level.upper(), 5.0)
    return level


#  ── 등급 추정 사다리 ────────────────────────────────────────────
#
#  진로선택 과목에는 석차등급이 없다. 성취도(A/B/C)만 나온다.
#  전에는 A를 무조건 1.5로 바꿨다 — A를 70% 주는 과목과 12% 주는
#  과목의 A가 같은 값이었다. 성적표에 있는 것을 다 받으면 더 잘 잰다.
#
#      1. 석차등급이 있으면 그대로
#      2. 성취도 + 성취도별 비율 → 그 구간의 가운데 백분위 → 등급
#      3. 원점수 + 과목평균 + 표준편차 → Z점수 → 백분위 → 등급
#      4. 아무것도 없으면 고정표(전과 같음)
#
#  어느 단계를 썼는지 함께 돌려준다. 학생에게 보여주기 위해서다.

#  9등급 누적 구간의 **가운데** 백분위(상위 %). 등급은 이 점들 사이를
#  직선으로 잇는다 — 평균을 낼 수 있게 소수를 돌려주기 위해서다.
_GRADE_CENTER = [2.0, 7.5, 17.0, 31.5, 50.0, 68.5, 83.0, 92.5, 98.0]

#  5등급제(2025 고1~) 누적 구간의 가운데
_GRADE_CENTER5 = [5.0, 22.0, 50.0, 78.0, 95.0]

GRADE_SOURCE_LABEL = {
    "seokcha": "석차등급",
    "dist": "성취도 비율 환산",
    "zscore": "원점수 Z환산",
    "fixed": "성취도 참고값",
}
GRADE_SOURCE_DETAIL = {
    "seokcha": "성적표의 석차등급을 그대로 썼습니다.",
    "dist": "성취도별 학생 비율로 이 성취도 구간의 가운데 백분위를 잡아 "
            "등급으로 바꿨습니다. 같은 A라도 A를 적게 주는 과목이 좋게 "
            "나옵니다.",
    "zscore": "원점수·과목평균·표준편차로 Z점수를 내고 백분위로 바꿔 "
              "등급을 추정했습니다. 성적이 정규분포라고 가정한 값입니다.",
    "fixed": "성취도만 있어 고정 참고값(A 1.5 · B 3.5 · C 5.5)을 "
             "썼습니다. 과목평균·표준편차나 성취도 비율을 넣으면 더 "
             "정확해집니다.",
}


def grade_from_pct(pct, scale=9):
    """상위 백분위(0~100, 작을수록 우수) → 등급(소수)."""
    try:
        p = float(pct)
    except (TypeError, ValueError):
        return None
    cen = _GRADE_CENTER5 if scale == 5 else _GRADE_CENTER
    if p <= cen[0]:
        return 1.0
    if p >= cen[-1]:
        return float(len(cen))
    for i in range(len(cen) - 1):
        if p <= cen[i + 1]:
            span = cen[i + 1] - cen[i]
            return round(i + 1 + (p - cen[i]) / span, 3)
    return float(len(cen))


def pct_from_dist(ach, dist):
    """성취도와 성취도별 비율(%) → 그 구간의 가운데 상위 백분위.

    dist 는 {"A": 34.5, "B": 40.0, "C": 25.5} 처럼 준다. 순서대로 위에서
    쌓아 그 성취도 구간의 가운데를 잡는다.
    """
    a = (ach or "").strip().upper()
    if not a:
        return None
    order = [x for x in ("A", "B", "C", "D", "E") if x in (dist or {})]
    #  한 칸만 적혀 있으면 비율이 아니다. A 비율만 주고 A를 물으면
    #  '위에 아무도 없고 A가 전부' 가 되어 늘 상위 50% 로 나온다.
    #  그건 값이 아니라 우연이다 — 없는 것으로 본다.
    if len(order) < 2 or a not in order:
        return None
    vals = []
    for k in order:
        try:
            v = float(str(dist[k]).replace("%", "").strip())
        except (TypeError, ValueError):
            return None
        if v < 0:
            return None
        vals.append(v)
    tot = sum(vals)
    if tot <= 0:
        return None
    #  합이 100 이 아니어도(반올림·일부 누락) 비율로 정규화해 쓴다
    above = 0.0
    for k, v in zip(order, vals):
        if k == a:
            return round(100.0 * (above + v / 2.0) / tot, 3)
        above += v
    return None


def _norm_cdf(z):
    return 0.5 * (1.0 + _erf(z / _SQRT2))


def pct_from_z(raw, mean, sd):
    """원점수·과목평균·표준편차 → 상위 백분위(작을수록 우수)."""
    try:
        r, m, s = float(raw), float(mean), float(sd)
    except (TypeError, ValueError):
        return None
    if s <= 0:
        return None
    z = (r - m) / s
    if z > 4 or z < -4:
        z = max(-4.0, min(4.0, z))
    return round(100.0 * (1.0 - _norm_cdf(z)), 3)


#  연세대가 적어 둔 Z 규칙 — 소수 첫째 자리까지 반올림하고, 3.0 을
#  넘거나 -3.0 보다 작으면 각각 3.0 · -3.0 으로 본다(인쇄 57쪽).
#  우리 `pct_from_z` 는 반올림 없이 ±4 로 자르므로 값이 조금 다르다.
#  대학이 적은 규칙이 있으면 그 규칙을 쓴다.
def pct_from_z_round(raw, mean, sd, clamp=3.0, nd=1):
    """원점수·평균·표준편차 → 석차백분율(0~100, 작을수록 우수).

    Z 를 반올림한 뒤 표준정규로 넘긴다 — 요강이 싣는 Z-석차백분율
    표(3.0→0.0013, 1.5→0.0668, 0.0→0.5000 …)가 그렇게 만들어졌다.
    """
    try:
        r, m, sd_ = float(raw), float(mean), float(sd)
    except (TypeError, ValueError):
        return None
    if sd_ <= 0:
        return None
    z = (r - m) / sd_
    z = max(-clamp, min(clamp, z))
    z = round(z, nd)
    return round(100.0 * (1.0 - _norm_cdf(z)), 4)


def guess_five(subjects):
    """성적표가 스스로 말하는 등급 체계. (5등급인가, 근거).

    2022 개정 교육과정(2025년 고1~)은 석차등급이 5등급이고 성취평가가
    A~E 5단계다. **등급 숫자만으로는 못 가린다** — 9등급제에서도 1~5만
    받을 수 있다. 그래서 성적표에만 있는 표시를 본다.

    이걸 놓치면 5등급 1등급(상위 10%)을 9등급 1등급(상위 4%)으로 읽어
    실제보다 좋게 본다 — 학생이 못 갈 곳을 갈 수 있다고 읽는 쪽이다.
    """
    for s in subjects or []:
        if (s.get("type") or "").strip() == "융합선택":
            return True, "'융합선택' 과목이 있습니다 (2022 개정 교육과정)"
        for f in ("dstD", "dstE"):
            if any(str(v or "").strip() for v in (s.get(f) or {}).values()):
                return True, "성취도별 분포에 D·E 가 있습니다 (5단계 성취평가)"
        for v in (s.get("ach") or {}).values():
            if str(v or "").strip().upper() in ("D", "E"):
                return True, "성취도에 D·E 가 있습니다 (5단계 성취평가)"
    return False, ""


def subject_grade(rec, scale=9):
    """과목 한 학기 성적 → (등급, 근거).

    rec 은 {"grade","ach","raw","mean","sd","dist"} 중 있는 것만 준다.
    """
    g = rec.get("grade")
    if g not in (None, ""):
        try:
            return float(g), "seokcha"
        except (TypeError, ValueError):
            pass
    p = pct_from_dist(rec.get("ach"), rec.get("dist") or {})
    if p is not None:
        return grade_from_pct(p, scale), "dist"
    p = pct_from_z(rec.get("raw"), rec.get("mean"), rec.get("sd"))
    if p is not None:
        return grade_from_pct(p, scale), "zscore"
    a = (rec.get("ach") or "").strip().upper()
    g = achievement_grade(a, scale)
    if g is not None:
        return g, "fixed"
    return None, None


def convert_5to9(g):
    """5등급 성적(1~5, 소수 가능)을 9등급 척도로 근사 환산."""
    try:
        g = float(g)
    except (TypeError, ValueError):
        return g
    if g <= 1:
        return _5TO9[1]
    if g >= 5:
        return _5TO9[5]
    lo = int(g); hi = lo + 1
    return round(_5TO9[lo] + (_5TO9[hi] - _5TO9[lo]) * (g - lo), 3)


def _naesin_avg(student):
    num = den = 0.0
    for k, v in (student.get("naesin") or {}).items():
        if k == "한국사":
            continue
        g = None
        u = 1.0
        if isinstance(v, dict):
            g = v.get("grade")
            u = float(v.get("units") or 1.0)
        elif isinstance(v, (int, float)):
            g = v
        if isinstance(g, (int, float)):
            num += g * u
            den += u
    return round(num / den, 3) if den > 0 else None


# 밴드 정의: (라벨, 색)
BANDS = ["안정", "적정", "소신", "위험", "매우위험"]

#  어디가 입결 컷의 등급 체계. 2027학년도까지 합격자는 전부 9등급제다.
IPGYEOL_CUT_SYSTEM = 9


#  5등급 평균 ↔ 9등급 평균. 실제 학생 성적에서 나온 값을 잇는다.
#    1.0~3.0  경기진학지도협의회 배치표 — 63개교 16,110명, 고1 두 학기
#             12과목. 1/12 간격 25점 (베리타스알파 2026.03.17)
#    4.0      광주시교육청 — 51개교 10,800명 (교육을 비추다 2026.04.14)
#    5.0      자료가 없어 _5TO9 의 값
#  1.0 은 부산(세 학기) 1.28 · 경기 1.39 · 광주 1.51 로 갈린다. 가운데이고
#  표가 가장 촘촘한 경기를 쓴다. 학기가 쌓일수록 낮아진다.
_AVG_1TO3 = (
    1.39, 1.53, 1.73, 1.87, 2.03, 2.18, 2.31, 2.45, 2.61,
    2.73, 2.88, 3.00, 3.16, 3.28, 3.41, 3.54, 3.68, 3.80,
    3.95, 4.08, 4.21, 4.34, 4.48, 4.61, 4.75,
)
AVG_5TO9 = tuple((1 + i / 12, v) for i, v in enumerate(_AVG_1TO3)) + (
    (4.0, 6.59), (5.0, 8.3))


def avg_5to9(avg):
    """5등급제 **평균**을 9등급제 평균으로 옮긴다."""
    if avg <= AVG_5TO9[0][0]:
        return AVG_5TO9[0][1]
    for (a, x), (b, y) in zip(AVG_5TO9, AVG_5TO9[1:]):
        if avg <= b:
            return round(x + (y - x) * (avg - a) / (b - a), 3)
    return AVG_5TO9[-1][1]


def naesin_avg_on_cut(student):
    """입결 컷과 견줄 내신 평균 — **컷의 체계(9등급)로 옮긴 뒤의 평균**.

    체질 ① 이후 학생 성적은 제 체계 그대로 엔진에 온다. 교과 환산은
    `gyogwa.to_scale_system` 이 표마다 옮겨 주지만, 밴드는 5등급 평균을
    9등급 컷에서 그대로 빼고 있었다. 5등급 2.10(≈9등급 3.03)이 컷 2.6
    학과에서 '위험' 대신 '안정' 으로 나왔다.

    **평균을 옮긴다.** 과목마다 옮기면(1등급=1.8) 전 과목 1등급이 1.8 이
    된다. 그런 학생은 실제로 1.3~1.5 다 — 1등급(상위 10%) 안에서도 위쪽에
    몰려 있기 때문이다. 대학 환산표에 넣을 때는 그대로 과목마다 옮긴다
    (`gyogwa.to_scale_system`) — 표가 과목 등급을 묻는다.

    반환: (컷 체계 평균, 학생 체계 평균, 학생 체계)
    """
    sys_ = int(student.get("grade_system") or 9)
    own = _naesin_avg(student)
    if sys_ == IPGYEOL_CUT_SYSTEM or own is None:
        return own, own, sys_
    #  옮길 길이 없으면 견주지 않는다
    return (avg_5to9(own) if sys_ == 5 else None), own, sys_


#  ── 학생의 세 축 (모바일 student.dart 와 같은 규칙) ───────────────
#
#    ① 내신 교육과정 → 내신 체계 9/5등급
#    ② 지원 학년도   → 수능 체제(2028~ 통합형), 자료 연도
#    ③ 졸업 여부·졸업 연도 → 지원자격, 대학별 졸업생 내신 처리
#
#  2015 이수 N수생은 9등급 내신으로 2028 통합수능을 친다. '교육과정'
#  하나로 묶으면 그 학생을 틀리게 본다. docs/2015_2022_전환_정리.md
TARGET_YEARS = (2027, 2028)
UNIFIED_SUNEUNG_YEAR = 2028
LAST_GRAD_2015 = 2027


def grad_year_choices(is22, target_year):
    hi = target_year - 1 if is22 else min(target_year - 1, LAST_GRAD_2015)
    return [hi - i for i in range(5)]


def normalize_axes(is22, target_year, graduate, grad_year):
    """세 축을 말이 되는 조합으로 맞춘다 → (target_year, graduate, grad_year, locked).

    고른 것을 거스르는 건 **있을 수 없는 조합**일 때뿐이다.
      2022 개정 내신 → 2028학년도부터(2025 고1 첫 세대), 2028이면 재학생
      2015 개정 · 2028 → 졸업생(N수) — 2015 이수자는 2027년 2월에 끝난다
    grad_year 는 **실제 졸업(예정) 연도**를 돌려준다(졸업예정자는 target_year).
    """
    if is22 and target_year < UNIFIED_SUNEUNG_YEAR:
        target_year = UNIFIED_SUNEUNG_YEAR
    locked = False
    if is22 and target_year == UNIFIED_SUNEUNG_YEAR:
        graduate, locked = False, True
    if not is22 and target_year > LAST_GRAD_2015:
        graduate, locked = True, True
    if graduate:
        ch = grad_year_choices(is22, target_year)
        if grad_year not in ch:
            grad_year = ch[0]
    else:
        grad_year = target_year
    return target_year, graduate, grad_year, locked


def axes_payload(is22, target_year, graduate, grad_year):
    """엔진에 보낼 세 축 값 — student 딕셔너리에 그대로 펴 넣는다."""
    target_year, graduate, grad_year, _ = normalize_axes(
        is22, target_year, graduate, grad_year)
    return {"grade_system": 5 if is22 else 9, "target_year": target_year,
            "graduate": graduate, "grad_year": grad_year}


def data_year_gap_notice(target_year, data_years):
    """지원 학년도보다 자료 학년도가 이르면 그 사실을 한 문단으로. 같으면 None."""
    ys = {int(y) for y in data_years if isinstance(y, (int, float))}
    if not ys or max(ys) >= target_year:
        return None
    newest = max(ys)
    return f"판정은 {newest}학년도 요강 기준 · {target_year}학년도 요강 미발표"


def preview_2028_for(univ, unit):
    """이 학과에 해당하는 '2028학년도에 바뀌는 것' (tools/curated_2028.py).

    의약계열 항목(`units` 정규식)은 그 학과에만, 나머지는 대학 전체에.
    계산에는 쓰지 않는다 — 글로 보여 줄 뿐이다.
    """
    pv = univ.get("preview_2028")
    if not isinstance(pv, dict):
        return None
    name = unit.get("unit") or ""
    items = [dict(e) for e in (pv.get("items") or [])
             if isinstance(e, dict)
             and (not e.get("units") or re.search(e["units"], name))]
    if not items:
        return None
    return {"as_of": pv.get("as_of"), "basis": pv.get("basis"),
            "sources": pv.get("sources"), "items": items}


def rec_2028_for(univ, unit):
    """이 학과의 2028 권장과목 (tools/curated_rec.py). 계산에는 쓰지 않는다."""
    r = univ.get("rec_2028")
    if not isinstance(r, dict):
        return None
    i = (r.get("map") or {}).get(unit.get("unit"))
    rows = r.get("rows") or []
    if not isinstance(i, int) or not 0 <= i < len(rows):
        return None
    return {"basis": r.get("basis"), "source": r.get("source"), "parts": rows[i]}


def rec_lines(rec, taken=()):
    """권장과목을 글로 → [(이름표, 글)]. 들은 과목에는 ✓ 를 붙인다."""
    key = lambda s: str(s).replace(" ", "")
    have = set(key(t) for t in taken)
    out = []
    for p in (rec or {}).get("parts") or []:
        segs = []
        for g in p.get("g") or []:
            c, n, t = g.get("c") or [], g.get("n"), g.get("t") or ""
            got = [x for x in c if key(x) in have]
            #  제2외국어처럼 고를 것이 수십이면 들은 과목만 적는다
            show = got if len(c) > 12 else c
            body = " · ".join(("✓" if x in got else "") + x for x in show)
            if n:
                body = "%s %d과목 이상%s" % (t or "다음 중", n, ": " + body if body else "")
            segs.append(body or t)
        if p.get("x"):
            segs.append(p["x"])
        out.append(("핵심과목" if p.get("k") == "핵심" else "권장과목",
                    " / ".join(segs)))
    return out


def eligibility_failure(elig, student):
    """지원자격(졸업 여부·졸업 연도)에 걸리면 그 이유를, 아니면 None.

    2028학년도에는 졸업예정자만 받는 전형(고려대 정시 교과우수, 국민대
    교과우수자 Ⅰ)과 졸업생만 받는 전형(국민대 Ⅱ)이 생겼다. 형식:

      {"grad": "expected_only" | "graduates_only",
       "grad_from": 2022, "grad_to": 2027,     # 졸업 연도(2월) 범위
       "label": "2028년 2월 졸업예정자만"}

    학생이 졸업 연도를 안 보낸 경우(예전 저장본)는 **판정하지 않는다** —
    모르는 것을 '지원불가' 로 읽으면 갈 수 있는 곳을 숨긴다.
    """
    if not elig:
        return None
    gy = student.get("grad_year")
    grad = student.get("graduate")
    if not isinstance(gy, int) or not isinstance(grad, bool):
        return None
    label = elig.get("label") or ""
    kind = elig.get("grad")
    if kind == "expected_only" and grad:
        return label or "졸업예정자만 지원"
    if kind == "graduates_only" and not grad:
        return label or "졸업생만 지원"
    lo, hi = elig.get("grad_from"), elig.get("grad_to")
    if isinstance(lo, int) and gy < lo:
        return label or f"{lo}년 이후 졸업자만 지원"
    if isinstance(hi, int) and gy > hi:
        return label or f"{hi}년 이전 졸업자만 지원"
    return None


def _navg_label(cut_avg, own_avg, sys_):
    """근거 칸에 적을 내신. 5등급제 학생이면 자기 숫자와 옮긴 숫자를 함께."""
    if sys_ == IPGYEOL_CUT_SYSTEM:
        return f"{cut_avg:.2f}"
    return f"{own_avg:.2f}({sys_}등급제)→9등급 {cut_avg:.2f}"


def _band_by_cut(diff):
    """컷 − 내신(+면 학생이 우수) → (밴드, 점수)."""
    if diff >= 0.5:
        return "안정", 90
    if diff >= 0.0:
        return "적정", 72
    if diff >= -0.3:
        return "소신", 55
    if diff >= -0.7:
        return "위험", 35
    return "매우위험", 15


def _cut_ref(unit):
    """컷이 없는 학과에 붙은 견줄 값(`cutref.py`). 없으면 None."""
    r = (unit or {}).get("cut_ref") if features.IPGYEOL_ENABLED else None
    return r if isinstance(r, dict) and \
        isinstance(r.get("cut"), (int, float)) else None


def admission_band(su, gy, student, unit):
    """
    합격 가능성 밴드. 반환: (band, score, basis) — BANDS 또는 특수라벨.

    이 학과의 작년 컷 → 없으면 비슷한 학과들의 컷(`cut_ref`) → 그것도 없으면
    판정보류. **환산점수나 최저 여유로 밴드를 만들지 않는다** — 환산점수는
    만점 가까이 몰려 있어 3등급 학생에게 의대를 '안정' 이라 했다.
    """
    st = su.get("status")
    if st == "fail":
        return ("지원불가", 0, "수능최저 미충족")
    if st == "unknown":
        return ("판정보류", None, "성적/조건 정보 부족")

    cut = (unit.get("ipgyeol_naesin") if unit else None) if features.IPGYEOL_ENABLED else None
    #  컷은 9등급이다 — 학생 평균도 9등급으로 옮겨서 견준다
    navg, own_avg, gsys = naesin_avg_on_cut(student)
    if navg is None:
        return ("판정보류", None, "내신 입력 시 판정")
    nl = _navg_label(navg, own_avg, gsys)
    if cut is not None:
        diff = cut - navg
        band, score = _band_by_cut(diff)
        more = "여유 " if diff >= 0 else ""
        return (band, score, f"내신 {nl} vs 컷 {cut} ({more}{diff:+.2f})")
    ref = _cut_ref(unit)
    if ref is None:
        return ("판정보류", None, "견줄 작년 합격컷 없음")
    diff = ref["cut"] - navg
    band, score = _band_by_cut(diff)
    if band == "안정":       # 이 학과의 컷이 아니다
        band, score = "적정", 72
    return (band, score, f"내신 {nl} vs {ref.get('from')} "
                         f"{ref.get('n')}곳 추정 컷 {ref['cut']} ({diff:+.2f})")


#  판정이 무엇에 근거했는지. 라벨은 모바일(app_constants.dart)과 같은 말을 쓴다.
BAND_SOURCE_LABEL = {
    "jeongsi": "작년 정시 70%컷 기준",
    "ipgyeol": "작년 합격컷 기준",
    "heuristic": "비슷한 학과 컷으로 추정",
    "nocut": "견줄 합격컷 없음",
    "nograde": "내신 입력 전",
    "skill": "논술·실기 점수로 선발",
    "blocked": "판정 불가",
}
BAND_SOURCE_DETAIL = {
    "jeongsi": "어디가에 공개된 작년 정시 70%컷 평균백분위와 비교했습니다.",
    "ipgyeol": "어디가에 공개된 작년 합격자 70%컷 내신과 비교했습니다. "
               "실제 합격 결과라 신뢰도가 높습니다.",
    "heuristic": "이 학과의 작년 합격컷이 없어, 같은 전형 유형 다른 학과들의 "
                 "컷과 비교했습니다. 실제와 다를 수 있어 '안정' 으로는 "
                 "표시하지 않습니다.",
    "nocut": "이 학과와 견줄 작년 합격컷이 없어 판정하지 않고 수능최저만 "
             "봤습니다.",
    "nograde": "내신을 넣으면 작년 합격컷과 비교합니다.",
    "skill": "논술·실기 점수가 합격을 가르는 전형입니다. 어디가는 이 전형의 "
             "결과를 공개하지 않아, 내신으로는 판정하지 않고 수능최저만 봤습니다.",
    "blocked": "수능최저 미충족 또는 성적 정보 부족으로 판정할 수 없습니다.",
}

#  논술·실기는 논술·실기 점수가 합격을 가른다. 내신만으로 밴드를 매기면
#  학생이 갈 수 있는 전형을 지레 포기하거나, 반대로 믿는다. 작년 결과도
#  어디가에 없다 — 있던 컷은 같은 학과의 교과·종합 것이었다.
SKILL_CATEGORIES = ("논술", "실기")

#  밴드를 매기지 않은 근거 — 화면에서 회색. 검증된 초록으로 보이면 안 된다.
BAND_SOURCE_HOLD = ("skill", "nocut", "nograde")


def band_source(su, gy, student, unit, is_jeongsi):
    """이 판정이 무엇에 근거했는가.

    모바일은 처음부터 이걸 화면에 배지로 보여줬는데 **PC 에는 아예 없었다.**
    발행본을 세어 보니 수시 판정의 36% 가 `heuristic`(추정)이다. 학생이
    그걸 모르고 보면 추정값을 합격컷 대조와 같은 무게로 믿는다.

    `admission_band` 와 **같은 조건**으로 판단해야 표시가 실제 판정과
    어긋나지 않는다.
    """
    if is_jeongsi:
        return "jeongsi"
    st = (su or {}).get("status")
    if st in ("fail", "unknown"):
        return "blocked"
    if naesin_avg_on_cut(student)[0] is None:
        return "nograde"
    cut = (unit.get("ipgyeol_naesin") if unit else None) \
        if features.IPGYEOL_ENABLED else None
    if cut is not None:
        return "ipgyeol"
    return "heuristic" if _cut_ref(unit) else "nocut"


def _student_pct_avg(student):
    """학생 수능 평균백분위(국어·수학·탐구 평균). 입력 없으면 None."""
    b = student.get("baekbunwi") or {}
    vals = [b.get(k) for k in ("국어", "수학", "탐구") if isinstance(b.get(k), (int, float))]
    if len(vals) < 2:
        return None
    return sum(vals) / len(vals)


#  정시 가중 판정에 쓰는 영역 — 영어는 뺀다(컷이 등급이라 백분위와
#  섞을 수 없다). 한국사도 대개 감점이라 뺀다.
_JS_AREAS = ("국어", "수학", "탐구")

#  예체능 학과인가 — 이름이나 단과대학으로 가린다
_JS_ARTS = re.compile(u"음악|미술|체육|무용|디자인|연극|영화|조소|회화|"
                      u"조각|작곡|성악|기악|관현악|실용음악|스포츠|"
                      u"예술|공예|도예|사진|만화|애니메이션|뮤지컬|연기")
#  이 덩어리가 **예체능 전용**이라고 적었나
_JS_ARTSONLY = re.compile(u"예\\s*체\\s*능|예능계|체능계|음악계|미술계|"
                          u"체육계|무용계")
#  **'대학수학능력시험' 안에 '대학' 이 들어 있다.** 이름이 붙었는지
#  보는 눈이 이 말에 걸리면, 표 제목뿐인 덩어리도 '이름 있음' 이 되어
#  그 대학 전체의 규칙을 아무에게도 못 쓴다(건국대 글로컬 22줄).
#  '(단, 의예과는 표준점수 반영)' 같은 곁말도 모집단위 이름이 아니다.
_JS_NOTNAME = re.compile(u"대\\s*학\\s*수\\s*학\\s*능\\s*력\\s*시\\s*험"
                         u"|수\\s*학\\s*능\\s*력\\s*시\\s*험"
                         u"|\\(\\s*단[,，][^)]*\\)")


def _js_isnamed(sc):
    """이 덩어리가 모집단위를 가릴 이름을 달고 있나."""
    return bool(_JS_NAMED.search(_JS_NOTNAME.sub(u" ", sc or u"")))


def _js_gye(scope):
    """이 덩어리는 어느 계열 것인가 — 줄 이름에 **먼저** 나오는 말."""
    i, j = (scope or "").find("자연"), (scope or "").find("인문")
    if i < 0 and j < 0:
        return None
    if i < 0:
        return "인문"
    if j < 0:
        return "자연"
    return "자연" if i < j else "인문"


#  모집단위를 가릴 수 있는 이름이 적혀 있나(표 제목뿐이면 아니다)
_JS_NAMED = re.compile(u"대학|학부|학과|전공|계열|중심|인문|자연|예체능|"
                       u"예능|체능|의예|한의예|치의예|약학|간호|교육과|"
                       u"디자인|음악|미술|무용|연극|영화|유형")


def js_pick_ratio(js_spec, unit):
    """이 모집단위에 걸리는 영역별 반영비율 한 덩어리.

    대학은 계열마다 다른 비율을 쓴다(한양대 자연 수학 40% · 인문 30%).
    어느 것을 쓸지 못 고르면 **아무것도 돌려주지 않는다** — 틀린 비율로
    계산하느니 예전 방식으로 물러나는 편이 낫다.

    눈을 차례로 보는 방식은 한 눈에서 여럿이 걸리면 포기했다. 아주대
    간호학과(자연)는 '자연1 … 간호대학' 과 '인문1 … 간호대학(일반전형4)'
    둘 다 단과대학이 맞아 못 골랐다. 계열까지 같이 보면 분명한데도.

    그래서 눈마다 점수를 주고 **가장 높은 하나가 유일할 때만** 쓴다.
    """
    blocks = [b for b in ((js_spec or {}).get("ratios") or [])
              if isinstance(b.get("areas"), dict)]
    return _js_best(blocks, unit)


def _js_best(blocks, unit):
    """여러 덩어리 가운데 이 모집단위에 걸리는 하나. 못 고르면 None.

    고정 비율에도 선택형에도 같은 눈을 쓴다 — 어느 쪽이든 물음은
    똑같다. '요강의 이 줄이 이 학생의 줄인가.'
    """
    if not blocks:
        return None, None

    gy = (unit.get("gyeyeol") or "").strip()
    want = "자연" if "자연" in gy else ("인문" if "인문" in gy else None)
    nm = (unit.get("unit") or "").strip()
    col = (unit.get("college") or "").strip()
    arts = bool(_JS_ARTS.search(nm + " " + col))

    best, second, pick = -1, -1, None
    plain = [b for b in blocks
             if not _js_isnamed(b.get("scope_match") or b.get("scope") or "")]
    for b in blocks:
        sc = b.get("scope_match") or b.get("scope") or ""
        #  **예체능 비율은 예체능 학과의 것이다.** 충남대 '음악계
        #  국60 수20 탐20' 이 경상대학 학생에게 걸리면 안 된다.
        if _JS_ARTSONLY.search(sc) and not arts:
            continue
        pt = 0
        if len(nm) >= 2 and nm in sc:
            pt += 3
        if len(col) >= 2 and col in sc:
            pt += 2
        #  **계열은 줄 이름에서 먼저 나오는 말로 본다.** 그냥 들어
        #  있는지만 보면 동국대 '자연계열 / 컴퓨터·AI학부(인문)' 가
        #  인문 학과에도 걸려 인문 덩어리와 비겼다. 괄호 안의 '(인문)'
        #  은 그 줄이 인문 것이라는 뜻이 아니라 그 학과를 가리키는
        #  꼬리표다. 줄의 계열은 **앞에** 적힌다.
        if want and _js_gye(b.get("scope") or sc) == want:
            pt += 2
        if arts and _JS_ARTSONLY.search(sc):
            pt += 2
        if re.search(u"계열\\s*구분\\s*없|전\\s*모집단위", sc):
            pt += 1
        if pt > best:
            second, best, pick = best, pt, b
        elif pt > second:
            second = pt
    #  **이름을 하나도 안 적은 덩어리가 꼭 하나면 그것이 기본이다.**
    #  서울대는 모집단위마다 국100·수120·탐80 을 그대로 다시 적고,
    #  디자인과만 한 번 100·100·100 이라고 적는다. 디자인과가 아닌
    #  학생에게는 이름 없는 쪽이 그 대학의 규칙이다. 나머지가 모두
    #  이름을 달고 있을 때만 쓴다 — 연세대처럼 둘 다 이름이 있으면
    #  물러나는 편이 낫다.
    #
    #  **덩어리가 하나뿐이어도 묻지 않고 쓰면 안 된다.** 예전에는
    #  하나면 그냥 썼다. 그런데 요강에서 건져 낸 유일한 덩어리가
    #  '의예과' 것인 대학이 있다 — 성균관대 33줄, 순천향대 51줄,
    #  건양대 16줄이 의예과·의학과 비율로 재어지고 있었다. 나머지
    #  모집단위의 규칙(우수 2개 영역, 최고 3개 각 33.3%)은 모양이
    #  아예 달라서, 그 하나를 모두에게 씌우면 전혀 다른 값이 나온다.
    #  이름이 없는 덩어리(= 그 대학 전체의 규칙)일 때만 그냥 쓴다.
    if best <= 0 and len(plain) == 1:
        return plain[0], (plain[0].get("scope") or "")
    if best <= 0 or best == second:
        return None, None
    return pick, (pick.get("scope") or "")

def _weighted(vals, ratio):
    """Σ(값 × 비율) / Σ(비율). 값이 둘 미만이면 None."""
    num = den = 0.0
    used = 0
    for a in _JS_AREAS:
        v, w = vals.get(a), ratio.get(a)
        if not isinstance(v, (int, float)) or not isinstance(w, (int, float)):
            continue
        if w <= 0:
            continue
        num += v * w
        den += w
        used += 1
    if used < 2 or den <= 0:
        return None
    return num / den


def js_pick_shape(js_spec, unit):
    """고정 비율이 없을 때 쓸 선택형·무리별 우수순 한 덩어리.

    고정형과 같은 이유로, 어느 것을 쓸지 못 고르면 돌려주지 않는다.
    """
    picks = []
    for p in ((js_spec or {}).get("picks") or []):
        if p.get("kind") == "선택":
            pk = p.get("pick") or {}
            #  순위별 비율이 없어도, '정해진 무리 안에서 상위 N개' 면 그
            #  N개를 같은 비율로 본다(한국체대 '국·수·영 3과목 중 상위
            #  2과목'). 어떻게 매기는지 아예 모르는 것과는 다르다.
            if not (pk.get("ranks") or pk.get("same") or pk.get("pool_n")):
                continue
        elif p.get("kind") not in ("무리별우수순", "고정+무리별우수순"):
            continue
        picks.append(p)
    #  **선택형도 여럿일 수 있다.** 성균관대는 한 표 안에서 계열마다
    #  무리가 다르다 — 자유전공·사회과학은 국·수 중 45·35, 의상·
    #  자연과학은 수·탐 중 40·30. 예전에는 '하나뿐일 때만' 썼기에
    #  성균관대 33줄이 통째로 물러나 있었다. 고정 비율과 같은 눈으로
    #  고른다.
    p, scope = _js_best(picks, unit)
    if p is None:
        return None, None
    return p, (scope or p.get("kind") or "")


def _ranked(vals, n, ranks):
    """높은 순으로 앞 N개에 순위 비율을 곱한다.

    대학이 하는 그대로다 — 잘한 영역을 골라 쓴다. 값이 N개보다 적으면
    있는 만큼만 쓰되 둘은 있어야 한다.
    """
    have = sorted((v for v in vals if isinstance(v, (int, float))),
                  reverse=True)
    if len(have) < 2:
        return None
    k = min(n or len(have), len(have))
    take = have[:k]
    ws = (ranks or [])[:k] or [1.0] * k
    if len(ws) < k:
        ws = ws + [ws[-1]] * (k - len(ws))
    num = sum(v * w for v, w in zip(take, ws))
    den = sum(ws)
    return (num / den) if den else None


def _by_shape(shape, vals):
    """선택형·무리별 우수순 한 덩어리로 값 하나를 낸다."""
    kind = shape.get("kind")
    if kind == "선택":
        pk = shape.get("pick") or {}
        n = pk.get("n") or 2
        ranks = pk.get("ranks")
        if not ranks and (pk.get("same") or pk.get("pool_n")):
            ranks = [1.0] * n
        return _ranked([vals.get(a) for a in _JS_AREAS], n, ranks)
    if kind in ("무리별우수순", "고정+무리별우수순"):
        num = den = 0.0
        used = 0
        #  **고정으로 정해진 영역은 그대로 곱한다.** 성균관대
        #  자유전공계열은 국·수 중 잘한 순서로 45·35 를 주고,
        #  탐구 10 · 영어 10 은 고정이다. 영어는 컷이 등급이라
        #  우리 셈에서 빠진다(_JS_AREAS).
        for a, w in (shape.get("fixed") or {}).items():
            v = vals.get(a)
            if a in _JS_AREAS and isinstance(v, (int, float)) and w > 0:
                num += v * w
                den += w
                used += 1
        for g in (shape.get("groups") or []):
            pool = [a for a in (g.get("pool") or []) if a in _JS_AREAS]
            ranks = g.get("ranks") or []
            if not pool or not ranks:
                continue
            have = sorted((vals.get(a) for a in pool
                           if isinstance(vals.get(a), (int, float))),
                          reverse=True)
            for v, w in zip(have, ranks):
                num += v * w
                den += w
                used += 1
        if used < 2 or den <= 0:
            return None
        return num / den
    return None


def _band_of(diff, basis):
    if diff >= 3:
        return ("안정", 90, basis)
    if diff >= 0:
        return ("적정", 72, basis)
    if diff >= -3:
        return ("소신", 55, basis)
    if diff >= -6:
        return ("위험", 35, basis)
    return ("매우위험", 15, basis)


def _js_eng_note(js, student, weight=None):
    """영어는 셈에서 빼는 대신 **따로 적는다**.

    영어 컷은 등급이고 국·수·탐 컷은 백분위라 한 자로 섞을 수 없다.
    그렇다고 아무 말도 안 하면, 영어를 10~30% 보는 대학에서 학생이
    자기 영어가 유리한지 불리한지 모른 채 숫자만 본다.

    요강의 등급 환산표로 점수를 만들어 섞는 길도 있었다. 그런데
    대학마다 만점이 다르고(건국대 200점, 단국대 100점, 충남대 감점)
    비율과 어떻게 맞물리는지도 다르다. 0~100으로 펴서 넣으면 그
    대학의 셈이 아닌 우리 셈이 된다. **없는 정밀도를 지어내느니
    등급 둘을 나란히 보여 주는 편이 낫다.**
    """
    my = (student.get("suneung") or {}).get("영어")
    cut = js.get("eng70")
    if not isinstance(my, (int, float)) or not isinstance(cut, (int, float)):
        return ""
    gap = cut - my                      # 등급은 낮을수록 좋다
    if gap > 0:
        how = "%d등급 앞섭니다" % gap
    elif gap < 0:
        how = "%d등급 뒤집니다" % (-gap)
    else:
        how = "같습니다"
    w = (" · 이 대학 영어 반영 %g%%" % weight) if weight else ""
    return "영어는 내 %g등급 · 70%%컷 %g등급으로 %s%s" % (my, cut, how, w)


def jeongsi_band(unit, student, js_spec=None):
    """정시 판정.

    **되도록 대학이 정한 비율로 견준다.** 어디가 영역별 70%컷과 요강
    반영비율이 둘 다 있으면 양쪽을 같은 비율로 가중한다. 하나라도
    없거나 어느 계열 비율인지 못 고르면 예전처럼 단순 평균으로 본다.
    """
    js = unit.get("js") or {}
    b = student.get("baekbunwi") or {}

    #  ── 가중 판정 ────────────────────────────────────────────────
    blk, scope = js_pick_ratio(js_spec, unit)
    if blk:
        ratio = blk.get("pct") or blk.get("areas") or {}
        cut_vals = {"국어": js.get("pct_kor70"),
                    "수학": js.get("pct_math70"),
                    "탐구": js.get("pct_tam70")}
        sv = _weighted(b, ratio)
        cv = _weighted(cut_vals, ratio)
        if sv is not None and cv is not None:
            diff = sv - cv
            hint = " · ".join("%s %g%%" % (a, ratio[a])
                              for a in _JS_AREAS if a in ratio)
            eng = _js_eng_note(js, student, ratio.get("영어"))
            basis = ("%s 비율로 가중 — 내 %.1f vs 70%%컷 %.1f (%+.1f) "
                     "[%s · 영어는 셈에서 뺐습니다%s]"
                     % (scope or "이 대학", sv, cv, diff, hint,
                        (" — " + eng) if eng else ""))
            return _band_of(diff, basis)

    #  ── 고정 비율이 없으면 선택형으로 ────────────────────────────
    #  목원대처럼 '잘한 N개를 골라 순위별 비율' 로 뽑는 대학이다.
    #  이 모양이야말로 가중이 크게 갈린다 — 한 영역만 아주 잘하면
    #  그것만 뽑아 쓰기 때문이다.
    shape, sname = js_pick_shape(js_spec, unit)
    if shape:
        cut_vals = {"국어": js.get("pct_kor70"),
                    "수학": js.get("pct_math70"),
                    "탐구": js.get("pct_tam70")}
        sv = _by_shape(shape, b)
        cv = _by_shape(shape, cut_vals)
        if sv is not None and cv is not None:
            diff = sv - cv
            eng = _js_eng_note(js, student,
                               (shape.get("fixed") or {}).get("영어"))
            basis = ("%s — 잘한 영역을 골라 셈해서 내 %.1f vs 70%%컷 %.1f "
                     "(%+.1f) [%s · 영어는 셈에서 뺐습니다%s]"
                     % (sname or "이 대학", sv, cv, diff,
                        (shape.get("text") or "")[:70],
                        (" — " + eng) if eng else ""))
            return _band_of(diff, basis)

    #  ── 물러난 자리 — 단순 평균 ──────────────────────────────────
    cut = js.get("pct_avg70")
    savg = _student_pct_avg(student)
    if cut is None:
        return ("판정보류", None, "전년도 백분위 미제출")
    if savg is None:
        return ("판정보류", None, f"70%컷 평균백분위 {cut} (수능 백분위 입력 시 판정)")
    diff = savg - cut  # +면 학생이 우수(백분위 높음)
    eng = _js_eng_note(js, student)
    basis = (f"평균백분위 {savg:.1f} vs 70%컷 {cut} ({diff:+.1f})"
             + (f" [{eng}]" if eng else ""))
    return _band_of(diff, basis)


def eval_unit(univ, track, unit, student):
    rule = model.resolve_suneung(univ, track, unit)
    su = suneung.evaluate(rule, student.get("suneung", {}))
    #  **못 건 조건은 걸었다고도, 안 걸었다고도 말하지 않으면 안 된다.**
    #  2028 수능에는 수학 선택과목이 없어 '미적분·기하 응시자' 조건을
    #  적용할 수 없다. 조용히 넘기면 학생은 그 조건이 지켜진 줄 안다.
    if (suneung.is_2022(student.get("suneung", {}))
            and suneung.has_math_select_cond(rule)):
        su = dict(su)
        su["detail"] = (su.get("detail") or "") + " " + suneung.NOTE_2022
    gy = gyogwa.evaluate(track, student.get("naesin", {}), univ=univ, unit=unit,
                         grade_system=int(student.get("grade_system") or 9))
    # 계열 적합성
    gy_ok = True
    if student.get("gyeyeol") and unit.get("gyeyeol") and unit["gyeyeol"] != "공통":
        gy_ok = (unit["gyeyeol"] == student["gyeyeol"])
    is_jeongsi = (track.get("category") == "정시") or (unit.get("admission_type") == "정시")
    if is_jeongsi:
        band, bscore, bbasis = jeongsi_band(unit, student, univ.get("js_spec"))
    else:
        band, bscore, bbasis = admission_band(su, gy, student, unit)
    bsource = band_source(su, gy, student, unit, is_jeongsi)
    if (not is_jeongsi and track.get("category") in SKILL_CATEGORIES
            and bsource != "blocked"):
        band, bscore = "판정보류", None
        bbasis = f"{track['category']} 전형 — 내신으로 판정 안 함"
        bsource = "skill"
    #  축 ③ — 지원자격. 갈 수 없는 전형을 '안정' 으로 보여 주면 안 된다.
    elig = unit.get("eligibility") or track.get("eligibility")
    elig_fail = eligibility_failure(elig, student)
    if elig_fail:
        band, bscore, bbasis = "지원불가", 0, f"지원자격 — {elig_fail}"
        bsource = "blocked"
    return {
        "univ": univ["name"], "univ_code": univ["code"],
        "year": univ.get("year"),
        "admission_type": (track.get("admission_type") or unit.get("admission_type")
                           or univ.get("admission_type", "수시")),
        "track": track["name"], "category": track["category"],
        "unit": unit["unit"], "gyeyeol": unit.get("gyeyeol"),
        "count": unit.get("count"),
        "gyeyeol_match": gy_ok,
        "suneung": su,
        "gyogwa": gy,
        "method": track.get("method"),
        # 학생이 지원 판단에 필요한 '기준' 원본.
        # gyogwa 는 계산 결과라서 어떤 교과를 어떤 환산표로 봤는지가 안 담긴다.
        "gyogwa_spec": track.get("gyogwa"),
        # 평가 세부사항 — 서류·면접을 무엇으로 나눠 보는가(역량·비율·평가내용).
        # 종합전형은 이게 없으면 '서류 100%' 라는 말밖에 남지 않는다.
        "evaluation": track.get("evaluation"),
        # 같은 점수면 무엇으로 가르는가 — 경계에 선 학생에게 필요하다
        "tiebreak": track.get("tiebreak"),
        # 학교폭력 조치사항 반영 · 면접 방식/시간/문항
        "violence": track.get("violence"),
        "interview": track.get("interview"),
        # 이 학과가 직접 쓴 '이런 학생을 뽑는다' 와 중히 보는 교과
        "injaesang": unit.get("injaesang"),
        "gyogwa_focus": unit.get("gyogwa_focus"),
        "profile_source": unit.get("profile_source"),
        "grade_weights": univ.get("grade_weights"),
        "suneung_groups": univ.get("suneung_groups"),
        #  정시에서 이 대학이 무엇을 보는가 — 영역별 반영비율·활용지표·
        #  영어 등급점수. 지금까지 정시는 어디가 70%컷만 보여 줬고 요강은
        #  한 줄도 안 봤다. 같은 백분위라도 대학마다 전혀 다른 자리에 선다.
        "js_spec": (univ.get("js_spec") if is_jeongsi else None),
        "auto": bool(univ.get("auto") or track.get("auto")),
        "confidence": (rule or {}).get("confidence") if rule else None,
        "eligibility": elig,
        "eligibility_fail": elig_fail,
        "preview_2028": preview_2028_for(univ, unit),
        "rec_2028": rec_2028_for(univ, unit),
        "band": band, "band_score": bscore, "band_basis": bbasis,
        # 이 판정이 무엇에 근거했는가 — 추정인지 작년 컷 대조인지
        "band_source": bsource,
        # 상세/원문 정보
        "college": unit.get("college"),
        "match": unit.get("match"),
        "unit_page": unit.get("unit_page"),
        "rule_page": unit.get("rule_page"),
        "rule_src": unit.get("rule_src"),
        "rule_sentence": unit.get("rule_sentence"),
        #  한 전형 유형 안에서 최저가 갈릴 때의 안내
        "su_note": track.get("su_note"),
        #  일반 학생과 무관한 전형(기회균형·특수교육·재직자 등).
        #  자료에는 두고 화면에서 기본으로 접는다 — 버리면 그 전형으로만
        #  뽑는 학과가 목록에서 사라진다.
        "narrow": bool(track.get("narrow")),
        "rule_label": (rule or {}).get("label") if rule else None,
        "source_file": unit.get("source_file") or univ.get("source_file"),
        # 입결(합격컷)
        #  이 컷이 어느 전형의 것인가 — 요강이 없는 대학은 전형을
        #  어디가 이름대로 나눠 담으므로 하나씩이다
        "ipgyeol_label": unit.get("ipgyeol_label"),
        #  전형별 컷이 갈리는데 어느 전형인지 못 가린 경우 — 전형별
        #  목록을 함께 준다. 한 숫자만 보여주면 학생은 그게 자기
        #  전형의 컷이라고 읽는다.
        "ipgyeol_choices": unit.get("ipgyeol_choices"),
        "ipgyeol_naesin": unit.get("ipgyeol_naesin"),
        #  이 학과의 컷이 없을 때 견준 비슷한 학과들의 컷(화면의 '추정 컷')
        "cut_ref": unit.get("cut_ref"),
        "ipgyeol_low": unit.get("ipgyeol_low"),
        "ipgyeol_type": unit.get("ipgyeol_type"),
        "ipgyeol_page": unit.get("ipgyeol_page"),
        # 어디가 결과공개(전형별 전년도 결과)
        "eodiga": unit.get("eodiga"),
        "eodiga_year": unit.get("eodiga_year"),
        "eodiga_score70": unit.get("eodiga_score70"),
        "eodiga_comp": unit.get("eodiga_comp"),
        # 정시(백분위) 결과
        "js": unit.get("js"),
        "js_records": unit.get("js_records"),
        # 원문 이미지·강조박스(라이트용, publish가 부착)
        "sources": unit.get("sources"),
    }


class BandCompare:
    """화면이 그리는 '나 대 컷' 하나.

    my 는 학생 값(없으면 None), cut 은 작년 70%컷. pct 면 백분위(클수록
    유리), 아니면 9등급 내신(작을수록 유리). gap 은 늘 +가 유리하다.
    """
    __slots__ = ("my", "cut", "pct", "estimated", "weighted")

    def __init__(self, my, cut, pct=False, estimated=False, weighted=False):
        self.my, self.cut, self.pct = my, cut, pct
        self.estimated, self.weighted = estimated, weighted

    @property
    def gap(self):
        if self.my is None:
            return None
        return self.my - self.cut if self.pct else self.cut - self.my

    @property
    def steps(self):
        """밴드가 갈리는 자리 — `_band_by_cut` · `_band_of` 와 같은 값."""
        return (-6, -3, 0, 3) if self.pct else (-0.7, -0.3, 0, 0.5)

    def fmt(self, v):
        return ("%.1f" if self.pct else "%.2f") % v


def band_compare(r, student, naesin_on_cut=None):
    """`eval_unit` 결과에서 '나 대 컷' 을 꺼낸다. 견줄 컷이 없으면 None.

    `admission_band` · `jeongsi_band` 와 같은 길을 간다. 어긋나면 그림의
    점과 판정 이름이 다른 말을 한다(tools/test_viz.py 가 본다).
    모바일 engine.dart 의 bandCompare 와 같다.
    """
    num = lambda v: float(v) if isinstance(v, (int, float)) else None
    if not (r.get("category") == "정시" or r.get("admission_type") == "정시"):
        if r.get("category") in SKILL_CATEGORIES:
            return None
        my = naesin_on_cut if naesin_on_cut is not None \
            else naesin_avg_on_cut(student)[0]
        own = num(r.get("ipgyeol_naesin")) if features.IPGYEOL_ENABLED else None
        if own is not None:
            return BandCompare(my, own)
        ref = _cut_ref(r)
        return BandCompare(my, float(ref["cut"]), estimated=True) if ref else None
    js, b, spec = r.get("js") or {}, student.get("baekbunwi") or {}, r.get("js_spec")
    cuts = {"국어": js.get("pct_kor70"), "수학": js.get("pct_math70"),
            "탐구": js.get("pct_tam70")}
    blk, _ = js_pick_ratio(spec, r)
    if blk:
        ratio = blk.get("pct") or blk.get("areas") or {}
        sv, cv = _weighted(b, ratio), _weighted(cuts, ratio)
        if sv is not None and cv is not None:
            return BandCompare(sv, cv, pct=True, weighted=True)
    shape, _ = js_pick_shape(spec, r)
    if shape:
        sv, cv = _by_shape(shape, b), _by_shape(shape, cuts)
        if sv is not None and cv is not None:
            return BandCompare(sv, cv, pct=True, weighted=True)
    cut = num(js.get("pct_avg70"))
    return None if cut is None else BandCompare(_student_pct_avg(student), cut, pct=True)


def run(student, univs=None, codes=None):
    if univs is None:
        univs = assemble.load_all()
    cats = set(student.get("categories") or [])
    results = []
    for code, univ in univs.items():
        #  `codes` 는 **빈 목록도 뜻이 있다** — '해당하는 대학이 없다'.
        #  예전에는 `if codes and ...` 였다. 빈 목록이 거짓이라 걸러내기를
        #  건너뛰고 전체를 돌려줬고, 화면에서는 대학을 골라도 아무 것도
        #  안 걸러지는 것처럼 보였다. 모바일 엔진은 처음부터 `!= null` 로
        #  판정했는데 PC 만 달랐다.
        if codes is not None and code not in codes:
            continue
        for track in univ.get("tracks", []):
            if cats and track["category"] not in cats:
                continue
            for unit in track.get("units", []):
                results.append(eval_unit(univ, track, unit, student))
    return results


def summarize(r):
    """한 결과의 종합 판정 라벨."""
    if r.get("eligibility_fail"):
        return "지원자격 미충족"
    if not r["gyeyeol_match"]:
        return "계열불일치"
    if r.get("category") == "정시":
        if r.get("band") == "판정보류":
            return "판정보류(백분위)"
        return "지원가능"
    st = r["suneung"]["status"]
    if st == "fail":
        return "수능최저 미충족"
    if st == "unknown":
        return "판정보류(성적부족)"
    # pass 또는 na
    return "지원가능"
