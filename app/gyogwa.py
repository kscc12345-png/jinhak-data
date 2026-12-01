"""
gyogwa.py — 학생부 교과 환산점수 계산.

학생 내신 입력 예 (교과영역별 평균 등급):
  {"국어":2.3, "수학":2.0, "영어":1.8, "사회":2.1, "과학":2.5, "한국사":3.0}
필요 시 이수단위 가중치도 지원:
  {"국어":{"grade":2.3,"units":12}, ...}
"""

import re

#  과목명 → 교과군. 대학 반영교과는 교과군으로 적히는데 학생 성적은
#  과목명으로 들어오므로, 둘을 잇는 사전이 필요하다.
#  (학생이 입력하면서 고른 계통 kind 가 있으면 그걸 먼저 믿는다)
_AREA_PAT = [
    #  좁은 쪽부터. '중국어' 는 '국어' 를, '경제수학' 은 '경제' 를 품는다.
    ("한국사", r"한국사"),
    ("제2외국어", r"중국어|일본어|독일어|프랑스어|스페인어|러시아어|아랍어|"
                r"베트남어|제2외국어"),
    ("한문", r"한문"),
    ("예체능", r"체육|운동|스포츠|음악|미술|연극|무용|합창|관현악|"
              r"디자인|사진|영상제작"),
    ("과학", r"물리|화학공학|화학|생명과학|지구과학|통합과학|과학탐구실험|"
             r"융합과학|과학사|생활과\s*과학|첨단과학|^과학"),
    ("수학", r"수학|미적분|기하|확률과\s*통계|대수|경제\s*수학|"
             r"인공지능\s*수학|실용\s*통계|수학과제\s*탐구|기본\s*수학"),
    ("사회", r"지리|역사|동아시아사|세계사|근현대사|윤리|정치|법과\s*사회|"
             r"경제|사회|문화|철학|심리|교육학|논리학|종교학|"
             r"진로와\s*직업|^사회"),
    ("영어", r"영어|영문학|영미\s*문학|영어권\s*문화"),
    ("국어", r"국어|문학|독서|화법|작문|언어와\s*매체|고전\s*읽기|"
             r"주제\s*탐구\s*독서|문학과\s*영상|직무\s*의사소통|매체\s*의사소통"),
    ("기술·가정", r"기술|가정|정보|소프트웨어|공학|지식\s*재산|"
                r"창의\s*경영|생활\s*과학|농업|해양|수산"),
]

_AREA_RE = [(a, re.compile(p)) for a, p in _AREA_PAT]

#  교과군 이름 자체(학생이 '사회'·'과학' 이라고 적은 경우)
#  '교양' 은 규칙(_AREA_PAT)에는 없다 — 과목명으로는 못 알아본다.
#  학생이 성적표를 보고 직접 고른 경우에만 믿는다.
_AREAS = ({a for a, _ in _AREA_PAT}
          | {"국어", "수학", "영어", "한국사", "교양"})


#  대학이 쓰는 표기 → 우리 교과군.
#
#  우리는 체육·예술을 '예체능' 하나로 묶는다. 그런데 요강은 '체육' 이나
#  '예술' 로 따로 적는다(고려대 교과전형 반영교과). 접어 주지 않으면
#  대학이 체육을 반영한다고 해도 학생의 '운동과 건강' 이 안 붙는다.
_AREA_ALIAS = {
    "체육": "예체능", "예술": "예체능", "음악": "예체능", "미술": "예체능",
    "체육·예술": "예체능", "체육/예술": "예체능", "예체능계": "예체능",
    "기술": "기술·가정", "가정": "기술·가정", "정보": "기술·가정",
    "기술가정": "기술·가정", "기술·가정/정보": "기술·가정",
    "제2외국어/한문": "제2외국어", "외국어": "제2외국어",
    "사회(역사/도덕 포함)": "사회", "사회(역사·도덕 포함)": "사회",
    "과학(과학탐구실험 포함)": "과학",
}


def canon_area(s):
    """교과군 이름을 우리 표기로 접는다. 모르면 그대로 돌려준다."""
    t = (s or "").strip()
    if t in _AREAS:
        return t
    a = _AREA_ALIAS.get(t)
    if a:
        return a
    #  공백만 다른 경우까지 본다 ('기술 · 가정')
    t2 = re.sub(r"\s+", "", t)
    if t2 in _AREAS:
        return t2
    return _AREA_ALIAS.get(t2, t)


def subject_area(name, kind=None):
    """과목명이 어느 교과군인지. kind(입력 시 고른 계통)를 먼저 믿는다."""
    nm = (name or "").strip()
    if nm in _AREAS:
        return nm
    if kind:
        k = canon_area(kind)
        if k in _AREAS:
            return k
    for area, rx in _AREA_RE:
        if rx.search(nm):
            return area
    return None


