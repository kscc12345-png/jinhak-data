# -*- coding: utf-8 -*-
"""
uikit.py — 라이트 화면의 색과 가벼운 위젯

색
  밝기(밝게/어둡게)와 고른 색 하나에서 화면 색 전부를 만든다. 화면 코드는
  C["card"] 처럼 **역할 이름**만 쓴다. 색을 바꾸면 C 의 속을 갈아 끼우고
  (`retheme`) 이미 그려진 위젯의 색을 옛 값 → 새 값으로 옮긴다. 그래서
  역할마다 값이 **서로 달라야 한다**(`_unique`).

위젯
  CustomTkinter 는 글자 한 줄에도 캔버스를 하나씩 만든다. 라이트 창은 그런
  조각이 600개라 창을 짓는 데만 몇 초가 걸렸다. 글자 · 투명 틀 · 입력칸 ·
  고르기 단추는 기본 tk 위젯으로 그린다. 이름과 쓰는 법은 ctk 와 같게 했다.
"""
import colorsys
import json
import os
import tkinter as tk
from functools import partial

import customtkinter as ctk
from customtkinter import ScalingTracker

FONT = "Malgun Gothic"
PRESETS = [("보라", "#6a4bea"), ("바다", "#2563eb"), ("하늘", "#0891b2"),
           ("숲", "#4f7d73"), ("장미", "#d6457a"), ("노을", "#e0662f"),
           ("올리브", "#7a8b3c"), ("먹", "#475569")]
DEFAULT = {"mode": "밝게", "color": PRESETS[0][1]}

#  글자색(green~red)은 휴대폰 앱(theme.dart)과 같은 값이다.
_BASE = {
    "밝게": {"bg": "#f0edfb", "card": "#ffffff", "card2": "#f4f2fc",
             "line": "#e4e0f3", "text": "#26224a", "muted": "#6a6588",
             "green": "#0f7a50", "cyan": "#2f55cf", "yellow": "#855700",
             "orange": "#b0450f", "red": "#93154f", "gray": "#6f6a8e"},
    "어둡게": {"bg": "#141226", "card": "#1e1b36", "card2": "#2a2647",
               "line": "#3c3762", "text": "#f0eefb", "muted": "#aaa5c9",
               "green": "#34d399", "cyan": "#8fb0ff", "yellow": "#fbbf24",
               "orange": "#fb923c", "red": "#ff8ab8", "gray": "#9a95b8"},
}
#  칠하는 색 — 막대 · 눈금 · 점. 옆 칸과 색약에서도 갈리게 고른 값이다.
_FILL = {"f_safe": "#12a06e", "f_fit": "#4c86f0", "f_try": "#e3ac00",
         "f_risk": "#e8572b", "f_far": "#a3195b", "f_no": "#8e89a8",
         "f_hold": "#c3bfd6"}


