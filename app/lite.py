# -*- coding: utf-8 -*-
"""
lite.py — 진학 분석기 (라이트 뷰어)

관리자가 발행한 데이터(published/)를 불러와 성적 입력·결과만 가볍게 본다.
PDF 처리·OCR 없음. 원문은 미리 만들어진 이미지로 본다.
없는 대학은 이메일로 관리자에게 요청.
"""
import os, sys, re, gzip, json, copy, time, webbrowser, threading, urllib.request, ssl
import tkinter as tk
from tkinter import ttk
import customtkinter as ctk

APP = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(APP)
PUBLISHED = os.environ.get("JINHAK_DATA") or os.path.join(BASE, "published")
PAGES = os.path.join(PUBLISHED, "pages")
sys.path.insert(0, APP)
import engine, features, meta, gradesheet, guidecards, uikit, viz
from uikit import Entry, Label, Plain, Segment

PREFS = os.path.join(BASE, "data", "ui.json")
#  색은 역할 이름으로만 쓴다. 값은 uikit.palette 가 만들고, 사용자가 색을
#  바꾸면 이 dict 의 속이 바뀐다(uikit.retheme).
C = uikit.palette(**uikit.load_prefs(PREFS))
uikit.set_defaults(C)


def band_color(band):
    """판정 이름을 쓸 때의 글자색. 칠하는 색은 viz.FILL 이다."""
    return C[viz.INK.get(band, "gray")]


BAND_ORDER = ["안정", "적정", "소신", "위험", "매우위험", "판정보류", "지원불가"]
FIXED_SUBS = ["국어", "수학", "영어", "한국사"]
SUBS = ["국어", "수학", "영어", "사회", "과학", "한국사"]
FONT = "Malgun Gothic"
SEMESTERS = ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2"]

ctk.set_appearance_mode(
    "light" if uikit.load_prefs(PREFS)["mode"] == "밝게" else "dark")


# 수능최저 기준이 **이 학과 것인지** 알려 준다 (unit.match).
# 발행본에서 '전형공통' 이 25%, '미확인' 이 45% 인데 화면은 구분하지 않고
# 보여줬다. 다른 학과의 기준을 이 학과에 적용해 판단할 수 있어서 밝힌다.
MATCH_LABEL = {
    "요강확인": "요강을 직접 확인한 기준 (원문 첨부)",
    "요강근거": "요강의 그 전형 절·표에서 범위째 읽은 기준",
    "요강명시": "요강이 '이 전형은 최저 없음' 이라고 적은 것",
    "이름일치": "이 학과에 명시된 기준",
    "이름일치(타전형)": "다른 전형에서 같은 학과 이름을 찾은 기준 — 참고용",
    "정밀구축": "이 학과에 명시된 기준 (검수 완료)",
    "단과일치": "같은 단과대학 기준을 적용 — 학과별 기준은 못 찾음",
    "단과일치(타전형)": "다른 전형의 같은 단과대학 기준 — 참고용",
    "계열추정": "계열 기준으로 추정 — 반드시 요강 확인",
    "전형공통": "이 전형 전체에 공통 적용되는 기준",
    "본문": "요강 본문 문장에서 찾은 기준",
    "어디가": "어디가 자료로 만든 항목 (요강 미확보)",
    "정시결과": "어디가 정시 결과 기반",
    "미확인": "요강에서 기준을 찾지 못함 — 미적용일 수 있음",
}
#  '어디가' 는 어디가 결과표에만 있는 학과다. 요강에서 못 찾았으니
#  최저는 '없음' 이 아니라 '모른다' 다 — 고려대(서울) 의예과가 최저
#  4개 합 5 인데 이 줄에는 아무것도 없었다(실측).
MATCH_CAUTION = {"단과일치", "단과일치(타전형)", "이름일치(타전형)",
                 "계열추정", "전형공통", "미확인", "어디가"}


GUIDE = os.path.join(PUBLISHED, "guide_cards.json")
GUIDE_OFF = os.path.join(BASE, "data", "guide_dismissed.json")
GUIDE_ROLE = {"확정": "green", "예고": "yellow", "소문": "blue"}


#  학생용 휴대폰 앱. 주소 뒤의 referrer 로 플레이 콘솔에서 이 QR 로 들어온
#  설치를 따로 센다. **주소를 바꾸면 QR 도 다시 만든다**(tools/test_appqr.py 가 본다).
APP_URL = ("https://play.google.com/store/apps/details?id=com.jinhak.myapp"
           "&referrer=utm_source%3Dteacher_pc%26utm_medium%3Dqr")
APP_QR = (                                        # 한 줄이 16진수 하나, 1 이 검은 칸
    "1fcc82a9f97f 1043b2362241 1755b523fa5d 17567de8635d "
    "175ed3fb6f5d 1051851d9041 1fd55555557f 1e9d1faa00 "
    "17c3f7f6aa7c f1c18e317 859eca4bfe6 14073f05df9c "
    "86b35e4e029 32d23aae3bf 1f6135341f62 8b56e9b99bf "
    "1cf80f38ae8b 437b883dbb5 3edef7636c4 8002e1396bc "
    "1f04ff6e5f0 1f1a8910c31f 1953bb512f56 d1b4313551e "
    "df7fbfca9f8 172b774ac045 dab1c52d96 509075696de "
    "9d52bb8e958 52844e97346 17dc5363522 1a2da419966d "
    "1e084388190 a3ebbd0e0a7 154795c158a f0410ff57c4 "
    "136b11f4a1f0 1a511de31d 1fcbff512f56 10564f1fbb1f "
    "175051fca3fb 175c3569e237 1753a794a74a 104a850dfb84 "
    "1fddeeb6c7c2").split()


def app_qr(cell=8):
    """QR 그림. 둘레의 흰 띠 4칸까지 규격이다 — 어두운 화면에서도 흰 바탕을 둔다."""
    from PIL import Image
    n = len(APP_QR)
    im = Image.new("1", (n + 8, n + 8), 1)
    for y, row in enumerate(APP_QR):
        bits = int(row, 16)
        for x in range(n):
            if bits >> (n - 1 - x) & 1:
                im.putpixel((x + 4, y + 4), 0)
    return im.resize((im.width * cell, im.height * cell), Image.NEAREST).convert("RGB")


class GuideCard(ctk.CTkFrame):
    """안내 카드 한 장. 평소엔 한 줄, 누르면 설명·출처가 펴진다.

    width 는 카드가 놓일 자리의 폭이다. <Configure> 로 따라가게 하지 말 것 —
    줄바꿈이 폭을 바꾸고 그 폭이 다시 줄바꿈을 바꿔 창이 멈췄다(2026-12-18).
    on_open 을 주면 그 자리에서 펴지 않고 그것을 부른다.
    """

    def __init__(self, master, card, width, on_dismiss=None, on_open=None):
        super().__init__(master, fg_color=C["card2"], corner_radius=10,
                         border_width=1, border_color=C["line"])
        self._open = False
        head = ctk.CTkFrame(self, fg_color="transparent", cursor="hand2")
        head.pack(fill="x", padx=12, pady=8)
        chip = Label(head, text=card["status"], font=(FONT, 11), width=38,
                            height=20, text_color=C[GUIDE_ROLE[card["status"]]])
        chip.pack(side="left", padx=(0, 8))
        self._arrow = Label(head, text="보기" if on_open else "펼치기", font=(FONT, 11),
                                   text_color=C["muted"])
        self._arrow.pack(side="right", padx=(8, 0))
        title = Label(head, text=card["title"], font=(FONT, 12),
                             wraplength=width - 130, text_color=C["text"], justify="left", anchor="w")
        title.pack(side="left", fill="x", expand=True)
        for w in (head, chip, self._arrow, title):
            w.bind("<Button-1>", lambda _e: (on_open or self.toggle)())

        self._more = Plain(self)
        body = Label(self._more, text=card["body"], font=(FONT, 12),
                            wraplength=width - 30, text_color=C["text"], justify="left", anchor="w")
        body.pack(fill="x")
        for s in card["sources"]:
            lk = Label(self._more, text=f"{s['name']} {s['date']}",
                              font=(FONT, 11, "underline"),
                              text_color=C["blue"], cursor="hand2")
            lk.pack(anchor="w")
            lk.bind("<Button-1>", lambda _e, u=s["url"]: webbrowser.open(u))
        foot = Plain(self._more); foot.pack(fill="x")
        Label(foot, text=f"다시 확인 {card['recheck']:%Y.%m}", font=(FONT, 11),
                     text_color=C["muted"]).pack(side="left")
        if on_dismiss:
            ctk.CTkButton(foot, text="다시 보지 않기", width=90, height=24,
                          font=(FONT, 11), fg_color="transparent",
                          hover_color=C["line"], text_color=C["muted"],
                          command=on_dismiss).pack(side="right")

    def toggle(self):
        self._open = not self._open
        self._arrow.configure(text="접기" if self._open else "펼치기")
        if self._open:
            self._more.pack(fill="x", padx=12, pady=(0, 8))
        else:
            self._more.pack_forget()