def all_subjects(student_gyogwa, exclude_areas=None):
    """'전 교과' — 학생이 가진 과목 전부. 뺄 교과군은 exclude_areas 로."""
    skip = set(exclude_areas or [])
    out = []
    for nm, v in student_gyogwa.items():
        kind = v.get("kind") if isinstance(v, dict) else None
        if subject_area(nm, kind) in skip:
            continue
        out.append(nm)
    return out


def expand_subjects(student_gyogwa, subjects):
    """반영교과(교과군) 목록을 **학생이 가진 과목**들로 펼친다.

    대학이 "반영교과 내 학생 이수 전 과목" 이라고 쓰는 그대로다.
    '과학' 을 반영한다면 학생의 물리학Ⅰ·생명과학Ⅰ 이 다 들어간다.
    """
    out, seen = [], set()
    for want0 in subjects:
        #  대학 표기를 우리 교과군으로 접는다 ('체육' → '예체능')
        want = canon_area(want0)
        #  ① 학생이 그 이름 그대로 가지고 있으면 그것(옛 자료 호환)
        if want0 in student_gyogwa and want0 not in seen:
            out.append(want0)
            seen.add(want0)
            #  여기서 멈추면 안 된다. 대학이 '체육' 을 반영한다고 했을 때
            #  학생 과목 중에 마침 '체육' 이 있으면 그 한 과목만 붙고
            #  '운동과 건강' 은 빠졌다. 이름이 맞은 것과 교과군을 펴는
            #  것은 별개다 — 둘 다 한다.
        #  ② 그 교과군에 속하는 과목을 모두
        if want not in _AREAS:
            continue          # 교과군이 아니면 펼 것이 없다
        for nm, v in student_gyogwa.items():
            if nm in seen:
                continue
            kind = v.get("kind") if isinstance(v, dict) else None
            if subject_area(nm, kind) == want:
                out.append(nm)
                seen.add(nm)
    return out


def _get(student_gyogwa, subj, univ=None):
    v = student_gyogwa.get(subj)
    if v is None:
        return None, 0
    if isinstance(v, dict):
        if "achievement" in v:
            ach = v["achievement"].upper() if isinstance(v["achievement"], str) else ""
            grade = {"A": 1.5, "B": 3.5, "C": 5.5}.get(ach, 5.0)
            return grade, v.get("units", 1)
            
        yearly = v.get("yearly_grades")
        if yearly and univ and univ.get("grade_weights"):
            w_dict = univ["grade_weights"].get("weights", {"1": 1, "2": 1, "3": 1})
            tw = 0.0
            w_sum = 0.0
            for y in ["1", "2", "3"]:
                if yearly.get(y) is not None:
                    wy = float(w_dict.get(y, 1))
                    w_sum += yearly[y] * wy
                    tw += wy
            if tw > 0:
                grade = w_sum / tw
                return grade, v.get("units", 1)
                
        return v.get("grade"), v.get("units", 1)
    return v, 1  # 단위 미제공 → 동일가중

def apply_selection_rules(student_gyogwa, subjects, rules, univ=None):
    filtered_subjects = list(subjects)
    for rule in rules:
        group = rule.get("group")
        pick = rule.get("pick")
        n = rule.get("n", 1)
        
        group_subjects = []
        for s in filtered_subjects:
            v = student_gyogwa.get(s)
            kind = v.get("kind") if isinstance(v, dict) else None
            #  '사회' 그룹이면 생활과윤리·한국지리처럼 **그 교과군 과목**을
            #  모은다. 이름에 '사회' 가 들어가는지로 보면 다 놓친다.
            if subject_area(s, kind) == group or group in s:
                group_subjects.append(s)
                
        if pick == "best" and group_subjects:
            def _get_grade(s):
                g, _ = _get(student_gyogwa, s, univ=univ)
                return g if g is not None else 999
            
            group_subjects.sort(key=_get_grade)
            to_keep = set(group_subjects[:n])
            filtered_subjects = [s for s in filtered_subjects if s not in group_subjects or s in to_keep]
            
    return filtered_subjects


def spec_for(g, unit=None):
    """이 모집단위에 적용할 반영교과 설정을 고른다.

    우선순위: 학과명(by_unit) > 단과대학(by_college) > 계열(by_gyeyeol) > 기본
    (동국대는 인문계열이면 사회, 자연계열이면 과학을 본다)
    """
    if not unit:
        return g
    for key, val in (("by_unit", unit.get("unit")),
                     ("by_college", unit.get("college")),
                     ("by_gyeyeol", unit.get("gyeyeol"))):
        table = g.get(key)
        if isinstance(table, dict) and val and val in table:
            sub = table[val]
            merged = dict(g)
            merged.update(sub if isinstance(sub, dict) else {"subjects": sub})
            return merged
    return g