# ── 색 셈 ────────────────────────────────────────────────────────
#  창 아이콘(64 · 32 · 16). 업데이트가 .py 만 나르므로 여기 담는다.
#  `tools/make_icons.py` 의 embedded() 가 만든 것이다 — 손으로 고치지 않는다.
APP_ICON = (
    ("iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAMAAACdt4HsAAABC2lDQ1BJQ0MgUHJvZmlsZQAAeJyVkLFOwlAUhr+L"
     "JILBOMjAwNCBgUWCDsaBCYaGzRRJKE5tKV2gbW5rfAHZGFjZiItvIK/ghomJg5OPQEh0NtdqysLAmb785885/zkg"
     "XgCydRj7sTT0ptYz+9rhJwKhOmA5UcjuEvD9nnjfzti/8gM3coA1UJE9sw+iCBS9hKuK7YQbiu/jMAZxrVjeGC0Q"
     "A6DqbbG9xU4olX8KNMajO7XrLzcF1+92gBxQJsJAp6nuTyzBI1x9wcEs1ew5LCdQ+ki1ygJOHuB5lWrpT0JLWr9S"
     "FsgMh7B5gmMTTl/h6Pb/ETuyqXlldAICPEa4aLTxcaihcUGdcy5/AKbWPz8bOFjoAAAAwFBMVEWNR8x1R9llRuL+"
     "/f5aRuejR8NURuqrR761iuFwPNW3h96PVtTk2/Ssedqxl+fs5vfIteuUaNqBRtKwR73Uxu99R9WladXEqud0U+lV"
     "RumRdOS4pOmDR9KtR72ad957R9ZVRumuR72ER9Ha0vR6R9aGR9CtSL2BPs2eheZ6R9deO9x6V9pVRup7SNaFR9Gu"
     "R7yFaeViPOhVRuq+sPGFR9J8SNeuSL3gz/EAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADV8rvsAAAAQHRSTlP+/v//"
     "/v4A/v////////////8EA/8F////yv//zMX/jpmMmf/GPD3//z3//0e5ubn//zv/REJC/wAAAAAAAAAAPMEcpgAA"
     "AuJJREFUeNqll+mWojAQhSsokYigoIj71trTe0/3bO//ZlNZVLKh4v3hUU7uR2pJeQJU6XszbVcUVEQs7dfPlBYF"
     "94G0v2nuS36u9z+IOAE27bYXQHxaFzRXgKnXT2oAZM8J4PAHQXDNDggs8jwHe/9X2gkA7CgC3mriD2rtqAOGMG3k"
     "V4CPHL6bBQBKB9jc5YcdTBv44awFePvnKj/K6xcAxlXrB68fjfEsStNoFhMBUSTwArT4GZkNei2lXrkiLM5WGWEA"
     "XoBuj05uxRj0+WdKvICq/+XnQ8ujkQ+gvT9t+TVgToBW/oHT2XuaCXDmAmjlH1UCT7EMIvpWfxIEXzP8UjIbUPW/"
     "nN5fZrINGFnhr/RrEkwChI9+mACteV+ejtmKzw0Uc0CgAP9qALj2Vfnn1f4DDOKBL5g4sqj3H1MBpFr/iqe/JoGo"
     "bmLsQD982bFWevvLxzKZMfgASGBzudI8Pqx7zGw/HdcBiHhJ64mZ548lsrV7aRSBPwQ2k6scA4BBUpaDMkLFHgA5"
     "RTBnzgHAWMb90dgJkNmWTZj55kcsAIkLoBbLQF+9A+gioG/VQF8sAF39GanO376ZQyPjiQOgzW9zB+bw6LoBZ4PM"
     "QezzS4CVg0rPqyowD8BZBe3QzKsnyR7A46jbtfpAA6yqnWgDki7K7ES96eRZSBi4/HHE/UYOdYAaBz2HWxSRA7QI"
     "whBcB98anKcMoGLNbwJUHVoR8/kT3W8CxPyUpXQlAGX4LcDxX8kKQm6gmoHQCTjm0Q2oNlHoARD5z5RZNcQCOvw2"
     "AAiUvVHm6IIkGdt+CyBmFzCoVxjWAi7LD7jZrwPgVn8n7MA97++g4I738w2EsG8eP/o7S1g393Nt4fkuf+cRiveG"
     "8Qt9DoE+N6qf0iOFgq6b+7d0CEVRLG4FHP3L4RBDwNvjolH8ws8vnjnNd0382yEdyqsv3oB/f9yagM+/lPvl3TlH"
     "xGG3uH4Dy+0j2rmf/geApTTW0GJ4tAAAAABJRU5ErkJggg=="),
    ("iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAMAAABEpIrGAAABC2lDQ1BJQ0MgUHJvZmlsZQAAeJyVkLFOwlAUhr+L"
     "JILBOMjAwNCBgUWCDsaBCYaGzRRJKE5tKV2gbW5rfAHZGFjZiItvIK/ghomJg5OPQEh0NtdqysLAmb785885/zkg"
     "XgCydRj7sTT0ptYz+9rhJwKhOmA5UcjuEvD9nnjfzti/8gM3coA1UJE9sw+iCBS9hKuK7YQbiu/jMAZxrVjeGC0Q"
     "A6DqbbG9xU4olX8KNMajO7XrLzcF1+92gBxQJsJAp6nuTyzBI1x9wcEs1ew5LCdQ+ki1ygJOHuB5lWrpT0JLWr9S"
     "FsgMh7B5gmMTTl/h6Pb/ETuyqXlldAICPEa4aLTxcaihcUGdcy5/AKbWPz8bOFjoAAAAwFBMVEWOR8x1R9lkRuJa"
     "RuejR8P9/f5uPNaqR761i+FURuqPVtTVxvGxlujk2vWVZtru5/iuetujZtW4h963ouqCPs6Ja+TMuO2xR73Dp+m+"
     "sPGtR76vSL2uSL2YfuiGSNCBRtOFR9GARtJ6W+RVRup5R9d+R9R7SNZ+R9RVRupVRuleOt17Wd9fOOlkPueiX9MA"
     "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB3dZCMAAAAQHRSTlP+/v/+"
     "/v///P8A/////////////////wH//6t9Rv+8jEcC/0erjEYCjLz//////wAAAAAAAAAAAAAAAAAAAAAA/Z1XVgAA"
     "AUZJREFUeNp9kemagjAMRVO1oSmrILjvu7O8/+NNLKWUUbm/+DiH5jYAER3vQ5NBHdHkdKErAdFt+J5zzrSHf1x0"
     "AluC4+fvBQDs4P75AOawgX7O8bhAoctSC+Q02AqGPw5FLDlxoapCC18wHCPpJU1aoR6Pc/N1GKZShodIhtgINX8U"
     "jMOEa2Aly++fNIWOgCXzgrsJgUrOB2sZTqxgB4RSVmivZ6qqjiC++JVuFqBncTxT2hMErrkAuv3gZKx8gefyFSP0"
     "9pcoNXaC8AV4FUTdXM6w5cAjfu1jPTjhHXkcsraDbc77y9BxrfKsfhpZ4VkibX9QntsKo0YwR7j1Z7nKLG8FblE1"
     "y8uiXFvuBMDE1eJLON4KvD/oZuQL8BqDgwB6+VM49fMFXPrOD4IV0LmPLwmutP14frCcToH2tNu8P2Cxoin9Ae9v"
     "EYu/p1kBAAAAAElFTkSuQmCC"),
    ("iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAMAAAAoLQ9TAAABC2lDQ1BJQ0MgUHJvZmlsZQAAeJyVkLFOwlAUhr+L"
     "JILBOMjAwNCBgUWCDsaBCYaGzRRJKE5tKV2gbW5rfAHZGFjZiItvIK/ghomJg5OPQEh0NtdqysLAmb785885/zkg"
     "XgCydRj7sTT0ptYz+9rhJwKhOmA5UcjuEvD9nnjfzti/8gM3coA1UJE9sw+iCBS9hKuK7YQbiu/jMAZxrVjeGC0Q"
     "A6DqbbG9xU4olX8KNMajO7XrLzcF1+92gBxQJsJAp6nuTyzBI1x9wcEs1ew5LCdQ+ki1ygJOHuB5lWrpT0JLWr9S"
     "FsgMh7B5gmMTTl/h6Pb/ETuyqXlldAICPEa4aLTxcaihcUGdcy5/AKbWPz8bOFjoAAAAwFBMVEWOR8x2R9hkRuJv"
     "O9VaR+akR8Lk2vaqeNz8/P6rhuLt6fqrR77ItO6ma9bXy/SDR9KFVtl8R9bDp+mSat6vSL1VRuqehuiNdO+xR72R"
     "beGlXs+8jN+sl+uAR9OAP8/e1PZ8XuO+svd/R9Sect5URuteOd0AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
     "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABR6ZUlAAAAQHRSTlP+/f//"
     "+/7///////T///9x/3H//2Vx//8A/////wH/////Af8B/wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAw7r8igAA"
     "AJBJREFUeNpNzlcOwzAMA1DKSr2yR/dI5/2vWEkB2vDDMJ8gw3hvi6JwzpGlf0L7H9Bi6axRAKzTrqpSGhkGzt1z"
     "zDE2PtwEdD3nI7HfPwY2+FziKPsv72sYcOOlgxCCAfEsoNcFiHiInUGqF6AuNvpaOMuxUeBU6ag+STcA2Y90boBf"
     "pJfo170sJ1zb9Xw6fAEUlgVJ+ypn9gAAAABJRU5ErkJggg=="))