class FlowFrame(ctk.CTkFrame):
    """자식을 가로로 채우다가 폭이 부족하면 다음 줄로 넘기는 컨테이너.

    `pack(side="left")` 로 길게 이어 붙이면 창이 좁아지거나 글씨를 키웠을 때
    뒤쪽 위젯이 **배치조차 되지 않아** 클릭할 수 없다.
    (실제로 미이수 학기 줄에서 서랍 폭 497px 에 필요폭 881px 이라
     '3-1' '3-2' 를 누를 수 없었다.)

    `place` 로 좌표를 직접 계산하면 안 된다. CustomTkinter 는 지정 폭에
    화면 배율을 곱하지만 `winfo_width()` 는 실제 픽셀을 주므로 단위가 섞인다.
    `grid` 를 쓰면 줄 수·높이를 grid 가 맞춰 준다.

    desktop.py 에도 같은 클래스가 있다. lite.py 는 학생에게 단독으로
    발행되므로 desktop 을 import 할 수 없어 일부러 복제해 둔다.
    한쪽을 고치면 반대쪽도 같이 고칠 것.
    """

    def __init__(self, master, gap_x=8, gap_y=6, **kw):
        kw.setdefault("fg_color", "transparent")
        super().__init__(master, **kw)
        self._items = []
        self._gap_x, self._gap_y = gap_x, gap_y
        self._cols = 0
        self._pending = False
        self.bind("<Configure>", self._schedule)

    def add(self, widget):
        """widget 은 이 FlowFrame 을 부모로 만들어서 넘긴다 (pack/grid 하지 말 것)."""
        self._items.append(widget)
        self._schedule()
        return widget

    def _schedule(self, _e=None):
        if self._pending:
            return
        self._pending = True
        self.after_idle(self._relayout)

    def _relayout(self):
        self._pending = False
        if not self._items:
            return
        avail = self.winfo_width()
        if avail <= 1:
            self.after(50, self._schedule)
            return
        widest = max(max(w.winfo_reqwidth(), w.winfo_width()) for w in self._items)
        cols = max(1, int(avail // (widest + self._gap_x)))
        if cols == self._cols:
            return
        self._cols = cols
        for i, w in enumerate(self._items):
            w.grid(row=i // cols, column=i % cols, sticky="w",
                   padx=(0, self._gap_x), pady=(0, self._gap_y))


PLAIN = os.path.join(PUBLISHED, "universities.json")
ENC = os.path.join(PUBLISHED, "universities.enc")
ACCESS = os.path.join(BASE, ".access")       # 검증된 접근코드 캐시(로컬)


def saved_code():
    if os.path.exists(ACCESS):
        try:
            return open(ACCESS, encoding="utf-8").read().strip()
        except Exception:
            return ""
    return ""


def save_code(code):
    try:
        with open(ACCESS, "w", encoding="utf-8") as f:
            f.write(code or "")
    except Exception:
        pass


# 자동 업데이트 대상 앱 모듈(publish.LITE_MODULES 와 동일해야 함)
LITE_MODULES = ["lite.py", "engine.py", "assemble.py", "suneung.py", "gyogwa.py",
                "model.py", "meta.py", "cryptobox.py", "features.py", "srcref.py",
                "gradesheet.py", "guidecards.py", "uikit.py", "viz.py",
                "version.json"]


def local_version_info():
    """로컬 app/version.json의 버전 정보 읽기."""
    p = os.path.join(APP, "version.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"version": "1.2.0", "version_code": 120, "min_version_code": 100}


def local_version_code():
    """로컬 앱의 정수 버전 코드(예: 120)."""
    return local_version_info().get("version_code", 120)


def local_app_version():
    """하위 호환용 버전 문자열."""
    return local_version_info().get("version", "1.2.0")


_SSL = {}


def _ssl_context(verify):
    """인증서 묶음을 읽는 데 수십 ms 가 든다 — 파일마다 새로 만들지 않는다."""
    if verify not in _SSL:
        _SSL[verify] = (ssl.create_default_context() if verify
                        else ssl._create_unverified_context())
    return _SSL[verify]


def http_fetch(url, timeout=20, etag="", step=None):
    """받은 것과 그 판 이름(ETag). 가진 것과 같은 판이면 (None, etag).

    **압축해서 받는다.** 자료가 11MB 인데 압축하면 0.7MB 다.
    step(받은 바이트, 전체) 로 얼마나 받았는지 알린다.
    회사/학교 프록시(자체서명 인증서)에서도 되도록 검증 실패 시 우회한다.
    """
    head = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"}
    if etag:
        head["If-None-Match"] = etag
    req = urllib.request.Request(url, headers=head)

    def go(verify):
        try:
            r = urllib.request.urlopen(req, context=_ssl_context(verify), timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code == 304:
                return None, etag
            raise
        with r:
            total, parts, n = int(r.headers.get("Content-Length") or 0), [], 0
            while True:
                b = r.read(65536)
                if not b:
                    break
                parts.append(b)
                n += len(b)
                if step:
                    step(n, total)
            if n < total:
                raise OSError("받다가 끊겼습니다")
            data = b"".join(parts)
            if r.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
            return data, r.headers.get("ETag") or ""
    try:
        return go(True)
    except urllib.error.HTTPError:
        raise                                     # 없는 파일은 다시 물어도 없다
    except Exception as e:
        return go(not isinstance(getattr(e, "reason", e), ssl.SSLError))


def http_get(url, timeout=20):
    return http_fetch(url, timeout)[0]


def write_file(path, data):
    """다 쓴 다음에 바꿔 끼운다 — 쓰다 멈춰도 앞의 파일이 남는다."""
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)


TAGS = os.path.join(PUBLISHED, ".etags.json")     # 받아 둔 파일이 어느 판인지


def load_tags():
    try:
        with open(TAGS, encoding="utf-8") as f:
            t = json.load(f)
        return t if isinstance(t, dict) else {}
    except (OSError, ValueError):
        return {}


def parse_univs(text):
    """json.loads 와 같은 답을 대학 하나씩 푼다.

    json 은 푸는 동안 다른 일을 다 세운다. 11MB 를 한 번에 풀면 뒤에서
    풀어도 창이 언다.
    """
    dec, gap = json.JSONDecoder(), re.compile(r"[\s,:]*")
    i, out = gap.match(text).end(), {}
    if text[i:i + 1] != "{":
        return json.loads(text)
    i += 1
    while True:
        i = gap.match(text, i).end()
        if text[i:i + 1] == "}":
            return out
        k, i = dec.raw_decode(text, i)
        out[k], i = dec.raw_decode(text, gap.match(text, i).end())


def read_univs(code=None):
    """반환 (dict|None, need_code:bool). 평문이면 그대로, 암호문이면 code 필요."""
    for p in [PLAIN, os.path.join(BASE, "universities.json")]:
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    return parse_univs(f.read()), False
            except Exception:
                return {}, False
    if os.path.exists(ENC):
        if not code:
            return None, True
        import cryptobox
        data = cryptobox.decrypt(open(ENC, "rb").read(), code)
        if data is None:
            return None, True           # 코드 틀림
        try:
            return parse_univs(data.decode("utf-8")), False
        except Exception:
            return None, True
    return {}, False


def load_config():
    p = os.path.join(PUBLISHED, "config.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {"admin_email": "", "update_url": "", "generated": "-"}


class Lite(ctk.CTk):
    def __init__(self):
        super().__init__()
        #  뒤에서 계산하는 동안 창은 차례를 기다린다. 기본값(5ms)이면 화면에
        #  글자 하나 그릴 때마다 5ms 씩 기다려 창이 뚝뚝 끊긴다.
        sys.setswitchinterval(0.0005)
        self.title("진학 분석기 (라이트)")
        uikit.use_app_icon(self, "Jinhak.Analyzer.Lite")
        self.geometry("1300x880")
        self.configure(fg_color=C["bg"])
        self.univs = {}
        self.cfg = load_config()
        self.student = {
            "gyeyeol": "자연",
            "weights": {"1": 2.0, "2": 4.0, "3": 4.0},
            "suneung": {"국어": 3, "수학": 3, "영어": 3, "한국사": 4, "수학선택": "미적분"},
        }
        def _d(): return {"1-1": "", "1-2": "", "2-1": "", "2-2": "", "3-1": "", "3-2": ""}
        self.subjects = [{"name": s, "fixed": True, "kind": None, "grade": _d(), "ach": _d(), "raw": _d(), "unit": _d()}
                         for s in FIXED_SUBS]
        self.subjects += [{"name": "사회", "fixed": False, "kind": "사회", "grade": _d(), "ach": _d(), "raw": _d(), "unit": _d()},
                          {"name": "과학", "fixed": False, "kind": "과학", "grade": _d(), "ach": _d(), "raw": _d(), "unit": _d()}]
        self.tamgu = [{"name": "탐구1", "g": "3", "pct": ""},
                      {"name": "탐구2", "g": "4", "pct": ""}]
        self.sem_active = {"1-1": True, "1-2": True, "2-1": True, "2-2": True, "3-1": True, "3-2": True}
        self.year_active = {"1": True, "2": True, "3": True}
        self.font_scale = 1.0
        self.active_semester = "1-1"
        self.grade_entries = {}; self.ach_entries = {}; self.raw_entries = {}; self.unit_entries = {}; self.suneung_entries = {}; self.weight_entries = {}
        self.baekbunwi_entries = {}
        self.results = []
        self.band_pick = None         # 판정 분포에서 누른 이름
        self._st = {}                 # 마지막으로 계산한 학생
        self._before_band = []        # 판정 거르기만 빼고 다 거른 줄
        self.prefs = uikit.load_prefs(PREFS)
        self._calc_key = self._calc_univs = self._calc_rows = None
        self._job = 0                 # 계산 번호 — 새 계산이 오면 앞의 것은 버린다
        self._fill = 0                # 표 채우기 번호
        self._notes = {}              # 위쪽에 적는 말 — 계산 · 내려받기
        self._fetching = self._loud = False
        self.guide = guidecards.load(GUIDE)
        self.guide_off = guidecards.load_dismissed(GUIDE_OFF)
        self.guide_slots = {}         # 자리 이름 → [틀, 지금 카드, 보이기, 숨기기, 폭]
        self.minsize(1100, 700)
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._quit_app)   # 닫으면 완전 종료(재실행 대비)
        self.after(200, self._ensure_data)

    def _quit_app(self):
        """창 닫을 때 백그라운드 스레드/after까지 완전 종료(좀비 프로세스 방지)."""
        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    def _ensure_data(self):
        """자료는 뒤에서 읽는다 — 10MB 를 푸는 동안 창이 얼어 있었다."""
        self._busy("자료 읽는 중")
        box = {}

        def work():
            try:
                box["r"] = read_univs(saved_code())
            except Exception:
                box["r"] = ({}, False)

        def wait():
            if "r" not in box:
                self.after(30, wait)
                return
            self._busy("")
            self._data_ready(*box["r"])
        threading.Thread(target=work, daemon=True).start()
        wait()

    def _data_ready(self, univs, need):
        if need:
            self._ask_code()
            return
        self.univs = univs or {}
        self._refresh_filters()           # 데이터 로드 후 대학·학년도 목록 채우기
        if self.univs:
            self.recompute()
        else:
            self._toast("데이터가 없습니다. '데이터 받기'를 누르거나 관리자에게 문의하세요.")
        if self.cfg.get("update_url"):
            self.after(400, lambda: self._fetch_data(silent=True))
            self.after(800, self._fetch_guide)
            self.after(1500, self._check_app_update)   # 앱(코드) 새 버전 확인

    def _check_app_update(self):
        """GitHub의 manifest.json과 버전 코드를 비교하여, 서버 버전이 명시적으로 높을 때만 업데이트."""
        url = self.cfg.get("update_url", "").rstrip("/")
        if not url:
            return

        def work():
            try:
                import json as _json
                man = _json.loads(http_get(f"{url}/manifest.json").decode("utf-8"))
                remote_code = man.get("version_code", 0)
                remote_ver = man.get("version", "최신")
                min_code = man.get("min_version_code", 0)
                mods = man.get("app_modules") or LITE_MODULES
                
                local_code = local_version_code()
                
                # ★ 원격 버전 코드가 로컬 버전 코드보다 클 때만 업데이트 제안
                # (remote_code <= local_code 일 때는 절대로 업데이트 창이 뜨지 않음)
                if remote_code > local_code:
                    forced = local_code < min_code
                    self.after(0, lambda: self._ask_app_update(remote_ver, remote_code, mods, forced=forced))
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _ask_app_update(self, remote_ver, remote_code, mods, forced=False):
        win = self._top(); win.title("프로그램 업데이트")
        win.geometry("440x220"); win.configure(fg_color=C["card"])
        win.resizable(False, False)
        win.protocol("WM_DELETE_WINDOW", lambda: None)
        win.grab_set()
        Label(win, text=f"새 버전(v{remote_ver})이 있습니다", font=("Malgun Gothic", 17, "bold"),
                     text_color=C["text"]).pack(pady=(22, 6))
        Label(win, text="프로그램을 최신 버전으로 업데이트해야 합니다.\n"
                     "업데이트 후 자동으로 다시 시작됩니다.",
                     font=("Malgun Gothic", 12), text_color=C["muted"],
                     justify="center").pack(pady=(0, 6))
        row = Plain(win); row.pack(pady=14)
        ctk.CTkButton(row, text="지금 업데이트", width=200, fg_color=C["accent"], hover_color=C["hover"], text_color=C["on"],
                      font=("Malgun Gothic", 14, "bold"),
                      command=lambda: (win.destroy(),
                                       self._do_app_update(mods))).pack(padx=8)

    def _do_app_update(self, mods):
        self._progress("프로그램 업데이트 중")
        url = self.cfg.get("update_url", "").rstrip("/")

        def work():
            from concurrent.futures import ThreadPoolExecutor
            try:
                got = {}

                def one(m):
                    got[m] = http_get(f"{url}/app/{m}")
                    self.after(0, lambda n=len(got): self._progress(
                        f"프로그램 업데이트 중  {n} / {len(mods)}"))
                with ThreadPoolExecutor(5) as ex:
                    list(ex.map(one, mods))
                #  다 받고, 읽히는지 본 다음에 덮는다. 받는 대로 덮으면 중간에
                #  끊겼을 때 새것과 옛것이 섞여 다시는 안 켜진다.
                new = []
                for m in mods:
                    if m.endswith(".py"):
                        compile(got[m], m, "exec")
                    p = os.path.join(APP, m)
                    if not os.path.exists(p) or open(p, "rb").read() != got[m]:
                        new.append(m)
                #  버전은 맨 끝에 — 앞에서 멈추면 다음에 다시 받는다
                for m in sorted(new, key=lambda m: m == "version.json"):
                    write_file(os.path.join(APP, m), got[m])
                self.after(0, self._restart_app)
            except Exception as e:
                self.after(0, lambda e=e: (self._progress_done(),
                    self._toast(f"업데이트 실패: {e}\n(기존 버전으로 계속 사용)")))
        threading.Thread(target=work, daemon=True).start()

    def _restart_app(self):
        """새 코드로 다시 시작. 새 창이 뜰 때까지 이 창을 남겨 둔다."""
        self._progress("업데이트를 마쳤습니다. 다시 시작합니다.")
        self.after(600, self._do_restart)

    def _do_restart(self):
        import subprocess
        try:
            subprocess.Popen([sys.executable, os.path.join(APP, "lite.py")], close_fds=True)
        except Exception:
            pass
        self.after(2500, lambda: os._exit(0))

    def _progress(self, msg):
        try:
            w = getattr(self, "_progwin", None)
            if not (w and w.winfo_exists()):
                w = ctk.CTkToplevel(self); w.title("작업 중")
                w.geometry("400x120"); w.configure(fg_color=C["card"])
                w.resizable(False, False); w.attributes("-topmost", True)
                w.protocol("WM_DELETE_WINDOW", lambda: None)
                self._proglabel = Label(w, text="", font=("Malgun Gothic", 13),
                    text_color=C["text"], wraplength=360, justify="left")
                self._proglabel.pack(expand=True, padx=18, pady=18)
                self._progwin = w
                w.lift()
            self._proglabel.configure(text=msg)
        except Exception:
            pass

    def _progress_done(self):
        try:
            if getattr(self, "_progwin", None) and self._progwin.winfo_exists():
                self._progwin.destroy()
        except Exception:
            pass

    def _refresh_filters(self):
        """데이터 로드/갱신 후 대학 드롭다운·학년도 탭을 실제 목록으로 갱신."""
        names = ["전체 대학"] + sorted(u["name"] for u in self.univs.values())
        self.univ_menu.configure(values=names)
        years = sorted({u.get("year") for u in self.univs.values() if u.get("year")},
                       reverse=True)
        #  전에는 year_seg(성적 입력의 1·2·3학년)를 바꿔 놓아서, 자료를 읽고
        #  나면 학년 단추가 '전체 · 2027학년도' 가 되고 누르면 죽었다.
        self.year_filter_seg.configure(values=["전체"] + [str(y) for y in years])

    def _top(self):
        """항상 최상단에 뜨는 새 창 생성."""
        w = ctk.CTkToplevel(self)
        w.lift()
        w.attributes("-topmost", True)
        w.after(50, lambda: w.winfo_exists() and w.focus_force())
        w.after(600, lambda: w.winfo_exists() and w.attributes("-topmost", False))
        return w

    def _ask_code(self):
        win = self._top(); win.title("접근 코드"); win.geometry("400x230")
        win.configure(fg_color=C["card"]); win.transient(self)
        try: win.grab_set()
        except Exception: pass
        Label(win, text="접근 코드", font=("Malgun Gothic", 17, "bold"),
                     text_color=C["text"]).pack(pady=(22, 4))
        Label(win, text="관리자에게 받은 접근 코드를 입력하세요.",
                     font=("Malgun Gothic", 12), text_color=C["muted"]).pack()
        ent = ctk.CTkEntry(win, width=250, show="●", justify="center",
                           fg_color=C["card2"], border_color=C["line"],
                           font=("Malgun Gothic", 14)); ent.pack(pady=14)
        msg = Label(win, text="", text_color=C["red"], font=("Malgun Gothic", 11))
        msg.pack()

        def submit(*_):
            code = ent.get().strip()
            u, need = read_univs(code)
            if need or u is None:
                msg.configure(text="코드가 올바르지 않습니다. 다시 시도하세요."); return
            save_code(code); self.univs = u or {}
            try: win.grab_release()
            except Exception: pass
            win.destroy()
            self._refresh_filters()
            if self.univs:
                self.recompute()
            if self.cfg.get("update_url"):
                self.after(400, lambda: self._fetch_data(silent=True))
        ctk.CTkButton(win, text="확인", command=submit, fg_color=C["accent"], hover_color=C["hover"], text_color=C["on"],
                      width=120, font=("Malgun Gothic", 13)).pack(pady=8)
        ent.bind("<Return>", submit); ent.focus()

    def _toggle_drawer(self):
        self.drawer_open = not self.drawer_open
        if self.drawer_open:
            self.drawer.grid()
        else:
            self.drawer.grid_remove()
        self.toggle_btn.configure(text="입력 닫기" if self.drawer_open else "성적 입력")
            


    def _card(self, parent, **kw):
        return ctk.CTkFrame(parent, fg_color=C["card"], corner_radius=20,
                            **kw)

    def _title(self, parent, text, size=14):
        return Label(parent, text=text, font=(FONT, size, "bold"), text_color=C["text"])

    def _section(self, parent, title):
        """입력 묶음 하나. 제목 아래 내용이 이어진다."""
        box = Plain(parent); box.pack(fill="x", pady=(0, 14))
        Label(box, text=title, font=(FONT, 14, "bold"),
              text_color=C["text"]).pack(anchor="w", padx=16, pady=(6, 6))
        return box

    def _mini_entry(self, parent, w=64, ph=""):
        return Entry(parent, width=w, justify="center", placeholder_text=ph,
                     font=(FONT, 12))

    #  ── 과목 행 식별 ────────────────────────────────────────────
    #
    #  예전에는 입력칸을 `id(subj)` 로 찾았다. 파이썬은 객체가 사라지면
    #  그 id 를 **다른 객체에 다시 쓴다.** 과목을 지우고 새로 추가하면
    #  새 과목이 지운 과목의 입력칸을 물려받아, 값이 엉뚱한 행에 붙고
    #  지운 행이 남아 있는 것처럼 보였다.
    #
    #  그래서 과목마다 사라지지 않는 번호를 붙인다.
    def _subj_key(self, subj):
        if not subj.get("sid"):
            self._sid_seq = getattr(self, "_sid_seq", 0) + 1
            subj["sid"] = "s%d" % self._sid_seq
        return subj["sid"]

    def _subj_sems(self, subj):
        """이 과목을 듣는 학기들. 예전 자료(sems 없음)는 전 학기로 본다."""
        if subj.get("fixed"):
            return list(SEMESTERS)
        s = subj.get("sems")
        return list(s) if s else list(SEMESTERS)

    def _subjects_of(self, sem):
        """그 학기에 보여줄 과목들.

        학기마다 듣는 과목이 다르다 — 2학년에 사회 셋, 3학년에 과학 넷을
        들을 수 있다. 예전에는 목록이 하나뿐이어서 한 학기에 추가하면
        모든 학기에 같이 생겼다.
        """
        return [s for s in self.subjects
                if s.get("fixed") or sem in self._subj_sems(s)]

    def _ask_subject_kind(self):
        """추가할 과목이 어느 **교과**인지 묻는다.

        전에는 계열(자연·인문)로 갈라 놓았고, 그 다음에는 일반·사회·
        과학 셋뿐이었다. 대학 반영교과는 교과군 이름으로 적혀 있고
        (`gyogwa.subject_area`) 우리는 학생이 고른 교과군을 과목명
        추측보다 먼저 믿는다. 그래서 성적표에 적힌 교과를 그대로
        고를 수 있게 열한 개를 다 편다.
        """
        win = self._top()
        win.title("과목 추가")
        win.geometry("430x300")
        win.configure(fg_color=C["bg"])
        win.resizable(False, False)
        Label(win, text="어떤 교과의 과목인가요?",
                     font=(FONT, 15, "bold"), text_color=C["text"]).pack(pady=(18, 4))
        Label(win, text="성적표에 적힌 교과를 고르세요 "
                               "(계열과 무관합니다)",
                     font=(FONT, 11), text_color=C["muted"]).pack(pady=(0, 12))
        picked = {"v": None}

        def pick(k):
            picked["v"] = k
            win.destroy()

        grid = Plain(win)
        grid.pack(pady=4, padx=16, fill="x")
        for i, (label, area) in enumerate(gradesheet.GYOGWA_CHOICES):
            r, cc = divmod(i, 3)
            grid.grid_columnconfigure(cc, weight=1)
            ctk.CTkButton(grid, text=label, height=32, font=(FONT, 12),
                          fg_color=C["card2"], hover_color=C["tint"],
                          text_color=C["text"],
                          command=lambda k=area: pick(k)
                          ).grid(row=r, column=cc, sticky="ew", padx=4, pady=4)
        ctk.CTkButton(win, text="취소", width=90, height=28, font=(FONT, 11),
                      fg_color=C["card2"], hover_color=C["line"],
                      text_color=C["text"], command=win.destroy).pack(pady=(12, 0))
        win.grab_set()
        self.wait_window(win)
        return picked["v"]

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        head = Plain(self, fg_color=C["bg"])
        head.grid(row=0, column=0, sticky="ew")
        bar = Plain(head); bar.pack(fill="x", padx=20, pady=(12, 0))

        def hbtn(text, width, cmd, side, pad, main=False):
            b = ctk.CTkButton(bar, text=text, width=width, height=34, corner_radius=12,
                              font=(FONT, 12), fg_color=C["accent" if main else "card"],
                              hover_color=C["hover" if main else "tint"],
                              text_color=C["on" if main else "text"], command=cmd)
            b.pack(side=side, padx=pad)
            return b
        Label(bar, text="진학 분석기", font=(FONT, 20, "bold"),
              text_color=C["text"]).pack(side="left")
        self.toggle_btn = hbtn("입력 닫기", 90, self._toggle_drawer, "left", (18, 0), True)
        self.busy_note = Label(bar, text="", font=(FONT, 12), text_color=C["muted"])
        self.busy_note.pack(side="left", padx=(14, 0))
        hbtn("화면 색", 76, self._open_colors, "right", (6, 0))
        hbtn("대학 요청", 84, self._request, "right", (6, 0))
        hbtn("학생 앱", 72, self._open_app_qr, "right", (6, 0))
        #  안내 글이 아직 없으면(처음 켠 날·받기 전) 빈 창을 여는 단추는 숨긴다
        self.guide_btn = hbtn("2028 입시 안내", 112, self._open_guide, "right", (6, 0))
        self.data_btn = hbtn("데이터 받기", 92, self._update, "right", (6, 0))
        self._show_guide_btn()
        hbtn("가＋", 40, lambda: self._apply_font_scale(0.1), "right", (3, 12))
        hbtn("가－", 40, lambda: self._apply_font_scale(-0.1), "right", 0)

        body = Plain(self)
        body.grid(row=1, column=0, sticky="nsew", padx=16, pady=14)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        #  왼쪽 — 성적 입력. 세 쪽으로 나눠 한 번에 하나만 그린다.
        self.drawer_open = True
        self.drawer = self._card(body, width=440)
        self.drawer.grid(row=0, column=0, sticky="nsw", padx=(0, 14))
        self.drawer.pack_propagate(False)
        self.page_seg = Segment(self.drawer, ["기본", "내신", "수능"], C,
                                command=self._show_page, font=(FONT, 13), pad=34)
        self.page_seg.pack(anchor="w", padx=20, pady=(16, 8))
        self.left = ctk.CTkScrollableFrame(self.drawer, fg_color=C["card"])
        self.left.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.pages = {k: Plain(self.left) for k in ("기본", "내신", "수능")}
        self._build_inputs(self.pages)
        self._show_page("기본")

        #  오른쪽 — 결과
        self.right = Plain(body)
        self.right.grid(row=0, column=1, sticky="nsew")
        self.right.grid_columnconfigure(0, weight=1)
        self.right.grid_rowconfigure(4, weight=1)
        self._build_stats(self.right)
        self._guide_slot("result", self.right, 1000,
                         grid=dict(row=3, column=0, sticky="ew", pady=(0, 10)))
        self._build_table(self.right)
        self._apply_axes(recompute=False)     # 세 축 안내 문구를 처음부터 채운다
        #  하단 배너 — 실을 것이 있을 때만 자리를 차지한다
        self.banner = ctk.CTkFrame(self, fg_color=C["card"], corner_radius=0, height=62)
        self.banner.pack_propagate(False)
        self._load_banner()

    def _show_page(self, name):
        for k, p in self.pages.items():
            if k != name:
                p.pack_forget()
        self.pages[name].pack(fill="x")
        self.left._parent_canvas.yview_moveto(0)

    def _load_banner(self):
        for w in self.banner.winfo_children():
            if isinstance(w, (ctk.CTkLabel, Label)):      # 틀의 제 캔버스는 둔다
                w.destroy()
        bp = os.path.join(PUBLISHED, "banner.png")
        link = self.cfg.get("banner_link", "")
        lbl = None
        if os.path.exists(bp):
            try:
                from PIL import Image
                im = Image.open(bp)
                h = 50; w = max(1, int(im.width * h / im.height))
                ci = ctk.CTkImage(light_image=im, dark_image=im, size=(w, h))
                lbl = ctk.CTkLabel(self.banner, image=ci, text=""); lbl.image = ci
                lbl.pack(pady=6)
            except Exception:
                lbl = None
        if lbl is None and self.cfg.get("banner_text"):
            lbl = Label(self.banner, text=self.cfg["banner_text"], font=(FONT, 12),
                        text_color=C["muted"])
            lbl.pack(pady=19)
        if lbl is None:
            self.banner.grid_forget()
            return
        self.banner.grid(row=2, column=0, sticky="ew")
        if link:
            lbl.configure(cursor="hand2")
            lbl.bind("<Button-1>", lambda e: webbrowser.open(link))

    # ---------- 입력 ----------
    def _build_inputs(self, p):
        c = self._section(p["기본"], "학생")
        def _row(label):
            r = Plain(c); r.pack(fill="x", padx=16, pady=3)
            Label(r, text=label, width=64, anchor="w", font=(FONT, 12),
                         text_color=C["muted"]).pack(side="left")
            return r
        r = _row("계열")
        self.gye_var = ctk.StringVar(value="자연")
        Segment(r, ["자연", "인문"], C, variable=self.gye_var,
            command=lambda _=None: self.recompute(), font=(FONT, 13)
            ).pack(side="left")
        #  ── 학생의 세 축 ── 내신 교육과정 · 지원 학년도 · 졸업 여부.
        #  2015 이수 N수생은 9등급 내신으로 2028 통합수능을 친다 — 하나로
        #  묶으면 그 학생을 틀리게 본다(engine.normalize_axes).
        r = _row("교육과정")
        self.curriculum_var = ctk.StringVar(value="2015")
        Segment(r, ["2015", "2022"], C,
                               variable=self.curriculum_var, command=self._on_curriculum_change, font=(FONT, 12)
                               ).pack(side="left")
        r = _row("지원")
        self.target_var = ctk.StringVar(value="2027")
        self.target_seg = Segment(r, [str(y) for y in engine.TARGET_YEARS], C,
            variable=self.target_var, command=lambda _=None: self._apply_axes(), font=(FONT, 12))
        self.target_seg.pack(side="left")
        r = _row("졸업")
        self.grad_var = ctk.StringVar(value="재학")
        self.grad_seg = Segment(r, ["재학", "N수"], C,
            variable=self.grad_var, command=lambda _=None: self._apply_axes(), font=(FONT, 12))
        self.grad_seg.pack(side="left", padx=(0, 8))
        self.grad_year_var = ctk.StringVar(value="")
        self.grad_year_menu = ctk.CTkOptionMenu(
            r, variable=self.grad_year_var, values=[""], width=90,
            command=lambda _=None: self._apply_axes())
        tags = Plain(c); tags.pack(fill="x", padx=16, pady=(6, 12))
        self.axes_note = Label(tags, text="", font=(FONT, 11), text_color=C["muted"])
        self.axes_note.pack(side="left")
        self.axes_warn = Label(tags, text="", font=(FONT, 11), text_color=C["orange"])
        self.axes_warn.pack(side="left", padx=(12, 0))

        # 학생 정보 관리
        c2 = self._section(p["기본"], "저장한 성적")
        r1 = Plain(c2); r1.pack(fill="x", padx=16, pady=(4,2))
        Label(r1, text="반", font=(FONT, 12)).pack(side="left")
        self.class_var = ctk.StringVar()
        Entry(r1, textvariable=self.class_var, width=40).pack(side="left", padx=4)
        Label(r1, text="번호", font=(FONT, 12)).pack(side="left")
        self.num_var = ctk.StringVar()
        Entry(r1, textvariable=self.num_var, width=40).pack(side="left", padx=4)
        Label(r1, text="이름", font=(FONT, 12)).pack(side="left")
        self.name_var = ctk.StringVar()
        Entry(r1, textvariable=self.name_var, width=80).pack(side="left", padx=4)
        ctk.CTkButton(r1, text="저장", width=50, command=self._save_student_data,
                      fg_color=C["accent"], hover_color=C["hover"], text_color=C["on"]).pack(side="left", padx=10)

        r2 = Plain(c2); r2.pack(fill="x", padx=16, pady=(2,8))
        self.student_list_var = ctk.StringVar(value="저장된 학생 선택")
        self.student_combo = ctk.CTkOptionMenu(r2, variable=self.student_list_var, values=["선택 안 됨"], command=self._load_student_data, width=200)
        self.student_combo.pack(side="left", padx=(0, 10))
        ctk.CTkButton(r2, text="삭제", width=50, command=self._delete_student_data).pack(side="left")
        self._refresh_student_list()

        c = self._section(p["내신"], "내신")
        yr_row = Plain(c); yr_row.pack(fill="x", padx=16, pady=(2, 2))
        Label(yr_row, text="학년", font=(FONT, 12), text_color=C["muted"]).pack(side="left", padx=(0, 6))
        self.year_seg = Segment(yr_row, ["1학년", "2학년", "3학년"], C,
            command=self._switch_year,
            font=(FONT, 13)); self.year_seg.set("1학년")
        self.year_seg.pack(side="left")
        sm_row = Plain(c); sm_row.pack(fill="x", padx=16, pady=(2, 4))
        Label(sm_row, text="학기", font=(FONT, 12), text_color=C["muted"]).pack(side="left", padx=(0, 6))
        self.sem_seg = Segment(sm_row, ["1학기", "2학기"], C,
            command=self._switch_semester, font=(FONT, 13))
        self.sem_seg.set("1학기"); self.sem_seg.pack(side="left")
        
        t_row = Plain(c); t_row.pack(fill="x", padx=16, pady=4)
        self.semester_title = Label(t_row, text="1학년 1학기", font=("Malgun Gothic", 14, "bold"), text_color=C["blue"])
        self.semester_title.pack(side="left")
        # 미이수 학기 — 라벨과 체크박스 6개를 한 줄에 붙였더니 서랍 폭(497px)에
        # 필요폭 881px 이 안 맞아 '3-1' '3-2' 가 배치되지 않아 클릭할 수 없었다.
        # 라벨을 위로 올리고 체크박스는 FlowFrame 에 담아 폭에 맞춰 줄을 나눈다.
        yrow = Plain(c); yrow.pack(fill="x", padx=16, pady=(0, 2))
        Label(yrow, text="미이수 학기", font=(FONT, 11),
                     text_color=C["muted"], anchor="w").pack(fill="x")
        sem_row = FlowFrame(yrow, gap_x=2, gap_y=2)
        sem_row.pack(fill="x", pady=(2, 0))
        self.sem_off_vars = {}
        self.year_off_vars = {}
        for s in SEMESTERS:
            v = ctk.BooleanVar(value=not self.sem_active.get(s, True))
            self.sem_off_vars[s] = v
            sem_row.add(ctk.CTkCheckBox(sem_row, text=s, variable=v, font=(FONT, 11),
                width=62, checkbox_width=16, checkbox_height=16, border_width=2,
                command=self._on_sem_active))
        #  내신 등급 체계는 내신 교육과정이 정한다(2015=9, 2022=5).
        self.five_var = ctk.BooleanVar(value=False)
        grid = Plain(c); grid.pack(fill="x", padx=16, pady=(8, 4))
        h_row = Plain(grid); h_row.pack(fill="x", pady=(0,4))
        Label(h_row, text="과목", width=64, font=(FONT, 11), text_color=C["muted"]).pack(side="left")
        Label(h_row, text="등급", width=48, font=(FONT, 11), text_color=C["muted"]).pack(side="left", padx=3)
        Label(h_row, text="성취도", width=48, font=(FONT, 11), text_color=C["muted"]).pack(side="left", padx=3)
        Label(h_row, text="원점수", width=48, font=(FONT, 11), text_color=C["muted"]).pack(side="left", padx=3)
        Label(h_row, text="시수", width=48, font=(FONT, 11), text_color=C["muted"]).pack(side="left", padx=3)

        for subj in [s for s in self.subjects if s["fixed"]]:
            key = self._subj_key(subj)
            row = Plain(grid); row.pack(fill="x", pady=2)
            Label(row, text=subj["name"], width=64, font=(FONT, 12), text_color=C["text"]).pack(side="left")
            eg = self._mini_entry(row, 48, ph="1~9"); eg.pack(side="left", padx=3); self.grade_entries[key] = eg
            ea = self._mini_entry(row, 48, ph="A/B/C"); ea.pack(side="left", padx=3); self.ach_entries[key] = ea
            er = self._mini_entry(row, 48, ph="0~100"); er.pack(side="left", padx=3); self.raw_entries[key] = er
            eu = self._mini_entry(row, 48, ph="단위"); eu.pack(side="left", padx=3); self.unit_entries[key] = eu
            for ex in [eg, ea, er, eu]: ex.bind("<KeyRelease>", lambda _=None: self._queue_recompute())
        self.elec_frame = Plain(c)
        self.elec_frame.pack(fill="x", padx=16, pady=(2, 4))
        self._rebuild_electives()
        #  등급을 어떻게 구했는지 알려 준다. '참고값' 이 많으면 성적표에
        #  있는 값을 더 넣으라는 뜻이다.
        self.grade_src_note = Label(c, text="", font=(FONT, 10),
                                           wraplength=290, justify="left",
                                           text_color=C["muted"])
        self.grade_src_note.pack(anchor="w", padx=16, pady=(0, 2))
        Label(c, text="학년 비중 (대학 기준 우선)", font=(FONT, 11),
                     text_color=C["muted"]).pack(anchor="w", padx=16, pady=(6, 2))
        wrow = Plain(c); wrow.pack(fill="x", padx=16, pady=(0, 10))
        for y in ["1", "2", "3"]:
            Label(wrow, text=f"{y}학년", font=(FONT, 11),
                         text_color=C["muted"]).pack(side="left", padx=(0, 2))
            e = self._mini_entry(wrow, 40); e.insert(0, str(int(self.student["weights"][y])))
            e.pack(side="left", padx=(0, 10)); e.bind("<KeyRelease>", lambda _=None: self._on_weight())
            self.weight_entries[y] = e
        self.weight_note = Label(c, text="", font=(FONT, 11), text_color=C["green"])
        self.weight_note.pack(anchor="w", padx=16, pady=(0, 12))
        self._load_year_entries("1-1")
        self._guide_slot("naesin", c, 390, pack=dict(fill="x", padx=16, pady=(0, 12)))

        c = self._section(p["수능"], "수능")
        grid = Plain(c); grid.pack(fill="x", padx=16, pady=(2, 4))
        su = self.student["suneung"]
        for i, a in enumerate(["국어", "수학", "영어", "한국사"]):
            r, col = divmod(i, 2)
            cell = Plain(grid)
            cell.grid(row=r, column=col, sticky="ew", padx=4, pady=4)
            grid.grid_columnconfigure(col, weight=1)
            Label(cell, text=a, width=48, font=(FONT, 12),
                         text_color=C["text"]).pack(side="left")
            e = self._mini_entry(cell, 64); e.insert(0, str(su[a])); e.pack(side="left", padx=6)
            e.bind("<KeyRelease>", lambda _=None: self._queue_recompute()); self.suneung_entries[a] = e
        mrow = Plain(c); mrow.pack(fill="x", padx=16, pady=(2, 6))
        Label(mrow, text="수학 선택", font=(FONT, 12), text_color=C["text"]).pack(side="left")
        self.math_var = ctk.StringVar(value="미적분")
        self.math_menu = ctk.CTkOptionMenu(mrow, values=["미적분", "기하", "확률과통계"], variable=self.math_var,
            command=lambda _=None: self.recompute(), width=130, font=(FONT, 12))
        self.math_menu.pack(side="right")
        Label(c, text="탐구 (선택과목 · 이름/등급/백분위)", font=(FONT, 11),
                     text_color=C["muted"]).pack(anchor="w", padx=16, pady=(4, 2))
        self.tamgu_frame = Plain(c)
        self.tamgu_frame.pack(fill="x", padx=16, pady=(0, 12))
        self._rebuild_tamgu()
        self._guide_slot("suneung", c, 390, pack=dict(fill="x", padx=16, pady=(0, 12)))

        c = self._section(p["수능"], "정시 백분위")
        bgrid = Plain(c); bgrid.pack(fill="x", padx=16, pady=(2, 14))
        for a in ["국어", "수학"]:
            cell = Plain(bgrid); cell.pack(side="left", padx=8)
            Label(cell, text=a, width=36, font=(FONT, 12),
                         text_color=C["text"]).pack(side="left")
            e = self._mini_entry(cell, 66, "0~100"); e.pack(side="left", padx=4)
            e.bind("<KeyRelease>", lambda _=None: self._queue_recompute())
            self.baekbunwi_entries[a] = e


    def _get_students_file(self):
        import os
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "students.json")

    def _refresh_student_list(self):
        import json, os
        f = self._get_students_file()
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as file:
                    data = json.load(file)
                keys = list(data.keys())
                if keys:
                    self.student_combo.configure(values=keys)
                    return
            except Exception:
                pass
        self.student_combo.configure(values=["저장된 학생 없음"])
        self.student_list_var.set("저장된 학생 선택")

    def _save_student_data(self):
        import json, os
        c, n, nm = self.class_var.get().strip(), self.num_var.get().strip(), self.name_var.get().strip()
        if not c or not n or not nm:
            return
        key = f"{c}반 {n}번 {nm}"
        self._save_year_entries(self.active_semester)
        self._save_tamgu()
        f = self._get_students_file()
        data = {}
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as file: data = json.load(file)
            except: pass
        
        # We must serialize self.subjects, suneung, weights
        def _clean_dict(d):
            return {k: v for k, v in d.items() if not k.startswith("_")}
        
        st_data = {
            "gye": self.gye_var.get(),
            "curr": self.curriculum_var.get(),
            "five": self.five_var.get(),
            #  세 축 — 지원 학년도 · 졸업 여부 · 졸업 연도
            "target": self.target_var.get(),
            "grad": self.grad_var.get(),
            "grad_year": self.grad_year_var.get(),
            "sem_active": getattr(self, "sem_active", {}),
            "year_active": getattr(self, "year_active", {}),
            "weights": self.student.get("weights", {}),
            "subjects": self.subjects,
            #  **칸에 적힌 것을 적는다.** self.student["suneung"] 은 처음 값
            #  (3·3·3·4) 그대로라, 저장하면 학생이 넣은 등급이 사라졌다.
            "suneung": {**{a: e.get().strip() for a, e in self.suneung_entries.items()},
                        "수학선택": self.math_var.get()},
            "baekbunwi": {a: e.get().strip() for a, e in self.baekbunwi_entries.items()},
            "suneung_detail": self.student.get("suneung_detail", {}),
            "tamgu": getattr(self, "tamgu", []),
        }
        data[key] = st_data
        with open(f, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
        self._refresh_student_list()
        self.student_list_var.set(key)

    def _load_student_data(self, key):
        import json, os
        if "선택" in key or "없음" in key: return
        f = self._get_students_file()
        if not os.path.exists(f): return
        try:
            with open(f, "r", encoding="utf-8") as file: data = json.load(file)
            st = data.get(key)
            if not st: return
            self.gye_var.set(st.get("gye", "자연"))
            #  예전 저장본: 5등급 체크를 켠 2015 개정 저장본은 사실상 2022
            #  개정 학생이다. 예전 칸 이름('현행(2015)', '2027학년도',
            #  '졸업생(N수)', '2027년 2월')도 앞 네 글자로 읽는다.
            curr = "2022" if (st.get("five") or str(st.get("curr", "")).startswith("2022")) else "2015"
            self.curriculum_var.set(curr)
            tg = str(st.get("target") or "")[:4]
            self.target_var.set(tg if tg.isdigit() else ("2028" if curr == "2022" else "2027"))
            g = str(st.get("grad") or "")
            self.grad_var.set("N수" if (g == "N수" or g.startswith("졸업생")) else "재학")
            gy = str(st.get("grad_year") or "")[:4]
            self.grad_year_var.set(gy + ".2" if gy.isdigit() else "")
            self._on_curriculum_change(curr)
            if hasattr(self, "sem_active"):
                if "sem_active" in st:
                    for s, active in st.get("sem_active", {}).items():
                        self.sem_active[s] = active
                        if s in self.sem_off_vars: self.sem_off_vars[s].set(not active)
                elif "year_active" in st:
                    for y, active in st.get("year_active", {}).items():
                        for sem in [f"{y}-1", f"{y}-2"]:
                            self.sem_active[sem] = active
                            if sem in self.sem_off_vars: self.sem_off_vars[sem].set(not active)
                for y in ["1", "2", "3"]:
                    self.year_active[y] = self.sem_active.get(f"{y}-1", True) or self.sem_active.get(f"{y}-2", True)
            for y, w in st.get("weights", {}).items():
                if y in getattr(self, "weight_entries", {}):
                    self.weight_entries[y].delete(0, "end")
                    self.weight_entries[y].insert(0, str(w))
            self.subjects = st.get("subjects", [])
            if st.get("suneung_detail"):
                self.student["suneung_detail"] = st["suneung_detail"]
            if st.get("tamgu"):
                self.tamgu = st["tamgu"]
                self._rebuild_tamgu()
            for k, v in st.get("suneung", {}).items():
                if k in getattr(self, "suneung_entries", {}):
                    self.suneung_entries[k].delete(0, "end")
                    self.suneung_entries[k].insert(0, str(v))
            ms = (st.get("suneung") or {}).get("수학선택")
            if ms in self.math_menu.cget("values"):
                self.math_var.set(ms)
            #  없으면 비운다 — 앞 학생의 백분위가 남으면 안 된다
            bb = st.get("baekbunwi")
            for a, e in self.baekbunwi_entries.items():
                e.delete(0, "end")
                if (bb or {}).get(a):
                    e.insert(0, bb[a])
            if bb is None:
                self._toast("예전 저장본에는 수능 등급과 백분위가 빠져 있습니다.\n"
                            "수능 칸을 확인하고 다시 저장해 주세요.")

            # extract class/num/name from key
            import re
            m = re.match(r"(\d+)반\s+(\d+)번\s+(.+)", key)
            if m:
                self.class_var.set(m.group(1))
                self.num_var.set(m.group(2))
                self.name_var.set(m.group(3))
                
            self._rebuild_electives()
            self._load_year_entries(self.active_semester)
            self.recompute()
        except Exception as e:
            print("Load error:", e)

    def _delete_student_data(self):
        import json, os
        key = self.student_list_var.get()
        if "선택" in key or "없음" in key: return
        f = self._get_students_file()
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as file: data = json.load(file)
                if key in data:
                    del data[key]
                    with open(f, "w", encoding="utf-8") as file: json.dump(data, file, ensure_ascii=False)
            except: pass
        self._refresh_student_list()
        self.class_var.set(""); self.num_var.set(""); self.name_var.set("")

    def _on_curriculum_change(self, val):
        #  축 ① — 내신 등급 체계는 교육과정이 정한다(2022 개정 = 5등급)
        self.five_var.set(val == "2022")
        self._apply_axes()

    def _axes(self):
        """화면의 세 축 → engine.normalize_axes 결과 (target, graduate, grad_year, locked)."""
        is22 = self.curriculum_var.get() == "2022"
        try:
            target = int(self.target_var.get()[:4])
        except ValueError:
            target = engine.TARGET_YEARS[0]
        grad = self.grad_var.get() == "N수"
        try:
            gy = int(self.grad_year_var.get()[:4])
        except ValueError:
            gy = None
        return (is22,) + engine.normalize_axes(is22, target, grad, gy)

    def _apply_axes(self, recompute=True):
        """세 축을 말이 되는 조합으로 맞추고 화면·수능 칸을 따라 바꾼다."""
        is22, target, grad, gy, locked = self._axes()
        self.target_var.set(str(target))
        self.grad_var.set("N수" if grad else "재학")
        self.grad_seg.configure(state="disabled" if locked else "normal")
        if grad:
            ch = [f"{y}.2" for y in engine.grad_year_choices(is22, target)]
            self.grad_year_menu.configure(values=ch)
            self.grad_year_var.set(f"{gy}.2")
            self.grad_year_menu.pack(side="left")
        else:
            self.grad_year_var.set("")
            self.grad_year_menu.pack_forget()
        unified = target >= engine.UNIFIED_SUNEUNG_YEAR
        self.axes_note.configure(text="  ·  ".join([
            "5등급" if is22 else "9등급",
            "통합수능" if unified else "선택형 수능",
            f"N수 {gy}.2" if grad else "재학"]))
        #  2028에는 9등급 졸업생 내신을 대학마다 따로 센다(Z점수 환산,
        #  전용 배점표, 별도 선발). 그 기준은 2028 요강이 나와야 담는다.
        self.axes_warn.configure(text="9등급 내신 대학별 환산" if (not is22 and unified) else "")
        if hasattr(self, "math_menu"):
            self._apply_suneung_system(target >= engine.UNIFIED_SUNEUNG_YEAR)
        self._refresh_guide()
        if recompute and hasattr(self, "math_menu"):
            self.recompute()

    def _apply_suneung_system(self, unified):
        """축 ② — 수능 체제는 **지원 학년도**가 정한다(2015 N수생도 2028엔 통합수능)."""
        names = sorted(t.get("name") for t in self.tamgu)
        if unified:
            self.math_menu.configure(values=["공통(선택없음)"])
            self.math_var.set("공통(선택없음)")
            #  이미 두 칸이면 점수를 지우지 않는다
            if names != ["통합과학", "통합사회"]:
                self.tamgu = [{"name": "통합사회", "g": "3", "pct": ""},
                              {"name": "통합과학", "g": "3", "pct": ""}]
        else:
            self.math_menu.configure(values=["미적분", "기하", "확률과통계"])
            if self.math_var.get() not in ["미적분", "기하", "확률과통계"]:
                self.math_var.set("미적분")
            if any(n in ("통합사회", "통합과학") for n in names):
                self.tamgu = [{"name": "탐구1", "g": "3", "pct": ""},
                              {"name": "탐구2", "g": "4", "pct": ""}]
        self._rebuild_tamgu()
        #  다시 계산은 부른 쪽(_apply_axes)이 정한다 — 창을 짓는 중에는
        #  아직 필터 막대가 없다

    def _rebuild_electives(self):
        #  이 학기에 안 보이는 과목의 입력칸은 **버려야 한다.** 안 버리면
        #  파괴된 위젯을 붙들고 있다가 학기를 바꿀 때 터진다.
        keep = {self._subj_key(s) for s in self.subjects if s.get("fixed")}
        for store in (self.grade_entries, self.ach_entries,
                      self.raw_entries, self.unit_entries):
            for k in [k for k in store if k not in keep]:
                store.pop(k, None)
        for w in self.elec_frame.winfo_children():
            w.destroy()
        yr = getattr(self, "active_semester", None) or "1-1"
        #  머리글 — 어느 칸이 무엇인지 한 번만 알려 준다
        hdr = Plain(self.elec_frame)
        hdr.pack(fill="x", pady=(0, 2))
        Label(hdr, text="구분", width=40, font=(FONT, 10),
                     text_color=C["muted"]).pack(side="left", padx=(8, 0))
        for t, w in (("등급", 44), ("성취도", 44), ("원점수", 44), ("시수", 44)):
            Label(hdr, text=t, width=w, font=(FONT, 10),
                         text_color=C["muted"]).pack(side="left", padx=3)
        Label(hdr, text="과목명", font=(FONT, 10),
                     text_color=C["muted"]).pack(side="left", padx=(6, 0))

        #  이 학기에 듣는 과목만 그린다
        for subj in [s for s in self._subjects_of(yr) if not s.get("fixed")]:
            key = self._subj_key(subj)
            row = ctk.CTkFrame(self.elec_frame, fg_color=C["card2"], corner_radius=8)
            row.pack(fill="x", pady=2)
            Label(row, text=subj.get("kind") or "일반", width=40,
                         font=(FONT, 11), text_color=C["muted"]).pack(side="left",
                                                                      padx=(8, 0))
            eg = self._mini_entry(row, 44, ph="1~9"); eg.pack(side="left", padx=3)
            self.grade_entries[key] = eg
            ea = self._mini_entry(row, 44, ph="A/B/C"); ea.pack(side="left", padx=3)
            self.ach_entries[key] = ea
            er = self._mini_entry(row, 44, ph="0~100"); er.pack(side="left", padx=3)
            self.raw_entries[key] = er
            eu = self._mini_entry(row, 44, ph="단위"); eu.pack(side="left", padx=3)
            self.unit_entries[key] = eu
            for ex in (eg, ea, er, eu):
                ex.bind("<KeyRelease>", lambda _=None: self._queue_recompute())

            #  과목명은 **시수 옆**에 둔다. 빈 칸이면 무엇을 넣는지 보여준다.
            ne = Entry(row, width=112, fg_color=C["card"],
                              border_color=C["line"], font=(FONT, 12),
                              placeholder_text="과목명")
            nm = str(subj.get("name") or "")
            if nm and not re.fullmatch(r"(?:일반|사회|과학)\d*", nm):
                ne.insert(0, nm)       # 자동으로 지은 이름은 안내 글자로 남긴다
            ne.pack(side="left", padx=(6, 0), pady=4)
            ne.bind("<KeyRelease>",
                    lambda _=None, s=subj, w=ne: (s.update(name=w.get()),
                                                  self._queue_recompute()))

            ctk.CTkButton(row, text="✕", width=24, height=24, fg_color=C["card"],
                          hover_color=C["line"], font=(FONT, 11),
                          text_color=C["muted"],
                          command=lambda s=subj: self._remove_subject(s)
                          ).pack(side="right", padx=6)

        add = Plain(self.elec_frame)
        add.pack(fill="x", pady=(4, 2))
        ctk.CTkButton(add, text="＋ 과목 추가", width=110, height=26,
                      font=(FONT, 11), fg_color=C["card2"], hover_color=C["tint"],
                      command=self._add_subject).pack(side="left")
        Label(add, text=f"  ({yr} 학기에만 추가됩니다)", font=(FONT, 10),
                     text_color=C["muted"]).pack(side="left")
        #  서랍은 320px 다. 성적표의 과목평균·표준편차·수강자수·
        #  성취도별 분포까지는 여기 안 들어간다 — 넓은 창에서 받는다.
        sheet = Plain(self.elec_frame)
        sheet.pack(fill="x", pady=(6, 2))
        ctk.CTkButton(sheet, text="성적표 그대로 입력", height=30,
                      font=(FONT, 12), fg_color=C["accent"], hover_color=C["hover"], text_color=C["on"],
                      command=self._open_sheet).pack(fill="x")

        self._load_year_entries(yr)
        
    def _open_sheet(self):
        """성적표 그대로 입력 창을 연다(관리자·라이트 공용 모듈)."""
        try:
            gradesheet.open_sheet(self, C, FONT, SEMESTERS, engine)
        except Exception as e:
            self._toast("입력 창을 열지 못했습니다: %s" % e, ms=8000)
            raise

    def _add_subject(self, kind=None):
        """과목을 **이 학기에만** 더한다.

        학기마다 듣는 과목이 다르다. 전에는 목록이 하나뿐이어서 한 학기에
        추가하면 여섯 학기에 모두 생겼고, 개수를 학년별로 다르게 둘 수
        없었다.
        """
        if kind is None:
            kind = self._ask_subject_kind()
            if not kind:
                return
        self._save_year_entries(self.active_semester)
        sem = getattr(self, "active_semester", None) or "1-1"
        d_val = (lambda: {s: "" for s in SEMESTERS})
        subj = {"name": "", "fixed": False, "kind": kind, "sems": [sem],
                "grade": d_val(), "ach": d_val(), "raw": d_val(),
                "unit": d_val()}
        self._subj_key(subj)
        self.subjects.append(subj)
        self._rebuild_electives()
        self.recompute()

    def _remove_subject(self, subj):
        """이 학기에서만 뺀다. 어느 학기에도 안 남으면 아예 지운다.

        전 학기에서 통째로 지우면 2학년 것을 지우려다 3학년 것까지
        사라진다.
        """
        self._save_year_entries(self.active_semester)
        sem = getattr(self, "active_semester", None) or "1-1"
        key = self._subj_key(subj)
        sems = [x for x in self._subj_sems(subj) if x != sem]
        for d in (subj.get("grade"), subj.get("ach"), subj.get("raw"),
                  subj.get("unit")):
            if isinstance(d, dict):
                d[sem] = ""
        if sems:
            subj["sems"] = sems
        else:
            self.subjects = [s for s in self.subjects if s is not subj]
            for d in (self.grade_entries, self.ach_entries,
                      self.raw_entries, self.unit_entries):
                d.pop(key, None)
        self._rebuild_electives()
        self.recompute()

    def _rebuild_tamgu(self):
        for w in self.tamgu_frame.winfo_children():
            w.destroy()
        self.tamgu_widgets = []
        #  탐구 칸 이름을 고칠 수 있는가 — 수능 체제(지원 학년도)가 정한다
        is_2022 = (getattr(self, "target_var", None) is not None
                   and self._axes()[1] >= engine.UNIFIED_SUNEUNG_YEAR)
        for t in self.tamgu:
            row = ctk.CTkFrame(self.tamgu_frame, fg_color=C["card2"], corner_radius=8)
            row.pack(fill="x", pady=2)
            ne = Entry(row, width=100, fg_color=C["card"], border_color=C["line"],
                              font=(FONT, 12)); ne.insert(0, t["name"])
            if is_2022: ne.configure(state="disabled")
            ne.pack(side="left", padx=(8, 4), pady=5)
            ne.bind("<KeyRelease>", lambda _=None, tt=t, w=ne: (tt.update(name=w.get()),
                                                                self._queue_recompute()))
            Label(row, text="등급", font=(FONT, 10), text_color=C["muted"]).pack(side="left")
            ge = self._mini_entry(row, 40); ge.insert(0, t["g"]); ge.pack(side="left", padx=3)
            ge.bind("<KeyRelease>", lambda _=None: self._queue_recompute())
            Label(row, text="백분위", font=(FONT, 10), text_color=C["muted"]).pack(side="left")
            pe = self._mini_entry(row, 48, "0~100"); pe.insert(0, t.get("pct", ""))
            pe.pack(side="left", padx=3); pe.bind("<KeyRelease>", lambda _=None: self._queue_recompute())
            self.tamgu_widgets.append((t, ne, ge, pe))
            if not is_2022:
                ctk.CTkButton(row, text="✕", width=24, height=24, fg_color=C["card"],
                    hover_color=C["line"], font=(FONT, 11), text_color=C["muted"],
                    command=lambda tt=t: self._remove_tamgu(tt)).pack(side="right", padx=6)
        if not is_2022:
            ctk.CTkButton(self.tamgu_frame, text="＋ 탐구 과목 추가", height=26, font=(FONT, 11),
                fg_color=C["card2"], hover_color=C["tint"],
                command=self._add_tamgu).pack(fill="x", pady=(4, 0))

    def _save_tamgu(self):
        for t, ne, ge, pe in getattr(self, "tamgu_widgets", []):
            t["name"] = ne.get(); t["g"] = ge.get(); t["pct"] = pe.get()

    def _add_tamgu(self):
        self._save_tamgu()
        self.tamgu.append({"name": f"탐구{len(self.tamgu)+1}", "g": "", "pct": ""})
        self._rebuild_tamgu(); self.recompute()

    def _remove_tamgu(self, t):
        self._save_tamgu()
        self.tamgu = [x for x in self.tamgu if x is not t]
        self._rebuild_tamgu(); self.recompute()

    #  입력칸은 **과목의 고정 번호**로 찾는다. id(객체) 로 찾으면 파이썬이
    #  사라진 객체의 id 를 재사용해 값이 다른 행에 붙는다(_subj_key 주석).
    def _load_year_entries(self, yr):
        for subj in self.subjects:
            key = self._subj_key(subj)
            for store, field in ((self.grade_entries, "grade"),
                                 (self.ach_entries, "ach"),
                                 (self.raw_entries, "raw"),
                                 (self.unit_entries, "unit")):
                e = store.get(key)
                if e is None:
                    continue
                e.delete(0, "end")
                v = (subj.get(field) or {}).get(yr, "")
                if v not in ("", None):
                    e.insert(0, str(v))

    def _save_year_entries(self, yr):
        d_val = (lambda: {s: "" for s in SEMESTERS})
        for subj in self.subjects:
            key = self._subj_key(subj)
            for store, field in ((self.grade_entries, "grade"),
                                 (self.ach_entries, "ach"),
                                 (self.raw_entries, "raw"),
                                 (self.unit_entries, "unit")):
                if not isinstance(subj.get(field), dict):
                    subj[field] = d_val()
                e = store.get(key)
                if e is None:
                    continue
                val = e.get().strip()
                subj[field][yr] = val.upper() if field == "ach" else val

    def _switch_year(self, val):
        self._save_year_entries(self.active_semester)
        y = {"1학년": "1", "2학년": "2", "3학년": "3"}[val]
        s = self.sem_seg.get().replace("학기", "")
        self.active_semester = f"{y}-{s}"
        self._load_year_entries(self.active_semester)
        if hasattr(self, "semester_title"):
            ys, ss = self.active_semester.split("-")
            self.semester_title.configure(text=f"{ys}학년 {ss}학기")
        self._rebuild_electives()

    def _switch_semester(self, val):
        self._save_year_entries(self.active_semester)
        y = {"1학년": "1", "2학년": "2", "3학년": "3"}[self.year_seg.get()]
        s = val.replace("학기", "")
        self.active_semester = f"{y}-{s}"
        self._load_year_entries(self.active_semester)
        if hasattr(self, "semester_title"):
            ys, ss = self.active_semester.split("-")
            self.semester_title.configure(text=f"{ys}학년 {ss}학기")
        self._rebuild_electives()

    def _on_sem_active(self):
        for s, v in self.sem_off_vars.items():
            self.sem_active[s] = not v.get()
        for y in ["1", "2", "3"]:
            self.year_active[y] = self.sem_active.get(f"{y}-1", True) or self.sem_active.get(f"{y}-2", True)
        self.recompute()


    def _apply_font_scale(self, delta):
        """실리 위주의 즉각적 폰트 조절 (렉 유발하는 set_widget_scaling 대신 초경량 Style 업데이트)."""
        self.font_scale = max(0.8, min(1.6, round(self.font_scale + delta, 1)))
        self._do_font_scale()

    def _do_font_scale(self):
        #  글자는 픽셀로 준다 — 포인트로 주면 화면 배율이 두 번 곱해진다
        s = self.font_scale * ctk.ScalingTracker.get_widget_scaling(self)
        st = ttk.Style()
        st.configure("J.Treeview", font=(FONT, -round(13 * s)), rowheight=round(36 * s))
        st.configure("J.Treeview.Heading", font=(FONT, -round(12 * s)))
        k = ctk.ScalingTracker.get_widget_scaling(self)
        self._fit_columns()
        self._scales = viz.ScaleCache(self, C, round(126 * k), round(24 * k))
        for iid in self.tree.get_children():
            r = self.results[int(iid)]
            self.tree.item(iid, image=self._scales.get(r["_cmp"], r["band"]))

    def _set_theme(self, mode=None, color=None):
        """밝기·색을 바꾼다. 적던 값과 목록은 그대로 둔다."""
        self.prefs = {"mode": mode or self.prefs["mode"],
                      "color": color or self.prefs["color"]}
        ctk.set_appearance_mode("light" if self.prefs["mode"] == "밝게" else "dark")
        uikit.retheme(self, C, uikit.palette(**self.prefs))
        self._style_table()
        self._draw_chart()
        uikit.save_prefs(PREFS, self.prefs)

    def _open_colors(self):
        win = self._top(); win.title("화면 색")
        win.geometry("360x300"); win.configure(fg_color=C["card"])
        win.resizable(False, False)
        Label(win, text="밝기", font=(FONT, 12), text_color=C["muted"]
              ).pack(anchor="w", padx=22, pady=(18, 4))
        mode = Segment(win, ["밝게", "어둡게"], C, font=(FONT, 13), pad=26,
                       command=lambda v: self._set_theme(mode=v))
        mode.set(self.prefs["mode"]); mode.pack(anchor="w", padx=22)
        Label(win, text="색", font=(FONT, 12), text_color=C["muted"]
              ).pack(anchor="w", padx=22, pady=(16, 4))
        grid = Plain(win); grid.pack(anchor="w", padx=18)
        s = ctk.ScalingTracker.get_widget_scaling(self)
        for i, (nm, col) in enumerate(uikit.PRESETS):
            #  견본은 화면 색이 바뀌어도 제 색이어야 한다 — 그래서 그냥 tk 로 그린다
            b = tk.Label(grid, text=nm, bg=col, fg="#ffffff", cursor="hand2",
                         font=uikit.px_font((FONT, 12), s), width=7, pady=round(7 * s))
            b.grid(row=i // 4, column=i % 4, padx=round(4 * s), pady=round(4 * s))
            b.bind("<Button-1>", lambda _e, c=col: self._set_theme(color=c))

        def pick():
            from tkinter import colorchooser
            c = colorchooser.askcolor(self.prefs["color"], parent=win, title="색 고르기")[1]
            if c:
                self._set_theme(color=c)
        ctk.CTkButton(win, text="직접 고르기", height=34, font=(FONT, 12), command=pick,
                      fg_color=C["card2"], hover_color=C["line"], text_color=C["text"]
                      ).pack(fill="x", padx=22, pady=(14, 0))
        return win

    def _open_app_qr(self):
        """학생이 제 휴대폰으로 찍어 앱을 받는 창."""
        win = self._top(); win.title("학생 앱")
        win.geometry("400x520"); win.configure(fg_color=C["card"])
        win.resizable(False, False)
        Label(win, text="학생용 휴대폰 앱", font=(FONT, 18, "bold"),
              text_color=C["text"]).pack(pady=(24, 4))
        Label(win, text="휴대폰 카메라로 비추면 설치 화면이 열립니다", font=(FONT, 12),
              text_color=C["muted"]).pack()
        s = ctk.ScalingTracker.get_widget_scaling(self)
        im = app_qr(max(4, round(300 * s / (len(APP_QR) + 8))))
        from PIL import ImageTk
        pic = ImageTk.PhotoImage(im, master=win)
        lb = tk.Label(win, image=pic, bg="#ffffff", bd=0)
        lb.image = pic
        lb.pack(pady=(16, 12))
        Label(win, text="안드로이드 전용 · 아이폰은 아직 지원하지 않습니다", font=(FONT, 12),
              text_color=C["muted"]).pack()
        row = Plain(win); row.pack(pady=(14, 0))

        def copy_link():
            self.clipboard_clear(); self.clipboard_append(APP_URL)
            a.configure(text="복사했습니다")
            win.after(1500, lambda: a.winfo_exists() and a.configure(text="링크 복사"))

        def save():
            from tkinter import filedialog
            p = filedialog.asksaveasfilename(parent=win, title="QR 그림 저장",
                                             defaultextension=".png", initialfile="진학분석기_앱_QR.png",
                                             filetypes=[("그림", "*.png")])
            if p:
                try:
                    app_qr(20).save(p)
                except OSError as e:
                    self._toast(f"저장하지 못했습니다: {e}")
        kw = dict(height=34, corner_radius=12, font=(FONT, 12), fg_color=C["card2"],
                  hover_color=C["line"], text_color=C["text"])
        a = ctk.CTkButton(row, text="링크 복사", width=120, command=copy_link, **kw)
        a.pack(side="left", padx=4)
        ctk.CTkButton(row, text="그림으로 저장", width=120, command=save, **kw).pack(side="left", padx=4)
        return win

    def _queue_recompute(self, ms=150):
        """키 입력 시 연속 재계산 렉 방지 디바운싱."""
        if hasattr(self, "_recompute_timer") and self._recompute_timer:
            self.after_cancel(self._recompute_timer)
        self._recompute_timer = self.after(ms, self.recompute)

    def _on_weight(self):
        for y, e in self.weight_entries.items():
            try: self.student["weights"][y] = max(0.0, float(e.get()))
            except ValueError: pass
        self._queue_recompute(100)

    def _on_univ_change(self, *_):
        uv = self.univ_var.get()
        if uv != "전체 대학":
            u = next((d for d in self.univs.values() if d["name"] == uv), None)
            gw = (u or {}).get("grade_weights")
            if gw and gw.get("weights"):
                w = gw["weights"]
                for y in ["1", "2", "3"]:
                    self.student["weights"][y] = float(w.get(y, 1))
                    self.weight_entries[y].delete(0, "end")
                    self.weight_entries[y].insert(0, str(int(float(w.get(y, 1)))))
                w_str = " ".join(f"{y}학년:{int(float(w.get(y, 1)))}%" for y in ["1", "2", "3"])
                self.weight_note.configure(
                    text=f"{uv} 비중 {w_str}", text_color=C["green"])
            else:
                self.weight_note.configure(text="학년비중 정보 미검출 — 수동 입력",
                                           text_color=C["muted"])
        else:
            self.weight_note.configure(text="")
        self.recompute()

    # ---------- 스탯/차트/필터/표 ----------
    def _build_stats(self, p):
        """맨 위 — 내 성적, 작년 컷 가운데 내 자리, 판정 분포."""
        self.hero = viz.Chart(p, C, self._paint_hero, height=146)
        self.hero.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.charts = Plain(p)
        self.charts.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for i in (0, 1):
            self.charts.grid_columnconfigure(i, weight=1, uniform="c")

        def box(col, title, draw, height):
            card = self._card(self.charts)
            card.grid(row=0, column=col, sticky="nsew", padx=(0, 5) if col == 0 else (5, 0))
            self._title(card, title, 13).pack(anchor="w", padx=18, pady=(10, 4))
            cv = viz.Chart(card, C, draw, height=height)
            cv.pack(fill="x", padx=18, pady=(0, 14))
            return cv
        self.cut_chart = box(0, "작년 내신컷과 학생 위치", self._paint_cuts, 112)
        self.band_chart = box(1, "합격 가능성", self._paint_bands, 112)
        #  지원 학년도보다 자료 학년도가 이르면 먼저 알린다 — 2028 지원자가
        #  2027 요강 판정을 2028 기준으로 믿지 않도록
        self.gap_note = Label(p, text="", font=(FONT, 12), text_color=C["orange"])
        self._short = False
        self.bind("<Configure>", self._on_window, add="+")

    def _on_window(self, e):
        """낮은 창에서는 그래프 줄을 접어 목록 자리를 남긴다."""
        if e.widget is not self:
            return
        short = e.height < 780 * ctk.ScalingTracker.get_widget_scaling(self)
        if short != self._short:
            self._short = short
            if short:
                self.charts.grid_remove()
            else:
                self.charts.grid()

    def _paint_hero(self, cv):
        st = self._st
        _cut, own, sys_ = engine.naesin_avg_on_cut(st)
        subs = [(k, v["grade"]) for k, v in (st.get("naesin") or {}).items()
                if isinstance(v.get("grade"), (int, float))]
        subs.sort(key=lambda x: FIXED_SUBS.index(x[0]) if x[0] in FIXED_SUBS else 9)
        rows = self._before_band
        viz.hero(cv, {
            "naesin": own, "sys": sys_, "pct": engine._student_pct_avg(st),
            "subs": subs, "trend": self._semester_avgs(), "univs": len(self.univs),
            "ok": sum(1 for r in rows if r["_verdict"] == "지원가능"),
            "total": len(rows) if self._calc_rows is not None else None})

    def _semester_avgs(self):
        """학기별 내신 평균(시수 가중, 한국사 제외). 흐름을 그리기 위한 것이다.

        판정에 쓰는 평균에는 학년 비중이 들어가므로 이 값들의 평균과 다르다.
        """
        out = []
        for sem in SEMESTERS:
            num = den = 0.0
            for subj in self.subjects if self.sem_active.get(sem, True) else ():
                if subj.get("name") == "한국사":
                    continue
                g, _why = engine.subject_grade(gradesheet.subject_record(subj, sem),
                                               scale=5 if self.five_var.get() else 9)
                if g is None:
                    continue
                try:
                    u = float((subj.get("unit") or {}).get(sem) or 1)
                except ValueError:
                    u = 1.0
                num += g * u; den += u
            out.append(num / den if den else None)
        return out

    def _paint_cuts(self, cv):
        my = engine.naesin_avg_on_cut(self._st)[0]
        bins, inside, total = [0] * 16, 0, 0
        for r in self._before_band:
            c = r.get("ipgyeol_naesin")
            if r.get("category") in engine.SKILL_CATEGORIES or \
                    not isinstance(c, (int, float)) or not 1 <= c <= 9:
                continue
            bins[min(15, int((c - 1) / .5))] += 1
            total += 1
            inside += my is not None and c >= my
        viz.histogram(cv, bins, my, inside, total)

    def _paint_bands(self, cv):
        cnt = {}
        for r in self._before_band:
            cnt[r["band"]] = cnt.get(r["band"], 0) + 1
        viz.band_bar(cv, cnt, BAND_ORDER, self.band_pick, self._pick_band)

    def _pick_band(self, band):
        self.band_pick = None if band == self.band_pick else band
        if self._calc_rows is not None:
            self._show_rows()

    def _draw_chart(self):
        for cv in (self.hero, self.cut_chart, self.band_chart):
            cv.redraw()

    def _build_filters(self, bar):

        def line(pady):
            r = Plain(bar); r.pack(fill="x", padx=14, pady=pady)
            return r

        def name(r, text, left=0):
            Label(r, text=text, font=(FONT, 11), text_color=C["muted"]
                  ).pack(side="left", padx=(left, 6))

        def redo(_=None):
            self.recompute()
        r = line((10, 4))
        self.univ_var = ctk.StringVar(value="전체 대학")
        self.univ_menu = ctk.CTkOptionMenu(r, values=["전체 대학"], variable=self.univ_var,
            command=self._on_univ_change, width=180, font=(FONT, 12))
        self.univ_menu.pack(side="left")
        self.search = Entry(r, placeholder_text="학과 검색", width=150, font=(FONT, 12))
        self.search.pack(side="left", padx=10)
        self.search.bind("<KeyRelease>", lambda _=None: self._queue_recompute(120))
        self.only_ok = ctk.CTkCheckBox(r, text="가능만", font=(FONT, 12), width=70,
            checkbox_width=18, checkbox_height=18, border_width=2, command=self.recompute)
        self.only_ok.pack(side="left", padx=(4, 8))
        #  기회균형·고른기회·특수교육·재직자 전형은 해당하는 학생이
        #  소수인데 목록을 채운다. 기본으로 접고, 필요한 학생이 펴 본다.
        #  (자료에서 빼면 그 전형으로만 뽑는 학과가 사라진다)
        self.show_narrow = ctk.CTkCheckBox(r, text="특별전형 포함", font=(FONT, 12),
            checkbox_width=18, checkbox_height=18, border_width=2, command=self.recompute)
        self.show_narrow.pack(side="left")
        r = line((4, 6))
        self.cat_var = ctk.StringVar(value="전체")
        name(r, "유형")
        Segment(r, ["전체", "교과", "종합", "논술", "실기"], C, variable=self.cat_var,
                command=redo, pad=7).pack(side="left")
        self.adm_var = ctk.StringVar(value="전체")
        name(r, "구분", 12)
        Segment(r, ["전체", "수시", "정시"], C, variable=self.adm_var,
                command=redo, pad=7).pack(side="left")
        self.year_var = ctk.StringVar(value="전체")
        name(r, "학년도", 12)
        self.year_filter_seg = Segment(r, ["전체"], C, variable=self.year_var,
                                       command=redo, pad=7)
        self.year_filter_seg.pack(side="left")

    def _build_table(self, p):
        card = self._card(p); card.grid(row=4, column=0, sticky="nsew")
        card.grid_rowconfigure(1, weight=1); card.grid_columnconfigure(0, weight=1)
        top = Plain(card); top.grid(row=0, column=0, columnspan=2, sticky="ew",
                                    padx=6, pady=(4, 0))
        self._build_filters(top)
        cols = ("대학", "학과", "유형", "컷", "컷과 차이", "판정", "지원", "정원", "출처")
        self.tree = ttk.Treeview(card, columns=cols, show="tree headings",
                                 style="J.Treeview")
        #  첫 칸 — 나와 컷을 한 자에 놓은 눈금(viz.ScaleCache)
        self.tree.heading("#0", text="학생 위치")
        for cn in cols:
            left = cn in ("대학", "학과")
            self.tree.heading(cn, text=cn, anchor="w" if left else "center")
            self.tree.column(cn, stretch=left, anchor="w" if left else "center")
        self._tree_w = 0
        self.tree.bind("<Configure>", self._on_tree_size)
        vs = ctk.CTkScrollbar(card, command=self.tree.yview, fg_color=C["card"])
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(14, 0), pady=(2, 12))
        vs.grid(row=1, column=1, sticky="ns", padx=(2, 8), pady=(2, 12))
        self.tree.bind("<Button-1>", self._on_click_cell)
        self.tree.bind("<Double-1>", self._on_double)
        self.tree.bind("<Return>", self._on_key_select)
        self.tree.bind("<space>", self._on_key_select)
        self._style_table()

    #  칸 폭(가장 좁을 때). '대학' '학과' 는 남는 자리를 나눠 갖는다.
    COLS = {"대학": 80, "학과": 104, "유형": 42, "컷": 68, "컷과 차이": 74,
            "판정": 60, "지원": 76, "정원": 40, "출처": 44}

    def _on_tree_size(self, e):
        if abs(e.width - self._tree_w) > 2:
            self._tree_w = e.width
            self._fit_columns()

    def _fit_columns(self):
        """좁은 창이나 큰 글자에서는 덜 급한 칸부터 접는다.

        그냥 두면 오른쪽 칸이 창 밖으로 밀려 '지원가능' 이 안 보인다.
        접은 값은 상세 창에 다 있다.
        """
        k = ctk.ScalingTracker.get_widget_scaling(self)
        need = {c: round(w * k * self.font_scale) for c, w in self.COLS.items()}
        first, show = round(148 * k), list(self.COLS)
        self.tree.column("#0", width=first, minwidth=first, stretch=False, anchor="center")
        for c in ("정원", "출처", "컷", "유형", "판정"):
            if self._tree_w < 20 or first + sum(need[x] for x in show) <= self._tree_w:
                break
            show.remove(c)
        self.tree.configure(displaycolumns=show)
        spare = max(0, self._tree_w - first - sum(need[x] for x in show))
        for c in show:
            more = {"대학": .4, "학과": .6}.get(c, 0)
            self.tree.column(c, width=round(need[c] + spare * more), minwidth=need[c])

    def _col_name(self, event):
        """누른 자리의 칸 이름. 접힌 칸이 있으면 '#9' 같은 번호는 밀린다."""
        c = self.tree.identify_column(event.x)
        return self.tree.column(c, "id") if c not in ("", "#0") else ""

    def _style_table(self):
        st = ttk.Style(); st.theme_use("clam")
        st.layout("J.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # 테두리 없이
        st.configure("J.Treeview", background=C["card"], fieldbackground=C["card"],
                     foreground=C["text"], borderwidth=0)
        st.configure("J.Treeview.Heading", background=C["card2"], foreground=C["muted"],
                     borderwidth=0, relief="flat", padding=(4, 6))
        st.map("J.Treeview.Heading", background=[("active", C["line"])])
        st.map("J.Treeview", background=[("selected", C["tint"])],
               foreground=[("selected", C["tint_on"])])
        #  판정은 첫 칸의 눈금이 색으로 보인다. 글자까지 칠하면 표가 온통
        #  한 색이 된다 — 갈 수 없거나 판정하지 않은 줄만 흐리게 한다.
        for b in BAND_ORDER:
            self.tree.tag_configure(b, foreground=C[
                "muted" if b in ("판정보류", "지원불가") else "text"])
        self._do_font_scale()

    # ---------- 2028 입시 안내 카드 ----------
    def _guide_slot(self, name, parent, width, pack=None, grid=None):
        """안내 카드가 들어갈 자리. 보일 카드가 없으면 자리도 없다."""
        holder = Plain(parent)
        show = ((lambda: holder.pack(**pack)) if pack
                else (lambda: holder.grid(**grid)))
        hide = holder.pack_forget if pack else holder.grid_forget
        self.guide_slots[name] = [holder, None, show, hide, width]

    def _guide_who(self):
        is22, target = self._axes()[:2]
        return ("2022 개정" if is22 else "현행(2015)"), target

    def _refresh_guide(self):
        who = self._guide_who()
        for name, slot in self.guide_slots.items():
            holder, shown, show, hide, width = slot
            card = guidecards.for_slot(self.guide, name, *who, dismissed=self.guide_off)
            if name == "result" and not self.results:
                card = None
            #  같은 카드면 그대로 둔다 — 성적을 칠 때마다 다시 지으면
            #  펼쳐 둔 것이 접힌다
            if shown == (card and (self.guide["version"], card["id"])):
                continue
            for w in holder.winfo_children():
                w.destroy()
            slot[1] = card and (self.guide["version"], card["id"])
            if card:
                i = card["id"]
                #  판정 화면에서는 펴지 않고 창으로 연다 — 작은 창에서 펴면
                #  학과 표가 밀려 사라진다
                GuideCard(holder, card, width,
                          on_dismiss=lambda i=i: self._dismiss_guide(i),
                          on_open=((lambda i=i: self._open_guide(i))
                                   if name == "result" else None)).pack(fill="x")
                show()
            else:
                hide()

    def _dismiss_guide(self, card_id):
        self.guide_off.add(card_id)
        guidecards.save_dismissed(GUIDE_OFF, self.guide_off)
        self._refresh_guide()

    def _fetch_guide(self):
        """새 안내 글 받기. 없거나 깨졌으면 지금 것을 그대로 쓴다."""
        url = self.cfg.get("update_url", "").rstrip("/")
        if not url:
            return

        def work():
            try:
                os.makedirs(PUBLISHED, exist_ok=True)
                if guidecards.store_if_newer(GUIDE, http_get(f"{url}/guide_cards.json")):
                    self.after(0, self._reload_guide)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()

    def _show_guide_btn(self):
        if not self.guide["cards"]:
            self.guide_btn.pack_forget()
        elif not self.guide_btn.winfo_manager():
            self.guide_btn.pack(side="right", padx=(6, 0), before=self.data_btn)

    def _reload_guide(self):
        self.guide = guidecards.load(GUIDE)
        self._show_guide_btn()
        self._refresh_guide()

    def _open_guide(self, focus=None):
        """모아보기. focus 는 펼쳐 둘 카드 — 판정 화면에서 눌러 들어온 것."""
        win = self._top(); win.title("2028 입시 안내")
        win.geometry("560x620"); win.resizable(False, False); win.configure(fg_color=C["bg"])
        only = ctk.StringVar(value="전체")
        Segment(win, ["전체", *guidecards.STATUSES], C, variable=only,
            command=lambda _=None: draw(), font=(FONT, 12)).pack(anchor="w", padx=16, pady=(16, 8))
        box = ctk.CTkScrollableFrame(win, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=8, pady=(0, 12))

        def draw():
            for w in box.winfo_children():
                w.destroy()
            cards = [c for c in guidecards.list_for(self.guide, *self._guide_who())
                     if only.get() in ("전체", c["status"])]
            for c in cards:
                here = c["id"] == focus
                g = GuideCard(box, c, 500, on_dismiss=(lambda i=c["id"]: (
                    win.destroy(), self._dismiss_guide(i))) if here else None)
                g.pack(fill="x", padx=4, pady=(0, 8))
                if here:
                    g.toggle()
            if not cards:
                Label(box, text="지금 볼 안내가 없습니다", font=(FONT, 13),
                             text_color=C["muted"]).pack(pady=40)
        draw()
        return win

    # ---------- 로직 ----------
    def _collect_student(self):
        self._save_year_entries(self.active_semester)
        self._save_tamgu()
        #  세 축 — 내신 체계(교육과정) · 지원 학년도(수능 체제) · 졸업 여부.
        #  예전에는 5등급 토글 하나가 수능 체제까지 정했는데, 2015 이수
        #  N수생은 9등급 내신으로 2028 통합수능을 친다.
        _is22, _target, _grad, _gy, _ = self._axes()
        _unified = _target >= engine.UNIFIED_SUNEUNG_YEAR
        st = {"gyeyeol": self.gye_var.get()}
        st.update(engine.axes_payload(_is22, _target, _grad, _gy))
        w = self.student["weights"]
        yrs = ["1", "2", "3"]
        tw = sum(w[y] for y in yrs) or 1
        #  **여기서 9등급으로 바꾸지 않는다.** 예전에는 토글 하나로
        #  모든 과목을 9등급으로 바꿔 엔진에 넘겼다. 그러면 대학 표가
        #  5칸인 날(2028 요강)이 왔을 때 갈 곳이 없다. 학생 성적은
        #  제 체계 그대로 두고, 체계가 몇인지만 적어 보낸다 —
        #  옮기는 일은 전형마다 그 표를 보고 `gyogwa.evaluate` 가 한다.
        conv = (lambda g: g)
        
        naesin = {}
        auto_n = 0
        grade_sources = {}
        for subj in self.subjects:
            subj_sources = {}
            zsum = 0.0
            zcnt = 0
            rsum = 0.0
            rcnt = 0
            nm = (subj.get("name") or "").strip()
            if not nm:
                #  이름을 아직 안 적었어도 **성적은 세어야 한다.** 예전에는
                #  이름이 비면 건너뛰어서, 등급만 넣은 과목이 내신 평균에
                #  안 들어갔다. 반영교과 판정에는 이름이 아니라 kind 를
                #  쓰므로 자리표시자로 충분하다.
                if not any((subj.get(f) or {}).get(s)
                           for f in ("grade", "ach", "raw")
                           for s in SEMESTERS):
                    continue        # 아무 것도 안 넣은 빈 행이다
                auto_n += 1
                nm = "%s%d" % (subj.get("kind") or "선택", auto_n)
                while nm in naesin:
                    auto_n += 1
                    nm = "%s%d" % (subj.get("kind") or "선택", auto_n)
            weighted_sum = 0
            total_units = 0
            valid_semesters = 0
            yearly_grades = {}
            subject_weight_sum = 0.0
            for y in yrs:
                s1, s2 = f"{y}-1", f"{y}-2"

                def get_sem(sem):
                    """그 학기 성적 → (등급, 이수단위, 어떻게 구했나).

                    석차등급이 없으면 성취도별 비율 → 원점수 Z환산 →
                    성취도 고정값 순으로 내려간다(`engine.subject_grade`).
                    전에는 A를 무조건 1.5로 바꿔서, A를 70% 주는 과목과
                    12% 주는 과목이 같은 값이었다.
                    """
                    if not self.sem_active.get(sem, True):
                        return None, 0, None
                    #  예전 자료에는 없는 칸이 있다 — get 으로 읽는다
                    rec = gradesheet.subject_record(subj, sem)
                    #  **추정 등급도 학생 체계로 낸다.** 안 그러면 한
                    #  평균 안에 5등급(석차)과 9등급(추정)이 섞인다.
                    score, why = engine.subject_grade(
                        rec, scale=5 if self.five_var.get() else 9)
                    #  5등급제 환산은 **석차등급에만** 건다. 나머지는
                    #  백분위에서 9등급으로 바로 계산한 값이다.
                    if score is not None and why == "seokcha":
                        score = conv(score)
                    u = (subj.get("unit") or {}).get(sem, "")
                    u_val = 1
                    if u:
                        try: u_val = int(float(u))
                        except ValueError: pass
                    return score, u_val, why

                score1, u1, why1 = get_sem(s1)
                score2, u2, why2 = get_sem(s2)
                #  **Z 석차백분위도 과목마다 모은다.** 연세대 추천형은
                #  공통·일반선택을 '등급점수 50% + Z점수 환산 50%' 로
                #  본다. 등급 하나로는 못 셈한다.
                for sem in (s1, s2):
                    if not self.sem_active.get(sem, True):
                        continue
                    _r = gradesheet.subject_record(subj, sem)
                    _z = engine.pct_from_z_round(_r.get("raw"),
                                                 _r.get("mean"),
                                                 _r.get("sd"))
                    if _z is not None:
                        zsum += _z
                        zcnt += 1
                    try:
                        rsum += float(str(_r.get("raw") or "").strip())
                        rcnt += 1
                    except ValueError:
                        pass
                #  여기서 w 를 쓰면 안 된다 — 학년 비중 w 를 덮어써서,
                #  등급을 한 칸만 넣어도 아래 w[y] 에서 죽었다.
                for _w in (why1, why2):
                    if _w:
                        grade_sources[_w] = grade_sources.get(_w, 0) + 1
                        subj_sources[_w] = subj_sources.get(_w, 0) + 1
                
                sem_sum = 0; sem_count = 0; sem_u = 0
                if score1 is not None: sem_sum += score1; sem_count += 1; sem_u += u1
                if score2 is not None: sem_sum += score2; sem_count += 1; sem_u += u2
                
                if sem_count > 0:
                    year_avg = sem_sum / sem_count
                    yearly_grades[y] = year_avg
                    weighted_sum += year_avg * w[y]
                    subject_weight_sum += w[y]
                    total_units += sem_u
                    valid_semesters += 1
                    
            if valid_semesters > 0 and subject_weight_sum > 0:
                weighted_avg = round(weighted_sum / subject_weight_sum, 2)
                zpct = round(zsum / zcnt, 4) if zcnt else None
                raw_avg = round(rsum / rcnt, 3) if rcnt else None
                naesin[nm] = {"grade": weighted_avg, "units": total_units,
                              "yearly_grades": yearly_grades,
                              "raw_data": subj.get("raw") or {},
                              "ach_data": subj.get("ach") or {},
                              "kind": subj.get("kind"),
                              "type": subj.get("type"),
                              #  Z 석차백분위(0~100, 작을수록 우수).
                              #  원점수·평균·표준편차를 다 넣은 학기만
                              #  센다 — 하나도 없으면 None 이고, 그
                              #  대학은 '못 셈' 이라고 말해야 한다.
                              "zpct": zpct,
                              #  학생이 **실제로 넣은** 원점수만의 평균.
                              #  비면 None — 지어낸 원점수로 '상윗값' 을
                              #  고르면 학생이 좋아 보인다.
                              "raw_avg": raw_avg,
                              #  이 과목의 등급을 어떻게 구했나 — 가장
                              #  많이 쓴 방법 하나를 남긴다
                              "grade_source": (max(subj_sources,
                                                   key=subj_sources.get)
                                               if subj_sources else None)}

        st["naesin"] = naesin
        st["grade_sources"] = grade_sources
        su = dict(self.student["suneung"])
        for a, e in self.suneung_entries.items():
            try: su[a] = int(float(e.get()))
            except ValueError: pass
        tg = []
        for t in self.tamgu:
            try: tg.append(int(float(t["g"])))
            except (ValueError, TypeError): pass
        tg.sort()
        su["탐구1"] = tg[0] if tg else 3
        su["탐구2"] = tg[1] if len(tg) > 1 else (tg[0] if tg else 3)
        su["수학선택"] = self.math_var.get()
        #  2028학년도 수능은 선택과목이 없다 — 엔진이 이 값으로
        #  '미적분·기하 응시자' 조건을 적용할지 가린다.
        if _unified:
            su["suneung_system"] = 2022
            #  통합사회·통합과학을 이름으로도 보낸다 — 2028 요강은
            #  '통합과학만', '사회·과학을 각각 한 영역' 처럼 가려 쓴다
            for t in self.tamgu:
                if t.get("name") in ("통합사회", "통합과학"):
                    try: su[t["name"]] = int(float(t["g"]))
                    except (ValueError, TypeError): pass
        st["suneung"] = su
        def _f(v):
            try: return float(v) if str(v).strip() else None
            except ValueError: return None
        bb = {a: _f(e.get()) for a, e in self.baekbunwi_entries.items()}
        tp = [x for x in (_f(t.get("pct")) for t in self.tamgu) if x is not None]
        bb["탐구"] = round(sum(tp) / len(tp), 1) if tp else None
        st["baekbunwi"] = bb
        cat = self.cat_var.get()
        st["categories"] = [] if cat == "전체" else [cat]
        return st

    def _show_grade_sources(self, src):
        """내신 등급을 어떤 방법으로 구했는지 한 줄로 알린다."""
        lb = getattr(self, "grade_src_note", None)
        if lb is None or not lb.winfo_exists():
            return
        if not src:
            lb.configure(text="")
            return
        words = (("seokcha", "석차등급"), ("dist", "성취도 비율 환산"),
                 ("zscore", "원점수 Z환산"), ("fixed", "성취도 참고값"))
        parts = ["%s %d" % (w, src[k]) for k, w in words if src.get(k)]
        txt = "등급 산출 — " + " · ".join(parts)
        if src.get("fixed"):
            txt += ("\n참고값 %d칸은 성취도만 보고 잡은 값입니다. "
                    "성적표 그대로 입력에서 A/B/C 비율이나 과목평균·"
                    "표준편차를 넣으면 정확해집니다." % src["fixed"])
            lb.configure(text=txt, text_color=C["orange"])
        else:
            lb.configure(text=txt, text_color=C["muted"])

    def recompute(self):
        """성적이 바뀌었으면 뒤에서 다시 계산하고, 거르기만 바뀌었으면 바로 보인다.

        전에는 검색어 한 글자에도 7천 줄을 처음부터 계산하면서 그동안
        (1~2초) 창이 얼어 있었다.
        """
        if not self.univs:
            return
        st = self._collect_student()
        self._show_grade_sources(st.get("grade_sources") or {})
        self._st = st
        #  유형 거르기는 다 계산한 뒤에 한다 — 단추를 누를 때마다 다시
        #  계산하지 않도록
        st["categories"] = []
        key = json.dumps(st, ensure_ascii=False, sort_keys=True, default=str)
        if key == self._calc_key and self._calc_univs is self.univs:
            if self._calc_rows is not None:
                self._show_rows()
            return                                # 계산 중이면 끝나고 보인다
        self._calc_key, self._calc_univs, self._calc_rows = key, self.univs, None
        self._job += 1
        self._busy("계산 중")
        box = {}
        threading.Thread(target=self._calc, daemon=True,
                         args=(self._job, copy.deepcopy(st), self.univs, box)).start()
        self._wait_calc(self._job, box)

    def _busy(self, text, who="계산"):
        """위쪽에 지금 하는 일을 적는다. 내려받기와 계산이 서로 지우지 않게 나누되,
        좁은 창에서 단추를 밀어내지 않도록 하나만 보인다."""
        self._notes[who] = text
        self.busy_note.configure(text=next(
            (self._notes[k] for k in ("받기", "계산", "알림") if self._notes.get(k)), ""))

    def _calc(self, job, st, univs, box):
        """뒤에서 도는 계산. 화면은 건드리지 않는다. 새 일이 오면 그만둔다."""
        try:
            rows = []
            for code in list(univs):
                if job != self._job:
                    return
                rows += engine.run(st, univs=univs, codes=[code])
            mine = engine.naesin_avg_on_cut(st)[0]
            for r in rows:
                r["_verdict"] = engine.summarize(r)
                r["_cmp"] = engine.band_compare(r, st, mine)
            box["rows"] = rows
        except Exception as e:
            box["err"] = e

    def _wait_calc(self, job, box):
        if job != self._job:
            return
        if "err" in box:
            #  예외를 삼키지 않는다 — 안 그러면 눌러도 아무 일이 없어 보인다
            self._busy("")
            self._calc_key = None
            self._toast("목록을 다시 계산하지 못했습니다: %s" % box["err"], ms=8000)
            raise box["err"]
        if "rows" not in box:
            self.after(25, lambda: self._wait_calc(job, box))
            return
        self._calc_rows = box["rows"]
        self._busy("")
        self._show_rows()

    def _show_rows(self):
        """계산해 둔 줄에서 지금 거르기에 맞는 것만 보인다."""
        res = self._calc_rows
        uv = self.univ_var.get()
        if uv != "전체 대학":
            res = [r for r in res if r.get("univ") == uv]
        yr = self.year_var.get()
        if yr != "전체":
            y = int("".join(ch for ch in yr if ch.isdigit()) or 0)
            res = [r for r in res if r.get("year") == y]
        adm = self.adm_var.get()
        if adm != "전체":
            res = [r for r in res if (r.get("admission_type") or "수시") == adm]
        cat = self.cat_var.get()
        if cat != "전체":
            res = [r for r in res if cat == (r.get("category") or "")]
        kw = self.search.get().strip().lower()
        if kw:
            res = [r for r in res if kw in (r["unit"] or "").lower()]
        #  특별전형(기회균형·특수교육·재직자 등)은 기본으로 접는다
        if not self.show_narrow.get():
            res = [r for r in res if not r.get("narrow")]
        if self.only_ok.get():
            res = [r for r in res if r["_verdict"] == "지원가능"]
        self._before_band = res
        if self.band_pick:
            res = [r for r in res if r["band"] == self.band_pick]
        bo = {b: i for i, b in enumerate(BAND_ORDER)}
        self.results = sorted(res, key=lambda r: (bo.get(r["band"], 9), r["univ"], r["unit"]))
        self._fill_tree(); self._update_stats(); self._draw_chart()
        self._refresh_guide()


    def _fill_tree(self):
        """보이는 만큼 먼저 채우고 나머지는 틈틈이 잇는다."""
        self.tree.delete(*self.tree.get_children())
        self.tree.yview_moveto(0)
        self._fill += 1
        self._fill_more(self._fill, 0, 40)

    def _fill_more(self, turn, start, n):
        if turn != self._fill:
            return                                # 그새 목록이 바뀌었다
        end = time.perf_counter() + .012            # 한 번에 창을 붙잡는 시간
        i = start
        while i < len(self.results) and (i < start + n or time.perf_counter() < end):
            r = self.results[i]
            pg = r.get("unit_page") or r.get("rule_page") or r.get("ipgyeol_page")
            src = f"p.{pg}" if pg else "원문" if r.get("sources") else "–"
            c = r["_cmp"]
            self.tree.insert("", "end", iid=str(i), tags=(r["band"],),
                image=self._scales.get(c, r["band"]),
                values=(r["univ"], r["unit"], r["category"],
                        "–" if c is None else ("추정 " if c.estimated else "") + c.fmt(c.cut),
                        viz.gap_text(c) or "–", r["band"], r["_verdict"],
                        r.get("count") or "–", src))
            i += 1
        if i < len(self.results):
            self.after(6, lambda: self._fill_more(turn, i, 0))

    def _update_stats(self):
        gap = engine.data_year_gap_notice(
            self._axes()[1], [d.get("year") for d in self.univs.values()])
        if gap:
            self.gap_note.configure(text=gap)
            self.gap_note.grid(row=2, column=0, sticky="w", padx=6, pady=(0, 6))
        else:
            self.gap_note.grid_forget()

    def _on_click_cell(self, event):
        # '출처' 열 단일클릭 시 원문 페이지 열기
        col = self._col_name(event)
        rowid = self.tree.identify_row(event.y)
        if not rowid:
            return
        try:
            idx = int(rowid)
            if 0 <= idx < len(self.results):
                r = self.results[idx]
                if col == "출처":
                    self.open_source(r)
        except Exception:
            pass

    #  예외를 삼키지 않는다. `except: pass` 로 두면 눌러도 아무 일이
    #  안 일어나고, 사용자는 '먹통' 이라고밖에 말할 수 없다. 무엇이
    #  잘못됐는지 화면에 알려야 고칠 수 있다.
    def _on_double(self, event):
        # 더블클릭 시 상세 정보 창 열기 (출처 열 제외)
        col = self._col_name(event)
        rowid = self.tree.identify_row(event.y)
        if not rowid:
            return
        try:
            idx = int(rowid)
        except ValueError:
            return
        if not (0 <= idx < len(self.results)) or col == "출처":
            return
        try:
            self.show_detail(self.results[idx])
        except Exception as e:
            self._toast("상세 정보를 열지 못했습니다: %s" % e, ms=8000)
            raise

    def _on_key_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        try:
            idx = int(sel[0])
        except ValueError:
            return
        if not (0 <= idx < len(self.results)):
            return
        try:
            self.show_detail(self.results[idx])
        except Exception as e:
            self._toast("상세 정보를 열지 못했습니다: %s" % e, ms=8000)
            raise

    # ---------- 상세 ----------
    def _criteria_box(self, parent, x):
        """대학이 공시한 지원 기준을 한 묶음으로 보여준다.

        합격컷만으로는 지원 판단이 안 된다. 전형요소를 몇 %씩 보는지,
        어떤 교과를 반영하는지, 학년별 비중이 어떻게 되는지가 있어야 한다.
        공시되지 않은 항목은 **없다고 적는다** — 빈칸이면 프로그램이 정보를
        못 받아온 것처럼 보인다. (모바일 앱과 같은 항목·같은 문구)
        """
        rows = []

        # 학년도 — 발행본에 2027 과 2026 이 섞여 있다(연세대 서울은 2026)
        if x.get("year"):
            rows.append(("학년도", f"{x['year']}학년도 요강"))

        #  2028 지원자에게 — 이 대학이 2028학년도에 바꾸는 것(전형계획·보도
        #  기준, tools/curated_2028.py). 판정은 위 학년도 요강으로 낸 것이고
        #  이 내용은 계산에 넣지 않았다.
        pv = x.get("preview_2028")
        if pv and getattr(self, "target_var", None) is not None \
                and self._axes()[1] >= engine.UNIFIED_SUNEUNG_YEAR:
            rows.append(("2028 기준", "%s · %s · 계산에 넣지 않음"
                         % (pv.get("basis") or "", pv.get("as_of") or "")))
            srcs = pv.get("sources") or {}
            for e in pv.get("items") or []:
                s = srcs.get(e.get("src")) or {}
                rows.append(("2028 " + (e.get("topic") or ""),
                             "%s [%s]" % (e.get("text"), s.get("name") or e.get("src"))))

        #  어디가 자료집의 학과별 권장과목 — 2022 개정 학생에게만. 판정과 무관하다
        rec = x.get("rec_2028")
        if rec and getattr(self, "curriculum_var", None) is not None \
                and self.curriculum_var.get() == "2022":
            rows.extend(engine.rec_lines(rec, (getattr(self, "_st", None) or {}).get("naesin") or ()))
            rows.append(("└ 출처", "%s · 판정에 넣지 않음" % (rec.get("basis") or "")))

        # 수능최저 기준의 출처 — 이 학과 것인지, 전형 공통인지, 못 찾은 것인지
        mk = x.get("match")
        if mk:
            lb = MATCH_LABEL.get(mk, mk)
            rows.append(("최저 근거", ("" + lb) if mk in MATCH_CAUTION else lb))

        #  어디가 컷이 **어느 전형의 것인지**. 요강이 없는 대학은 전형을
        #  어디가 이름대로 나눠 담는다. 예전에는 한 학과의 전형 셋을
        #  하나로 합치고 '일반' 컷을 대표로 썼다 — 서울대 사회복지학과가
        #  2.36 으로 보였고, 지역균형은 1.30 이었다.
        if x.get("ipgyeol_label"):
            rows.append(("입결 전형", str(x["ipgyeol_label"])))
        #  전형별로 컷이 갈리는데 어느 전형인지 못 가렸다. 가장 엄격한
        #  것을 대표로 쓰고 있으니, 전형별 값을 다 보여 자기 전형을
        #  찾게 한다.
        ch = x.get("ipgyeol_choices")
        if ch:
            rows.append(("전형별 입결",
                         " · ".join("%s %s등급" % (c.get("track"),
                                                c.get("cut"))
                                    for c in ch)))

        # 최저 기준의 원문 — 교차 점검용.
        # 요강을 읽어 채운 값은 반드시 원문·출처를 붙인다.
        rsent = x.get("rule_sentence")
        if rsent:
            rows.append(("최저 원문", str(rsent)))
            rsrc, rpg = x.get("rule_src"), x.get("rule_page")
            if rsrc:
                # 쪽 번호는 보조 수단이다 — 요강은 판본마다 쪽이 다르다.
                # 위에 붙인 '최저 원문' 을 Ctrl+F 로 찾는 것이 확실하다.
                rows.append(("└ 출처",
                             f"{rsrc} · (참고) 관리자 PDF {rpg}쪽" if rpg
                             else str(rsrc)))

        #  한 유형 안에서 최저가 갈린다 — 어느 전형 기준인지 알려 준다.
        #  (서울대 지역균형은 3합 7, 일반전형은 미적용이다)
        if x.get("su_note"):
            rows.append(("전형별 최저", str(x["su_note"])))

        # 충족 여유 — '통과' 만으로는 얼마나 여유가 있는지 알 수 없다
        su = x.get("suneung") or {}
        mg, stt = su.get("margin"), su.get("status")
        if isinstance(mg, (int, float)) and stt in ("pass", "fail"):
            v = abs(mg)
            vs = f"{v:.0f}" if float(v).is_integer() else f"{v:.2f}"
            if mg == 0:
                rows.append(("여유", "기준과 정확히 같음 — 여유 없음"))
            else:
                rows.append(("여유", f"기준보다 {vs}등급 여유" if mg > 0
                             else f"기준에서 {vs}등급 부족"))

        # 계열 불일치 — 지원 자체가 안 되는 경우
        if x.get("gyeyeol_match") is False:
            rows.append(("계열", "학생 계열과 모집 계열이 다릅니다"))

        # ⚠️ 자동 추출본의 method / gyogwa 는 요강에서 읽은 값이 아니라 **기본값**이다.
        # {"교과":100} 과 반영교과 국어·수학·영어·사회·과학 은 교과 계산이 죽지
        # 않게 넣어 둔 자리표시자다. 발행본 5,577 학과 중 5,498 개가 이것이고
        # 진짜 공시값은 배재대 3개 전형뿐이었다.
        # 이걸 "대학이 공시한 기준" 으로 보여주면 학생이 틀린 기준을 믿는다.
        def _is_placeholder(mm):
            if not isinstance(mm, dict):
                return False
            if mm.get("placeholder"):
                return True
            if not x.get("auto"):          # 검수된 전형이면 그대로 믿는다
                return False
            subs = mm.get("subjects")
            if isinstance(subs, list):
                return [str(s) for s in subs] == ["국어", "수학", "영어", "사회", "과학"]
            keys = [k for k in mm if k != "placeholder"]
            return keys == ["교과"] and mm.get("교과") == 100

        m = x.get("method")
        msrc = m.get("_source") if isinstance(m, dict) else None
        if isinstance(m, dict) and m and not _is_placeholder(m):
            #  요강이 '점' 으로 적었으면 그대로 '점' 이라고 말한다.
            #  충북대는 '학생부교과 80점' 이라고 적는데 이걸 '80%' 로
            #  보여주면 나머지 20% 가 있는 것처럼 읽힌다.
            _u = "점" if m.get("_unit") == "점" else "%"
            parts = [f"{k} {v}{_u}" for k, v in m.items()
                     if isinstance(v, (int, float)) and v > 0]
            if parts:
                rows.append(("전형요소", " + ".join(parts)))
            # 위치 — 쪽 번호는 판본마다 달라서 섹션 제목을 준다.
            # (로컬 동국대 요강의 인쇄 46쪽은 논술 전형방법인데 대학 홈페이지
            #  요강의 46쪽은 특성화고교 기준학과였다)
            sec = (msrc or {}).get("section")
            if sec:
                rows.append(("└ 위치", f"요강 「{sec}」"))
            # 1단계 / 2단계 구조
            stages = (msrc or {}).get("stages")
            if isinstance(stages, list) and len(stages) > 1:
                segs = []
                for st in stages:
                    if not isinstance(st, dict):
                        continue
                    no = st.get("stage")
                    el = st.get("elements") or {}
                    #  단계도 요강이 적은 단위를 따른다. 서울대 일반전형은
                    #  '1단계 성적 100점 + 면접 100점' 이다 — %로 보여주면
                    #  합이 200% 가 되어 잘못 읽은 값처럼 보인다.
                    su = "점" if (st.get("unit") == "점"
                                 or m.get("_unit") == "점") else "%"
                    body = " + ".join(f"{k} {v}{su}" for k, v in el.items())
                    head = "일괄" if not no else f"{no}단계"
                    if body:
                        segs.append(f"{head} {body}")
                if segs:
                    mult = (msrc or {}).get("multiplier")
                    txt = "  →  ".join(segs)
                    rows.append(("선발 단계",
                                 txt + (f"   (1단계 {mult})" if mult else "")))
            # 원문 문장 — 교차 점검용
            tx = (msrc or {}).get("text")
            if tx:
                rows.append(("요강 원문", str(tx)))
        else:
            rows.append(("전형요소", "요강에서 확인되지 않음"))

        spec = x.get("gyogwa_spec")
        _fake = _is_placeholder(spec)
        if _fake:
            rows.append(("반영교과", "요강에서 확인되지 않음 (전 과목으로 계산)"))
        if isinstance(spec, dict) and not _fake:
            subs = spec.get("subjects")
            if subs:
                rows.append(("반영교과", "·".join(str(s) for s in subs)))
                gsrc = spec.get("_source") or {}
                if gsrc.get("section"):
                    rows.append(("└ 위치", f"요강 「{gsrc['section']}」"))
                if gsrc.get("text"):
                    rows.append(("└ 원문", str(gsrc["text"])))
            scale = spec.get("scale")
            if isinstance(scale, dict) and scale:
                keys = sorted(scale, key=lambda k: int(k) if str(k).isdigit() else 99)
                txt = " / ".join(f"{k}등급 {scale[k]:g}" for k in keys[:5])
                rows.append(("등급환산", txt + (" …" if len(keys) > 5 else "")))
                ssrc = spec.get("_scale_source") or {}
                if ssrc.get("printed_page") or ssrc.get("section"):
                    w = []
                    if ssrc.get("section"):
                        w.append(f"요강 「{ssrc['section']}」")
                    if ssrc.get("printed_page"):
                        w.append(f"{ssrc['printed_page']}쪽")
                    rows.append(("└ 위치", " · ".join(w)))
            #  진로선택 과목은 등급이 없고 성취도(A/B/C)만 나온다. 대학이
            #  정한 환산값을 보여준다. **계산은 아직 고정 근사값을 쓴다** —
            #  성취도를 점수로 바꾸는 자리가 대학별이 아니라 학생 입력
            #  단계에 있어서, 그걸 옮기는 것은 내신 계산 전체를 건드린다.
            ach = spec.get("ach_scale")
            if isinstance(ach, dict) and ach:
                rows.append(("진로선택 환산",
                             " / ".join(f"{k} {ach[k]:g}점"
                                        for k in sorted(ach))
                             + "   (요강 공시값 · 계산에는 아직 반영 안 됨)"))
            sel = spec.get("selection_rules")
            if sel:
                def _one(rr):
                    if not isinstance(rr, dict):
                        return str(rr)
                    pick = "상위" if rr.get("pick") == "best" else (rr.get("pick") or "")
                    n = rr.get("n")
                    g = rr.get("group", "")
                    return f"{g}" if n is None else f"{g} 중 {pick} {n}과목"
                rows.append(("과목선택", ", ".join(_one(rr) for rr in sel)))

        #  평가 세부사항 — 서류·면접을 무엇으로 나눠 보는가.
        #  종합전형에서 '서류 100%' 만 알려 주면 학생이 준비할 것을 모른다.
        #  요강에 표로 실려 있으니 그대로 보여준다.
        ev = x.get("evaluation")
        if isinstance(ev, dict):
            for kind, label in (("서류", "서류평가"), ("면접", "면접평가")):
                blk = ev.get(kind)
                if not isinstance(blk, dict):
                    continue
                items = blk.get("items") or []
                if not items:
                    continue
                head = []
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    nm = str(it.get("item") or "")
                    if not nm:
                        continue
                    w, wb = it.get("weight"), it.get("weights_by")
                    pt, ms = it.get("points"), it.get("max_score")
                    if isinstance(w, (int, float)):
                        head.append(f"{nm} {int(w)}%")
                    elif isinstance(wb, dict) and wb:
                        head.append(nm + " " + "/".join(f"{v}%" for v in wb.values()))
                    elif isinstance(pt, (int, float)):
                        #  비율이 아니라 배점이다(충북대 서류평가는 80점 만점)
                        head.append(f"{nm} {pt:g}점")
                    elif isinstance(ms, (int, float)):
                        head.append(f"{nm} 최대 {ms:g}점")
                    else:
                        head.append(nm)
                if head:
                    rows.append((label, " · ".join(head)))
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    cont = [str(c) for c in (it.get("content") or []) if str(c).strip()]
                    if not cont:
                        continue
                    area = str(it.get("area") or "")
                    nm = str(it.get("item") or "")
                    ttl = f"{area} · {nm}" if area and area != nm else nm
                    rows.append(("└ " + ttl, " / ".join(cont)))
                where = []
                if blk.get("section"):
                    where.append(f"요강 「{blk['section']}」")
                if blk.get("printed_page"):
                    where.append(f"{blk['printed_page']}쪽")
                if blk.get("from_text"):
                    where.append("표가 아닌 본문에서 읽음")
                if where:
                    rows.append(("└ 위치", " · ".join(where)))
            fmt = ev.get("interview_format")
            if isinstance(fmt, dict) and fmt:
                parts = []
                if fmt.get("minutes"):
                    parts.append(f"{fmt['minutes']}분 내외")
                if fmt.get("examiners"):
                    parts.append(f"면접관 {fmt['examiners']}인 이상")
                if fmt.get("kinds"):
                    parts.append("·".join(str(k) for k in fmt["kinds"]))
                if parts:
                    rows.append(("면접 방식", " · ".join(parts)))

        #  면접 방식·시간·문항 — '면접 30%' 만으로는 준비할 것을 모른다
        itv = x.get("interview")
        if isinstance(itv, dict):
            irows = itv.get("rows") or []
            if irows:
                rows.append(("면접 안내", "요강이 밝힌 방식과 시간"))
                for r in irows:
                    if not isinstance(r, dict):
                        continue
                    bits = [str(r[k]) for k in ("way", "time") if r.get(k)]
                    if r.get("examiners"):
                        bits.append(f"면접관 {r['examiners']}인")
                    if not bits:
                        continue
                    sc = str(r.get("scope") or "").strip()
                    rows.append(("└ " + sc if sc else "└", " · ".join(bits)))
            qs = itv.get("questions") or []
            if qs:
                rows.append(("면접 문항", "요강에 실린 예시"))
                for q in qs:
                    if not isinstance(q, dict) or not q.get("q"):
                        continue
                    head = str(q.get("area") or "").strip()
                    rows.append(("└ " + head if head else "└", str(q["q"])))
            if irows or qs:
                iw = []
                if itv.get("section"):
                    iw.append(f"요강 「{itv['section']}」")
                if itv.get("printed_page"):
                    iw.append(f"{itv['printed_page']}쪽")
                if iw:
                    rows.append(("└ 위치", " · ".join(iw)))

        #  학교폭력 조치사항 — 합불에 직접 영향을 준다. 원문을 그대로 옮긴다.
        vio = x.get("violence")
        if isinstance(vio, dict):
            vt = vio.get("table") or {}
            if vt:
                rows.append(("학교폭력 감점",
                             " · ".join(f"{k} {v}" for k, v in vt.items())))
            vtx = vio.get("text") or []
            if vtx:
                if not vt:
                    rows.append(("학교폭력 반영", "요강 원문"))
                for t in vtx:
                    if str(t).strip():
                        rows.append(("└", str(t).strip()))
            if vt or vtx:
                vw = []
                if vio.get("section"):
                    vw.append(f"요강 「{vio['section']}」")
                if vio.get("printed_page"):
                    vw.append(f"{vio['printed_page']}쪽")
                if vw:
                    rows.append(("└ 위치", " · ".join(vw)))

        #  같은 점수면 무엇으로 가르는가 — 경계에 선 학생에게 필요하다
        tie = x.get("tiebreak")
        if isinstance(tie, dict) and tie.get("items"):
            rows.append(("동점자", "같은 점수일 때 가르는 기준"))
            for t in tie["items"]:
                if not isinstance(t, dict) or not t.get("rule"):
                    continue
                st = str(t.get("stage") or "").strip()
                rows.append(("└ " + st if st else "└", str(t["rule"])))
            tw = []
            if tie.get("section"):
                tw.append(f"요강 「{tie['section']}」")
            if tie.get("printed_page"):
                tw.append(f"{tie['printed_page']}쪽")
            if tw:
                rows.append(("└ 위치", " · ".join(tw)))

        #  이 학과가 중히 보는 교과 — 과목 선택을 앞둔 학생에게 가장 직접적이다
        foc = x.get("gyogwa_focus")
        if isinstance(foc, dict):
            if foc.get("core"):
                rows.append(("핵심교과", str(foc["core"])))
            if foc.get("recommend"):
                rows.append(("권장교과", str(foc["recommend"])))
        #  이 학과가 직접 쓴 '이런 학생을 뽑는다'
        inja = x.get("injaesang")
        if isinstance(inja, list) and inja:
            rows.append(("인재상", "학과가 밝힌 선발 기준"))
            for s in inja:
                if str(s).strip():
                    rows.append(("└", str(s).strip()))
        psrc = x.get("profile_source")
        if isinstance(psrc, dict):
            w = []
            if isinstance(inja, list) and inja and psrc.get("injaesang_printed_page"):
                w.append(f"인재상 {psrc['injaesang_printed_page']}쪽")
            if isinstance(foc, dict) and foc and psrc.get("focus_printed_page"):
                w.append(f"핵심교과 {psrc['focus_printed_page']}쪽")
            if w:
                rows.append(("└ 위치", "요강 " + " · ".join(w)))

        gw = x.get("grade_weights")
        if isinstance(gw, dict) and isinstance(gw.get("weights"), dict):
            w = gw["weights"]
            txt = " : ".join(f"{y}학년 {w.get(y, '-')}" for y in ("1", "2", "3"))
            lb = gw.get("label")
            rows.append(("학년비중", f"{txt}  ({lb} · 대학 공시)" if lb else f"{txt}  (대학 공시)"))
        else:
            rows.append(("학년비중", "미공시 — 입력한 비중으로 계산"))

        cnt = x.get("count")
        eod_recruit = None
        for e in (x.get("eodiga") or []):
            if isinstance(e, dict) and e.get("recruit"):
                eod_recruit = int(e["recruit"]); break
        if cnt or eod_recruit:
            parts = []
            if cnt: parts.append(f"요강 {cnt}명")
            if eod_recruit and eod_recruit != cnt: parts.append(f"어디가 {eod_recruit}명")
            rows.append(("모집인원", " · ".join(parts)))
        else:
            rows.append(("모집인원", "요강에서 확인되지 않음"))

        pages = [f"{lb} p.{x.get(k)}" for lb, k in
                 (("모집단위", "unit_page"), ("수능최저", "rule_page"), ("입결", "ipgyeol_page"))
                 if x.get(k)]
        if pages:
            rows.append(("원문", " · ".join(pages)))

        if not rows:
            return
        box = self._card(parent)
        box.pack(fill="x", pady=(0, 10), padx=(0, 6))
        self._title(box, "지원 기준").pack(anchor="w", padx=18, pady=(14, 4))
        grid = Plain(box); grid.pack(fill="x", padx=18)
        grid.grid_columnconfigure(1, weight=1)
        for i, (label, val) in enumerate(rows):
            Label(grid, text=label, anchor="w", font=(FONT, 11), wraplength=96,
                  justify="left", text_color=C["muted"]
                  ).grid(row=i, column=0, sticky="nw", padx=(0, 12), pady=3)
            Label(grid, text=val, font=(FONT, 11), text_color=C["text"],
                  anchor="w", justify="left", wraplength=510
                  ).grid(row=i, column=1, sticky="w", pady=3)
        Plain(box, width=1, height=8).pack(pady=(0, 4))

    def _peers(self, r):
        """같은 대학 같은 학과의 전형들. 목록 거르기와 상관없이 다 모은다."""
        same = [x for x in (self._calc_rows or self.results)
                if x["univ"] == r["univ"] and x["unit"] == r["unit"]
                and (x is r or self.show_narrow.get() or not x.get("narrow"))]
        return same if any(x is r for x in same) else [r]

    def show_detail(self, r):
        """학과 하나 — 왼쪽에서 전형을 고르면 오른쪽에 그 전형의 비교가 나온다."""
        same = self._peers(r)
        win = self._top(); win.title(f"{r['univ']} · {r['unit']}")
        win.geometry("1080x800"); win.minsize(860, 560)
        win.configure(fg_color=C["bg"]); win.resizable(True, True)
        now = {"i": next(i for i, x in enumerate(same) if x is r)}
        hero = viz.Chart(win, C, lambda cv: self._paint_unit(cv, same[now["i"]]), height=128)
        hero.pack(fill="x", padx=16, pady=(16, 12))
        body = Plain(win); body.pack(fill="both", expand=True, padx=(16, 8), pady=(0, 12))
        left = Plain(body, width=286)
        left.pack(side="left", fill="y"); left.pack_propagate(False)
        side = ctk.CTkScrollableFrame(left, fg_color="transparent")
        side.pack(fill="both", expand=True)
        right = ctk.CTkScrollableFrame(body, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))
        cards = []

        def show(i):
            now["i"] = i
            for n, c in enumerate(cards):
                c.configure(border_width=2 if n == i else 0)
            hero.redraw()
            for w in right.winfo_children():
                w.destroy()
            right._parent_canvas.yview_moveto(0)
            try:
                self._detail_body(right, same[i])
            except Exception as e:
                Label(right, text=f"상세 정보를 불러오는 중 오류가 발생했습니다:\n{e}",
                      font=(FONT, 12), text_color=C["red"]).pack(padx=16, pady=16)
                raise
        for i, x in enumerate(same):
            cards.append(self._track_card(side, x, lambda i=i: show(i)))
        show(now["i"])
        return win

    def _paint_unit(self, cv, x):
        """상세 창 머리 — 학과 이름, 내 값, 차이, 작년 컷."""
        s, W = cv._s, cv.W
        H = round(cv._want_h * s)
        im, d = viz.paint_hero(cv, H, 22 * s)
        c, K, wt = x["_cmp"], viz.K, "#ffffff"
        mid = W - 214 * s
        if c is not None and c.gap is not None:
            d.rounded_rectangle([(mid - 58 * s) * K, (H / 2 - 5 * s) * K,
                                 (mid + 58 * s) * K, (H / 2 + 27 * s) * K], 16 * s * K, fill=wt)
        cv.put(im)
        info = f"{x.get('gyeyeol') or '-'}계열"
        if x.get("count"):
            info += f"  ·  정원 {x['count']}명"
        elif x.get("count_total"):
            #  전형별 인원을 요강에서 못 찾은 경우. 총계를 총계라고
            #  밝혀서 보여준다 — 안 보여주면 규모를 가늠할 수 없다.
            info += f"  ·  총 모집 {x['count_total']}명(전형별 미상)"
        if x.get("college"):
            info += f"  ·  {x['college']}"
        room = (mid - 170 * s if c is not None else W - 30 * s) - 24 * s
        cv.text(24 * s, 30 * s, x["univ"], 13, fill=wt)
        size = 23
        while True:                               # 긴 학과 이름은 줄여서라도 한 줄에
            t = cv.text(24 * s, 60 * s, x["unit"], size, True, wt)
            if size <= 13 or cv.bbox(t)[2] <= 24 * s + room:
                break
            cv.delete(t); size -= 1
        cv.text(24 * s, 94 * s, info, 12, fill=wt, width=room)
        if c is None:
            return
        pct = c.pct
        _, own, sys_ = engine.naesin_avg_on_cut(self._st)
        #  5등급제 학생에게는 옮긴 값이 보인다 — 넣은 값을 함께 적는다
        mine = ("학생 백분위" if pct else "학생 내신" if sys_ == 9 or own is None
                else f"학생 내신 {own:.2f} 환산")
        cv.text(mid - 76 * s, 38 * s, mine, 12, fill=wt, anchor="e")
        cv.text(mid - 76 * s, 74 * s, "–" if c.my is None else c.fmt(c.my), 31, True, wt, "e")
        if c.gap is not None:
            cv.text(mid, H / 2 + 11 * s, viz.gap_text(c), 13, True,
                    uikit.readable(uikit.palette("밝게", self.prefs["color"])[
                        viz.INK.get(viz.zone_of(c), "gray")], "#ffffff"), "center")
        cv.text(mid + 76 * s, 38 * s, "추정 컷" if c.estimated else "작년 컷", 12, fill=wt)
        cv.text(mid + 76 * s, 74 * s, c.fmt(c.cut), 31, True, wt)

    def _badge(self, parent, text, role, size=12):
        """옅은 바탕의 이름표."""
        return ctk.CTkLabel(parent, text=text, font=(FONT, size, "bold"), height=26,
                            corner_radius=9, fg_color=C["card2"], text_color=C[role])

    def _track_card(self, parent, x, pick):
        card = ctk.CTkFrame(parent, fg_color=C["card"], corner_radius=16,
                            border_width=0, border_color=C["accent"], cursor="hand2")
        card.pack(fill="x", pady=(0, 8), padx=(0, 6))
        top = Plain(card); top.pack(fill="x", padx=14, pady=(10, 2))
        self._badge(top, x["band"], viz.INK.get(x["band"], "gray")).pack(side="right")
        name = Label(top, text=x["category"], font=(FONT, 13, "bold"), text_color=C["text"])
        name.pack(side="left")
        sub = Label(card, text=x.get("track") or "-", font=(FONT, 11), anchor="w",
                    justify="left", wraplength=228, text_color=C["muted"])
        sub.pack(fill="x", padx=14, pady=(0, 2 if x["_cmp"] else 12))
        c = x["_cmp"]
        if c is not None:
            def draw(cv):
                s = cv._s
                im, d = cv.art(round(cv._want_h * s))
                viz.draw_scale(d, C, c, (0, 13 * s, cv.W), 8 * s, cv.bg, 7 * s)
                cv.put(im)
                cv.text(0, 36 * s, "학생 " + ("–" if c.my is None else c.fmt(c.my)), 12, True, C["blue"])
                cv.text(cv.W, 36 * s, ("추정 컷 " if c.estimated else "컷 ") + c.fmt(c.cut),
                        12, True, anchor="e")
            viz.Chart(card, C, draw, height=46).pack(fill="x", padx=14, pady=(0, 10))

        def bind(w):
            w.bind("<Button-1>", lambda _e: pick(), add="+")
            for k in w.winfo_children():
                bind(k)
        bind(card)
        return card

    def _detail_body(self, body, x):
        def card(title=None):
            box = self._card(body); box.pack(fill="x", pady=(0, 10), padx=(0, 6))
            if title:
                head = Plain(box); head.pack(fill="x", padx=18, pady=(14, 4))
                self._title(head, title).pack(side="left")
                box.head = head
            return box

        def note(box, text, role="muted", size=12, bold=False, pady=(0, 4)):
            Label(box, text=text, font=(FONT, size) + (("bold",) if bold else ()),
                  text_color=C[role], wraplength=660, justify="left", anchor="w"
                  ).pack(anchor="w", padx=18, pady=pady)

        # ── 나와 컷 ──
        c, bs = x["_cmp"], x.get("band_source") or ""
        box = card(x.get("track") or f"{x['category']}전형")
        self._badge(box.head, x["band"], viz.INK.get(x["band"], "gray"), 13).pack(side="right")
        Label(box.head, text=x["_verdict"], font=(FONT, 12), text_color=C["muted"]
              ).pack(side="right", padx=(0, 10))
        if c is not None:
            viz.Chart(box, C, lambda cv: viz.scale_view(cv, c), height=54
                      ).pack(fill="x", padx=18, pady=(6, 4))
        #  **이 판정이 무엇에 근거했는지 밝힌다.** 발행본 수시 판정의
        #  36% 는 추정이다. 그걸 모르고 보면 학생이 추정값을 작년 합격컷
        #  대조와 같은 무게로 믿는다.
        if engine.BAND_SOURCE_LABEL.get(bs):
            note(box, engine.BAND_SOURCE_LABEL[bs],
                 "orange" if bs == "heuristic" else
                 "muted" if bs in engine.BAND_SOURCE_HOLD else "green", bold=True)
            note(box, engine.BAND_SOURCE_DETAIL.get(bs, ""), size=11)
        #  engine 의 근거 글은 휴대폰 앱과 글자까지 같다 — 교사용 말투는 여기서만 바꾼다
        basis = re.sub(r"(?<!\S)내 (?=-?\d)", "학생 ", x.get("band_basis") or "-")
        note(box, f"{basis}  ·  매칭 {x.get('match', '-')}", size=11)
        if features.IPGYEOL_ENABLED and x.get("ipgyeol_naesin"):
            t = f"합격 내신컷 {x['ipgyeol_naesin']}등급 ({x.get('ipgyeol_type', '')})"
            if x.get("ipgyeol_low") is not None:
                t += f"  ·  합격 최저 {x['ipgyeol_low']}등급"
            note(box, t, "text", bold=True)
        Plain(box, width=1, height=8).pack(pady=(0, 4))

        # ── 정시 영역별 ──
        js = x.get("js") or {}
        if js:
            self._jeongsi_card(card, note, x, js)

        # ── 수능최저 ──
        su = x["suneung"]
        req = x.get("rule_sentence") or x.get("rule_label") or su.get("label") \
            or "수능최저 미적용(또는 정보 없음)"
        if x.get("category") != "정시":
            self._suneung_card(card, note, x, su, req)

        # ── 어디가 전년도 결과 ──
        ed = x.get("eodiga") or []
        if ed:
            box = card(f"어디가 {x.get('eodiga_year') or ''} 결과")
            g = Plain(box); g.pack(fill="x", padx=18, pady=(0, 14))
            g.grid_columnconfigure(0, weight=1)
            for k, t in enumerate(("전형", "경쟁률", "충원", "50%컷", "70%컷", "환산 70%")):
                Label(g, text=t, font=(FONT, 11), text_color=C["muted"]
                      ).grid(row=0, column=k, sticky="w" if k == 0 else "e", padx=(0 if k == 0 else 22, 0))
            for n, e in enumerate(ed[:8], 1):
                lab = (e.get("label") or "").replace("학생부교과", "교과").replace("학생부종합", "종합")
                v = lambda k: "–" if e.get(k) is None else "%g" % e[k] \
                    if isinstance(e[k], (int, float)) else str(e[k])
                Label(g, text=lab.strip() or "전형", font=(FONT, 12), wraplength=300,
                      justify="left", text_color=C["text"]).grid(row=n, column=0, sticky="w", pady=2)
                for k, key in enumerate(("competition", "chungwon", "grade50", "grade70", "score70"), 1):
                    Label(g, text=v(key), font=(FONT, 12, "bold"),
                          text_color=C["blue" if key == "grade70" else "text"]
                          ).grid(row=n, column=k, sticky="e", padx=(22, 0), pady=2)

        # ── 요강 요약 ──
        guide = meta.get_admission_guide(x.get("univ", ""), x.get("category", ""),
                                         x.get("track_name", ""), req,
                                         status=su.get("status"), unit=x.get("unit", ""))
        box = card("요강 요약")
        note(box, f"선발 방식: {guide['method']}", "text")
        note(box, f"수능 최저: {guide['suneung']}", "text")
        for cp in guide["checkpoints"]:
            note(box, cp, "green", bold=True)
        if any(sym in (x.get("unit") or "") for sym in "*†★◆※"):
            note(box, "요강 각주 대상 학과", "blue", bold=True)
        Plain(box, width=1, height=8).pack(pady=(0, 4))

        # 대학이 공시한 지원 기준 (전형요소·반영교과·환산표·학년비중·모집인원)
        self._criteria_box(body, x)
        if x.get("sources"):
            ctk.CTkButton(body, text=f"출처 원문 {len(x['sources'])}", height=40, corner_radius=14,
                          font=(FONT, 13, "bold"), fg_color=C["accent"], hover_color=C["hover"],
                          text_color=C["on"], command=lambda: self.open_source(x)
                          ).pack(fill="x", pady=(0, 10), padx=(0, 6))

    def _jeongsi_card(self, card, note, x, js):
        b, su = self._st.get("baekbunwi") or {}, self._st.get("suneung") or {}
        num = lambda v: v if isinstance(v, (int, float)) else None
        rows = []

        def pct(name, my, cut):
            my, cut = num(my), num(cut)
            if cut is not None:
                rows.append((name, None if my is None else my / 100, cut / 100,
                             "–" if my is None else "%.1f" % my, "%.1f" % cut))

        def grade(name, my, cut):
            my, cut = num(my), num(cut)
            if cut is not None:
                rows.append((name, None if my is None else (10 - my) / 9, (10 - cut) / 9,
                             "–" if my is None else "%g등급" % my, "%g등급" % cut))
        pct("평균", engine._student_pct_avg(self._st), js.get("pct_avg70"))
        pct("국어", b.get("국어"), js.get("pct_kor70"))
        pct("수학", b.get("수학"), js.get("pct_math70"))
        pct("탐구", b.get("탐구"), js.get("pct_tam70"))
        grade("영어", su.get("영어"), js.get("eng70"))
        grade("한국사", su.get("한국사"), js.get("hist70"))
        yr = x.get("eodiga_year") or js.get("year") or ""
        box = card(f"어디가 {yr} 정시 결과")
        for text, role in (("70%컷", "cut"), ("학생", "accent")):
            Label(box.head, text=text, font=(FONT, 11), text_color=C["muted"]
                  ).pack(side="right", padx=(4, 0))
            Plain(box.head, fg_color=C[role], width=14, height=6).pack(side="right", padx=(12, 0))
        if rows:
            viz.Chart(box, C, lambda cv: viz.pair_bars(cv, rows), height=38 * len(rows)
                      ).pack(fill="x", padx=18, pady=(2, 6))
        parts = []
        for k, t in (("pct_avg50", "평균백분위 50%컷 {}"), ("score70", "환산 70%컷 {}"),
                     ("competition", "경쟁률 {}:1"), ("chungwon", "충원 {}명"),
                     ("recruit", "모집 {}명")):
            v = js.get(k)
            if v is not None:
                parts.append(t.format("%g" % v if isinstance(v, (int, float)) else v))
        if parts:
            note(box, "  ·  ".join(parts), size=11)
        Plain(box, width=1, height=8).pack(pady=(0, 4))

    def _suneung_card(self, card, note, x, su, req):
        st, match = su.get("status"), x.get("match") or ""
        #  못 찾은 것은 '없음' 이 아니라 '모른다' 다
        lost = match in ("미확인", "어디가") or bool(x.get("su_note"))
        label, role = {"pass": ("충족", "green"), "fail": ("미충족", "red"),
                       "unknown": ("확인 필요", "orange")}.get(
            st, ("확인 필요", "orange") if lost else ("최저 없음", "muted"))
        box = card("수능최저")
        self._badge(box.head, label, role, 13).pack(side="right")
        note(box, req, "text", bold=True)
        if st in ("pass", "fail"):
            mine = self._st.get("suneung") or {}
            row = Plain(box); row.pack(fill="x", padx=18, pady=(4, 6))
            for i, (k, v) in enumerate((
                    ("국어", mine.get("국어")), ("수학", mine.get("수학")),
                    ("영어", mine.get("영어")),
                    ("탐구", f"{mine.get('탐구1')}·{mine.get('탐구2')}"),
                    ("한국사", mine.get("한국사")))):
                row.grid_columnconfigure(i, weight=1, uniform="g")
                t = ctk.CTkFrame(row, fg_color=C["card2"], corner_radius=12)
                t.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0))
                Label(t, text=str(v), font=(FONT, 17, "bold"), text_color=C["blue"]
                      ).pack(pady=(6, 0))
                Label(t, text=k, font=(FONT, 11), text_color=C["muted"]).pack(pady=(0, 6))
        if su.get("detail") and su["detail"] != req:
            note(box, su["detail"], "text")
        Plain(box, width=1, height=8).pack(pady=(0, 4))

    def open_source(self, r):
        srcs = r.get("sources") or []
        if not srcs:
            self._toast("이 항목의 원문 이미지가 없습니다.\n(아직 발행 전이거나 원문 없음)")
            return
        os.makedirs(PAGES, exist_ok=True)
        url = self.cfg.get("update_url", "").rstrip("/")
        from PIL import Image, ImageDraw
        base_imgs = []                # (라벨, 박스 그린 이미지)
        for s in srcs:
            img = s.get("img")
            if not img:
                continue
            path = os.path.join(PAGES, img)
            if not os.path.exists(path) and url:      # 로컬에 없으면 온라인에서 받아옴
                try:
                    with open(path, "wb") as f:
                        f.write(http_get(f"{url}/pages/{img}"))
                except Exception:
                    pass
            if not os.path.exists(path):
                continue
            try:
                im = Image.open(path).convert("RGB")
            except Exception:
                continue
            boxes = s.get("boxes") or []
            if boxes:                 # 해당 학과 행·셀을 빨간 박스로
                d = ImageDraw.Draw(im); W, H = im.width, im.height
                for b in boxes:
                    x0, y0, x1, y1 = b[0]*W, b[1]*H, b[2]*W, b[3]*H
                    d.rectangle([3, y0-3, W-3, y1+3], outline=(231, 42, 42), width=3)
                    d.rectangle([x0-2, y0-2, x1+2, y1+2], outline=(231, 42, 42), width=2)
            base_imgs.append((s.get("label", "원문"), im))
        if not base_imgs:
            self._toast("원문 이미지를 불러오지 못했습니다.\n(오프라인이거나 발행 전)")
            return
        win = self._top(); win.title(f"원문: {r['univ']} {r['unit']}")
        win.geometry("1040x1000"); win.configure(fg_color=C["bg"])
        win.resizable(True, True)
        state = {"zoom": 1.0, "imgs": []}
        bar = ctk.CTkFrame(win, fg_color=C["card"], corner_radius=0); bar.pack(fill="x")
        Label(bar, text="확대/축소", font=("Malgun Gothic", 12),
                     text_color=C["muted"]).pack(side="left", padx=(14, 8), pady=8)
        Label(bar, text="빨간 박스 = 해당 학과", font=("Malgun Gothic", 11),
                     text_color=C["red"]).pack(side="right", padx=14)
        zlabel = Label(bar, text="100%", font=("Malgun Gothic", 12, "bold"),
                              text_color=C["blue"], width=56)
        sf = ctk.CTkScrollableFrame(win, fg_color="transparent")

        def draw():
            for w in sf.winfo_children():
                w.destroy()
            state["imgs"].clear()
            for l, im in base_imgs:
                Label(sf, text=l, font=("Malgun Gothic", 14, "bold"),
                             text_color=C["blue"]).pack(anchor="w", padx=10, pady=(12, 4))
                w0 = int(im.width * state["zoom"]); h0 = int(im.height * state["zoom"])
                ci = ctk.CTkImage(light_image=im, dark_image=im, size=(w0, h0))
                state["imgs"].append(ci)
                ctk.CTkLabel(sf, image=ci, text="").pack(padx=10, pady=4)
            zlabel.configure(text=f"{int(state['zoom']*100)}%")

        def zoom(d):
            state["zoom"] = max(0.4, min(3.0, round(state["zoom"] + d, 2))); draw()
        ctk.CTkButton(bar, text="－", width=40, height=28, font=("Malgun Gothic", 16, "bold"),
                      fg_color=C["card2"], hover_color=C["line"], command=lambda: zoom(-0.25)
                      ).pack(side="left", padx=2, pady=8)
        zlabel.pack(side="left", padx=4)
        ctk.CTkButton(bar, text="＋", width=40, height=28, font=("Malgun Gothic", 16, "bold"),
                      fg_color=C["accent"], hover_color=C["hover"], text_color=C["on"], command=lambda: zoom(0.25)
                      ).pack(side="left", padx=2, pady=8)
        sf.pack(fill="both", expand=True)
        win.bind("<Control-MouseWheel>", lambda e: zoom(0.25 if e.delta > 0 else -0.25))
        draw()

    # ---------- 요청/업데이트 ----------
    def _request(self):
        """없는 대학 요청 — 앱 안에서 바로 전송(이메일 불필요)."""
        topic = self.cfg.get("request_topic", "")
        win = self._top(); win.title("대학/데이터 요청")
        win.geometry("440x300"); win.configure(fg_color=C["card"])
        Label(win, text="대학 요청", font=(FONT, 17, "bold"),
                     text_color=C["text"]).pack(pady=(20, 4))
        box = ctk.CTkTextbox(win, height=110, fg_color=C["card2"], border_color=C["line"],
                             font=(FONT, 13)); box.pack(fill="x", padx=20, pady=12)
        box.insert("1.0", "대학명: \n학과(선택): \n내용: ")
        msg = Label(win, text="", font=(FONT, 11), text_color=C["green"]); msg.pack()

        def send():
            text = box.get("1.0", "end").strip()
            if not text:
                msg.configure(text="내용을 입력하세요.", text_color=C["red"]); return
            if not topic:
                # 폴백: 이메일
                em = self.cfg.get("admin_email", "")
                if em:
                    import urllib.parse
                    webbrowser.open(f"mailto:{em}?subject=진학분석기 요청&body="
                                    + urllib.parse.quote(text))
                    win.destroy()
                else:
                    msg.configure(text="요청 채널이 설정되지 않았습니다.", text_color=C["red"])
                return

            def work():
                try:
                    req = urllib.request.Request(
                        f"https://ntfy.sh/{topic}",
                        data=text.encode("utf-8"),
                        headers={"Title": "jinhak request", "User-Agent": "Mozilla/5.0"})
                    urllib.request.urlopen(req, context=ssl._create_unverified_context(),
                                           timeout=15).read()
                    self.after(0, lambda: (msg.configure(text="전송 완료! 감사합니다.",
                                           text_color=C["green"]),
                                           win.after(1200, win.destroy)))
                except Exception:
                    self.after(0, lambda: msg.configure(text="전송 실패(인터넷 확인).",
                               text_color=C["red"]))
            threading.Thread(target=work, daemon=True).start()

        ctk.CTkButton(win, text="전송", command=send, fg_color=C["accent"], hover_color=C["hover"], text_color=C["on"], width=140,
                      font=(FONT, 13, "bold")).pack(pady=10)

    def _update(self):
        if not self.cfg.get("update_url", "").rstrip("/"):
            self._toast("업데이트 주소(update_url)가 설정되지 않았습니다.\n"
                        "관리자가 config.json에 Git raw 주소를 넣어야 합니다.")
            return
        self._fetch_data(silent=False)
        self._fetch_guide()

    def _fetch_data(self, silent=True):
        """온라인에서 최신 데이터 확인·다운로드. silent=True면 조용히(자동)."""
        url = self.cfg.get("update_url", "").rstrip("/")
        if not url:
            return
        self._loud = self._loud or not silent
        if self._loud:
            self._busy("자료 확인 중", "받기")
        if self._fetching:
            return                                # 받는 중에 또 눌러도 한 번만 받는다
        self._fetching = True
        os.makedirs(PUBLISHED, exist_ok=True)
        ui = lambda fn, *a: self.after(0, lambda: fn(*a))

        def work():
            try:
                lp = os.path.join(PUBLISHED, "manifest.json")
                remote = http_get(f"{url}/manifest.json")
                rgen = json.loads(remote.decode("utf-8")).get("generated")
                try:
                    with open(lp, encoding="utf-8") as f:
                        lgen = json.load(f).get("generated")
                except (OSError, ValueError):
                    lgen = None
                if not self._loud and rgen == lgen:
                    return                        # 이미 최신
                tags, univs, new = load_tags(), None, False
                shown = [-1]

                def step(n, total):
                    pct = n * 100 // total if total else 0
                    if pct >= shown[0] + 5:
                        shown[0] = pct
                        ui(self._busy, f"새 자료 받는 중 {pct}%", "받기")
                #  암호문/평문 + 배너 중 있는 것. **바뀐 것만 받는다** — 프로그램만
                #  새로 내도 발행 시각이 바뀌어서 자료를 통째로 다시 받고 있었다.
                for name in ("universities.enc", "universities.json", "banner.png"):
                    p = os.path.join(PUBLISHED, name)
                    old = tags.get(name) or ["", -1]
                    same = os.path.exists(p) and os.path.getsize(p) == old[1]
                    try:
                        data, tag = http_fetch(f"{url}/{name}", etag=old[0] if same else "",
                                               step=step if name != "banner.png" else None)
                    except urllib.error.HTTPError as e:
                        if e.code == 404:
                            continue
                        raise
                    if data is None:
                        continue
                    if name == "universities.json":
                        ui(self._busy, "새 자료 읽는 중", "받기")
                        univs = parse_univs(data.decode("utf-8"))   # 깨졌으면 덮지 않는다
                    write_file(p, data)
                    tags[name] = [tag, len(data)]
                    new = new or name != "banner.png"
                write_file(TAGS, json.dumps(tags).encode("utf-8"))
                write_file(os.path.join(PUBLISHED, "config.json"), http_get(f"{url}/config.json"))
                write_file(lp, remote)            # 맨 끝에 — 앞에서 멈추면 다음에 다시 받는다
                need = False
                if new and univs is None:
                    univs, need = read_univs(saved_code())
                ui(self._data_new, new, univs, need)
            except Exception as e:
                if self._loud:
                    ui(self._toast, f"업데이트 실패: {e}\n(오프라인이면 기존 데이터 사용)")
            finally:
                ui(self._fetch_end)
        threading.Thread(target=work, daemon=True).start()

    def _fetch_end(self):
        self._fetching = self._loud = False
        self._busy("", "받기")

    def _data_new(self, new, univs, need):
        """받은 자료로 바꾼다. 자료가 그대로면 다시 계산하지 않는다."""
        self.cfg = load_config()
        self._load_banner()
        if need:
            self._ask_code()
        elif new:
            self.univs = univs or {}
            self._refresh_filters()
            self.recompute()
            self._say("새 자료로 바꿨습니다")
        elif self._loud:
            self._say("이미 최신 자료입니다")

    def _say(self, text, ms=6000):
        """잠깐 알리는 말은 위쪽에 적는다. 창을 띄우면 하던 입력이 끊기고 1초쯤 멈춘다."""
        self._busy(text, "알림")
        if getattr(self, "_say_off", None):
            self.after_cancel(self._say_off)
        self._say_off = self.after(ms, lambda: self._busy("", "알림"))

    def _toast(self, msg, ms=4500):
        try:
            if getattr(self, "_toastwin", None) and self._toastwin.winfo_exists():
                self._toastwin.destroy()
        except Exception:
            pass
        t = self._top(); t.geometry("380x120"); t.configure(fg_color=C["card"])
        t.transient(self); t.title(""); t.resizable(False, False)
        Label(t, text=msg, font=("Malgun Gothic", 13), text_color=C["text"],
                     wraplength=340, justify="left").pack(expand=True, padx=16, pady=16)
        self._toastwin = t
        t.after(ms, lambda: (t.winfo_exists() and t.destroy()))


if __name__ == "__main__":
    Lite().mainloop()