def take_top(student_gyogwa, subjects, n, univ=None):
    """성적 좋은 N개만 남긴다('석차등급 상위 10과목' 같은 경우)."""
    if not n or n <= 0 or len(subjects) <= n:
        return list(subjects)

    def _g(nm):
        g, _ = _get(student_gyogwa, nm, univ=univ)
        return g if g is not None else 999
    #  원래 순서를 지키면서 상위 N만 (화면에 뜨는 순서가 뒤바뀌지 않게)
    keep = set(sorted(subjects, key=_g)[:n])
    return [x for x in subjects if x in keep]


def achievement_of(rec):
    """이 과목의 성취도 한 글자.

    성적표는 학기마다 성취도를 준다(`ach_data`). 과목 하나로 묶을 때는
    **가장 많이 받은 것**을 쓰고, 같으면 나중 학기 것을 쓴다.
    """
    if not isinstance(rec, dict):
        return ""
    one = rec.get("ach") or rec.get("achievement")
    if isinstance(one, str) and one.strip():
        return one.strip().upper()
    data = rec.get("ach_data")
    if not isinstance(data, dict):
        return ""
    cnt, last = {}, ""
    for k in sorted(data):
        v = (data.get(k) or "")
        v = v.strip().upper() if isinstance(v, str) else ""
        if not v:
            continue
        cnt[v] = cnt.get(v, 0) + 1
        last = v
    if not cnt:
        return ""
    best = max(cnt.values())
    tied = [v for v, c in cnt.items() if c == best]
    return last if last in tied else tied[0]


def raw_score_of(rec, name, raw_scale):
    """원점수 환산점수 — 학생이 **실제로 넣은** 원점수로만.

    한국외대는 '등급 환산점수 또는 원점수 환산점수 중 상윗값' 을 쓴다
    (인쇄 38쪽). 표가 교과마다 다르다 — 수학은 80점이 960점이고
    나머지 교과는 85점이 960점이다. 그래서 표를 교과군으로 고른다
    (`raw_scale` = {"수학": {...}, "*": {...}}, 열쇠는 '이 점수 이상').

    `raw_data` 는 쓰지 않는다. 앱이 빈 칸을 50점으로 채워 보내므로,
    그걸로 상윗값을 고르면 6~9등급 학생이 가짜 50점으로 올라간다.
    """
    if not raw_scale or not isinstance(rec, dict):
        return None
    r = rec.get("raw_avg")
    if not isinstance(r, (int, float)):
        return None
    area = subject_area(name, rec.get("kind")) if name else None
    tbl = raw_scale.get(area) or raw_scale.get("*")
    if not tbl:
        return None
    best = None
    for k, v in tbl.items():
        try:
            th, val = float(k), float(v)
        except (TypeError, ValueError):
            continue
        if r >= th and (best is None or th > best[0]):
            best = (th, val)
    return best[1] if best else None


def subject_score(rec, grade, scale, ach_scale=None, raw_scale=None,
                  name=None):
    """과목 하나의 환산점수.

    **석차등급이 없는 과목은 성취도 표로 매긴다.** 대학이 그 표를 따로
    주는데(아주대 A 100·B 98·C 90, 중앙대 진로선택 A 10.00·B 9.43·
    C 8.86) 예전에는 성취도를 등급으로 추측해 등급표에 넣었다.

    **'석차등급이 없다' 는 것을 `grade` 가 비었는지로 알 수 없다.**
    우리는 성취도·원점수에서 등급을 추정해 `grade` 를 늘 채우기
    때문이다. 그 등급을 어떻게 구했는지(`grade_source`)를 봐야 한다 —
    'seokcha' 가 아니면 성적표에 석차등급이 없었다는 뜻이다.
    """
    if ach_scale and isinstance(rec, dict):
        src = (rec.get("grade_source") or "").strip()
        raw = rec.get("grade")
        no_seokcha = (src and src != "seokcha") or raw in (None, "")
        a = achievement_of(rec)
        if no_seokcha and a and a in ach_scale:
            try:
                return float(ach_scale[a])
            except (TypeError, ValueError):
                pass
    sc = scale_score(grade, scale)
    #  **석차등급이 있는 과목은 원점수 환산과 견줘 높은 쪽.**
    #  과목별로 평균 낸 원점수로 고르므로, 학기마다 고르는 요강보다
    #  조금 낮게 나올 수 있다 — 학생을 덜 좋게 보는 쪽이라 둔다.
    if raw_scale and has_seokcha(rec):
        rv = raw_score_of(rec, name, raw_scale)
        if rv is not None and (sc is None or rv > sc):
            return rv
    return sc