def use_app_icon(root, app_id):
    """창 제목줄 · 작업 표시줄에 우리 아이콘을 건다. 나중에 뜨는 창도 따라온다."""
    try:
        #  이게 없으면 작업 표시줄이 파이썬 아이콘으로 묶는다
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except (ImportError, AttributeError, OSError):
        pass
    root._app_icon = [tk.PhotoImage(data=b, master=root) for b in APP_ICON]
    root.iconphoto(True, *root._app_icon)

    #  customtkinter 는 창을 띄우고 0.2초 뒤에 제 아이콘을 덮어쓴다. 그것만 막는다
    def keep(real):
        def iconbitmap(self, bitmap=None, default=None):
            if "CustomTkinter_icon" in str(bitmap):
                return None
            return real(self, bitmap, default)
        return iconbitmap
    for cls in (ctk.CTk, ctk.CTkToplevel):
        if not getattr(cls, "_own_icon", False):
            cls.iconbitmap = keep(cls.iconbitmap)
            cls.wm_iconbitmap = keep(cls.wm_iconbitmap)
            cls._own_icon = True


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in rgb)


def is_color(v):
    try:
        return isinstance(v, str) and len(v) == 7 and v[0] == "#" and bool(_rgb(v))
    except ValueError:
        return False


def mix(a, b, t):
    """a 를 t 만큼, b 를 나머지만큼 섞는다."""
    return _hex([x * t + y * (1 - t) for x, y in zip(_rgb(a), _rgb(b))])


