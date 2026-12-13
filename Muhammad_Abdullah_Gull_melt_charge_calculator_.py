#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MELT CHARGE CALCULATOR  -  graphical version
=============================================
A step-by-step wizard that tells you how many grams of base metal and
master alloys to weigh out before melting and casting an alloy.

Run it with:     python melt_charge_calculator_gui.py

Needs only standard Python 3.8+ with Tkinter (included with Python on
Windows and macOS; on Ubuntu/Debian:  sudo apt install python3-tk).

How the maths works (mass balance)
----------------------------------
For every alloying element i in the target composition:

    sum over sources j of ( m_j * fraction of i in source j * recovery_i )
        = target fraction of i * melt weight

One equation per element, solved together (Gaussian elimination), so a
master alloy that carries two elements (e.g. Al-5Ti-1B) is handled
correctly. The base metal is whatever is left to reach the melt weight.

NOTE: master alloy compositions are TYPICAL commercial grades. Always
check your supplier's certificate. The database is easy to edit: add a
line to MASTER_ALLOYS below.
"""

import os
import re
import sys
from datetime import datetime

try:
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, font as tkfont
except ImportError:  # pragma: no cover
    print("Tkinter is not installed.\n"
          "  Windows/macOS: reinstall Python from python.org (tick 'tcl/tk').\n"
          "  Ubuntu/Debian: sudo apt install python3-tk")
    sys.exit(1)


# ===========================================================================
# 1. DATA  (edit freely)
# ===========================================================================

ELEMENT_NAMES = {
    "Al": "Aluminium", "Mg": "Magnesium", "Cu": "Copper", "Zn": "Zinc",
    "Si": "Silicon", "Mn": "Manganese", "Fe": "Iron", "Ti": "Titanium",
    "B": "Boron", "Sr": "Strontium", "Ni": "Nickel", "Cr": "Chromium",
    "Zr": "Zirconium", "V": "Vanadium", "Be": "Beryllium", "Sc": "Scandium",
    "Y": "Yttrium", "Gd": "Gadolinium", "Nd": "Neodymium", "Ca": "Calcium",
    "P": "Phosphorus", "Sn": "Tin", "Pb": "Lead", "Sb": "Antimony",
    "Bi": "Bismuth", "Ag": "Silver", "Co": "Cobalt", "Li": "Lithium",
    "Mo": "Molybdenum", "W": "Tungsten", "Nb": "Niobium", "Cd": "Cadmium",
}
ELEMENT_SYMBOLS = set("""
H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu
Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba
La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb
Bi Th U
""".split())
NAME_TO_SYM = {n.lower(): s for s, n in ELEMENT_NAMES.items()}
NAME_TO_SYM["aluminum"] = "Al"

BASE_METALS = [("Al", "Aluminium"), ("Mg", "Magnesium"),
               ("Cu", "Copper"), ("Zn", "Zinc")]

PURITY_DEFAULT = {"Al": 99.7, "Mg": 99.9, "Cu": 99.95, "Zn": 99.9}
PURITY_CHIPS = {"Al": [99.0, 99.5, 99.7, 99.9, 99.99],
                "Mg": [99.8, 99.9, 99.95],
                "Cu": [99.9, 99.95, 99.99],
                "Zn": [99.5, 99.9, 99.99]}

# Elements shown as one-click "quick add" buttons for each base metal
COMMON_ELEMENTS = {
    "Al": ["Si", "Cu", "Mg", "Zn", "Mn", "Fe", "Ti", "Ni", "Sr", "Cr", "Zr", "B"],
    "Mg": ["Al", "Zn", "Mn", "Zr", "Y", "Gd", "Nd", "Ca"],
    "Cu": ["Zn", "Sn", "Pb", "Ni", "Al", "Si", "Mn", "Fe", "P", "Be", "Cr"],
    "Zn": ["Al", "Cu", "Mg"],
}
GENERIC_ELEMENTS = ["Al", "Cu", "Si", "Mg", "Mn", "Fe", "Ni", "Cr", "Ti", "Zn"]


def _ma(name, comp, note=""):
    """A master alloy: wt% of the alloying element(s); the rest is base metal."""
    return {"name": name, "comp": comp, "note": note, "custom": False}


# Listed in order of preference (first = most common choice).
MASTER_ALLOYS = {
    "Al": [
        _ma("Al-50Cu", {"Cu": 50}, "standard copper hardener"),
        _ma("Al-33Cu", {"Cu": 33}, "eutectic, melts low and dissolves fast"),
        _ma("Al-20Si", {"Si": 20}, "silicon hardener"),
        _ma("Al-50Si", {"Si": 50}, "rich in Si, so smaller additions"),
        _ma("Al-10Mn", {"Mn": 10}, "manganese hardener"),
        _ma("Al-20Mn", {"Mn": 20}, "manganese hardener (richer)"),
        _ma("Al-10Fe", {"Fe": 10}, "iron hardener"),
        _ma("Al-20Fe", {"Fe": 20}, "iron hardener (richer)"),
        _ma("Al-5Ti", {"Ti": 5}, "grain refiner"),
        _ma("Al-10Ti", {"Ti": 10}, "grain refiner (richer)"),
        _ma("Al-5Ti-1B", {"Ti": 5, "B": 1}, "grain refiner, gives Ti and B"),
        _ma("Al-3B", {"B": 3}, "boron hardener"),
        _ma("Al-10Sr", {"Sr": 10}, "modifier for eutectic Si"),
        _ma("Al-20Ni", {"Ni": 20}, "nickel hardener"),
        _ma("Al-10Cr", {"Cr": 10}, "chromium hardener"),
        _ma("Al-5Zr", {"Zr": 5}, "zirconium hardener"),
        _ma("Al-10V", {"V": 10}, "vanadium hardener"),
        _ma("Al-5Be", {"Be": 5}, "beryllium hardener (toxic!)"),
        _ma("Al-2Sc", {"Sc": 2}, "scandium hardener"),
        _ma("Al-50Mg", {"Mg": 50}, "alternative to pure Mg"),
    ],
    "Mg": [
        _ma("Mg-30Zr", {"Zr": 30}, "zirconium grain refiner"),
        _ma("Mg-25Y", {"Y": 25}, "yttrium hardener"),
        _ma("Mg-25Gd", {"Gd": 25}, "gadolinium hardener"),
        _ma("Mg-25Nd", {"Nd": 25}, "neodymium hardener"),
        _ma("Mg-20Ca", {"Ca": 20}, "calcium hardener"),
        _ma("Mg-3Mn", {"Mn": 3}, "manganese hardener"),
    ],
    "Cu": [
        _ma("Cu-15P", {"P": 15}, "phosphor copper"),
        _ma("Cu-10Si", {"Si": 10}, "silicon hardener"),
        _ma("Cu-30Mn", {"Mn": 30}, "manganese hardener"),
        _ma("Cu-10Fe", {"Fe": 10}, "iron hardener"),
        _ma("Cu-4Be", {"Be": 4}, "beryllium hardener (toxic!)"),
        _ma("Cu-10Cr", {"Cr": 10}, "chromium hardener"),
    ],
    "Zn": [],
}

# Elements normally added as the pure metal (low melting point, dissolve easily)
PURE_PREFERRED = {
    "Al": {"Mg", "Zn", "Sn", "Pb", "Sb", "Bi", "Ag"},
    "Mg": {"Al", "Zn", "Ag", "Sn"},
    "Cu": {"Zn", "Sn", "Pb", "Ni", "Al", "Ag", "Co"},
    "Zn": {"Al", "Cu", "Mg", "Sn", "Pb"},
}
# Pure metals that dissolve slowly (high melting point)
REFRACTORY = {"Si", "Mn", "Fe", "Ti", "Cr", "Ni", "Zr", "V", "B", "Mo", "W",
              "Nb", "Co", "Sc"}
# Typical % of each element that survives melting (used only if the user asks)
RECOVERY_DEFAULT = {"Mg": 90, "Zn": 95, "Sr": 90, "Ca": 85, "Li": 85, "Be": 95}

# (name, base metal, composition in wt%)  -  nominal values for a quick start
PRESETS = [
    ("A356", "Al", {"Si": 7.0, "Mg": 0.35}),
    ("AlSi10Mg", "Al", {"Si": 10.0, "Mg": 0.3}),
    ("Al-12Si", "Al", {"Si": 12.0}),
    ("Al-4.5Cu", "Al", {"Cu": 4.5}),
    ("AZ91D", "Mg", {"Al": 9.0, "Zn": 0.7, "Mn": 0.2}),
    ("Brass 70/30", "Cu", {"Zn": 30.0}),
    ("Zamak 3", "Zn", {"Al": 4.0, "Mg": 0.04}),
]


# ===========================================================================
# 2. CALCULATION ENGINE
# ===========================================================================

class CalcError(Exception):
    """Raised when the requested recipe is physically impossible."""


def plain(sym):
    return ELEMENT_NAMES.get(sym, sym)


def ename(sym):
    n = ELEMENT_NAMES.get(sym)
    return f"{n} ({sym})" if n else sym


def parse_element(text):
    """'Silicon (Si)', 'silicon', 'si' -> 'Si'.  None if not an element."""
    t = (text or "").strip()
    if t.endswith(")") and "(" in t:
        t = t[t.rfind("(") + 1:-1].strip()
    if t.lower() in NAME_TO_SYM:
        return NAME_TO_SYM[t.lower()]
    t = t.capitalize()
    return t if t in ELEMENT_SYMBOLS else None


def parse_number(text):
    """'4.5', '4,5', '4.5 %' -> 4.5.  None if not a number."""
    t = (text or "").strip().replace("%", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", t):
        t = t.replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def parse_weight(text, unit):
    """Returns grams, or None.  Accepts '2500', '2.5 kg', '800g'."""
    t = (text or "").strip().lower().replace(" ", "")
    mult = 1000.0 if unit == "kg" else 1.0
    if t.endswith("kg"):
        t, mult = t[:-2], 1000.0
    elif t.endswith("g"):
        t, mult = t[:-1], 1.0
    v = parse_number(t)
    return None if v is None else v * mult


def full_comp(alloy, base):
    """Complete composition (wt%) of a source; the balance is the base metal."""
    comp = dict(alloy["comp"])
    rest = 100.0 - sum(comp.values())
    if rest > 1e-9:
        comp[base] = comp.get(base, 0.0) + rest
    return comp


def make_pure(el):
    note = "pure metal, dissolves slowly" if el in REFRACTORY else "pure metal"
    return {"name": "Pure " + el, "comp": {el: 100.0}, "note": note, "custom": False}


def candidates(base, el, target_pct, customs=()):
    """Every usable source for element `el`, best first."""
    opts = [a for a in MASTER_ALLOYS.get(base, []) if a["comp"].get(el, 0) > target_pct]
    # alloys where `el` is the main element come before multi-element ones
    opts.sort(key=lambda a: 0 if next(iter(a["comp"])) == el else 1)
    if el in PURE_PREFERRED.get(base, set()):
        opts.insert(0, make_pure(el))
    else:
        opts.append(make_pure(el))
    opts += [c for c in customs if c["comp"].get(el, 0) > target_pct]
    return opts


def suggest(base, el, target_pct, exclude=()):
    """First source that needs < 20 % of the melt, else the richest one."""
    opts = [a for a in candidates(base, el, target_pct) if a["name"] not in exclude]
    for a in opts:
        if target_pct / a["comp"][el] <= 0.20:
            return a
    return max(opts, key=lambda a: a["comp"][el])


def parse_composition(raw, base):
    """'Ti=5, B=1' -> {'Ti': 5.0, 'B': 1.0}.  None if invalid."""
    comp = {}
    for part in raw.replace(";", ",").split(","):
        bits = part.replace("=", " ").replace(":", " ").replace("%", " ").split()
        if len(bits) != 2:
            return None
        sym = parse_element(bits[0])
        val = parse_number(bits[1])
        if sym is None or val is None or sym == base or not 0 < val < 100:
            return None
        comp[sym] = val
    if not comp or sum(comp.values()) > 100:
        return None
    return comp


def solve_linear(A, b):
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-12:
            raise CalcError("These sources cannot be combined to hit the target "
                            "(two of them supply the same element in the same ratio).")
        M[col], M[piv] = M[piv], M[col]
        for r in range(n):
            if r != col:
                f = M[r][col] / M[col][col]
                for c in range(col, n + 1):
                    M[r][c] -= f * M[col][c]
    return [M[i][n] / M[i][i] for i in range(n)]


def calculate(base, targets, picks, recovery, melt_g=1000.0):
    """Masses (grams) for a melt of melt_g.  picks = {element: source}."""
    elems = list(targets)
    alloys = [picks[e] for e in elems]
    A = [[full_comp(a, base).get(ei, 0.0) / 100.0 * recovery[ei] / 100.0
          for a in alloys] for ei in elems]
    b = [targets[e] / 100.0 * melt_g for e in elems]
    masses = solve_linear(A, b)

    for a, m, e in zip(alloys, masses, elems):
        if m < -1e-9:
            givers = [b["name"] for b in alloys if b is not a and b["comp"].get(e, 0) > 0]
            who = (" and ".join(givers) + (" already supplies" if len(givers) == 1
                                           else " already supply")) if givers else \
                "The other sources already supply"
            raise CalcError(f"{who} more {plain(e)} than the target allows, so "
                            f"{a['name']} would need a negative weight.")
    masses = [max(m, 0.0) for m in masses]

    base_g = melt_g - sum(masses)
    if base_g <= 0:
        raise CalcError("The master alloys needed weigh more than the whole melt.")

    extras = {}
    for a, m in zip(alloys, masses):
        for el, pct in full_comp(a, base).items():
            if el != base and el not in targets:
                extras[el] = extras.get(el, 0.0) + m * pct / 100.0

    return {"elems": elems, "alloys": alloys, "masses": masses,
            "base_g": base_g, "extras": extras, "melt_g": melt_g}


def alloy_label(base, targets):
    return base + "-" + "-".join(f"{v:g}{k}" for k, v in targets.items())


def achieved_pct(ctx):
    """Composition (wt%) recalculated from the weights - the proof."""
    base, res, rec = ctx["base"], ctx["res"], ctx["recovery"]
    out = {}
    for el in res["elems"]:
        got = sum(m * full_comp(a, base).get(el, 0.0) / 100.0
                  for a, m in zip(res["alloys"], res["masses"]))
        out[el] = got * rec[el] / 100.0 / 10.0
    return out


def collect_warnings(ctx):
    """Plain-language cautions for the recipe."""
    res, f = ctx["res"], ctx["melt_g"] / 1000.0
    out = []
    if ctx["purity"] < 99.0:
        out.append("The base metal is below 99 % pure. Check that its impurity level "
                   "is acceptable for your alloy specification.")
    small = [a["name"] for a, m in zip(res["alloys"], res["masses"]) if m * f < 0.5]
    if small:
        out.append("Very small amount(s): " + ", ".join(small) +
                   ". Weigh carefully on a balance with 0.01 g resolution.")
    for a in res["alloys"]:
        if a["name"].startswith("Pure ") and a["name"][5:] in REFRACTORY:
            out.append(f"{a['name']} melts at a very high temperature and dissolves "
                       "slowly. A master alloy is normally the better choice.")
    if any(r < 100 for r in ctx["recovery"].values()):
        out.append("Extra metal was added to make up for melting losses, so the charge "
                   "weighs a little more than the finished casting.")
    return out


def build_report(ctx):
    """The full charge sheet as plain text (for copy / save)."""
    base, res, targets = ctx["base"], ctx["res"], ctx["targets"]
    melt_g, purity = ctx["melt_g"], ctx["purity"]
    f = melt_g / 1000.0
    scaled = abs(melt_g - 1000.0) > 1e-9
    W = 68
    L = ["=" * W, "MELT CHARGE SHEET".center(W), "=" * W,
         f" Date           : {datetime.now():%Y-%m-%d %H:%M}",
         f" Alloy          : {alloy_label(base, targets)}",
         f" Base metal     : {plain(base)} ({base}), purity {purity:g} %",
         f" Casting weight : {melt_g:,.0f} g", "-" * W, " WEIGH OUT (grams)"]
    head = f"  {'Material':<38}{'per 1000 g':>12}"
    if scaled:
        head += f"{'for ' + format(melt_g, 'g') + ' g':>14}"
    L += [head, "  " + "-" * (len(head) - 2)]

    def row(label, g):
        s = f"  {label:<38}{g:>12,.2f}"
        return s + (f"{g * f:>14,.2f}" if scaled else "")

    L.append(row(f"{plain(base)} ({purity:g} % pure)", res["base_g"]))
    for a, m, el in zip(res["alloys"], res["masses"], res["elems"]):
        L.append(row(f"{a['name']}  (for {el})", m))
    L.append("  " + "-" * (len(head) - 2))
    L.append(row("TOTAL", res["base_g"] + sum(res["masses"])))
    L += ["-" * W, " COMPOSITION CHECK (calculated back from the weights)",
          f"  {'Element':<14}{'Target %':>10}{'Result %':>12}"]
    got = achieved_pct(ctx)
    for el in res["elems"]:
        L.append(f"  {el:<14}{targets[el]:>10.3f}{got[el]:>12.3f}")
    extra_pct = {e: g / 10.0 for e, g in res["extras"].items()}
    for el, p in extra_pct.items():
        L.append(f"  {el + ' (extra)':<14}{'-':>10}{p:>12.3f}")
    bal = 100.0 - sum(targets.values()) - sum(extra_pct.values())
    L.append(f"  {base + ' (balance)':<14}{'':>10}{bal:>12.3f}")
    imp = res["base_g"] * (100.0 - purity) / 100.0
    L += ["-" * W, f" Impurities from the base metal: about {imp:.3f} g per 1000 g"]
    L += [" ! " + w for w in collect_warnings(ctx)]
    L += ["-" * W,
          " Assumes the balance of every master alloy is the base metal.",
          " Master alloy compositions are typical - check your supplier's data.",
          "=" * W]
    return "\n".join(L)


# ===========================================================================
# 3. LOOK & FEEL  (colours, fonts and small reusable widgets)
# ===========================================================================

BG = "#F3F4F6"
CARD = "#FFFFFF"
BORDER = "#DDE1E7"
INK = "#1F2933"
MUTED = "#667085"
SIDEBAR = "#161D29"
SIDE_TXT = "#AEB8C6"
ACCENT = "#E8590C"        # molten orange
ACCENT_DARK = "#C94A08"
ACCENT_SOFT = "#FFEDE0"
OK, OK_SOFT = "#2B8A3E", "#E6F4EA"
WARN, WARN_SOFT = "#8A5A00", "#FFF4D6"
ERR, ERR_SOFT = "#C92A2A", "#FDECEC"
INFO, INFO_SOFT = "#1C6FB8", "#E7F1FB"
SWATCH = ["#64748B", "#E8590C", "#0C8599", "#5F3DC4", "#2B8A3E",
          "#C2255C", "#E67700", "#1971C2", "#862E9C"]
CUSTOM_LABEL = "+  Add my own master alloy..."

FNT = {}


def enable_hidpi():
    """Sharp text on high-resolution Windows screens."""
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass


def init_fonts(root):
    avail = set(tkfont.families(root))
    fam = next((f for f in ("Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu",
                            "Noto Sans", "DejaVu Sans", "Arial") if f in avail),
               "TkDefaultFont")
    FNT.update(
        tiny=(fam, 9, "bold"), small=(fam, 10), base=(fam, 11),
        bold=(fam, 11, "bold"), h2=(fam, 14, "bold"), h1=(fam, 22, "bold"),
        big=(fam, 17, "bold"), tile=(fam, 24, "bold"),
        strike=(fam, 11, "bold", "overstrike"),
    )


def label(parent, text="", font="base", fg=INK, bg=None, wrap=False, **kw):
    bg = parent.cget("bg") if bg is None else bg
    lbl = tk.Label(parent, text=text, font=FNT[font], fg=fg, bg=bg,
                   justify="left", anchor="w", **kw)
    if wrap:  # follow the width of the parent so text re-flows with the window
        parent.bind("<Configure>",
                    lambda e: lbl.configure(wraplength=max(200, e.width - 8)), add="+")
    return lbl


def make_entry(parent, var, width=8, justify="left", font="base"):
    return tk.Entry(parent, textvariable=var, width=width, font=FNT[font], bg="white",
                    fg=INK, relief="flat", highlightthickness=2,
                    highlightbackground=BORDER, highlightcolor=ACCENT,
                    insertbackground=INK, justify=justify)


def flag(entry, bad):
    entry.configure(highlightbackground=ERR if bad else BORDER,
                    highlightcolor=ERR if bad else ACCENT)


class Btn(tk.Label):
    """A flat button that looks the same on Windows, macOS and Linux."""
    STYLES = {
        "primary": dict(bg=ACCENT, fg="#FFFFFF", hover=ACCENT_DARK, border=ACCENT),
        "ghost": dict(bg=CARD, fg=INK, hover="#EEF0F3", border=BORDER),
        "soft": dict(bg=ACCENT_SOFT, fg=ACCENT_DARK, hover="#FFDCC4", border=ACCENT_SOFT),
    }

    def __init__(self, parent, text, command, kind="primary", font="bold",
                 padx=22, pady=10):
        st = self.STYLES[kind]
        super().__init__(parent, text=text, font=FNT[font], fg=st["fg"], bg=st["bg"],
                         padx=padx, pady=pady, cursor="hand2", highlightthickness=1,
                         highlightbackground=st["border"])
        self.st, self.command = st, command
        self.bind("<Enter>", lambda e: self.configure(bg=st["hover"]))
        self.bind("<Leave>", lambda e: self.configure(bg=st["bg"]))
        self.bind("<Button-1>", lambda e: self.command and self.command())

    def set_text(self, text):
        self.configure(text=text)


class Chip(tk.Label):
    """A small clickable pill (purity values, quick-add elements, presets)."""

    def __init__(self, parent, text, command, selected=False, font="small", bg=CARD):
        super().__init__(parent, text=text, font=FNT[font], padx=12, pady=6,
                         cursor="hand2", highlightthickness=1, bg=bg)
        self.command, self.selected, self.base_bg = command, selected, bg
        self.paint(False)
        self.bind("<Enter>", lambda e: self.paint(True))
        self.bind("<Leave>", lambda e: self.paint(False))
        self.bind("<Button-1>", lambda e: self.command and self.command())

    def set_selected(self, sel):
        self.selected = sel
        self.paint(False)

    def paint(self, hover):
        if self.selected:
            self.configure(bg=ACCENT_SOFT, fg=ACCENT_DARK, highlightbackground=ACCENT)
        else:
            self.configure(bg="#EEF1F5" if hover else self.base_bg, fg=INK,
                           highlightbackground=BORDER)


class Tile(tk.Frame):
    """Big selectable tile (used for the base metal)."""

    def __init__(self, parent, symbol, name, command):
        super().__init__(parent, bg=CARD, highlightthickness=2,
                         highlightbackground=BORDER, cursor="hand2")
        self.sym = tk.Label(self, text=symbol, font=FNT["tile"], bg=CARD, fg=INK,
                            cursor="hand2")
        self.nm = tk.Label(self, text=name, font=FNT["small"], bg=CARD, fg=MUTED,
                           cursor="hand2")
        self.sym.pack(padx=24, pady=(14, 0))
        self.nm.pack(padx=24, pady=(0, 12))
        for w in (self, self.sym, self.nm):
            w.bind("<Button-1>", lambda e: command())

    def set_selected(self, sel):
        bg = ACCENT_SOFT if sel else CARD
        self.configure(bg=bg, highlightbackground=ACCENT if sel else BORDER)
        self.sym.configure(bg=bg, fg=ACCENT_DARK if sel else INK)
        self.nm.configure(bg=bg, fg=ACCENT_DARK if sel else MUTED)


class Choice(tk.Frame):
    """A selectable card with a title and a short description."""

    def __init__(self, parent, title, desc, command):
        super().__init__(parent, bg=CARD, highlightthickness=2,
                         highlightbackground=BORDER, cursor="hand2")
        self.t = tk.Label(self, text=title, font=FNT["bold"], bg=CARD, fg=INK,
                          anchor="w", cursor="hand2")
        self.d = tk.Label(self, text=desc, font=FNT["small"], bg=CARD, fg=MUTED,
                          anchor="w", justify="left", wraplength=330, cursor="hand2")
        self.t.pack(fill="x", padx=16, pady=(12, 2))
        self.d.pack(fill="x", padx=16, pady=(0, 12))
        for w in (self, self.t, self.d):
            w.bind("<Button-1>", lambda e: command())

    def set_selected(self, sel):
        bg = ACCENT_SOFT if sel else CARD
        self.configure(bg=bg, highlightbackground=ACCENT if sel else BORDER)
        self.t.configure(bg=bg, fg=ACCENT_DARK if sel else INK)
        self.d.configure(bg=bg)


class Check(tk.Frame):
    """A big, clear tick box (the standard one is tiny on some systems)."""

    def __init__(self, parent, var, command=None, text="", font="base"):
        bg = parent.cget("bg")
        super().__init__(parent, bg=bg, cursor="hand2")
        self.var, self.command = var, command
        self.box = tk.Canvas(self, width=24, height=24, bg=bg, highlightthickness=0,
                             cursor="hand2")
        self.box.pack(side="left")
        widgets = [self, self.box]
        if text:
            t = tk.Label(self, text=text, font=FNT[font], bg=bg, fg=INK, cursor="hand2")
            t.pack(side="left", padx=(8, 0))
            widgets.append(t)
        for w in widgets:
            w.bind("<Button-1>", self.toggle)
        var.trace_add("write", lambda *a: self.paint())
        self.paint()

    def toggle(self, _e=None):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def paint(self):
        on = self.var.get()
        self.box.delete("all")
        self.box.create_rectangle(2, 2, 22, 22, width=2, fill=OK if on else "white",
                                  outline=OK if on else "#98A2B3")
        if on:
            self.box.create_text(12, 12, text="\u2713", fill="white", font=FNT["bold"])


class Card(tk.Frame):
    """A white panel with a thin border.  Put content in card.body."""

    def __init__(self, parent, padx=22, pady=18):
        super().__init__(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        self.body = tk.Frame(self, bg=CARD)
        self.body.pack(fill="both", expand=True, padx=padx, pady=pady)


class CompBar(tk.Canvas):
    """A horizontal stacked bar.  parts = [(text, value, colour), ...]."""

    def __init__(self, parent, height=34):
        super().__init__(parent, height=height, bg=CARD, highlightthickness=0)
        self.parts = []
        self.bind("<Configure>", lambda e: self.redraw())

    def set(self, parts):
        self.parts = parts
        self.redraw()

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), int(self["height"])
        total = sum(p[1] for p in self.parts)
        if w < 10 or total <= 0:
            return
        x = 0.0
        for text, val, color in self.parts:
            seg = w * val / total
            if seg < 1:
                continue
            self.create_rectangle(x, 0, x + seg - (2 if seg > 4 else 0), h,
                                  fill=color, outline="")
            if seg > 90:
                self.create_text(x + seg / 2 - 1, h / 2, text=text, fill="white",
                                 font=FNT["small"])
            x += seg


class ScrollFrame(tk.Frame):
    """A vertically scrolling area (mouse wheel works)."""

    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self.win, width=e.width))
        self.bind("<Enter>", self._bind_wheel)
        self.bind("<Leave>", self._unbind_wheel)

    def _bind_wheel(self, _e):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.canvas.bind_all("<Button-4>", self._on_wheel)
        self.canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _e):
        for ev in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.unbind_all(ev)

    def _on_wheel(self, e):
        if self.inner.winfo_reqheight() <= self.canvas.winfo_height():
            return
        if e.num == 4:
            step = -1
        elif e.num == 5:
            step = 1
        else:
            step = -1 if e.delta > 0 else 1
        self.canvas.yview_scroll(step * 2, "units")

    def to_top(self):
        self.canvas.yview_moveto(0)


# ===========================================================================
# 4. THE APPLICATION WINDOW  (sidebar + wizard pages + navigation)
# ===========================================================================

class App(tk.Tk):
    STEP_NAMES = ["Base metal", "Final alloy", "Master alloys",
                  "Casting size", "Your recipe"]

    def __init__(self):
        enable_hidpi()
        super().__init__()
        init_fonts(self)
        self.title("Melt Charge Calculator")
        self.geometry("1120x780")
        self.minsize(960, 680)
        self.configure(bg=BG)
        self.option_add("*TCombobox*Listbox.font", FNT["base"])
        self.setup_style()

        # state shared by the pages
        self.base_var = tk.StringVar(value="Al")
        self.other_var = tk.StringVar()
        self.purity_var = tk.StringVar(value=f"{PURITY_DEFAULT['Al']:g}")
        self.mode_var = tk.StringVar(value="suggest")
        self.weight_var = tk.StringVar(value="1")
        self.unit_var = tk.StringVar(value="kg")
        self.targets = {}
        self.ctx = None
        self.cur = -1
        self.done = set()

        self.build_sidebar()
        self.build_main()
        inner = self.scroll.inner
        self.pages = [BasePage(self, inner), AlloyPage(self, inner),
                      SourcesPage(self, inner), CastingPage(self, inner),
                      ResultPage(self, inner)]
        self.show(0)
        self.bind("<Return>", self.on_enter_key)

    # ---------------------------------------------------------------- style
    def setup_style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("TCombobox", fieldbackground="white", background="#EEF1F5",
                     bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                     arrowcolor=INK, padding=6)
        st.map("TCombobox",
               fieldbackground=[("disabled", "#EEF0F3"), ("readonly", "white")],
               foreground=[("disabled", "#3B4656")],
               bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
               darkcolor=[("focus", ACCENT)])
        st.configure("Vertical.TScrollbar", background="#C8CED6", troughcolor=BG,
                     bordercolor=BG, arrowcolor=INK, relief="flat")

    # -------------------------------------------------------------- sidebar
    def build_sidebar(self):
        sb = tk.Frame(self, bg=SIDEBAR, width=268)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)
        logo = tk.Frame(sb, bg=SIDEBAR)
        logo.pack(anchor="w", padx=26, pady=(30, 4))
        tk.Label(logo, text="Mc", font=FNT["bold"], bg=ACCENT, fg="white",
                 width=3, pady=7).pack(side="left")
        t = tk.Frame(logo, bg=SIDEBAR)
        t.pack(side="left", padx=12)
        tk.Label(t, text="Melt Charge", font=FNT["h2"], bg=SIDEBAR, fg="white").pack(anchor="w")
        tk.Label(t, text="Calculator", font=FNT["small"], bg=SIDEBAR, fg=SIDE_TXT).pack(anchor="w")
        tk.Label(sb, text="Find out how much of every material to weigh out "
                 "before you melt and cast.", font=FNT["small"], bg=SIDEBAR,
                 fg=SIDE_TXT, wraplength=212, justify="left").pack(
                     anchor="w", padx=26, pady=(14, 26))
        self.step_widgets = []
        for i, name in enumerate(self.STEP_NAMES):
            row = tk.Frame(sb, bg=SIDEBAR, cursor="hand2")
            row.pack(fill="x", padx=14, pady=2)
            cv = tk.Canvas(row, width=30, height=30, bg=SIDEBAR, highlightthickness=0,
                           cursor="hand2")
            cv.pack(side="left", padx=(10, 12), pady=8)
            lb = tk.Label(row, text=name, font=FNT["base"], bg=SIDEBAR, fg=SIDE_TXT,
                          cursor="hand2")
            lb.pack(side="left")
            for w in (row, cv, lb):
                w.bind("<Button-1>", lambda e, k=i: self.goto(k))
            self.step_widgets.append((row, cv, lb))
        tk.Label(sb, text="Every amount is first worked out for a 1000 g (1 kg) melt, "
                 "then scaled to your casting weight.", font=FNT["small"], bg=SIDEBAR,
                 fg="#7D889A", wraplength=212, justify="left").pack(
                     side="bottom", anchor="w", padx=26, pady=24)

    def update_sidebar(self):
        for i, (row, cv, lb) in enumerate(self.step_widgets):
            cur = i == self.cur
            done = i in self.done and not cur
            bg = "#232D3D" if cur else SIDEBAR
            row.configure(bg=bg)
            cv.configure(bg=bg)
            lb.configure(bg=bg, fg="white" if cur else SIDE_TXT,
                         font=FNT["bold"] if cur else FNT["base"])
            cv.delete("all")
            if cur:
                cv.create_oval(2, 2, 28, 28, fill=ACCENT, outline="")
                cv.create_text(15, 15, text=str(i + 1), fill="white", font=FNT["bold"])
            elif done:
                cv.create_oval(2, 2, 28, 28, fill=OK, outline="")
                cv.create_text(15, 15, text="\u2713", fill="white", font=FNT["bold"])
            else:
                cv.create_oval(3, 3, 27, 27, outline="#46526A", width=2)
                cv.create_text(15, 15, text=str(i + 1), fill=SIDE_TXT, font=FNT["small"])

    # ----------------------------------------------------------------- main
    def build_main(self):
        m = tk.Frame(self, bg=BG)
        m.pack(side="left", fill="both", expand=True)
        self.main = m
        head = tk.Frame(m, bg=BG)
        head.pack(fill="x", padx=32, pady=(24, 10))
        self.step_lbl = tk.Label(head, font=FNT["tiny"], fg=ACCENT, bg=BG, anchor="w")
        self.title_lbl = tk.Label(head, font=FNT["h1"], fg=INK, bg=BG, anchor="w",
                                  justify="left")
        self.sub_lbl = tk.Label(head, font=FNT["base"], fg=MUTED, bg=BG, anchor="w",
                                justify="left")
        for w, pad in ((self.step_lbl, 0), (self.title_lbl, 2), (self.sub_lbl, 4)):
            w.pack(fill="x", pady=(pad, 0))
        head.bind("<Configure>", lambda e: (
            self.title_lbl.configure(wraplength=e.width - 8),
            self.sub_lbl.configure(wraplength=e.width - 8)))
        self.banner_holder = tk.Frame(m, bg=BG)
        self.banner_holder.pack(fill="x")

        foot = tk.Frame(m, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        foot.pack(side="bottom", fill="x")
        fi = tk.Frame(foot, bg=CARD)
        fi.pack(fill="x", padx=32, pady=14)
        self.back_btn = Btn(fi, "\u2190  Back", self.back, "ghost")
        self.back_btn.pack(side="left")
        self.next_btn = Btn(fi, "Next  \u2192", self.on_next, "primary")
        self.next_btn.pack(side="right")
        self.foot_hint = tk.Label(fi, text="", font=FNT["small"], fg=MUTED, bg=CARD)
        self.foot_hint.pack(side="right", padx=18)

        self.scroll = ScrollFrame(m, BG)
        self.scroll.pack(fill="both", expand=True)

    # ------------------------------------------------------------ messages
    def clear_notice(self):
        for w in self.banner_holder.winfo_children():
            w.destroy()
        self.banner_holder.configure(height=1)   # an empty frame must not keep its old height

    def notify(self, kind, text):
        self.clear_notice()
        bg, fg = {"error": (ERR_SOFT, ERR), "warn": (WARN_SOFT, WARN),
                  "ok": (OK_SOFT, OK), "info": (INFO_SOFT, INFO)}[kind]
        f = tk.Frame(self.banner_holder, bg=bg, highlightthickness=1,
                     highlightbackground=fg)
        lbl = tk.Label(f, text=text, bg=bg, fg=fg, font=FNT["base"], justify="left",
                       anchor="w")
        lbl.pack(side="left", fill="x", expand=True, padx=(14, 6), pady=10)
        x = tk.Label(f, text="\u00d7", bg=bg, fg=fg, font=FNT["h2"], cursor="hand2")
        x.pack(side="right", padx=12)
        x.bind("<Button-1>", lambda e: self.clear_notice())
        f.bind("<Configure>", lambda e: lbl.configure(wraplength=max(200, e.width - 80)))
        f.pack(fill="x", padx=32, pady=(0, 10))

    def toast(self, text):
        t = tk.Label(self.main, text="  " + text + "  ", bg=INK, fg="white",
                     font=FNT["bold"], pady=10)
        t.place(relx=0.5, rely=0.88, anchor="s")
        self.after(2200, t.destroy)

    # ---------------------------------------------------------- navigation
    def base_symbol(self):
        v = self.base_var.get()
        return parse_element(self.other_var.get()) if v == "other" else v

    def show(self, i):
        self.clear_notice()
        if 0 <= self.cur < len(self.pages):
            self.pages[self.cur].pack_forget()
        self.cur = i
        page = self.pages[i]
        page.pack(fill="x")
        page.on_show()
        self.step_lbl.configure(text=f"STEP {i + 1} OF {len(self.pages)}")
        self.title_lbl.configure(text=page.title)
        self.sub_lbl.configure(text=page.subtitle_text())
        last = i == len(self.pages) - 1
        self.back_btn.set_text("\u2190  Change inputs" if last else "\u2190  Back")
        self.back_btn.pack_forget() if i == 0 else self.back_btn.pack(side="left")
        self.next_btn.set_text("New calculation" if last else
                               ("Calculate recipe  \u2192" if i == 3 else "Next  \u2192"))
        self.foot_hint.configure(text="" if last else "Tip: press Enter to continue")
        self.update_sidebar()
        self.scroll.to_top()

    def back(self):
        if self.cur > 0:
            self.show(self.cur - 1)

    def on_next(self):
        if self.cur == len(self.pages) - 1:
            self.reset()
        else:
            self.goto(self.cur + 1)

    def on_enter_key(self, _e):
        if self.cur < len(self.pages) - 1:
            self.on_next()

    def goto(self, i):
        if i == self.cur:
            return
        if i < self.cur:
            self.show(i)
            return
        for j in range(self.cur, i):
            if j != self.cur:
                self.show(j)
            if not self.pages[j].validate():
                return
            self.done.add(j)
        if i == len(self.pages) - 1 and not self.compute():
            return
        self.show(i)

    def reset(self):
        if not messagebox.askyesno("New calculation",
                                   "Start again? Everything you entered will be cleared.",
                                   parent=self):
            return
        for p in self.pages:
            p.reset()
        self.done.clear()
        self.show(0)

    # --------------------------------------------------------- calculation
    def compute(self):
        base, targets = self.base_symbol(), dict(self.targets)
        picks = self.pages[2].get_picks()
        melt_g = self.pages[3].get_weight()
        recovery = self.pages[3].get_recovery(targets)
        purity = self.pages[0].get_purity()
        try:
            res = calculate(base, targets, picks, recovery, 1000.0)
        except CalcError as err:
            self.show(2)
            self.notify("error", f"{err}  Please choose different master alloys.")
            return False
        self.ctx = {"base": base, "targets": targets, "picks": picks,
                    "recovery": recovery, "purity": purity, "melt_g": melt_g,
                    "res": res}
        self.pages[4].render(self.ctx)
        return True


# ===========================================================================
# 5. THE WIZARD PAGES
# ===========================================================================

class Page(tk.Frame):
    title = ""

    def __init__(self, app, parent):
        super().__init__(parent, bg=BG)
        self.app = app

    def subtitle_text(self):
        return ""

    def on_show(self):
        pass

    def validate(self):
        return True

    def reset(self):
        pass


# ------------------------------------------------------------------ step 1
class BasePage(Page):
    title = "Which metal is the main ingredient?"

    def subtitle_text(self):
        return ("Choose the metal your alloy is mostly made of. "
                "For an aluminium alloy, pick Aluminium.")

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.purity_touched = False
        self.tiles, self.chips, self.preset_chips = {}, [], []

        # --- base metal
        card = Card(self)
        card.pack(fill="x", padx=32, pady=(4, 14))
        label(card.body, "Base metal", "h2").pack(anchor="w")
        label(card.body, "It makes up most of the weight of the casting.", "small",
              MUTED).pack(anchor="w", pady=(0, 12))
        row = tk.Frame(card.body, bg=CARD)
        row.pack(anchor="w")
        for code, name in BASE_METALS + [("other", "Other metal")]:
            t = Tile(row, code if code != "other" else "+", name,
                     lambda c=code: self.select_base(c))
            t.pack(side="left", padx=(0, 12))
            self.tiles[code] = t
        self.other_row = tk.Frame(card.body, bg=CARD)
        label(self.other_row, "Chemical symbol of your metal (for example Ti, Ni, Pb):",
              "base").pack(side="left")
        self.other_entry = make_entry(self.other_row, app.other_var, width=6)
        self.other_entry.pack(side="left", padx=10, ipady=4)
        app.other_var.trace_add("write", lambda *a: self.update_hint())

        # --- purity
        pc = Card(self)
        pc.pack(fill="x", padx=32, pady=(0, 14))
        label(pc.body, "How pure is your base metal?", "h2").pack(anchor="w")
        label(pc.body, "You can find this on the certificate or ingot label. "
              "99.99 % means only 0.01 % is other elements.", "small", MUTED,
              wrap=True).pack(fill="x", pady=(0, 10))
        r = tk.Frame(pc.body, bg=CARD)
        r.pack(anchor="w")
        self.purity_entry = make_entry(r, app.purity_var, width=8, justify="center",
                                       font="big")
        self.purity_entry.pack(side="left", ipady=5)
        self.purity_entry.bind("<Key>", lambda e: setattr(self, "purity_touched", True))
        label(r, "% pure", "bold").pack(side="left", padx=(10, 22))
        self.chip_row = tk.Frame(r, bg=CARD)
        self.chip_row.pack(side="left")
        self.purity_hint = label(pc.body, "", "small", MUTED)
        self.purity_hint.pack(anchor="w", pady=(10, 0))
        app.purity_var.trace_add("write", lambda *a: self.update_hint())

        # --- quick start
        qc = Card(self)
        qc.pack(fill="x", padx=32, pady=(0, 14))
        label(qc.body, "Quick start (optional)", "h2").pack(anchor="w")
        label(qc.body, "Not sure what to enter? Load a common alloy and the next steps "
              "are filled in for you.", "small", MUTED, wrap=True).pack(fill="x", pady=(0, 10))
        grid = tk.Frame(qc.body, bg=CARD)
        grid.pack(anchor="w")
        for i, (name, base, comp) in enumerate(PRESETS):
            ch = Chip(grid, f"{name}   \u00b7   {alloy_label(base, comp)}",
                      lambda n=name, b=base, c=comp: self.load_preset(n, b, c))
            ch.grid(row=i // 3, column=i % 3, padx=(0, 10), pady=4, sticky="ew")
            self.preset_chips.append((name, ch))
        for c in range(3):
            grid.columnconfigure(c, uniform="presets")
        self.preset_msg = label(qc.body, "", "small", OK)
        self.preset_msg.pack(anchor="w", pady=(8, 0))

        self.select_base("Al")

    def select_base(self, code):
        self.app.base_var.set(code)
        for c, t in self.tiles.items():
            t.set_selected(c == code)
        if code == "other":
            self.other_row.pack(anchor="w", pady=(14, 0))
            self.other_entry.focus_set()
        else:
            self.other_row.pack_forget()
        if not self.purity_touched:
            self.app.purity_var.set(f"{PURITY_DEFAULT.get(code, 99.9):g}")
        for w in self.chip_row.winfo_children():
            w.destroy()
        self.chips = []
        for v in PURITY_CHIPS.get(code, [99.0, 99.5, 99.9, 99.99]):
            ch = Chip(self.chip_row, f"{v:g} %", lambda x=v: self.pick_purity(x))
            ch.pack(side="left", padx=(0, 8))
            self.chips.append((ch, v))
        self.update_hint()

    def pick_purity(self, v):
        self.purity_touched = True
        self.app.purity_var.set(f"{v:g}")

    def update_hint(self):
        p = parse_number(self.app.purity_var.get())
        ok = p is not None and 90 <= p <= 100
        flag(self.purity_entry, not ok and bool(self.app.purity_var.get().strip()))
        if ok:
            self.purity_hint.configure(
                text=f"That means about {(100 - p) * 10:.2f} g of other elements in "
                     "every 1000 g of base metal.", fg=MUTED)
        else:
            self.purity_hint.configure(
                text="Type a number between 90 and 100, for example 99.7", fg=ERR)
        for ch, v in self.chips:
            ch.set_selected(ok and abs(v - p) < 1e-9)

    def load_preset(self, name, base, comp):
        self.select_base(base)
        self.app.pages[1].set_targets(comp)
        for n, ch in self.preset_chips:
            ch.set_selected(n == name)
        self.preset_msg.configure(
            text=f"\u2713  Loaded {name} ({alloy_label(base, comp)}). Check the purity "
                 "above, then press Next.")

    def get_purity(self):
        return parse_number(self.app.purity_var.get())

    def validate(self):
        a = self.app
        if a.base_var.get() == "other" and a.base_symbol() is None:
            a.notify("error", "Please type the chemical symbol of your base metal "
                              "(for example Ti).")
            flag(self.other_entry, True)
            return False
        flag(self.other_entry, False)
        p = self.get_purity()
        if p is None or not 90 <= p <= 100:
            a.notify("error", "The purity must be a number between 90 and 100 "
                              "(for example 99.7).")
            return False
        return True

    def reset(self):
        self.purity_touched = False
        self.app.other_var.set("")
        self.preset_msg.configure(text="")
        for _, ch in self.preset_chips:
            ch.set_selected(False)
        self.select_base("Al")


# ------------------------------------------------------------------ step 2
class ElementRow(tk.Frame):
    def __init__(self, page, element="", pct=""):
        super().__init__(page.rows_frame, bg=CARD)
        self.page = page
        self.el_var = tk.StringVar(value=ename(element) if element else "")
        self.pct_var = tk.StringVar(value=pct)
        top = tk.Frame(self, bg=CARD)
        top.pack(fill="x")
        self.combo = ttk.Combobox(top, textvariable=self.el_var, font=FNT["base"],
                                  values=page.element_choices(), width=22)
        self.combo.pack(side="left", ipady=3)
        label(top, "   amount", "small", MUTED).pack(side="left")
        self.entry = make_entry(top, self.pct_var, width=9, justify="center")
        self.entry.pack(side="left", padx=(8, 6), ipady=6)
        label(top, "% of the alloy", "base").pack(side="left")
        rm = tk.Label(top, text="\u00d7", font=FNT["h2"], fg=MUTED, bg=CARD,
                      cursor="hand2", padx=10)
        rm.pack(side="right")
        rm.bind("<Button-1>", lambda e: page.remove_row(self))
        rm.bind("<Enter>", lambda e: rm.configure(fg=ERR))
        rm.bind("<Leave>", lambda e: rm.configure(fg=MUTED))
        self.err = label(self, "", "small", ERR)
        self.el_var.trace_add("write", lambda *a: page.refresh())
        self.pct_var.trace_add("write", lambda *a: page.refresh())

    def show_error(self, msg):
        self.err.configure(text=msg)
        self.err.pack(anchor="w", pady=(3, 0))
        flag(self.entry, True)

    def clear_error(self):
        self.err.pack_forget()
        flag(self.entry, False)


class AlloyPage(Page):
    title = "What should the final alloy contain?"

    def subtitle_text(self):
        name = plain(self.app.base_symbol() or "base metal")
        return (f"Add each alloying element and how much of it you want, as a percentage "
                f"of the total weight. The rest will automatically be {name}.")

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.rows = []
        sc = Card(self)
        sc.pack(fill="x", padx=32, pady=(4, 14))
        label(sc.body, "YOUR ALLOY", "tiny", MUTED).pack(anchor="w")
        self.name_lbl = label(sc.body, "-", "big")
        self.name_lbl.pack(anchor="w", pady=(0, 8))
        self.bar = CompBar(sc.body, height=16)
        self.bar.pack(fill="x")
        self.total_lbl = label(sc.body, "", "base", MUTED)
        self.total_lbl.pack(anchor="w", pady=(8, 0))

        card = Card(self)
        card.pack(fill="x", padx=32, pady=(0, 14))
        label(card.body, "Alloying elements", "h2").pack(anchor="w")
        self.rows_frame = tk.Frame(card.body, bg=CARD)
        self.rows_frame.pack(fill="x", pady=(8, 4))
        self.empty_lbl = label(self.rows_frame, "No elements yet. Tap one of the buttons "
                               "below, or press \"Add element\".", "base", MUTED, wrap=True)
        Btn(card.body, "+  Add element", lambda: self.add_row(), "soft",
            padx=16, pady=8).pack(anchor="w", pady=(6, 14))
        label(card.body, "Quick add", "bold").pack(anchor="w")
        label(card.body, "Common additions for your base metal - tap to add.", "small",
              MUTED).pack(anchor="w", pady=(0, 8))
        self.quick = tk.Frame(card.body, bg=CARD)
        self.quick.pack(anchor="w")

    # -- helpers
    def element_choices(self):
        base = self.app.base_symbol()
        common = [s for s in COMMON_ELEMENTS.get(base, GENERIC_ELEMENTS) if s != base]
        rest = sorted(s for s in ELEMENT_NAMES if s != base and s not in common)
        return [ename(s) for s in common + rest]

    def build_quick(self):
        for w in self.quick.winfo_children():
            w.destroy()
        base = self.app.base_symbol()
        for i, sym in enumerate(s for s in COMMON_ELEMENTS.get(base, GENERIC_ELEMENTS)
                                if s != base):
            Chip(self.quick, f"+ {ename(sym)}",
                 lambda s=sym: self.quick_add(s)).grid(
                     row=i // 4, column=i % 4, padx=(0, 10), pady=4, sticky="ew")
        for c in range(4):
            self.quick.columnconfigure(c, uniform="quick")

    def add_row(self, element="", pct="", focus=True):
        r = ElementRow(self, element, pct)
        r.pack(fill="x", pady=5)
        self.rows.append(r)
        self.refresh()
        if focus:
            (r.entry if element else r.combo).focus_set()
        return r

    def remove_row(self, r):
        r.destroy()
        self.rows.remove(r)
        self.refresh()

    def quick_add(self, sym):
        for r in self.rows:
            if parse_element(r.el_var.get()) == sym:
                r.entry.focus_set()
                return
        self.add_row(sym)

    def set_targets(self, comp):
        for r in list(self.rows):
            r.destroy()
        self.rows = []
        for el, p in comp.items():
            self.add_row(el, f"{p:g}", focus=False)
        self.refresh()

    # -- live summary
    def lenient_targets(self):
        base, t = self.app.base_symbol(), {}
        for r in self.rows:
            s, p = parse_element(r.el_var.get()), parse_number(r.pct_var.get())
            if s and p and p > 0 and s != base and s not in t:
                t[s] = p
        return t

    def refresh(self):
        if self.rows:
            self.empty_lbl.pack_forget()
        else:
            self.empty_lbl.pack(fill="x")
        base, t = self.app.base_symbol(), self.lenient_targets()
        if not base:
            return
        total = sum(t.values())
        bal = 100.0 - total
        self.name_lbl.configure(text=alloy_label(base, t) if t else f"{base}  (pure)")
        parts = [(f"{plain(s)} {p:g} %", p, SWATCH[(i + 1) % len(SWATCH)])
                 for i, (s, p) in enumerate(t.items())]
        if bal > 0:
            parts.append((f"{plain(base)} {bal:.2f} %", bal, SWATCH[0]))
        self.bar.set(parts)
        over = bal <= 0.1
        self.total_lbl.configure(
            text=f"Added elements: {total:g} %        {plain(base)} (the rest): "
                 f"{bal:.3f} %" if not over else
                 "The added elements make up almost 100 % - there is no room for the "
                 "base metal.", fg=ERR if over else MUTED)

    def on_show(self):
        vals = self.element_choices()
        for r in self.rows:
            r.combo.configure(values=vals)
        self.build_quick()
        self.refresh()
        self.app.sub_lbl.configure(text=self.subtitle_text())

    # -- strict validation
    def get_targets(self):
        base, targets, bad = self.app.base_symbol(), {}, False
        for r in self.rows:
            r.clear_error()
            raw_el, raw_p = r.el_var.get().strip(), r.pct_var.get().strip()
            if not raw_el and not raw_p:
                continue
            sym, p = parse_element(raw_el), parse_number(raw_p)
            if sym is None:
                r.show_error("I don't recognise this element. Pick one from the list "
                             "or type its symbol, e.g. Si.")
            elif sym == base:
                r.show_error(f"{plain(base)} is your base metal - it fills the rest "
                             "automatically.")
            elif sym in targets:
                r.show_error(f"{plain(sym)} is already in the list.")
            elif p is None or p <= 0:
                r.show_error("Type the amount as a number above 0, for example 4.5")
            elif p >= 100:
                r.show_error("The amount must be below 100 %.")
            else:
                targets[sym] = p
                continue
            bad = True
        return targets, bad

    def validate(self):
        targets, bad = self.get_targets()
        if bad:
            self.app.notify("error", "Please fix the items marked in red.")
            return False
        if not targets:
            self.app.notify("error", "Add at least one alloying element - tap one of "
                                     "the Quick add buttons.")
            return False
        if sum(targets.values()) > 99.9:
            self.app.notify("error", "The added elements total almost 100 %, leaving no "
                                     "room for the base metal.")
            return False
        self.app.targets = targets
        return True

    def reset(self):
        for r in list(self.rows):
            r.destroy()
        self.rows = []
        self.app.targets = {}
        self.refresh()


# ------------------------------------------------------------------ step 3
class CustomDialog(tk.Toplevel):
    """Pop-up to describe a master alloy that is not in the list."""

    def __init__(self, app, base, el, pct):
        super().__init__(app)
        self.title("Add your own master alloy")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(app)
        self.result, self.base, self.el, self.pct = None, base, el, pct
        body = tk.Frame(self, bg=CARD)
        body.pack(padx=26, pady=22)
        label(body, "Name of the master alloy", "bold").pack(anchor="w")
        self.name_var = tk.StringVar(value=f"{base}-?{el}")
        e1 = make_entry(body, self.name_var, width=34)
        e1.pack(anchor="w", pady=(4, 14), ipady=5)
        label(body, "What does it contain?", "bold").pack(anchor="w")
        label(body, f"Type each element and its % by weight, e.g.  {el}=40   or   "
              f"Ti=5, B=1.\nThe rest is {plain(base)}.", "small", MUTED).pack(anchor="w")
        self.comp_var = tk.StringVar(value=f"{el}=")
        self.e2 = make_entry(body, self.comp_var, width=34)
        self.e2.pack(anchor="w", pady=(4, 6), ipady=5)
        self.err = label(body, "", "small", ERR)
        self.err.pack(anchor="w")
        btns = tk.Frame(body, bg=CARD)
        btns.pack(anchor="e", pady=(14, 0))
        Btn(btns, "Cancel", self.destroy, "ghost", padx=18, pady=8).pack(side="left", padx=8)
        Btn(btns, "Add", self.ok, "primary", padx=22, pady=8).pack(side="left")
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_width()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.e2.focus_set()
        self.e2.icursor("end")
        self.grab_set()
        self.wait_window()

    def ok(self):
        name = self.name_var.get().strip()
        comp = parse_composition(self.comp_var.get(), self.base)
        if not name:
            self.err.configure(text="Please give the master alloy a name.")
        elif comp is None:
            self.err.configure(text="Could not read that. Use the form  Cu=40  or  "
                                    "Ti=5, B=1")
        elif self.el not in comp:
            self.err.configure(text=f"It must contain {plain(self.el)}.")
        elif comp[self.el] <= self.pct:
            self.err.configure(text=f"It only has {comp[self.el]:g} % {self.el} - less "
                                    f"than the final alloy needs ({self.pct:g} %).")
        else:
            self.result = {"name": name, "comp": comp, "note": "your own master alloy",
                           "custom": True}
            self.destroy()


class SourcesPage(Page):
    title = "How will you add each element?"

    def subtitle_text(self):
        return ("A master alloy is a ready-made metal that is rich in one element "
                "(Al-50Cu is half copper). It melts into the bath more smoothly than "
                "the pure element.")

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.sig, self.cards, self.picks, self.sugg, self.customs = None, {}, {}, {}, {}
        mc = Card(self, pady=16)
        mc.pack(fill="x", padx=32, pady=(4, 14))
        label(mc.body, "How do you want to choose?", "h2").pack(anchor="w", pady=(0, 10))
        row = tk.Frame(mc.body, bg=CARD)
        row.pack(fill="x")
        row.columnconfigure((0, 1), weight=1, uniform="a")
        self.ch_suggest = Choice(row, "Suggest for me  (recommended)",
                                 "The program picks a sensible master alloy for every "
                                 "element.", lambda: self.set_mode("suggest"))
        self.ch_manual = Choice(row, "I'll choose myself",
                                "Pick from the list, or enter a master alloy of your own.",
                                lambda: self.set_mode("manual"))
        self.ch_suggest.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.ch_manual.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.mode_hint = label(mc.body, "", "small", MUTED, wrap=True)
        self.mode_hint.pack(fill="x", pady=(10, 0))
        self.cards_frame = tk.Frame(self, bg=BG)
        self.cards_frame.pack(fill="x", padx=32)

    def set_mode(self, mode):
        self.app.mode_var.set(mode)
        self.apply_mode()

    def apply_mode(self):
        auto = self.app.mode_var.get() == "suggest"
        self.ch_suggest.set_selected(auto)
        self.ch_manual.set_selected(not auto)
        if auto and self.sugg:
            self.picks = dict(self.sugg)
        for c in self.cards.values():
            c["combo"].configure(state="disabled" if auto else "readonly")
        self.mode_hint.configure(
            text="These were chosen for you. Switch to \"I'll choose myself\" to change "
                 "them." if auto else
                 "Use the drop-down lists to change any of them. A master alloy can be "
                 "used for one element only.")
        self.refresh_options()

    def on_show(self):
        base, targets = self.app.base_symbol(), self.app.targets
        sig = (base, tuple(sorted(targets.items())))
        if sig != self.sig:
            if not self.sig or self.sig[0] != base:
                self.customs = {}
            self.rebuild(base, targets)
            self.sig = sig
        self.apply_mode()

    def rebuild(self, base, targets):
        for w in self.cards_frame.winfo_children():
            w.destroy()
        self.cards = {}
        used, self.sugg = set(), {}
        for el, pct in targets.items():
            a = suggest(base, el, pct, used)
            self.sugg[el] = a
            used.add(a["name"])
        old = self.picks
        manual = self.app.mode_var.get() == "manual"
        self.picks = {}
        for el, pct in targets.items():
            keep = old.get(el)
            ok = keep and keep["comp"].get(el, 0) > pct
            self.picks[el] = keep if (manual and ok) else self.sugg[el]
        for el, pct in targets.items():
            c = Card(self.cards_frame, padx=20, pady=14)
            c.pack(fill="x", pady=(0, 12))
            top = tk.Frame(c.body, bg=CARD)
            top.pack(fill="x")
            label(top, ename(el), "h2").pack(side="left")
            label(top, f"   needs {pct:g} % in the final alloy", "base", MUTED).pack(side="left")
            tag = tk.Label(top, text="SUGGESTED", font=FNT["tiny"], fg=OK, bg=OK_SOFT,
                           padx=9, pady=3)
            var = tk.StringVar()
            combo = ttk.Combobox(c.body, textvariable=var, state="readonly",
                                 font=FNT["base"], width=70)
            combo.pack(fill="x", pady=(10, 6), ipady=4)
            combo.bind("<<ComboboxSelected>>", lambda e, k=el: self.on_pick(k))
            info = label(c.body, "", "small", MUTED, wrap=True)
            info.pack(fill="x")
            self.cards[el] = {"var": var, "combo": combo, "info": info, "tag": tag,
                              "map": {}}

    @staticmethod
    def opt_label(a, el):
        if a["name"].startswith("Pure "):
            return f"{a['name']}   \u00b7   pure metal"
        return f"{a['name']}   \u00b7   {a['comp'][el]:g} % {el}   \u00b7   {a['note']}"

    def refresh_options(self):
        base, targets = self.app.base_symbol(), self.app.targets
        for el, pct in targets.items():
            if el not in self.cards or el not in self.picks:
                continue
            others = {self.picks[o]["name"] for o in self.picks if o != el}
            opts = [a for a in candidates(base, el, pct, self.customs.get(el, ()))
                    if a["name"] not in others]
            cur = self.picks[el]
            if cur["name"] not in [a["name"] for a in opts]:
                opts.insert(0, cur)
            card = self.cards[el]
            card["map"] = {self.opt_label(a, el): a for a in opts}
            card["combo"]["values"] = list(card["map"]) + [CUSTOM_LABEL]
            card["var"].set(self.opt_label(cur, el))
            grams = pct * 1000 / cur["comp"][el]
            card["info"].configure(
                text=f"About {grams:,.1f} g of this per 1000 g of melt.")
            if cur["name"] == self.sugg[el]["name"]:
                card["tag"].pack(side="right")
            else:
                card["tag"].pack_forget()

    def on_pick(self, el):
        card = self.cards[el]
        chosen = card["var"].get()
        if chosen == CUSTOM_LABEL:
            dlg = CustomDialog(self.app, self.app.base_symbol(), el, self.app.targets[el])
            if dlg.result:
                self.customs.setdefault(el, []).append(dlg.result)
                self.picks[el] = dlg.result
            self.refresh_options()
            return
        self.picks[el] = card["map"][chosen]
        self.refresh_options()

    def get_picks(self):
        return dict(self.picks)

    def validate(self):
        try:
            calculate(self.app.base_symbol(), self.app.targets, self.picks,
                      {e: 100.0 for e in self.app.targets})
        except CalcError as err:
            self.app.notify("error", f"{err}  Please choose different master alloys.")
            return False
        return True

    def reset(self):
        self.sig, self.picks, self.sugg, self.customs = None, {}, {}, {}
        self.app.mode_var.set("suggest")
        for w in self.cards_frame.winfo_children():
            w.destroy()
        self.cards = {}


# ------------------------------------------------------------------ step 4
class CastingPage(Page):
    title = "How much metal are you casting?"

    def subtitle_text(self):
        return ("Enter the weight of the finished casting. If you also pour gates and "
                "risers from the same melt, include their weight too.")

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.sig, self.rec_vars = None, {}
        card = Card(self)
        card.pack(fill="x", padx=32, pady=(4, 14))
        label(card.body, "Casting weight", "h2").pack(anchor="w", pady=(0, 10))
        r = tk.Frame(card.body, bg=CARD)
        r.pack(anchor="w")
        self.entry = make_entry(r, app.weight_var, width=9, justify="center", font="big")
        self.entry.pack(side="left", ipady=5)
        self.unit_chips = {}
        for u in ("g", "kg"):
            c = Chip(r, u, lambda x=u: self.set_unit(x), font="bold")
            c.pack(side="left", padx=(10, 0))
            self.unit_chips[u] = c
        self.conv = label(r, "", "base", MUTED)
        self.conv.pack(side="left", padx=18)
        label(card.body, "Common sizes", "small", MUTED).pack(anchor="w", pady=(14, 6))
        q = tk.Frame(card.body, bg=CARD)
        q.pack(anchor="w")
        for text, g in (("500 g", 500), ("1 kg", 1000), ("2 kg", 2000),
                        ("5 kg", 5000), ("10 kg", 10000), ("25 kg", 25000)):
            Chip(q, text, lambda v=g: self.quick(v)).pack(side="left", padx=(0, 8))
        label(card.body, "You will always see the amounts for 1000 g (1 kg) as well as "
              "for your own weight.", "small", MUTED, wrap=True).pack(fill="x", pady=(14, 0))
        app.weight_var.trace_add("write", lambda *a: self.update_conv())

        lc = Card(self)
        lc.pack(fill="x", padx=32, pady=(0, 14))
        self.comp_var = tk.BooleanVar(value=False)
        Check(lc.body, self.comp_var, self.toggle_loss,
              text="Make up for melting losses  (optional)", font="bold").pack(anchor="w")
        label(lc.body, "Some elements, such as magnesium and zinc, partly burn off in the "
              "furnace. Tick this to add a little extra of them.", "small", MUTED,
              wrap=True).pack(fill="x", pady=(2, 0))
        self.loss_frame = tk.Frame(lc.body, bg=CARD)

        sc = Card(self)
        sc.pack(fill="x", padx=32, pady=(0, 14))
        label(sc.body, "Your setup", "h2").pack(anchor="w", pady=(0, 6))
        self.summary = tk.Frame(sc.body, bg=CARD)
        self.summary.pack(fill="x")
        self.set_unit(app.unit_var.get())

    def set_unit(self, u):
        self.app.unit_var.set(u)
        for k, c in self.unit_chips.items():
            c.set_selected(k == u)
        self.update_conv()

    def quick(self, g):
        if g >= 1000:
            self.app.weight_var.set(f"{g / 1000:g}")
            self.set_unit("kg")
        else:
            self.app.weight_var.set(f"{g:g}")
            self.set_unit("g")

    def update_conv(self):
        g = self.get_weight()
        ok = g is not None and 1 <= g <= 1e7
        flag(self.entry, not ok and bool(self.app.weight_var.get().strip()))
        self.conv.configure(
            text=f"=  {g:,.0f} g" if ok else "Type a number, for example 2.5",
            fg=MUTED if ok else ERR)

    def get_weight(self):
        return parse_weight(self.app.weight_var.get(), self.app.unit_var.get())

    def toggle_loss(self):
        if self.comp_var.get():
            self.loss_frame.pack(fill="x", pady=(12, 0))
        else:
            self.loss_frame.pack_forget()

    def build_loss(self, targets):
        for w in self.loss_frame.winfo_children():
            w.destroy()
        self.rec_vars = {}
        label(self.loss_frame, "How much of each element stays in the melt?", "bold").pack(
            anchor="w", pady=(0, 6))
        for el in targets:
            row = tk.Frame(self.loss_frame, bg=CARD)
            row.pack(anchor="w", pady=3)
            var = tk.StringVar(value=f"{RECOVERY_DEFAULT.get(el, 100):g}")
            self.rec_vars[el] = var
            tk.Label(row, text=ename(el), font=FNT["base"], bg=CARD, fg=INK, width=18,
                     anchor="w").pack(side="left")
            make_entry(row, var, width=7, justify="center").pack(side="left", ipady=4)
            label(row, "%   (100 = no loss)", "small", MUTED).pack(side="left", padx=8)

    def get_recovery(self, targets):
        rec = {e: 100.0 for e in targets}
        if self.comp_var.get():
            for el, var in self.rec_vars.items():
                v = parse_number(var.get())
                if el in rec and v is not None and 50 <= v <= 100:
                    rec[el] = v
        return rec

    def on_show(self):
        targets = self.app.targets
        sig = tuple(targets)
        if sig != self.sig:
            self.build_loss(targets)
            self.sig = sig
        self.update_conv()
        base = self.app.base_symbol()
        picks = self.app.pages[2].get_picks()
        for w in self.summary.winfo_children():
            w.destroy()
        rows = [("Alloy", alloy_label(base, targets), "bold"),
                ("Base metal", f"{plain(base)}, {self.app.purity_var.get()} % pure", "base")]
        rows += [(f"{plain(el)} from", a["name"], "base") for el, a in picks.items()]
        for i, (k, v, fnt) in enumerate(rows):
            tk.Label(self.summary, text=k, font=FNT["base"], fg=MUTED, bg=CARD, width=18,
                     anchor="w").grid(row=i, column=0, sticky="w", pady=2)
            tk.Label(self.summary, text=v, font=FNT[fnt], fg=INK, bg=CARD,
                     anchor="w").grid(row=i, column=1, sticky="w", pady=2)

    def validate(self):
        g = self.get_weight()
        if g is None or not 1 <= g <= 1e7:
            self.app.notify("error", "Please type the casting weight as a number "
                                     "(between 1 g and 10 000 kg), for example 2.5")
            return False
        if self.comp_var.get():
            for el, var in self.rec_vars.items():
                v = parse_number(var.get())
                if v is None or not 50 <= v <= 100:
                    self.app.notify("error", f"The amount of {plain(el)} that stays in "
                                             "the melt must be between 50 and 100 %.")
                    return False
        return True

    def reset(self):
        self.sig = None
        self.app.weight_var.set("1")
        self.set_unit("kg")
        self.comp_var.set(False)
        self.toggle_loss()


# ------------------------------------------------------------------ step 5
def fmt_weight(g):
    return f"{g / 1000:g} kg  ({g:,.0f} g)" if g >= 1000 else f"{g:g} g"


class ResultPage(Page):
    title = "Your melt recipe"

    def subtitle_text(self):
        return "Weigh out these amounts, melt, and cast. Tick each item as you weigh it."

    def __init__(self, app, parent):
        super().__init__(app, parent)
        self.holder = tk.Frame(self, bg=BG)
        self.holder.pack(fill="x")
        self.ctx, self.checks = None, []

    def reset(self):
        for w in self.holder.winfo_children():
            w.destroy()

    def render(self, ctx):
        self.reset()
        self.ctx = ctx
        base, res, targets = ctx["base"], ctx["res"], ctx["targets"]
        melt_g, purity = ctx["melt_g"], ctx["purity"]
        f = melt_g / 1000.0
        scaled = abs(melt_g - 1000.0) > 1e-9
        h = self.holder

        # --- hero
        hero = Card(h, pady=16)
        hero.pack(fill="x", padx=32, pady=(4, 14))
        left = tk.Frame(hero.body, bg=CARD)
        left.pack(side="left")
        label(left, "ALLOY", "tiny", MUTED).pack(anchor="w")
        label(left, alloy_label(base, targets), "big").pack(anchor="w")
        label(left, f"{plain(base)} base metal, {purity:g} % pure", "small",
              MUTED).pack(anchor="w")
        right = tk.Frame(hero.body, bg=CARD)
        right.pack(side="right")
        label(right, "CASTING WEIGHT", "tiny", MUTED).pack(anchor="e")
        label(right, fmt_weight(melt_g), "big").pack(anchor="e")

        # --- materials
        mats = [{"name": plain(base), "sub": f"base metal, {purity:g} % pure",
                 "g": res["base_g"], "color": SWATCH[0]}]
        for k, (a, m, el) in enumerate(zip(res["alloys"], res["masses"], res["elems"])):
            kind = "pure metal" if a["name"].startswith("Pure ") else "master alloy"
            mats.append({"name": a["name"], "sub": f"{kind}  \u00b7  gives {plain(el)}",
                         "g": m, "color": SWATCH[(k + 1) % len(SWATCH)]})

        card = Card(h)
        card.pack(fill="x", padx=32, pady=(0, 14))
        label(card.body, "Weigh out", "h2").pack(anchor="w")
        self.progress = label(card.body, "", "small", MUTED)
        self.progress.pack(anchor="w", pady=(0, 10))
        bar = CompBar(card.body, height=30)
        bar.pack(fill="x", pady=(0, 14))
        bar.set([(m["name"], m["g"], m["color"]) for m in mats])

        grid = tk.Frame(card.body, bg=CARD)
        grid.pack(fill="x")
        grid.columnconfigure(2, weight=1)
        head_main = f"For {fmt_weight(melt_g).split('  ')[0]}" if scaled else "For 1000 g"
        tk.Label(grid, text=head_main.upper(), font=FNT["tiny"], fg=MUTED, bg=CARD,
                 anchor="e").grid(row=0, column=3, sticky="e", padx=(10, 0))
        if scaled:
            tk.Label(grid, text="PER 1000 G", font=FNT["tiny"], fg=MUTED, bg=CARD,
                     anchor="e").grid(row=0, column=4, sticky="e", padx=(26, 0))
        self.checks = []
        r = 1
        for m in mats:
            tk.Frame(grid, bg=BORDER, height=1).grid(row=r, column=0, columnspan=5,
                                                     sticky="ew", pady=(8, 8))
            r += 1
            var = tk.BooleanVar(value=False)
            Check(grid, var, self.update_progress).grid(row=r, column=0, sticky="w")
            dot = tk.Canvas(grid, width=14, height=14, bg=CARD, highlightthickness=0)
            dot.create_rectangle(1, 1, 13, 13, fill=m["color"], outline="")
            dot.grid(row=r, column=1, padx=(2, 10))
            nm = tk.Frame(grid, bg=CARD)
            nm.grid(row=r, column=2, sticky="w")
            name_lbl = tk.Label(nm, text=m["name"], font=FNT["bold"], fg=INK, bg=CARD,
                                anchor="w")
            name_lbl.pack(anchor="w")
            tk.Label(nm, text=m["sub"], font=FNT["small"], fg=MUTED, bg=CARD,
                     anchor="w").pack(anchor="w")
            main_lbl = tk.Label(grid, text=f"{m['g'] * f:,.2f} g", font=FNT["big"],
                                fg=INK, bg=CARD, anchor="e")
            main_lbl.grid(row=r, column=3, sticky="e", padx=(10, 0))
            if scaled:
                tk.Label(grid, text=f"{m['g']:,.2f} g", font=FNT["base"], fg=MUTED,
                         bg=CARD, anchor="e").grid(row=r, column=4, sticky="e",
                                                   padx=(26, 0))
            self.checks.append((var, name_lbl, main_lbl))
            r += 1
        tk.Frame(grid, bg=INK, height=2).grid(row=r, column=0, columnspan=5,
                                              sticky="ew", pady=(10, 8))
        r += 1
        total = sum(m["g"] for m in mats)
        tk.Label(grid, text="Total", font=FNT["bold"], fg=INK, bg=CARD,
                 anchor="w").grid(row=r, column=2, sticky="w")
        tk.Label(grid, text=f"{total * f:,.2f} g", font=FNT["big"], fg=INK, bg=CARD,
                 anchor="e").grid(row=r, column=3, sticky="e", padx=(10, 0))
        if scaled:
            tk.Label(grid, text=f"{total:,.2f} g", font=FNT["base"], fg=MUTED, bg=CARD,
                     anchor="e").grid(row=r, column=4, sticky="e", padx=(26, 0))
        self.update_progress()

        # --- check
        got = achieved_pct(ctx)
        cc = Card(h)
        cc.pack(fill="x", padx=32, pady=(0, 14))
        label(cc.body, "Does it hit the target?", "h2").pack(anchor="w")
        label(cc.body, "The composition worked out backwards from the weights above.",
              "small", MUTED).pack(anchor="w", pady=(0, 10))
        g2 = tk.Frame(cc.body, bg=CARD)
        g2.pack(fill="x")
        g2.columnconfigure(0, weight=1)
        for c, t in ((1, "TARGET"), (2, "RESULT"), (3, "")):
            tk.Label(g2, text=t, font=FNT["tiny"], fg=MUTED, bg=CARD, width=11,
                     anchor="e").grid(row=0, column=c, sticky="e")
        r = 1
        for el in res["elems"]:
            hit = abs(got[el] - targets[el]) < 5e-4
            tk.Label(g2, text=ename(el), font=FNT["base"], bg=CARD, fg=INK,
                     anchor="w").grid(row=r, column=0, sticky="w", pady=3)
            tk.Label(g2, text=f"{targets[el]:.3f} %", font=FNT["base"], bg=CARD,
                     fg=MUTED, anchor="e", width=11).grid(row=r, column=1, sticky="e")
            tk.Label(g2, text=f"{got[el]:.3f} %", font=FNT["bold"], bg=CARD, fg=INK,
                     anchor="e", width=11).grid(row=r, column=2, sticky="e")
            tk.Label(g2, text="\u2713" if hit else "!", font=FNT["bold"], bg=CARD,
                     fg=OK if hit else ERR, width=11, anchor="e").grid(
                         row=r, column=3, sticky="e")
            r += 1
        extra_pct = {e: g / 10.0 for e, g in res["extras"].items()}
        for el, p in extra_pct.items():
            tk.Label(g2, text=f"{ename(el)}  (extra, from a master alloy)", font=FNT["base"],
                     bg=CARD, fg=MUTED, anchor="w").grid(row=r, column=0, sticky="w", pady=3)
            tk.Label(g2, text=f"{p:.3f} %", font=FNT["base"], bg=CARD, fg=MUTED,
                     anchor="e", width=11).grid(row=r, column=2, sticky="e")
            r += 1
        bal = 100.0 - sum(targets.values()) - sum(extra_pct.values())
        tk.Label(g2, text=f"{plain(base)}  (the rest)", font=FNT["base"], bg=CARD,
                 fg=MUTED, anchor="w").grid(row=r, column=0, sticky="w", pady=3)
        tk.Label(g2, text=f"{bal:.3f} %", font=FNT["base"], bg=CARD, fg=MUTED,
                 anchor="e", width=11).grid(row=r, column=2, sticky="e")

        # --- notes
        imp = res["base_g"] * (100.0 - purity) / 100.0
        notes = [("info", f"The base metal brings in about {imp:.2f} g of other elements "
                          f"per 1000 g of melt ({imp / 10:.3f} %).")]
        notes += [("warn", w) for w in collect_warnings(ctx)]
        for kind, text in notes:
            bg, fg = (INFO_SOFT, INFO) if kind == "info" else (WARN_SOFT, WARN)
            box = tk.Frame(h, bg=bg, highlightthickness=1, highlightbackground=fg)
            box.pack(fill="x", padx=32, pady=(0, 8))
            lbl = tk.Label(box, text=text, bg=bg, fg=fg, font=FNT["base"],
                           justify="left", anchor="w")
            lbl.pack(fill="x", padx=14, pady=9)
            box.bind("<Configure>", lambda e, l=lbl: l.configure(wraplength=e.width - 40))

        # --- actions
        act = tk.Frame(h, bg=BG)
        act.pack(fill="x", padx=32, pady=(8, 28))
        Btn(act, "Copy recipe", self.copy, "soft").pack(side="left")
        Btn(act, "Save as text file", self.save_text, "ghost").pack(side="left", padx=10)
        Btn(act, "Save as CSV (Excel)", self.save_csv, "ghost").pack(side="left")

    def update_progress(self):
        n = sum(1 for v, _, _ in self.checks if v.get())
        for var, name_lbl, main_lbl in self.checks:
            on = var.get()
            name_lbl.configure(font=FNT["strike"] if on else FNT["bold"],
                               fg=MUTED if on else INK)
            main_lbl.configure(fg=MUTED if on else INK)
        total = len(self.checks)
        self.progress.configure(
            text=f"{n} of {total} weighed" + ("   \u2713  All done - ready to melt!"
                                               if n == total and total else ""),
            fg=OK if n == total and total else MUTED)

    # -- exports
    def _file_stem(self):
        c = self.ctx
        return "melt_charge_" + re.sub(r"[^A-Za-z0-9.\-]+", "_",
                                       alloy_label(c["base"], c["targets"]))

    def copy(self):
        self.app.clipboard_clear()
        self.app.clipboard_append(build_report(self.ctx))
        self.app.toast("Recipe copied to the clipboard")

    def save_text(self):
        path = filedialog.asksaveasfilename(
            parent=self.app, defaultextension=".txt", initialfile=self._file_stem() + ".txt",
            filetypes=[("Text file", "*.txt")])
        if path:
            self._write(path, build_report(self.ctx))

    def save_csv(self):
        import csv
        c = self.ctx
        path = filedialog.asksaveasfilename(
            parent=self.app, defaultextension=".csv", initialfile=self._file_stem() + ".csv",
            filetypes=[("CSV file (opens in Excel)", "*.csv")])
        if not path:
            return
        res, f = c["res"], c["melt_g"] / 1000.0
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(["Material", "Role", "g per 1000 g", f"g for {c['melt_g']:g} g"])
                w.writerow([plain(c["base"]), f"base metal ({c['purity']:g} % pure)",
                            round(res["base_g"], 2), round(res["base_g"] * f, 2)])
                for a, m, el in zip(res["alloys"], res["masses"], res["elems"]):
                    w.writerow([a["name"], f"gives {plain(el)}", round(m, 2), round(m * f, 2)])
            self.app.toast("CSV file saved")
        except OSError as err:
            messagebox.showerror("Could not save", str(err), parent=self.app)

    def _write(self, path, text):
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            self.app.toast("File saved")
        except OSError as err:
            messagebox.showerror("Could not save", str(err), parent=self.app)


# ===========================================================================
# 6. START
# ===========================================================================

def main():
    App().mainloop()


if __name__ == "__main__":
    main()