def has_seokcha(rec):
    """성적표에 **석차등급이 실제로 적혀 있던** 과목인가.

    `grade` 가 찼는지로는 못 가린다 — 우리는 성취도·원점수에서 추정해
    늘 채우기 때문이다. 어떻게 구했는지(`grade_source`)를 봐야 한다.

    **모르면 있다고 본다.** 옛 저장본에는 이 표시가 없다. 없다고 보면
    멀쩡한 과목이 평균에서 통째로 빠진다.
    """
    if not isinstance(rec, dict):
        return True
    src = (rec.get("grade_source") or "").strip()
    return (not src) or src == "seokcha"


def filter_subjects(student_gyogwa, subjects, g):
    """요강이 '이런 과목은 안 본다' 고 적은 것을 걸러 낸다.

    두 가지다.

      `seokcha_only`  석차등급이 적힌 과목만 (건국대 '진로선택과목은
                      정성평가로만 반영', 중앙대 논술 '석차등급이 없는
                      과목은 반영하지 않음'). **2028학년도에는 이것이
                      거의 모든 대학의 규칙이 된다** — 사회·과학 융합선택
                      9과목에 석차등급이 안 적히고, 그 과목을 아예 안
                      보는 대학이 2028 전형계획에만 일곱 곳이다.
      `type_mix`      비율을 매긴 유형만 본다. 거기 없는 유형은 그
                      대학이 안 보는 과목이다.

    **평균 등급도 같이 걸러야 한다.** 점수에서만 빼면 학생은 '반영교과
    평균 2.3등급' 을 보면서 그 평균에 안 들어간 과목으로 계산된 점수를
    본다.
    """
    out = subjects
    if g.get("seokcha_only"):
        out = [s for s in out if has_seokcha(student_gyogwa.get(s))]
    mix = g.get("type_mix")
    if mix:
        want = set()
        for blk in mix:
            want |= set(blk.get("types") or [])
        if want:
            out = [s for s in out
                   if subject_type(student_gyogwa.get(s)) in want]
    return out


def subject_type(rec):
    """이 과목이 공통인가 일반선택인가 진로선택인가 융합선택인가.

    성적표의 '교과 종류' 칸이다. 2022 개정에서 융합선택이 더해져 넷이
    됐고, **사회·과학 융합선택 9과목은 석차등급이 안 적힌다.**
    """
    if isinstance(rec, dict):
        t = (rec.get("type") or "").strip()
        if t:
            return t
    return u"일반선택"          # 성적표에서 안 고르면 가장 흔한 쪽


#  석차등급이 뜻하는 석차백분율(연세대 인쇄 58쪽 표).
#  Z 로 낸 석차백분율이 이 값을 넘으면(= 더 나쁘면) 이 값을 쓴다.
#  Z 가 학생을 제 등급보다 나쁘게 만들지 못하게 막는 자리다.
GRADE_PCT = {1: 0.04, 2: 0.11, 3: 0.23, 4: 0.40,
             5: 0.60, 6: 0.77, 7: 0.89, 8: 0.96, 9: 1.00}


def z_score_of(rec, grade):
    """Z 점수 환산점수 = 100 × (1 − 석차백분율).

    연세대 추천형 — 공통·일반선택을 '등급점수 50% + Z점수 환산 50%' 로
    본다(인쇄 57쪽). 원점수·평균·표준편차가 있어야 하므로, 학생이 그
    칸을 안 채웠으면 **셀 수 없다**. 지어내지 않고 None 을 돌려준다.

    요강은 한 가지를 더 적는다 — Z 로 낸 석차백분율이 그 과목 석차등급의
    범위를 넘으면 등급 쪽을 쓴다. 성적표에 원점수를 유난히 낮게 받은
    과목 하나가 Z 때문에 통째로 무너지는 것을 막는 장치다.
    """
    if not isinstance(rec, dict):
        return None
    z = rec.get("zpct")
    if not isinstance(z, (int, float)):
        return None
    pct = float(z) / 100.0
    if isinstance(grade, (int, float)):
        cap = GRADE_PCT.get(int(round(float(grade))))
        if cap is not None and pct > cap:
            pct = cap
    return 100.0 * (1.0 - pct)


def _one_part(student_gyogwa, subs, use, scale, ach_scale, univ,
              ignore_units):
    """한 묶음(또는 묶음 안의 한 몫)을 그 지표로 셈한다."""
    use = (use or "").strip()
    if use == u"성취도":
        #  성취도 표가 없으면 지어내지 않고 버린다 — 남은 몫 비율로 간다
        if not ach_scale:
            return None, []
        return reflected_avg(student_gyogwa, subs, univ=univ,
                             ignore_units=ignore_units,
                             scale=scale, ach_scale=ach_scale)
    if use == u"Z환산":
        #  **원점수·평균·표준편차를 안 넣은 학생은 셀 수 없다.**
        num = den = 0.0
        used = []
        for nm in subs:
            g, un = _get(student_gyogwa, nm, univ=univ)
            v = z_score_of(student_gyogwa.get(nm), g)
            if v is None:
                continue
            if ignore_units:
                un = 1
            num += v * un
            den += un
            used.append(nm)
        return ((num / den) if den else None), used
    return reflected_avg(student_gyogwa, subs, univ=univ,
                         ignore_units=ignore_units, scale=scale)