def contrast(a, b):
    def lum(h):
        v = [c / 255 for c in _rgb(h)]
        v = [c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def readable(color, bg, need=4.5):
    """bg 위의 글자로 읽힐 때까지 color 의 밝기를 옮긴다(색감은 그대로)."""
    h, l, s = colorsys.rgb_to_hls(*[v / 255 for v in _rgb(color)])
    step = -0.02 if contrast("#000000", bg) > contrast("#ffffff", bg) else 0.02
    while contrast(color, bg) < need and 0 <= l + step <= 1:
        l += step
        color = _hex([v * 255 for v in colorsys.hls_to_rgb(h, l, s)])
    return color


def _unique(p):
    """역할마다 값이 다르게 끝자리를 1씩 옮긴다. 눈에는 안 보인다."""
    seen = set()
    for k, v in p.items():
        r, g, b = _rgb(v)
        step = -1 if b > 127 else 1
        while _hex((r, g, b)) in seen:
            b += step
        p[k] = _hex((r, g, b))
        seen.add(p[k])
    return p


def palette(mode, color):
    """역할 → 색.

    accent  고른 색(칠하는 곳)          on     그 위의 글자
    hover   누를 자리에 올렸을 때        blue   고른 색으로 쓰는 글자
    tint    고른 것 표시(옅은 바탕)      tint_on 그 위의 글자
    """
    p = dict(_BASE[mode])
    on = max(("#ffffff", "#16202a"), key=lambda c: contrast(c, color))
    #  색 바탕엔 흰 글자가 곱다. 조금 모자라면 색을 살짝 눌러 흰 글자를 살린다.
    if contrast("#ffffff", color) >= 3.6:
        on, color = "#ffffff", readable(color, "#ffffff")
    tint = mix(color, p["card"], .22 if mode == "밝게" else .34)
    #  머리띠 위 단추 — 글자가 더 또렷해지는 쪽으로 바탕을 민다
    away = "#000000" if on == "#ffffff" else "#ffffff"
    p.update(soft=mix(away, color, .16), soft_h=mix(away, color, .28),
             faint=mix(p["gray"], p["card"], .45),
             purple=color)      # purple 은 gradesheet 가 쓰는 옛 이름
    p.update(accent=color, on=on, hover=mix(color, p["text"], .84),
             blue=readable(readable(color, p["card"]), p["card2"]),
             tint=tint, tint_on=readable(color, tint))
    #  큰 카드의 물감 — 고른 색에서 옆 색으로 번진다. 흰 글자가 올라간다.
    h, l, sat = colorsys.rgb_to_hls(*[v / 255 for v in _rgb(color)])
    #  붉은 쪽에서 앞으로 돌면 갈색이 된다 — 그때는 보라 쪽으로 돈다
    way = -1 if h >= 320 / 360 or h < 35 / 360 else 1
    for k, d, q in (("hero1", -.02, 1), ("hero2", .03, .95), ("hero3", .11, .62)):
        c = colorsys.hls_to_rgb((h + way * d) % 1, min(l, .6), sat * q)
        p[k] = readable(_hex([v * 255 for v in c]), "#ffffff")
    p.update(_FILL, far=mix(color, p["card"], .26 if mode == "밝게" else .4),
             cut=mix(p["muted"], p["card"], .78))
    return _unique(p)


# ── 저장 ─────────────────────────────────────────────────────────
def load_prefs(path):
    out = dict(DEFAULT)
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("mode") in _BASE:
            out["mode"] = d["mode"]
        if is_color(d.get("color")):
            out["color"] = d["color"].lower()
    except (OSError, ValueError, AttributeError):
        pass
    return out


def save_prefs(path, prefs):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(prefs, f, ensure_ascii=False)
    except OSError:
        pass


# ── 갈아 끼우기 ───────────────────────────────────────────────────
#  색을 따로 안 준 ctk 위젯이 쓰는 기본색
def set_defaults(C):
    t = ctk.ThemeManager.theme
    for k in ("CTkButton", "CTkOptionMenu", "CTkEntry"):
        t[k]["corner_radius"] = 10
    t["CTk"]["fg_color"] = t["CTkToplevel"]["fg_color"] = C["bg"]
    t["CTkFrame"].update(fg_color=C["card"], top_fg_color=C["card2"],
                         border_color=C["line"])
    t["CTkButton"].update(fg_color=C["card2"], hover_color=C["line"],
                          border_color=C["line"], text_color=C["text"],
                          text_color_disabled=C["muted"])
    t["CTkLabel"].update(text_color=C["text"])
    t["CTkEntry"].update(fg_color=C["card"], border_color=C["line"],
                         text_color=C["text"], placeholder_text_color=C["muted"])
    t["CTkCheckBox"].update(fg_color=C["accent"], border_color=C["muted"],
                            hover_color=C["hover"], checkmark_color=C["on"],
                            text_color=C["text"], text_color_disabled=C["muted"])
    t["CTkOptionMenu"].update(fg_color=C["card2"], button_color=C["card2"],
                              button_hover_color=C["line"], text_color=C["text"],
                              text_color_disabled=C["muted"])
    t["CTkSegmentedButton"].update(
        fg_color=C["card2"], selected_color=C["tint"], selected_hover_color=C["tint"],
        unselected_color=C["card2"], unselected_hover_color=C["line"],
        text_color=C["text"], text_color_disabled=C["muted"])
    t["CTkScrollbar"].update(button_color=C["line"], button_hover_color=C["muted"])
    t["CTkScrollableFrame"].update(label_fg_color=C["card2"])
    t["CTkTextbox"].update(fg_color=C["card2"], border_color=C["line"],
                           text_color=C["text"],
                           scrollbar_button_color=C["line"],
                           scrollbar_button_hover_color=C["muted"])
    t["DropdownMenu"].update(fg_color=C["card"], hover_color=C["tint"],
                             text_color=C["text"])


_CTK_OPTS = ("fg_color", "bg_color", "border_color", "text_color", "hover_color",
             "button_color", "button_hover_color", "checkmark_color",
             "selected_color", "selected_hover_color", "unselected_color",
             "unselected_hover_color", "dropdown_fg_color", "dropdown_hover_color",
             "dropdown_text_color", "placeholder_text_color", "text_color_disabled",
             "scrollbar_button_color", "scrollbar_button_hover_color",
             "top_fg_color")


def _plan(w, m, out):
    """바꿀 것을 먼저 다 모은다 — 바꾸면서 읽으면 두 번 바뀌는 값이 생긴다."""
    if isinstance(w, _Light):
        out.append((w.retheme, {"m": m}))
        if not isinstance(w, Plain):
            return
    elif isinstance(w, (ctk.CTk, ctk.CTkToplevel, ctk.CTkBaseClass,
                        ctk.CTkScrollableFrame)):
        new = {}
        for o in _CTK_OPTS:
            try:
                v = w.cget(o)
            except Exception:
                #  스크롤 막대는 제 색을 다른 이름으로 내준다
                v = getattr(w, "_" + o, None) if isinstance(w, ctk.CTkScrollbar) else None
            if isinstance(v, str) and v in m:
                new[o] = m[v]
        if new:
            out.append((w.configure, new))
        if isinstance(w, ctk.CTkScrollableFrame):
            bg = str(tk.Frame.cget(w, "bg"))
            if bg in m:
                out.append((partial(tk.Frame.configure, w), {"bg": m[bg]}))
        if isinstance(w, (ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkOptionMenu,
                          ctk.CTkEntry, ctk.CTkTextbox, ctk.CTkLabel,
                          ctk.CTkSegmentedButton)):
            return
    elif isinstance(w, tk.Canvas):
        bg = str(w.cget("bg"))
        if bg in m:
            out.append((w.configure, {"bg": m[bg]}))
    for c in w.winfo_children():
        _plan(c, m, out)


def retheme(root, C, new):
    """C 를 new 로 갈고, 이미 그려진 위젯의 색을 따라 바꾼다."""
    m = {C[k]: new[k] for k in new if k in C}
    out = []
    _plan(root, m, out)
    C.update(new)
    _round.clear()
    set_defaults(C)
    for f, kw in out:
        try:
            f(**kw)
        except tk.TclError:
            pass


# ── 가벼운 위젯 ───────────────────────────────────────────────────
def bg_of(w):
    """이 위젯 안에 놓일 것의 바탕색."""
    while w is not None:
        if isinstance(w, (ctk.CTk, ctk.CTkToplevel, ctk.CTkBaseClass,
                          ctk.CTkScrollableFrame)):
            v = w.cget("fg_color")
            if isinstance(v, str) and v != "transparent":
                return v
            w = w.master.master.master if isinstance(w, ctk.CTkScrollableFrame) \
                else w.master
        else:
            return str(w.cget("bg"))
    return "#ffffff"


def px_font(font, scale):
    """('맑은 고딕', 12, 'bold') → 화면 배율을 곱한 픽셀 글꼴(ctk 와 같은 셈)."""
    f = font or (FONT, 13)
    return (f[0], -round(abs(f[1]) * scale)) + tuple(f[2:])


_round = {}


def rounded(w, width, height, radius, fill, bg, line=None):
    """모서리가 둥근 바탕 그림. 같은 것은 한 번만 만든다."""
    from PIL import Image, ImageDraw, ImageTk
    root = w._root()
    key = (str(root), id(root), width, height, radius, fill, bg, line)
    if key not in _round:
        k = 4
        im = Image.new("RGB", (width * k, height * k), bg)
        d = ImageDraw.Draw(im)
        box = (0, 0, width * k - 1, height * k - 1)
        if line:
            d.rounded_rectangle(box, radius * k, fill=line)
            box = (k, k, (width - 1) * k - 1, (height - 1) * k - 1)
            radius = max(0, radius - 1)
        d.rounded_rectangle(box, radius * k, fill=fill)
        _round[key] = ImageTk.PhotoImage(im.reduce(k), master=root)
    return _round[key]


class _Light:
    """배율과 색 갈아 끼우기를 ctk 처럼 맞춘다."""

    def _begin(self):
        self._s = ScalingTracker.get_widget_scaling(self)
        ScalingTracker.add_widget(self._rescale, self)

    def _rescale(self, widget_scaling, _window_scaling):
        self._s = widget_scaling
        self._resize()

    def _resize(self):
        pass

    def destroy(self):
        ScalingTracker.remove_widget(self._rescale, self)
        super().destroy()

    def _pad(self, kw):
        for k in ("padx", "pady"):
            if k in kw:
                v = kw[k]
                kw[k] = (tuple(round(x * self._s) for x in v)
                         if isinstance(v, (tuple, list)) else round(v * self._s))
        return kw

    def pack(self, **kw):
        super().pack(**self._pad(kw))

    def grid(self, **kw):
        super().grid(**self._pad(kw))


class Plain(_Light, tk.Frame):
    """바탕만 있는 틀. ctk.CTkFrame(fg_color="transparent") 자리에 쓴다."""

    def __init__(self, master, fg_color="transparent", width=0, height=0, **kw):
        self._clear = fg_color == "transparent"
        super().__init__(master, bd=0, highlightthickness=0,
                         bg=bg_of(master) if self._clear else fg_color, **kw)
        self._begin()
        if width or height:
            tk.Frame.configure(self, width=round(width * self._s),
                               height=round(height * self._s))

    def configure(self, **kw):
        kw.pop("bg_color", None)
        if "fg_color" in kw:
            kw["bg"] = kw.pop("fg_color")
        return super().configure(**kw)

    def retheme(self, m):
        bg = str(self.cget("bg"))
        if bg in m:
            super().configure(bg=m[bg])


class Label(_Light, tk.Label):
    """글자. ctk.CTkLabel 자리에 쓴다(그림은 빼고)."""

    _dot = {}

    def __init__(self, master, text="", font=None, text_color=None, fg_color=None,
                 width=0, height=0, wraplength=0, justify="center",
                 anchor="center", **kw):
        fg = text_color or ctk.ThemeManager.theme["CTkLabel"]["text_color"]
        super().__init__(master, text=text, bd=0, highlightthickness=0,
                         bg=fg_color or bg_of(master), fg=fg, justify=justify,
                         anchor=anchor, padx=0, pady=3, **kw)
        self._begin()
        self._want = {"font": font, "width": width, "height": height,
                      "wraplength": wraplength}
        self._resize()

    def _resize(self):
        w, s = self._want, self._s
        kw = {"font": px_font(w["font"], s), "wraplength": round(w["wraplength"] * s)}
        if w["width"] or w["height"]:
            #  글자만 있는 tk.Label 의 폭은 '글자 수' 다. 빈 그림을 하나 대면
            #  픽셀이 된다.
            root = self._root()
            dot = Label._dot.get(root) or Label._dot.setdefault(
                root, tk.PhotoImage(master=root, width=1, height=1))
            kw.update(image=dot, compound="center")
            kw["width"] = round(w["width"] * s) if w["width"] else self._natural(kw["font"])
            kw["height"] = round((w["height"] or 20) * s)
        tk.Label.configure(self, **kw)

    def _natural(self, font):
        from tkinter.font import Font
        return Font(root=self, font=font).measure(str(tk.Label.cget(self, "text"))) + 4

    def configure(self, **kw):
        kw.pop("bg_color", None)
        for a, b in (("text_color", "fg"), ("fg_color", "bg")):
            if a in kw:
                kw[b] = kw.pop(a)
        again = False
        for k in self._want:
            if k in kw:
                self._want[k] = kw.pop(k)
                again = True
        if kw:
            tk.Label.configure(self, **kw)
        if again:
            self._resize()

    def retheme(self, m):
        new = {o: m[str(self.cget(o))] for o in ("fg", "bg")
               if str(self.cget(o)) in m}
        if new:
            tk.Label.configure(self, **new)


class Entry(_Light, tk.Frame):
    """입력칸. 안내 글자는 값이 아니다 — get() 은 빈 글자를 준다."""

    def __init__(self, master, width=64, height=28, justify="left",
                 placeholder_text="", font=None, fg_color=None, border_color=None,
                 textvariable=None):
        t = ctk.ThemeManager.theme["CTkEntry"]
        self._line = border_color or t["border_color"]
        self._fill = fg_color or t["fg_color"]
        self._ink, self._dim = t["text_color"], t["placeholder_text_color"]
        self._focus_c = ctk.ThemeManager.theme["CTkCheckBox"]["fg_color"]
        super().__init__(master, bd=0, highlightthickness=0, bg=bg_of(master))
        self._now = self._line
        self._skin = tk.Label(self, bd=0, highlightthickness=0, bg=bg_of(master))
        self._skin.place(x=0, y=0)
        self._hint, self._hinting = placeholder_text, False
        self._size, self._font = (width, height), font
        self.e = tk.Entry(self, bd=0, relief="flat", justify=justify,
                          highlightthickness=0, bg=self._fill, fg=self._ink,
                          insertbackground=self._ink, disabledbackground=self._fill,
                          disabledforeground=self._dim)
        if textvariable is not None:
            self.e.configure(textvariable=textvariable)
        self._begin()
        self._resize()
        self._skin.bind("<Button-1>", lambda _e: self.e.focus_set())
        self.e.bind("<FocusIn>", self._in)
        self.e.bind("<FocusOut>", self._out)
        self._show_hint()

    def _resize(self):
        w, h = (round(v * self._s) for v in self._size)
        tk.Frame.configure(self, width=w, height=h)
        self.e.configure(font=px_font(self._font, self._s))
        #  가운데 맞춘 좁은 칸은 안내 글자('0~100')가 들어가게 여백을 줄인다
        x = round((7 if str(self.e.cget("justify")) == "left" else 3) * self._s)
        y = round(3 * self._s)
        self.e.place(x=x, y=y, width=max(1, w - 2 * x), height=max(1, h - 2 * y))
        self._paint(self._now)

    def _paint(self, line):
        self._now = line
        bg = str(tk.Frame.cget(self, "bg"))
        w, h = (round(v * self._s) for v in self._size)
        self._skin.configure(bg=bg, image=rounded(
            self, w, h, round(8 * self._s), self._fill, bg, line))

    def _show_hint(self):
        if self._hint and not self._hinting and not self.e.get():
            self._hinting = True
            self.e.configure(fg=self._dim)
            self.e.insert(0, self._hint)

    def _drop_hint(self):
        if self._hinting:
            self._hinting = False
            self.e.delete(0, "end")
            self.e.configure(fg=self._ink)

    def _in(self, _e=None):
        self._drop_hint()
        self._paint(self._focus_c)

    def _out(self, _e=None):
        self._paint(self._line)
        self._show_hint()

    def get(self):
        return "" if self._hinting else self.e.get()

    def insert(self, i, s):
        self._drop_hint()
        self.e.insert(i, s)

    def delete(self, a, b=None):
        if not self._hinting:
            self.e.delete(a, b)
            if self.e.focus_get() is not self.e:
                self._show_hint()

    def bind(self, seq=None, func=None, add=None):
        return self.e.bind(seq, func, "+" if add is None else add)

    def focus_set(self):
        self.e.focus_set()

    def configure(self, **kw):
        kw.pop("bg_color", None)
        if "state" in kw:
            self.e.configure(state=kw.pop("state"))
        if kw:
            super().configure(**kw)

    def retheme(self, m):
        for k in ("_line", "_fill", "_ink", "_dim", "_focus_c"):
            setattr(self, k, m.get(getattr(self, k), getattr(self, k)))
        bg = str(tk.Frame.cget(self, "bg"))
        tk.Frame.configure(self, bg=m.get(bg, bg))
        self._paint(m.get(self._now, self._now))
        self.e.configure(bg=self._fill, insertbackground=self._ink,
                         fg=self._dim if self._hinting else self._ink,
                         disabledbackground=self._fill, disabledforeground=self._dim)


class Segment(_Light, tk.Frame):
    """여럿 중 하나 고르기. ctk.CTkSegmentedButton 자리에 쓴다."""

    def __init__(self, master, values, C, variable=None, command=None,
                 font=None, pad=12):
        super().__init__(master, bd=0, highlightthickness=0, bg=bg_of(master))
        self._C, self._font, self._padx = C, font or (FONT, 12), pad
        self._cmd, self._state = command, "normal"
        self._var = variable or tk.StringVar(self, values[0] if values else "")
        self._cells = []
        self._begin()
        self._trace = self._var.trace_add("write", lambda *_: self._paint())
        self._fill(values)

    def destroy(self):
        try:
            self._var.trace_remove("write", self._trace)
        except tk.TclError:
            pass
        super().destroy()

    def _fill(self, values):
        for _v, c in self._cells:
            c.destroy()
        self._cells = []
        for i, v in enumerate(values):
            c = tk.Label(self, text=v, bd=0, highlightthickness=0, cursor="hand2")
            c.grid(row=0, column=i, padx=(0, round(4 * self._s)))
            c.bind("<Button-1>", lambda _e, v=v: self._click(v))
            self._cells.append((v, c))
        self._resize()
        self._paint()

    def _resize(self):
        from tkinter.font import Font
        font = px_font(self._font, self._s)
        f = Font(root=self, font=font)
        self._ch = f.metrics("linespace") + round(10 * self._s)
        self._cw = {v: f.measure(v) + 2 * round(self._padx * self._s)
                   for v, _c in self._cells}
        for _v, c in self._cells:
            c.configure(font=font, compound="center", padx=0, pady=0)
        if hasattr(self, "_cw"):
            self._paint()

    def _paint(self):
        C, now, off = self._C, self._var.get(), self._state == "disabled"
        bg = str(tk.Frame.cget(self, "bg"))
        rest = C["card"] if bg == C["bg"] else C["card2"]
        for v, c in self._cells:
            on = v == now
            fill = (C["tint"] if off else C["accent"]) if on else rest
            c.configure(bg=bg, image=rounded(self, self._cw[v], self._ch,
                                             round(9 * self._s), fill, bg),
                        fg=(C["tint_on"] if off else C["on"]) if on else
                        C["muted"] if off else C["text"])

    def _click(self, v):
        if self._state == "disabled" or v == self._var.get():
            return
        self._var.set(v)
        if self._cmd:
            self._cmd(v)

    def get(self):
        return self._var.get()

    def set(self, v):
        self._var.set(v)

    def configure(self, **kw):
        kw.pop("bg_color", None)
        if "values" in kw:
            self._fill(kw.pop("values"))
        if "state" in kw:
            self._state = kw.pop("state")
            self._paint()
        if kw:
            super().configure(**kw)

    def retheme(self, m):
        #  C 는 이미 새것이다
        bg = str(tk.Frame.cget(self, "bg"))
        tk.Frame.configure(self, bg=m.get(bg, bg))
        self._paint()