def type_mix_score(student_gyogwa, subjects, blocks, scale,
                   ach_scale=None, univ=None, ignore_units=False):
    """**과목 유형마다 다른 비율**로 묶어 셈한다.

    대학이 요강에 이렇게 적는다 —

        중앙대   공통/일반선택 90%(석차등급) + 진로선택 10%(성취도)
        이화여대 공통/일반선택 80% + 진로선택 20%
        연세대   공통 30% + 일반선택 50% + 진로선택 20%

    2028학년도에는 여기에 융합선택이 더해진다. 그 과목은 석차등급이
    없어서 성취도로만 매기거나 아예 안 보는 대학으로 갈린다 — 그래서
    묶음마다 '무엇으로 매기나(`use`)' 를 따로 적는다.

    **성적이 없는 묶음은 빼고 남은 묶음의 비율로 본다.** 진로선택을
    하나도 안 들은 학생 때문에 나머지까지 버릴 일은 아니다.
    """
    num = den = 0.0
    used = []
    for blk in blocks or []:
        want = set(blk.get("types") or [])
        try:
            w = float(blk.get("weight") or 0)
        except (TypeError, ValueError):
            w = 0.0
        if not want or w <= 0:
            continue
        subs = [s for s in subjects
                if subject_type(student_gyogwa.get(s)) in want]
        #  **묶음마다 반영교과가 다를 수 있다.** 경희대는 공통·일반선택에
        #  한국사를 넣고 진로선택에는 안 넣는다.
        if blk.get("subjects"):
            keep = set(expand_subjects(student_gyogwa, blk["subjects"]))
            subs = [s for s in subs if s in keep]
        #  **'그 유형 중 상위 N과목' 은 유형을 가린 뒤에 고른다.**
        #  경희대 '진로선택 국·영·수·사·과 교과 중 상위 3개 과목'.
        #  2028학년도에는 이 모양이 흔해진다 — 아주대 융합선택 상위 5,
        #  단국대·인하대 상위 3.
        if blk.get("top_n"):
            subs = take_top(student_gyogwa, subs, int(blk["top_n"]),
                            univ=univ)
        if not subs:
            continue
        #  **한 묶음 안에서 지표를 또 나누는 대학이 있다.** 연세대
        #  추천형은 공통·일반선택을 '등급점수 50% + Z점수 환산 50%' 로
        #  본다. 그래서 묶음이 `parts` 를 가질 수 있다.
        parts = blk.get("parts")
        if parts:
            pn = pd = 0.0
            u2 = []
            for pt in parts:
                try:
                    pw = float(pt.get("weight") or 0)
                except (TypeError, ValueError):
                    pw = 0.0
                if pw <= 0:
                    continue
                pa, pu = _one_part(student_gyogwa, subs, pt.get("use"),
                                   scale, ach_scale, univ, ignore_units)
                if pa is None:
                    continue
                pn += pa * pw
                pd += pw
                u2 = u2 or pu
            a = (pn / pd) if pd else None
        else:
            a, u2 = _one_part(student_gyogwa, subs, blk.get("use"),
                              scale, ach_scale, univ, ignore_units)
        if a is None:
            continue
        num += a * w
        den += w
        used += u2
    if den == 0:
        return None, used
    return num / den, used


def reflected_avg(student_gyogwa, subjects, univ=None, weights=None,
                  ignore_units=False, scale=None, ach_scale=None,
                  raw_scale=None):
    """반영교과의 (이수단위 가중) 평균.

    weights 가 있으면 교과군별 가중치를 함께 건다 —
    건국대 연기우수자의 '국어(50%), 영어(50%)' 같은 경우다.

    **`scale` 을 주면 과목마다 환산점수를 내고 그 평균을 돌려준다.**
    요강이 적는 그대로다 —

        동국대(WISE)  Σ(과목별 등급점수 × 이수단위) ÷ Σ(반영교과 이수단위)
        공주대        Σ(과목별 변환점수 × 이수단위) ÷ 반영한 이수단위 합계
        충남대        과목등급점수 = 등급 점수 × 학점(단위)수
        연세대        교과 이수단위 가중 평균하여 반영

    예전에는 **평균 등급을 먼저 내고** 그 평균을 표에 넣었다. 표가
    직선이면 같지만(충남대 100·90·80·70…) 휘어 있으면 다르다. 그리고
    휘는 쪽이 늘 학생에게 후했다 — 한 과목이 나쁠 때 평균부터 내면
    그 절벽이 가려진다. 78개 전형 중 54개가 달라지고, 한국외대·경희대는
    만점의 5.5%였다.
    """
    num = den = 0.0
    used = []
    for s in subjects:
        g, u = _get(student_gyogwa, s, univ=univ)
        if g is None:
            continue
        val = g
        if scale is not None:
            val = subject_score(student_gyogwa.get(s), g, scale, ach_scale,
                                raw_scale=raw_scale, name=s)
            if val is None:
                continue
        if ignore_units:
            u = 1          # '이수단위 미적용'(동국대) — 과목마다 같은 무게
        if weights:
            v = student_gyogwa.get(s)
            kind = v.get("kind") if isinstance(v, dict) else None
            area = subject_area(s, kind)
            w = weights.get(area, weights.get(s))
            if w is None:
                continue          # 가중치를 안 준 교과는 반영하지 않는다
            u = u * float(w)
        num += val * u
        den += u
        used.append(s)
    if den == 0:
        return None, used
    return num / den, used


def group_avg(groups, student_gyogwa, univ=None, ignore_units=False,
              scale=None, ach_scale=None):
    """묶음마다 상위 N과목을 골라 평균을 내고, 묶음 비율대로 합친다.

    배재대는 【국어·영어·수학】 에서 상위 5과목 50%,
    【한국사·사회·과학·제2외국어·한문】 에서 상위 5과목 50% 다.
    교과군 하나마다 고르는 selection_rules 로는 '세 교과군을 합쳐 상위
    5과목' 을 적을 수 없다.

    성적이 없는 묶음은 **빼고 남은 묶음의 비율로** 본다 — 제2외국어를
    안 배운 학생 때문에 나머지 묶음까지 버릴 일은 아니다.
    """
    num = den = 0.0
    used = []
    for blk in groups or []:
        subs = expand_subjects(student_gyogwa, blk.get("subjects") or [])
        n = blk.get("n")
        if n:
            #  '우수한 과목 순 5과목' — 교과군을 가리지 않고 성적 순이다
            subs = take_top(student_gyogwa, subs, int(n), univ=univ)
        a, u = reflected_avg(student_gyogwa, subs, univ=univ,
                             ignore_units=ignore_units,
                             scale=scale, ach_scale=ach_scale)
        w = blk.get("weight", 1)
        try:
            w = float(w)
        except (TypeError, ValueError):
            w = 0.0
        if a is None or w <= 0:
            continue
        num += a * w
        den += w
        used += u
    if den == 0:
        return None, used
    return num / den, used


def scale_system_of(scale):
    """이 환산표가 **몇 등급제**인가. 표 자신에게 묻는다.

    2022 개정 교육과정(2025년 고1~)은 석차등급이 5등급이다. 2028학년도
    요강부터는 대학이 5칸짜리 표를 준다. 그때까지 우리가 가진 표는 전부
    9칸이다(발행본 112개 전부).

    **표를 5칸으로 다시 찍어 통일하면 안 된다.** 대학 표는 급간이 고르지
    않다 — 서울시립대는 1~5등급이 100·99·98·97·96 으로 거의 평평하다가
    6등급부터 90·80·70·0 으로 절벽이다. 5칸만 남기면 그 절벽이 직선으로
    펴져, 만점 대비 최대 12.6% 가 어긋났다(112개 중 87개가 1% 이상).

    그래서 표는 원본 그대로 두고, **학생 성적을 그 표의 체계로 옮긴다.**
    2028 요강이 5칸으로 들어오면 그때는 옮길 일이 없어진다.
    """
    ks = [float(k) for k in (scale or {}) if str(k).replace(".", "").isdigit()]
    if not ks:
        return 9
    return 9 if max(ks) >= 6 else 5


def to_scale_system(student_gyogwa, src, dst):
    """학생 내신을 **과목별로** 다른 등급 체계로 옮긴다.

    평균을 낸 뒤에 옮기면 안 된다 — 환산이 직선이 아니라서 '과목별로
    옮긴 뒤의 평균' 과 '평균을 옮긴 값' 이 다르다. 지금껏 화면 쪽에서
    과목별로 옮겨 왔고, 그 자리를 여기로 가져왔을 뿐이다.
    """
    if src == dst or not student_gyogwa:
        return student_gyogwa
    if src == 5 and dst == 9:
        conv = _engine().convert_5to9
    else:
        #  9 → 5 는 쓸 자리가 없다(대학 표가 5칸인데 학생이 9등급인
        #  경우). 생기면 그때 근거를 갖고 넣는다 — 지금 지어내지 않는다.
        return None
    out = {}
    for nm, v in student_gyogwa.items():
        if not isinstance(v, dict):
            out[nm] = v
            continue
        w = dict(v)
        g = w.get("grade")
        if isinstance(g, (int, float)):
            w["grade"] = conv(g)
        out[nm] = w
    return out


def _engine():
    import engine
    return engine


def scale_score(avg_grade, scale):
    """등급환산표(scale: {"1":100,"2":99,...})로 점수 환산(선형보간)."""
    if avg_grade is None or not scale:
        return None
    pts = sorted((float(k), float(v)) for k, v in scale.items())
    lo = pts[0][0]; hi = pts[-1][0]
    if avg_grade <= lo:
        return pts[0][1]
    if avg_grade >= hi:
        return pts[-1][1]
    for (g1, s1), (g2, s2) in zip(pts, pts[1:]):
        if g1 <= avg_grade <= g2:
            r = (avg_grade - g1) / (g2 - g1)
            return s1 + r * (s2 - s1)
    return None


def b_penalty_of(student_gyogwa, a_subjects, maxp, univ=None):
    """반영교과 **밖의** 과목으로 깎는 점수.

    연세대 추천형(인쇄 58쪽) —

        반영과목 B 감점 = (B 중 석차등급 9등급 또는 성취도 C인 과목의
                          이수단위 합) ÷ (B 이수단위 합) × 5

    B 는 반영과목 A(국·수·영·사·과)를 뺀 나머지 전부다. 체육·예술·
    기술가정·제2외국어·한문 같은 과목을 아예 안 본다고 생각하기 쉬운데,
    **아주 못 받은 과목은 깎인다.**

    석차등급이 있는 과목은 등급으로, 없는 과목(체육·예술·진로선택의
    3단계 성취도)은 성취도 C 로 가린다. 과목별로 평균 낸 등급을 쓰므로
    8.5 이상이면 9등급 학기가 섞였다고 보고 깎는다 — 학기마다 보는 요강
    보다 조금 엄하게 나올 수 있다. 덜 좋게 보는 쪽이라 둔다.
    """
    a_set = set(a_subjects or [])
    num = den = 0.0
    hit = []
    for nm, rec in (student_gyogwa or {}).items():
        if nm in a_set or not isinstance(rec, dict):
            continue
        g, un = _get(student_gyogwa, nm, univ=univ)
        if g is None and not achievement_of(rec):
            continue                      # 이수/미이수 — 반영하지 않음
        try:
            un = float(un or 1)
        except (TypeError, ValueError):
            un = 1.0
        if has_seokcha(rec) and isinstance(g, (int, float)):
            bad = g >= 8.5
        else:
            bad = achievement_of(rec) in ("C", "E")
        den += un
        if bad:
            num += un
            hit.append(nm)
    if den <= 0:
        return 0.0, hit
    return float(maxp) * num / den, hit


def evaluate(track, student_gyogwa, univ=None, unit=None, grade_system=9):
    """
    반환 dict(applies, avg_grade, score, max_score, pct, subjects, detail)

    `grade_system` 은 **학생 성적이 몇 등급제인가**다(2022 개정이면 5).
    표가 쓰는 체계와 다르면 과목별로 옮긴 뒤에 평균을 낸다.
    """
    g = track.get("gyogwa")
    if not g or track.get("method", {}).get("교과", 0) == 0:
        return {"applies": False, "detail": "교과 미반영 전형"}
    #  계열·모집단위마다 반영교과가 다른 대학이 있다(동국대 인문=사회 /
    #  자연=과학). 이 모집단위에 맞는 설정을 먼저 고른다.
    g = spec_for(g, unit)
    #  **이 표가 쓰는 등급 체계로 학생 성적을 옮긴다.**
    #  예전에는 화면 쪽에서 전역 토글 하나로 모든 과목을 9등급으로
    #  바꿔 엔진에 넘겼다. 그러면 표가 5칸인 대학이 생겼을 때 갈 곳이
    #  없다. 표마다 묻고 표마다 옮기면, 2028 요강이 5칸으로 들어오는
    #  순간 **옮길 일이 없어진다**.
    want_sys = scale_system_of(g.get("scale"))
    moved = None
    orig_gyogwa = student_gyogwa
    if grade_system != want_sys:
        moved = to_scale_system(student_gyogwa, grade_system, want_sys)
        if moved is None:
            return {"applies": True, "avg_grade": None, "score": None,
                    "detail": "%d등급 성적을 이 대학의 %d등급 표에 "
                              "맞출 근거가 없습니다"
                              % (grade_system, want_sys)}
        student_gyogwa = moved
    #  묶음마다 상위 N과목을 골라 비율대로 합치는 대학(배재대)
    if g.get("groups"):
        avg, used = group_avg(g["groups"], student_gyogwa, univ=univ,
                              ignore_units=bool(g.get("ignore_units")))
    else:
        #  '전 교과' 인 대학(서울시립대 논술·고교추천)은 학생 과목 전부를 본다.
        if g.get("all_subjects"):
            subs = all_subjects(student_gyogwa, g.get("exclude_areas"))
        else:
            #  반영교과(교과군) → 학생이 가진 과목으로 펼친다.
            #  이걸 안 하면 학생의 선택과목(물리학Ⅰ·생활과윤리 …)이 통째로 빠진다.
            subs = expand_subjects(student_gyogwa, g.get("subjects") or [])
        #  요강이 '안 본다' 고 적은 과목을 **상위 N과목을 고르기 전에**
        #  걷어낸다. 나중에 빼면 이미 그 과목이 자리를 차지한 뒤다.
        subs = filter_subjects(student_gyogwa, subs, g)
        if "selection_rules" in g:
            subs = apply_selection_rules(student_gyogwa, subs, g["selection_rules"], univ=univ)
        #  '상위 N과목만' 은 교과군을 가리지 않고 성적 순으로 고른다
        if g.get("top_n"):
            subs = take_top(student_gyogwa, subs, g["top_n"], univ=univ)
        avg, used = reflected_avg(student_gyogwa, subs, univ=univ,
                                  weights=g.get("weights"),
                                  ignore_units=bool(g.get("ignore_units")))
    if avg is None:
        want = "전 교과" if g.get("all_subjects") else \
            ", ".join(g.get("subjects")
                      or [x for blk in (g.get("groups") or [])
                          for x in (blk.get("subjects") or [])])
        return {"applies": True, "avg_grade": None, "score": None,
                "detail": f"반영교과({want}) 성적 미입력"}
    #  **점수는 과목마다 환산하고 평균 낸다** — 요강이 적는 그대로다.
    #  평균 등급(`avg`)은 학생에게 보여 주는 숫자로만 쓴다.
    scale = g.get("scale")
    score = None
    if scale:
        if g.get("type_mix"):
            score, _ = type_mix_score(
                student_gyogwa, used, g["type_mix"], scale,
                ach_scale=g.get("ach_scale"), univ=univ,
                ignore_units=bool(g.get("ignore_units")))
        elif g.get("groups"):
            score, _ = group_avg(g["groups"], student_gyogwa, univ=univ,
                                 ignore_units=bool(g.get("ignore_units")),
                                 scale=scale, ach_scale=g.get("ach_scale"))
        else:
            score, _ = reflected_avg(student_gyogwa, used, univ=univ,
                                     weights=g.get("weights"),
                                     ignore_units=bool(g.get("ignore_units")),
                                     scale=scale, ach_scale=g.get("ach_scale"),
                                     raw_scale=g.get("raw_scale"))
    mx = max((float(v) for v in scale.values()), default=None) if scale else None
    #  **반영교과 밖의 과목으로 깎는다**(연세대 반영과목 B, 최대 5점).
    #  백분율보다 먼저 깎아야 한다 — 뒤에 깎으면 백분율만 옛 값이다.
    pen_note = ""
    bp = g.get("b_penalty")
    if bp and score is not None:
        a_subs = expand_subjects(orig_gyogwa, g.get("subjects") or [])
        pen, hit = b_penalty_of(orig_gyogwa, a_subs, bp.get("max") or 0,
                                univ=univ)
        if pen > 0:
            score = max(0.0, score - pen)
            pen_note = (" [반영교과 밖 과목 감점 −%.2f점: %s]"
                        % (pen, ", ".join(hit[:4])
                           + (" 외" if len(hit) > 4 else "")))
    pct = round(score / mx * 100, 2) if (score is not None and mx) else None
    #  **학생이 알아보는 숫자는 자기 체계의 평균이다.** 5등급 학생에게
    #  '평균 3.00등급' 이라고만 하면 자기 성적이 아닌 것처럼 보인다.
    #  점수는 대학 표의 체계로 내고, 평균은 둘 다 적는다.
    own = None
    if moved is not None and used:
        own, _ = reflected_avg(orig_gyogwa, used, univ=univ,
                               weights=g.get("weights"),
                               ignore_units=bool(g.get("ignore_units")))
    detail = (f"반영교과 평균 {own:.2f}등급({grade_system}등급 기준)"
              if own is not None else f"반영교과 평균 {avg:.2f}등급")
    if score is not None:
        detail += f" → {score:.2f}/{mx:g}점({pct}%)"
    if moved is not None:
        detail += (f" [이 대학 표는 {want_sys}등급제라 과목별로 옮겨 "
                   f"셈했습니다 — 2027학년도 요강 기준입니다]")
    detail += pen_note
    return {"applies": True, "avg_grade": round(avg, 3), "score": score,
            "max_score": mx, "pct": pct, "subjects": used,
            "avg_own": round(own, 3) if own is not None else None,
            "grade_system": grade_system, "scale_system": want_sys,
            "detail": detail}
