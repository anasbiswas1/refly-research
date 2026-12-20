"""The manuscript's figures in the house style of the series: numbered colour panels, simple icons, one colour per
method, lettering in Arial (or its metric twin Liberation Sans) at 8 pt or more when printed at 6.48 in, 600 dpi PNG
and vector PDF. Every number comes from the committed reports or is rebuilt from the frozen designs; nothing is typed in."""
from __future__ import annotations

import json
from io import BytesIO

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                                  # noqa: E402
from matplotlib.patches import (Circle, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle, Wedge,  # noqa: E402
                                Arc)
from matplotlib.lines import Line2D                                              # noqa: E402

import config as C

STAGE = "15_house"
OUT = C.FIGURES / STAGE
WIDTH = 6.48                       # printed width in inches (the text width of the manuscript)
DPI = 600

INK, MUTED = "#191919", "#5c5c5c"
WHITE, LGREY, GREY = "#ffffff", "#e6e6e6", "#8a8a8a"
BLUE, DBLUE, LBLUE = "#257de0", "#0b4fa0", "#dce9fa"
CYAN, DCYAN, LCYAN = "#0e8fa3", "#0b5f6c", "#dff2f5"
GREEN, DGREEN, LGREEN = "#00a37a", "#04704f", "#dff5ee"
PURPLE, DPURPLE, LPURPLE = "#7c3aed", "#4c1d95", "#ece7fb"
AMBER, DAMBER, LAMBER = "#d98e04", "#7a5200", "#fdf1d4"
ORANGE, DORANGE, LORANGE = "#f47230", "#a8461a", "#fde6da"
RED, DRED, LRED = "#e03b2f", "#a3241b", "#fbe3e1"
SLATE, LSLATE = "#546e7a", "#eceff1"
PANEL_EDGE = "#7e97ab"


def font_family() -> str:
    from matplotlib import font_manager as fm
    names = {f.name for f in fm.fontManager.ttflist}
    for cand in ("Arial", "Helvetica", "Liberation Sans"):
        if cand in names:
            return cand
    return "DejaVu Sans"


FONT = font_family()
MIN_PT = 8.0
LABELS: list = []                  # (figure, font size) of every label drawn, for the report


def style():
    plt.rcParams.update({"font.family": FONT, "font.size": 9, "axes.titlesize": 9.5, "axes.labelsize": 9,
                         "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
                         "axes.linewidth": 0.6, "xtick.color": MUTED, "ytick.color": MUTED, "axes.labelcolor": INK,
                         "text.color": INK, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                         "xtick.major.size": 2.5, "ytick.major.size": 2.5, "pdf.fonttype": 42, "ps.fonttype": 42,
                         "mathtext.fontset": "dejavusans", "savefig.dpi": DPI})


def render(fig, name):
    out = {}
    for ext in ("png", "pdf"):
        buf = BytesIO()
        meta = {"Software": "REFLY"} if ext == "png" else {"Creator": "REFLY", "CreationDate": None, "ModDate": None}
        fig.savefig(buf, format=ext, dpi=DPI, facecolor="white", metadata=meta)
        out[ext] = buf.getvalue()
    sizes = [t.get_fontsize() for t in fig.findobj(matplotlib.text.Text) if t.get_text().strip()]
    LABELS.append((name, min(sizes), max(sizes)))
    plt.close(fig)
    return out


# ----------------------------------------------------------------------------- drawing primitives
def canvas(height_units):
    """A drawing area 100 units wide at the printed width; one unit is 0.0648 in."""
    fig = plt.figure(figsize=(WIDTH, WIDTH * height_units / 100))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, height_units)
    ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def rbox(ax, xy, w, h, fc, ec="none", lw=0.8, r=1.0, z=1, ls="-"):
    ax.add_patch(FancyBboxPatch(xy, w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, ls=ls,
                                zorder=z))


def arrow(ax, a, b, color=INK, lw=1.1, ls="-", ms=9, z=4, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=ms, color=color, lw=lw, linestyle=ls, zorder=z,
                                 shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={rad}"))


def txt(ax, x, y, s, fs=8.0, color=INK, ha="center", va="center", weight="normal", z=7, style="normal", bg=None):
    assert fs >= MIN_PT, (s, fs)
    t = ax.text(x, y, s, fontsize=fs, color=color, ha=ha, va=va, weight=weight, zorder=z, linespacing=1.2, style=style)
    if bg:
        t.set_bbox(dict(boxstyle="round,pad=0.15,rounding_size=0.3", fc=bg, ec="none"))
    return t


def badge(ax, x, y, label, color, r=1.9, fs=9.0, z=8):
    ax.add_patch(Circle((x, y), r, fc=color, ec="none", zorder=z))
    txt(ax, x, y - 0.05, label, fs=fs, color=WHITE, weight="bold", z=z + 1)


def panel(ax, x0, x1, y0, y1, num, title, fc, ec, fs=9.5):
    rbox(ax, (x0, y0), x1 - x0, y1 - y0, fc, r=1.4, z=0)
    badge(ax, x0 + 2.8, y1 - 2.9, num, ec)
    txt(ax, x0 + 5.4, y1 - 2.9, title, fs=fs, weight="bold", ha="left")


def drone(ax, x, y, s=1.0, color=INK, z=6, fc=None):
    """A quadcopter seen from above."""
    for dx, dy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        ax.plot([x, x + 1.35 * s * dx], [y, y + 1.35 * s * dy], color=color, lw=1.4 * s, zorder=z,
                solid_capstyle="round")
        ax.add_patch(Circle((x + 1.6 * s * dx, y + 1.6 * s * dy), 0.95 * s, fc=fc or WHITE, ec=color, lw=1.0 * s,
                            zorder=z))
    ax.add_patch(FancyBboxPatch((x - 0.75 * s, y - 0.75 * s), 1.5 * s, 1.5 * s,
                                boxstyle=f"round,pad=0,rounding_size={0.35 * s}", fc=color, ec="none", zorder=z + 1))


def solar(ax, x, y, w=4.0, h=2.4, color=BLUE, fc=LBLUE, z=5, cols=3, rows=2, lw=0.8):
    """A tilted solar panel with its cell grid."""
    sk = 0.35 * h
    pts = [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2 + sk, y + h / 2), (x - w / 2 + sk, y + h / 2)]
    ax.add_patch(Polygon(pts, closed=True, fc=fc, ec=color, lw=lw, zorder=z))
    for i in range(1, cols):
        f = i / cols
        ax.plot([x - w / 2 + f * w, x - w / 2 + f * w + sk], [y - h / 2, y + h / 2], color=color, lw=0.5, zorder=z + 1)
    for j in range(1, rows):
        g = j / rows
        ax.plot([x - w / 2 + g * sk, x + w / 2 + g * sk], [y - h / 2 + g * h, y - h / 2 + g * h], color=color,
                lw=0.5, zorder=z + 1)


def camera(ax, x, y, s=1.0, color=INK, z=6):
    rbox(ax, (x - 1.3 * s, y - 0.85 * s), 2.6 * s, 1.7 * s, color, r=0.3 * s, z=z)
    ax.add_patch(Rectangle((x - 0.5 * s, y + 0.85 * s), 1.0 * s, 0.4 * s, fc=color, ec="none", zorder=z))
    ax.add_patch(Circle((x, y), 0.55 * s, fc=WHITE, ec="none", zorder=z + 1))
    ax.add_patch(Circle((x, y), 0.3 * s, fc=color, ec="none", zorder=z + 2))


def chip(ax, x, y, s=3.0, color=INK, label="", fs=8.0, z=5, fc=WHITE):
    ax.add_patch(FancyBboxPatch((x - s / 2, y - s / 2), s, s, boxstyle="round,pad=0,rounding_size=0.4", fc=fc,
                                ec=color, lw=1.0, zorder=z))
    for k in range(3):
        t = -s / 2 + (k + 0.5) * s / 3
        for (px, py, pw, ph) in [(x + t - 0.15, y + s / 2, 0.3, 0.5), (x + t - 0.15, y - s / 2 - 0.5, 0.3, 0.5),
                                 (x + s / 2, y + t - 0.15, 0.5, 0.3), (x - s / 2 - 0.5, y + t - 0.15, 0.5, 0.3)]:
            ax.add_patch(Rectangle((px, py), pw, ph, fc=color, ec="none", zorder=z))
    if label:
        txt(ax, x, y, label, fs=fs, weight="bold", color=color, z=z + 1)


def page(ax, x, y, w=2.4, h=3.0, ec=BLUE, fc=WHITE, lw=0.9, z=5, lines=3, struck=False):
    f = 0.6
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2 - f),
                          (x + w / 2 - f, y + h / 2), (x - w / 2, y + h / 2)], closed=True, fc=fc, ec=ec, lw=lw,
                         zorder=z))
    top, bot = y + h / 2 - 0.9, y - h / 2 + 0.6
    for i in range(lines):
        yy = top - i * (top - bot) / max(lines - 1, 1)
        ax.plot([x - w / 2 + 0.4, x + w / 2 - 0.4 - (0.5 if i == lines - 1 else 0)], [yy, yy], color=ec, lw=0.6,
                zorder=z + 1)
    if struck:
        ax.plot([x - w / 2 - 0.3, x + w / 2 + 0.3], [y - h / 2 - 0.3, y + h / 2 + 0.3], color=RED, lw=1.3, zorder=z + 2)


def photo(ax, x, y, w=2.6, h=2.0, ec=BLUE, fc=WHITE, z=5):
    """A stored frame: a small picture with a sun and a hill."""
    rbox(ax, (x - w / 2, y - h / 2), w, h, fc, ec=ec, lw=0.9, r=0.25, z=z)
    ax.add_patch(Circle((x + w * 0.22, y + h * 0.18), 0.22 * h, fc=AMBER, ec="none", zorder=z + 1))
    ax.add_patch(Polygon([(x - w / 2 + 0.2, y - h / 2 + 0.2), (x - w * 0.08, y + h * 0.12), (x + w * 0.12, y - h * 0.08),
                          (x + w * 0.3, y + h * 0.02), (x + w / 2 - 0.2, y - h / 2 + 0.2)], closed=True, fc=ec,
                         ec="none", alpha=0.75, zorder=z + 1))


def stack(ax, x, y, n=3, ec=BLUE, z=5):
    for i in range(n):
        photo(ax, x + 0.7 * i, y + 0.5 * i, ec=ec, z=z + 3 * i)


def check(ax, x, y, s=1.0, color=GREEN, z=8, lw=2.0, sy=None):
    sy = s if sy is None else sy
    ax.plot([x - 0.6 * s, x - 0.12 * s, x + 0.75 * s], [y, y - 0.55 * sy, y + 0.65 * sy], color=color, lw=lw, zorder=z,
            solid_capstyle="round", solid_joinstyle="round")


def cross(ax, x, y, s=0.8, color=RED, z=8, lw=2.0):
    ax.plot([x - s, x + s], [y - s, y + s], color=color, lw=lw, zorder=z, solid_capstyle="round")
    ax.plot([x - s, x + s], [y + s, y - s], color=color, lw=lw, zorder=z, solid_capstyle="round")


def person(ax, x, y, s=1.0, color=SLATE, z=6):
    ax.add_patch(Circle((x, y + 1.6 * s), 0.95 * s, fc=color, ec="none", zorder=z))
    ax.add_patch(Wedge((x, y - 0.2 * s), 1.9 * s, 0, 180, fc=color, ec="none", zorder=z))


def coin(ax, x, y, r=1.2, z=6):
    ax.add_patch(Circle((x, y), r, fc=AMBER, ec=DAMBER, lw=0.8, zorder=z))
    ax.add_patch(Circle((x, y), r * 0.68, fc="none", ec=WHITE, lw=0.8, zorder=z + 1))


def magnifier(ax, x, y, r=1.4, color=PURPLE, z=7):
    ax.add_patch(Circle((x, y), r, fc=WHITE, ec=color, lw=1.6, zorder=z))
    ax.plot([x + 0.7 * r, x + 1.7 * r], [y - 0.7 * r, y - 1.7 * r], color=color, lw=2.4, zorder=z,
            solid_capstyle="round")


def shield(ax, x, y, s=1.0, color=SLATE, z=6):
    ax.add_patch(Polygon([(x - 1.5 * s, y + 1.4 * s), (x, y + 2.0 * s), (x + 1.5 * s, y + 1.4 * s), (x + 1.4 * s, y - 0.4 * s),
                          (x, y - 1.9 * s), (x - 1.4 * s, y - 0.4 * s)], closed=True, fc=color, ec="none", zorder=z))


def loop(ax, x, y, w, h, color, z=4, lw=1.4):
    """A closed flight route drawn as a rounded loop."""
    rbox(ax, (x - w / 2, y - h / 2), w, h, "none", ec=color, lw=lw, r=min(w, h) / 2.2, z=z)


# ----------------------------------------------------------------------------- Fig. 1: the method
# Algorithm numbers as in the manuscript: 1 option families, 2 flight test, 3 price search, 4 independent checks,
# 5 exact count and price, 6 refusal group, 7 acting on a verified plan.
ALG = dict(options=1, test=2, price=3, check=4, exact=5, group=6, act=7)


def framework():
    H = 100
    fig, ax = canvas(H)
    # row 1: what the operator has, and what goes wrong
    panel(ax, 1, 49, 71, 99, "1", "Paid inspection", LBLUE, BLUE)
    for px in (6.5, 12.5, 18.5, 24.5):
        solar(ax, px, 80.8, w=4.4, h=2.3)
    drone(ax, 9.5, 91.0, s=0.85, color=DBLUE)
    drone(ax, 23.0, 91.0, s=0.85, color=DBLUE)
    for cx in (9.5, 23.0):
        ax.plot([cx, 16.2], [89.4, 82.2], color=BLUE, lw=0.8, ls=(0, (2, 1.5)), zorder=3)
    txt(ax, 16.0, 75.3, "every panel needs views from two\ncameras, 20 to 75\u00b0 apart", fs=8, color=DBLUE)
    stack(ax, 33.6, 90.2, n=3, ec=BLUE)
    for k in range(2):
        page(ax, 42.6 + 1.0 * k, 90.6 + 0.6 * k, w=2.6, h=3.2, ec=BLUE, z=5 + 3 * k)
    check(ax, 45.6, 89.0, s=0.9, lw=1.8, z=12)
    txt(ax, 40.5, 85.3, "frames, poses and\npaid products", fs=8, color=DBLUE)
    for k, lab in enumerate(("P0", "P1", "P2")):
        chip(ax, 35.2 + 5.4 * k, 79.6, s=3.0, color=DBLUE, label=lab, fs=8)
    txt(ax, 40.6, 74.6, "processing services", fs=8, color=DBLUE)
    arrow(ax, (49.3, 85), (50.8, 85), color=INK)

    panel(ax, 51, 99, 71, 99, "2", "A service or a camera is revoked", LRED, RED)
    shield(ax, 56.5, 88.2, s=1.15, color=SLATE)
    txt(ax, 56.5, 88.0, "!", fs=9, color=WHITE, weight="bold", z=9)
    chip(ax, 64.5, 88.2, s=3.6, color=DRED, label="P1", fs=8.5)
    ax.add_patch(Circle((67.0, 90.7), 1.25, fc=RED, ec=WHITE, lw=0.8, zorder=9))
    cross(ax, 67.0, 90.7, s=0.55, color=WHITE, lw=1.4, z=10)
    txt(ax, 61.0, 82.9, "the registry revokes\nP1 (or a camera)", fs=8, color=DRED)
    for k in range(3):
        page(ax, 80.5 + 3.4 * k, 89.0, w=2.6, h=3.2, ec=DRED, struck=True)
    txt(ax, 84.0, 82.9, "its products are discarded,\nnew calls are blocked", fs=8, color=DRED)
    solar(ax, 56.5, 76.0, w=4.4, h=2.3, color=DRED, fc=WHITE)
    cross(ax, 57.0, 76.0, s=0.9, lw=2.0)
    txt(ax, 61.0, 76.0, "some panels\nlose a view", fs=8, color=DRED, ha="left")
    person(ax, 79.5, 74.8, s=0.9, color=SLATE)
    txt(ax, 82.3, 76.0, "the operator sets\na flight budget b", fs=8, color=INK, ha="left")

    # row 1 to row 2
    ax.plot([75, 75, 17], [71, 68.75, 68.75], color=INK, lw=1.1, zorder=4, solid_joinstyle="miter")
    arrow(ax, (17, 71), (17, 66.6), color=INK)

    # row 2: REFLY
    panel(ax, 1, 33, 37.5, 66.5, "3", "Legal view pairs", LCYAN, CYAN)
    solar(ax, 17, 49.4, w=5.0, h=2.6, color=DCYAN, fc=WHITE)
    camera(ax, 6.5, 59.6, s=0.9, color=DCYAN)
    drone(ax, 27.5, 59.6, s=0.75, color=CYAN)
    ax.plot([7.3, 16.4], [58.4, 50.8], color=DCYAN, lw=1.0, zorder=3)
    ax.plot([26.7, 17.8], [58.2, 50.8], color=CYAN, lw=1.0, zorder=3, ls=(0, (2.5, 1.5)))
    ax.add_patch(Arc((17.1, 50.8), 7, 7, theta1=50, theta2=136, color=DCYAN, lw=0.8, zorder=3))
    txt(ax, 6.5, 55.4, "stored\nframe", fs=8, color=DCYAN)
    txt(ax, 27.5, 55.4, "new\ntrip", fs=8, color=CYAN)
    txt(ax, 17, 42.0, f"options for each panel (Alg. {ALG['options']}):\nstored frames, new trips, jobs;\n"
        "trusted paid work is kept", fs=8, color=DCYAN)
    arrow(ax, (33.3, 52), (34.8, 52), color=INK)

    panel(ax, 35, 66, 37.5, 66.5, "4", "Count flights first", LGREEN, GREEN)
    rows = [(59.0, "0", "stored images alone"), (52.8, "1", "one trip serves every\nremaining panel"),
            (46.6, "2", f"two trips (Alg. {ALG['test']})"),
            (40.4, "k*", f"any budget: exact\ninteger count (Alg. {ALG['exact']})")]
    for yy, n, lab in rows:
        rbox(ax, (37, yy - 2.6), 27, 5.2, WHITE, r=0.9, z=2)
        badge(ax, 39.6, yy, n, DGREEN, r=1.75, fs=8.5 if n != "k*" else 8.0)
        txt(ax, 42.3, yy, lab, fs=8, ha="left", color=DGREEN)
    arrow(ax, (66.3, 52), (67.8, 52), color=INK)
    txt(ax, 67.0, 54.3, "\u2264 b", fs=8, color=INK)

    panel(ax, 68, 99, 37.5, 66.5, "5", "Price the jobs", LAMBER, AMBER)
    for k in range(3):
        coin(ax, 72.6 + 1.7 * k, 59.0 + 0.7 * k, r=1.25)
    txt(ax, 78.6, 59.6, "cheapest jobs at that\nflight count", fs=8, color=DAMBER, ha="left")
    chip(ax, 75.6, 54.4, s=2.4, color=DAMBER)
    solar(ax, 72.0, 50.2, w=3.4, h=1.8, color=DAMBER, fc=WHITE)
    solar(ax, 79.4, 50.2, w=3.4, h=1.8, color=DAMBER, fc=WHITE)
    ax.plot([75.0, 72.6], [53.1, 51.3], color=DAMBER, lw=0.9, zorder=3)
    ax.plot([76.2, 78.8], [53.1, 51.3], color=DAMBER, lw=0.9, zorder=3)
    txt(ax, 84.4, 52.3, "a shared job\nis paid once", fs=8, color=DAMBER, ha="left")
    txt(ax, 83.5, 45.3, "forced jobs first; groups that\nshare no job are priced apart", fs=8, color=DAMBER)
    txt(ax, 83.5, 40.4, f"lowest price proved by branch and\nbound (Alg. {ALG['price']}) or the program (Alg. {ALG['exact']})",
        fs=8, color=DAMBER)

    # row 2 to the check
    arrow(ax, (50.5, 37.3), (50.5, 34.7), color=INK)
    txt(ax, 51.5, 36.0, "more than b", fs=8, color=INK, ha="left")
    arrow(ax, (83.5, 37.3), (83.5, 34.7), color=INK)
    txt(ax, 84.5, 36.0, "plan", fs=8, color=INK, ha="left")

    rbox(ax, (1, 24.5), 98, 10.0, LPURPLE, r=1.4, z=0)
    badge(ax, 3.8, 29.5, "6", PURPLE)
    txt(ax, 6.4, 29.5, "Check before reporting", fs=9.5, weight="bold", ha="left")
    page(ax, 35.0, 29.5, w=3.4, h=4.4, ec=DPURPLE, lines=3)
    magnifier(ax, 37.0, 28.6, r=1.3, color=PURPLE)
    txt(ax, 42.0, 29.5, "every pair is rebuilt from corner geometry, job prerequisites and\n"
        f"the registry version (Alg. {ALG['check']}); a plan or a refusal is reported\nonly if it holds",
        fs=8, color=DPURPLE, ha="left")
    arrow(ax, (25, 24.3), (25, 22.2), color=INK)
    arrow(ax, (75, 24.3), (75, 22.2), color=INK)

    # row 3: the two outputs
    rbox(ax, (1, 1), 48, 21.0, LORANGE, r=1.4, z=0)
    txt(ax, 25, 19.0, "Refusal with a reason", fs=9.5, weight="bold", color=DORANGE)
    hits = ((0, 1), (2, 4), (3, 0))
    for i in range(4):
        for j in range(6):
            pxx, pyy = 4.5 + j * 2.6, 4.5 + i * 2.9
            hit = (i, j) in hits
            ax.add_patch(Rectangle((pxx - 0.85, pyy - 0.7), 1.7, 1.4, fc=ORANGE if hit else WHITE,
                                   ec=DORANGE if hit else PANEL_EDGE, lw=0.5, zorder=3))
            if hit:
                ax.add_patch(Circle((pxx, pyy), 1.45, fc="none", ec=DORANGE, lw=0.9, zorder=4))
    txt(ax, 21.5, 10.9, "a refusal group: no single\ntrip can help two of these\npanels, so at least 3 flights\n"
        f"are needed (Alg. {ALG['group']})", fs=8, color=DORANGE, ha="left")
    txt(ax, 21.5, 3.6, "or: a panel has no legal pair", fs=8, color=DORANGE, ha="left")

    rbox(ax, (51, 1), 48, 21.0, LGREEN, r=1.4, z=0)
    txt(ax, 75, 19.0, "Verified recovery plan", fs=9.5, weight="bold", color=DGREEN)
    check(ax, 57.0, 14.3, s=1.6, lw=2.8)
    txt(ax, 62.5, 14.3, "fewest new flights first,\nthen the lowest price", fs=8, color=DGREEN, ha="left")
    drone(ax, 56.0, 7.4, s=0.6, color=DGREEN)
    photo(ax, 59.5, 7.4, w=2.4, h=1.8, ec=DGREEN)
    txt(ax, 62.5, 7.9, "which trips to fly, which stored\nframes to process, at what price", fs=8, color=DGREEN,
        ha="left")
    txt(ax, 75, 3.0, "price proved, or given with its bounds at the deadline", fs=8, color=DGREEN, style="italic")
    return finish(fig, "framework")


# ----------------------------------------------------------------------------- chart helpers
METHOD = {"REFLY": BLUE, "Reassign-and-refly": ORANGE, "Trip-aware greedy": PURPLE, "Row scan": CYAN, "MILP": AMBER}
GRID = "#e9edf1"


def title(ax, letter, text, color=BLUE, x=0.0, y=1.05):
    """A lettered badge and a bold title above an axes."""
    ax.annotate(letter, xy=(x, y), xycoords="axes fraction", fontsize=9, color=WHITE, weight="bold", ha="center",
                va="center", bbox=dict(boxstyle="circle,pad=0.28", fc=color, ec="none"), zorder=10,
                annotation_clip=False)
    ax.annotate(text, xy=(x, y), xycoords="axes fraction", xytext=(11, 0), textcoords="offset points", fontsize=9.5,
                weight="bold", ha="left", va="center", color=INK, annotation_clip=False)


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, lw=0.7, zorder=0)
    ax.set_axisbelow(True)


def note(ax, x, y, s, color, fc, ha="left", va="center", fs=8.0, transform=None, weight="normal"):
    """A rounded callout box."""
    assert fs >= MIN_PT
    return ax.text(x, y, s, fontsize=fs, color=color, ha=ha, va=va, weight=weight, zorder=12, linespacing=1.2,
                   transform=transform or ax.transData,
                   bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.5", fc=fc, ec=color, lw=0.7))


def key(fig, items, y=0.015, ncol=None, fs=8.0, x=0.5):
    """A legend in a light rounded box at the foot of the figure."""
    handles = []
    for kind, color, label, *rest in items:
        if kind == "tile":
            handles.append(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.25", fc=color,
                                          ec=rest[0] if rest else "none", lw=0.7, label=label))
        elif kind == "line":
            handles.append(Line2D([], [], color=color, lw=2.0, ls=rest[0] if rest else "-",
                                  marker=rest[1] if len(rest) > 1 else None, ms=5, label=label))
        else:
            handles.append(Line2D([], [], color=color, ls="", marker=kind, ms=rest[1] if len(rest) > 1 else 5.5,
                                  mfc=rest[0] if rest and rest[0] else color, mec=color, mew=1.2, label=label))
    lg = fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(x, y), ncol=ncol or len(items),
                    frameon=True, fontsize=fs, handlelength=1.6, columnspacing=1.4, borderpad=0.55,
                    handletextpad=0.5)
    lg.get_frame().set(facecolor="#f7f8fa", edgecolor=LGREY, linewidth=0.8, boxstyle="round,pad=0.2,rounding_size=0.6")
    return lg


def tile(ax, x, y, w, h, fc, ec="none", lw=0.6, r=0.12, z=2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw,
                                zorder=z))


def overlaps(fig):
    """Pairs of visible labels whose boxes overlap (the figure must have none)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    hidden = set()
    for a in fig.axes:
        for axis in (a.xaxis, a.yaxis):
            lo, hi = sorted(axis.get_view_interval())
            span = (hi - lo) * 1e-6
            for loc, lab in zip(axis.get_majorticklocs(), axis.get_majorticklabels()):
                if not a.axison or not (lo - span <= loc <= hi + span):
                    hidden.add(id(lab))
    texts = [t for t in fig.findobj(matplotlib.text.Text) if t.get_visible() and t.get_text().strip()
             and id(t) not in hidden and t.get_window_extent(r).width > 0]
    boxes = [(t.get_text(), t.get_window_extent(r).shrunk(0.96, 0.9)) for t in texts]
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if boxes[i][1].overlaps(boxes[j][1]):
                bad.append((boxes[i][0], boxes[j][0]))
    return bad


OVERLAPS = {}


def finish(fig, name):
    OVERLAPS[name] = overlaps(fig)
    return render(fig, name)


# ----------------------------------------------------------------------------- Fig. 2: the flight test on farm 4
def flight_test(case, example):
    need = case["need"]
    rows = sorted(need)
    first, second = case["flown"]
    cols = sorted({t for r in rows for t in need[r]["single"]} | {first, second})
    a, b = example["panels"]
    assert not set(need[a]["single"]) & set(need[b]["single"])
    assert all(second in need[r]["single"] for r in rows if first not in need[r]["single"])
    nr, nc = len(rows), len(cols)
    DONE = "#dcf1e6"
    fig = plt.figure(figsize=(WIDTH, 5.2))
    axes = [fig.add_axes([0.115, 0.627, 0.875, 0.292]), fig.add_axes([0.115, 0.163, 0.875, 0.292])]
    for stage, ax in zip(("one", "two"), axes):
        ax.set_xlim(-0.3, nc + 0.1)
        ax.set_ylim(nr + 0.05, -0.35)
        ax.axis("off")
        for y, r in enumerate(rows):
            alone = set(need[r]["single"])
            done = stage == "two" and first in alone
            if stage == "one" and r in (a, b):
                tile(ax, -0.22, y - 0.1, nc + 0.28, 1.0, LORANGE, ec=ORANGE, lw=0.9, r=0.25, z=1)
            for x, t in enumerate(cols):
                if done:
                    fc = DONE
                elif t in alone:
                    fc = BLUE
                else:
                    fc = "#f0f3f6"
                tile(ax, x + 0.06, y + 0.06, 0.82, 0.68, fc, r=0.14, z=3)
            lab_color = DORANGE if (stage == "one" and r in (a, b)) else (DGREEN if done else INK)
            ax.text(-0.45, y + 0.4, f"Panel {r}", ha="right", va="center", fontsize=8.5, color=lab_color,
                    weight="bold" if lab_color != INK else "normal")
            if done:
                check(ax, nc / 2 - 7.5, y + 0.36, s=0.34, sy=-0.42, lw=1.8, z=6)
                ax.text(nc / 2 - 6.8, y + 0.4, f"repaired by trip {first}", ha="left", va="center", fontsize=8,
                        color=DGREEN, zorder=6, bbox=dict(boxstyle="round,pad=0.15", fc=DONE, ec="none"))
        for x, t in enumerate(cols):
            hit = stage == "two" and t in (first, second)
            ax.text(x + 0.47, nr + 0.05, str(t), ha="center", va="top", fontsize=8, rotation=90,
                    color=DBLUE if hit else MUTED, weight="bold" if hit else "normal")
        ax.text(nc / 2, nr + 1.25, "new trip that could be flown", ha="center", va="top", fontsize=8.5, color=INK)
        if stage == "two":
            for k, t in enumerate((first, second)):
                x = cols.index(t)
                tile(ax, x - 0.04, -0.12, 1.02, nr + 0.06, "none", ec=GREEN, lw=1.6, r=0.3, z=5)
                ax.text(x + 0.47, -0.42, ("1st", "2nd")[k], ha="center", va="bottom", fontsize=8, color=DGREEN,
                        weight="bold")
    title(axes[0], "A", f"One flight is not enough: panels {a} and {b} share no trip", color=ORANGE, x=-0.085, y=1.13)
    title(axes[1], "B", f"Two flights are enough: trip {first} first, then trip {second}", color=GREEN, x=-0.085, y=1.2)
    key(fig, [("tile", BLUE, "trip repairs the panel by itself"), ("tile", LORANGE, "the two panels that clash", ORANGE),
              ("tile", DONE, "already repaired"), ("tile", "none", "trips flown", GREEN)], y=0.0)
    return finish(fig, "flight_test")


# ----------------------------------------------------------------------------- Fig. 3: farm 4 plan view
def farm4(case, example):
    from scene import CAMS
    from repair import bits
    sc, paid, plan = case["sc"], case["paid"], case["plan"]
    R = sc["rotation"]
    local = sc["centre"] @ R
    home = np.array([0., local[:, 1].min() - 6.])
    to_local = lambda p: (np.asarray(p) @ R)[:2]
    jobs = [sc["jobs"][j] for j in plan["jobs"]]
    processed = [q["raw"] for q in jobs if q["kind"] != "trip"]
    flown = case["flown"]
    paid_trips = {j for j in bits(paid) if sc["jobs"][j]["kind"] == "trip"}
    colours = {flown[0]: GREEN, flown[1]: BLUE}
    dark = {flown[0]: DGREEN, flown[1]: DBLUE}
    fig = plt.figure(figsize=(WIDTH, 3.55))
    ax = fig.add_axes([0.01, 0.02, 0.66, 0.96])
    ax.set_aspect("equal")
    ax.axis("off")
    x0, x1 = local[:, 0].min() - 3.5, local[:, 0].max() + 4.5
    y0, y1 = home[1] - 3.2, local[:, 1].max() + 3.0
    tile(ax, x0, y0, x1 - x0, y1 - y0, "#f4f7f2", ec="#d5dccf", lw=0.8, r=2.0, z=0)
    for k, (x, y) in enumerate(local[:, :2]):
        hot = k in example["panels"]
        solar(ax, x - 0.2, y, w=1.3, h=1.1, color=DORANGE if hot else "#7e97ab", fc=ORANGE if hot else "#e3ecf4",
              z=2, cols=2, rows=2, lw=0.6)
        if hot:
            ax.text(x + 1.35, y + 0.1, str(k), va="center", ha="left", fontsize=9, color=DORANGE, weight="bold",
                    zorder=8, bbox=dict(boxstyle="round,pad=0.15", fc=WHITE, ec="none"))
    used, unused = [], []
    for t in flown:
        trip = sc["trips"][t]
        shots = [np.asarray(p)[:2] for p, _ in trip["shots"]]
        out = np.vstack([home] + shots)
        ax.plot(out[:, 0], out[:, 1], color=colours[t], lw=1.9, zorder=3, solid_capstyle="round")
        ax.plot([shots[-1][0], home[0]], [shots[-1][1], home[1]], color=colours[t], lw=1.3, ls=(0, (3, 2)), zorder=3)
        mid = (out[0] + out[1]) / 2
        ax.add_patch(FancyArrowPatch(out[0] + 0.45 * (out[1] - out[0]), out[0] + 0.55 * (out[1] - out[0]),
                                     arrowstyle="-|>", mutation_scale=9, color=colours[t], lw=0, zorder=4))
        for s_, p in enumerate(shots):
            raw = next(i for i, r in enumerate(sc["raws"]) if r["kind"] == "new" and r["trip"] == t
                       and r["uid"].endswith(f"/{s_}"))
            (used if raw in processed else unused).append((p, colours[t]))
    for p, c in unused:
        ax.plot(*p, "o", ms=5.0, mfc=WHITE, mec=c, mew=1.3, zorder=5)
    for p, c in used:
        ax.plot(*p, "o", ms=5.6, color=c, mec=WHITE, mew=0.6, zorder=5)
    mission = [to_local(sc["raws"][r]["pos"]) for r in processed
               if sc["raws"][r]["kind"] == "new" and sc["jobs"][sc["raws"][r]["trip"]]["kind"] == "trip"
               and sc["raws"][r]["trip"] in paid_trips]
    historic = [to_local(sc["raws"][r]["pos"]) for r in processed if sc["raws"][r]["kind"] == "hist"]
    for p in mission:
        ax.plot(*p, "D", ms=5.0, color=PURPLE, mec=WHITE, mew=0.6, zorder=5)
    for p in historic:
        ax.plot(*p, "^", ms=6.0, color=AMBER, mec=WHITE, mew=0.6, zorder=5)
    assert len(used) + len(mission) + len(historic) == len(processed)
    assert len(used) + len(unused) == sum(len(sc["trips"][t]["shots"]) for t in flown)
    ax.add_patch(Circle(home, 1.25, fc=INK, ec=WHITE, lw=1.0, zorder=6))
    ax.text(home[0], home[1] - 0.05, "H", ha="center", va="center", fontsize=8, color=WHITE, weight="bold", zorder=7)
    ax.text(home[0] - 1.9, home[1], "home", ha="right", va="center", fontsize=8.5, color=INK, weight="bold")
    # scale bar, 5 m
    sx, sy = x1 - 8.0, y0 + 1.4
    ax.plot([sx, sx + 5], [sy, sy], color=INK, lw=1.6, solid_capstyle="butt")
    ax.text(sx + 2.5, sy + 0.6, "5 m", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xlim(x0 - 0.5, x1 + 0.5)
    ax.set_ylim(y0 - 0.5, y1 + 0.5)

    kx = fig.add_axes([0.685, 0.06, 0.305, 0.88])
    kx.axis("off")
    kx.set_xlim(0, 10)
    kx.set_ylim(0, 20)
    tile(kx, 0, 0, 10, 20, "#f7f8fa", ec=LGREY, lw=0.8, r=0.6, z=0)
    kx.text(0.6, 19.0, "Plan for farm " + str(example["farm"]) + ", " + example["source"] + " revoked", fontsize=8.5,
            weight="bold", va="center")
    rows = []
    for t in flown:
        rows.append(("line", colours[t], f"trip {t}, camera {CAMS[sc['trips'][t]['cam']]}"))
    rows += [("dash", INK, "return to home"), ("o", INK, f"new frame, processed ({len(used)})"),
             ("oo", INK, f"new frame, unused ({len(unused)})"), ("D", PURPLE, f"mission replay ({len(mission)})"),
             ("^", AMBER, f"historic replay ({len(historic)})"), ("panel", ORANGE, "panels that clash")]
    y = 16.6
    for kind, c, lab in rows:
        if kind == "line":
            kx.plot([0.6, 2.0], [y, y], color=c, lw=2.0)
        elif kind == "dash":
            kx.plot([0.6, 2.0], [y, y], color=c, lw=1.3, ls=(0, (3, 2)))
        elif kind == "o":
            kx.plot(1.3, y, "o", ms=5.6, color=c)
        elif kind == "oo":
            kx.plot(1.3, y, "o", ms=5.0, mfc=WHITE, mec=c, mew=1.3)
        elif kind == "panel":
            solar(kx, 1.2, y, w=1.1, h=0.75, color=DORANGE, fc=ORANGE, z=3, cols=2, rows=2, lw=0.6)
        else:
            kx.plot(1.3, y, kind, ms=5.5 if kind == "D" else 6.0, color=c)
        kx.text(2.5, y, lab, fontsize=8, va="center")
        y -= 2.0
    return finish(fig, "farm4"), dict(new_processed=len(used), new_unused=len(unused), mission=len(mission),
                                      historic=len(historic))


# ----------------------------------------------------------------------------- Fig. 4: flights for the same withdrawal
def pairs():
    d = pd.read_csv(C.REPORTS / "06_confirmation" / "flight_pairs.csv")
    d = d[d.cause == "service"]
    order = ["0", "1", "2", "no plan"]
    labels = ["0", "1", "2", "no plan"]
    fig = plt.figure(figsize=(WIDTH, 3.35))
    axes = [fig.add_axes([0.105, 0.19, 0.37, 0.56]), fig.add_axes([0.615, 0.19, 0.37, 0.56])]
    totals, record = [], {}
    for ax, (right, name, letter) in zip(axes, [("c", "Reassign-and-refly", "A"), ("d", "Trip-aware greedy", "B")]):
        m = d[d.right == right].pivot_table(index="refly", columns="rival", values="events", aggfunc="sum",
                                            fill_value=0).reindex(index=order, columns=order, fill_value=0)
        totals.append(int(m.values.sum()))
        better = worse = 0
        for i, r in enumerate(order):
            for j, c in enumerate(order):
                v = int(m.loc[r, c])
                better += v if j > i else 0
                worse += v if j < i else 0
                if i == j:
                    fc, tc = LBLUE, DBLUE
                elif v > 0 and c == "no plan":
                    fc, tc = ORANGE, WHITE
                elif v > 0 and j > i:
                    fc, tc = GREEN, WHITE
                else:
                    fc, tc = "#f0f3f6", GREY
                tile(ax, j + 0.05, 3 - i + 0.05, 0.9, 0.9, fc, r=0.14)
                ax.text(j + 0.5, 3 - i + 0.5, str(v), ha="center", va="center", color=tc, fontsize=9.5,
                        weight="bold" if v else "normal")
        ax.set_xlim(-0.02, 4.02)
        ax.set_ylim(-0.02, 4.02)
        ax.set_aspect("auto")
        ax.set_xticks([j + 0.5 for j in range(4)])
        ax.set_xticklabels(labels, fontsize=8.5, color=INK)
        ax.xaxis.tick_top()
        ax.set_yticks([3 - i + 0.5 for i in range(4)])
        ax.set_yticklabels(labels, fontsize=8.5, color=INK)
        ax.tick_params(length=0, pad=2)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.text(2.0, 4.42, f"{name}, new flights", ha="center", va="bottom", fontsize=8.5, color=METHOD[name],
                weight="bold")
        ax.set_ylabel("REFLY, new flights", fontsize=8.5, color=DBLUE, weight="bold", labelpad=4)
        title(ax, letter, f"REFLY against {name.lower()}", color=METHOD[name], x=-0.22, y=1.33)
        record[name] = dict(better=better, worse=worse, total=int(m.values.sum()))
        verdict = f"REFLY better in {better} of {int(m.values.sum())}" + \
            (", never worse" if worse == 0 else f", worse in {worse}")
        ax.text(2.0, -0.32, verdict, ha="center", va="top", fontsize=8, color=DGREEN, weight="bold")
    assert len(set(totals)) == 1
    key(fig, [("tile", LBLUE, "same outcome"), ("tile", GREEN, "REFLY used fewer flights"),
              ("tile", ORANGE, "only REFLY found a plan")], y=0.0)
    return finish(fig, "pairs"), record


# ----------------------------------------------------------------------------- Fig. 5: the flight budget
def budget():
    b = pd.read_csv(C.REPORTS / "09_sensitivity" / "budget.csv")
    top = int(b["limit"].max())
    both = int(b.set_index("limit").loc[top, "other"])
    at2 = b.set_index("limit").loc[2]
    fig = plt.figure(figsize=(WIDTH, 3.0))
    a1 = fig.add_axes([0.105, 0.27, 0.385, 0.58])
    a2 = fig.add_axes([0.585, 0.27, 0.405, 0.58])
    grid(a1)
    a1.axvspan(1.6, 2.4, color=LGREEN, zorder=0)
    a1.text(2.0, 468, "two-flight\nlimit", ha="center", va="top", fontsize=8, color=DGREEN, weight="bold")
    xs = np.repeat(b["limit"].values, 2)[1:]
    ya = np.repeat(b["a"].values, 2)[:-1]
    yo = np.repeat(b["other"].values, 2)[:-1]
    a1.fill_between(xs, yo, ya, color=BLUE, alpha=0.12, lw=0, zorder=1)
    a1.step(b["limit"], b["a"], where="post", color=BLUE, lw=2.0, zorder=3)
    a1.plot(b["limit"], b["a"], "o", color=BLUE, ms=4.6, mec=WHITE, mew=0.7, zorder=4)
    a1.step(b["limit"], b["other"], where="post", color=ORANGE, lw=2.0, zorder=3)
    a1.plot(b["limit"], b["other"], "s", color=ORANGE, ms=4.2, mec=WHITE, mew=0.7, zorder=4)
    a1.annotate("", xy=(2.0, at2["a"] - 6), xytext=(2.0, at2["other"] + 6),
                arrowprops=dict(arrowstyle="<|-|>", color=INK, lw=0.9, mutation_scale=7), zorder=5)
    note(a1, 2.6, 80, f"{int(at2['a'])} against {int(at2['other'])}:\n"
         f"{int(at2['a'] - at2['other'])} more plans", DBLUE, WHITE)
    a1.text(top, b["a"].iloc[-1] + 14, f"REFLY, {int(b['a'].iloc[-1])}", ha="right", va="bottom", fontsize=8.5,
            color=DBLUE, weight="bold")
    a1.text(top + 0.3, b["other"].iloc[-1] - 14, str(int(b["other"].iloc[-1])), ha="right", va="top", fontsize=8.5,
            color=DORANGE, weight="bold")
    a1.text(top, b.set_index("limit").loc[6, "other"] - 27, "reassign-and-refly", ha="right", va="top", fontsize=8.5,
            color=DORANGE, weight="bold")
    a1.set_xticks(range(top + 1))
    a1.set_ylim(0, 480)
    a1.set_xlim(-0.5, top + 0.5)
    a1.set_xlabel("most new flights allowed")
    a1.set_ylabel(f"withdrawals with a\nverified plan (of {int(b['scheduled'].iloc[0])})")
    title(a1, "A", "Plans found under each budget", color=BLUE, x=-0.16, y=1.13)
    grid(a2)
    v = b["net_on_unlimited_matches"].values
    colours = [BLUE if l == 2 else "#a9c9f2" for l in b["limit"]]
    a2.bar(b["limit"], v, color=colours, width=0.72, zorder=2)
    for x, y in zip(b["limit"], v):
        a2.text(x, y + 4, str(int(y)), ha="center", va="bottom", fontsize=8, color=DBLUE if x == 2 else MUTED,
                weight="bold" if x == 2 else "normal")
    a2.set_xticks(range(top + 1))
    a2.set_ylim(0, max(v) * 1.2)
    a2.set_xlim(-0.6, top + 0.6)
    a2.set_xlabel("most new flights allowed")
    a2.set_ylabel(f"extra plans from REFLY (of the\n{both} both repair without a cap)")
    title(a2, "B", "REFLY's extra plans", color=BLUE, x=-0.16, y=1.13)
    for a in (a1, a2):
        a.tick_params(axis="both", labelsize=8.5)
    key(fig, [("line", BLUE, "REFLY", "-", "o"), ("line", ORANGE, "reassign-and-refly", "-", "s"),
              ("tile", LGREEN, "the two-flight limit used in the planning study")], y=0.0)
    return finish(fig, "budget"), int(b["net_on_unlimited_matches"].sum())


# ----------------------------------------------------------------------------- Fig. 6: larger farms
def scale():
    import scale_study as Z
    from scale_report import LAYOUTS
    limit = Z.LIMIT
    records = pd.read_csv(C.REPORTS / "11_scale" / "records.csv")
    w = pd.read_csv(C.REPORTS / "11_scale" / "withdrawals.csv")
    t = pd.read_csv(C.REPORTS / "13_refusal_groups" / "timed.csv")
    new = t.set_index("uid")[f"answer_s_{limit}s"]
    mask = records.method.isin(("a", "scan")) & ~records.start_failed
    assert set(records.loc[mask, "uid"]) == set(new.index)
    records.loc[mask, f"answer_s_{limit}s"] = records.loc[mask, "uid"].map(new).astype(float)
    df, w = records[~records.start_failed], w[~w.start_failed]
    sizes = sorted(LAYOUTS)
    series = [("binary_free", "MILP, no limit", AMBER, (0, (4, 2)), "D", 1.6),
              ("binary", "MILP, two-flight limit", AMBER, "-", "D", 1.6),
              ("scan", "row scan, two-flight limit", CYAN, "-", "s", 1.6),
              ("a_free", "REFLY, no limit", BLUE, (0, (4, 2)), "o", 1.8),
              ("a", "REFLY, two-flight limit", BLUE, "-", "o", 2.4)]
    fig = plt.figure(figsize=(WIDTH, 3.35))
    ax = fig.add_axes([0.095, 0.31, 0.4, 0.56])
    bx = fig.add_axes([0.6, 0.31, 0.39, 0.56])
    ax.axhspan(0.01, C.P4_SECONDS, color=LGREEN, zorder=0)
    ax.text(sizes[0] * 0.92, 0.014, f"answer within {C.P4_SECONDS} s", ha="left", va="bottom", fontsize=8,
            color=DGREEN, weight="bold")
    ax.axhline(limit, color=MUTED, lw=0.8, ls=(0, (2, 2)), zorder=1)
    ax.text(sizes[0] * 0.92, limit * 1.12, f"{limit} s deadline", ha="left", va="bottom", fontsize=8, color=MUTED)
    med = {}
    for m, label, color, ls, mk, lw in series:
        med[m] = [df[(df.method == m) & (df["size"] == n)][f"answer_s_{limit}s"].fillna(limit).median() for n in sizes]
        ax.plot(sizes, med[m], ls=ls, marker=mk, ms=4.6 if mk != "D" else 4.0, lw=lw, color=color, mec=WHITE,
                mew=0.6, label=label, zorder=3)
    big = sizes[-1]
    note(ax, big * 0.95, 0.06, f"{big:,} panels, two-flight\nlimit: REFLY {med['a'][-1]:.2f} s,\nMILP {med['binary'][-1]:.1f} s",
         DBLUE, WHITE, ha="right", va="bottom")
    ax.set(xscale="log", yscale="log", xticks=sizes, xticklabels=[f"{n:,}" for n in sizes], ylim=(0.01, limit * 3.2),
           xlim=(sizes[0] * 0.8, sizes[-1] * 1.25))
    ax.minorticks_off()
    ax.set_xlabel("panels on the farm")
    ax.set_ylabel("median time to a proved answer (s)")
    grid(ax)
    title(ax, "A", "Time to a proved answer", color=BLUE, x=-0.17, y=1.11)
    shared = w[w.shared]
    mean = {col: [shared[shared["size"].eq(n)][col].mean() for n in sizes] for col in ("need", "refly_need")}
    bx.fill_between(sizes, mean["need"], mean["refly_need"], color=ORANGE, alpha=0.12, lw=0, zorder=1)
    bx.plot(sizes, mean["refly_need"], marker="s", ms=4.4, lw=2.0, ls=(0, (4, 2)), color=ORANGE, mec=WHITE, mew=0.6,
            zorder=3)
    bx.plot(sizes, mean["need"], marker="o", ms=4.6, lw=2.2, ls=(0, (4, 2)), color=BLUE, mec=WHITE, mew=0.6, zorder=3)
    bx.axhline(C.MAX_NEW_FLIGHTS, color=MUTED, lw=0.8, ls=(0, (2, 2)), zorder=1)
    bx.text(sizes[-1] * 1.2, C.MAX_NEW_FLIGHTS + 1.5, "two-flight limit", ha="right", va="bottom", fontsize=8,
            color=MUTED)
    bx.text(sizes[-2] * 0.97, mean["refly_need"][-2] + 3, "reassign-and-refly", ha="right", va="bottom", fontsize=8.5,
            color=DORANGE, weight="bold")
    bx.text(sizes[-1] * 1.2, mean["need"][-1] - 6, "REFLY", ha="right", va="top", fontsize=8.5, color=DBLUE,
            weight="bold")
    note(bx, sizes[0] * 0.95, max(mean["refly_need"]) * 0.82,
         f"{big:,} panels: {mean['need'][-1]:.1f} flights\nagainst {mean['refly_need'][-1]:.1f}", DBLUE, WHITE,
         ha="left", va="center")
    bx.set(xscale="log", xticks=sizes, xticklabels=[f"{n:,}" for n in sizes], ylim=(0, max(mean["refly_need"]) * 1.1),
           xlim=(sizes[0] * 0.8, sizes[-1] * 1.25))
    bx.minorticks_off()
    bx.set_xlabel("panels on the farm")
    bx.set_ylabel("mean new flights per withdrawal")
    grid(bx)
    title(bx, "B", "Flights needed", color=BLUE, x=-0.15, y=1.11)
    for a in (ax, bx):
        a.tick_params(axis="both", labelsize=8.5)
    order = [4, 3, 2, 1, 0]
    key(fig, [("line", series[k][2], series[k][1], series[k][3], series[k][4]) for k in order], y=0.0, ncol=2,
        x=0.29)
    key(fig, [("line", BLUE, "REFLY, no limit", (0, (4, 2)), "o"),
              ("line", ORANGE, "reassign-and-refly, no limit", (0, (4, 2)), "s")], y=0.0, ncol=1, x=0.795)
    record = dict(sizes=sizes, medians={m: [round(float(v), 4) for v in med[m]] for m in med},
                  flights={c: [round(float(v), 3) for v in mean[c]] for c in mean})
    return finish(fig, "scale"), record


# ----------------------------------------------------------------------------- Fig. 7: a refusal group
def groups():
    import scale_study as Z
    import retry_methods as RM
    import refusal_groups as G
    import refusal_report as RR
    from agent import lost_jobs
    from baselines import blocked_for
    from scene import LOSSES
    census = pd.read_csv(C.REPORTS / "13_refusal_groups" / "census.csv")
    x = RR.example(census)
    entry = next(e for e in Z.design() if e["spec"]["farm"] == x.farm)
    sc, paid, _ = Z.scene_for(entry["spec"])
    f = LOSSES.index(x.source)
    loss = lost_jobs(sc, f)
    K, B = paid & ~loss, blocked_for(sc, paid, loss, "a")
    trips = {t["job"] for t in sc["trips"]}
    P = RM.compile_remaining(sc, f, K, B)
    items = dict(G.supports(P, trips, K))
    group = [int(p) for p in x.panels.split()]
    assert G.find_group(list(items.items()), C.MAX_NEW_FLIGHTS + 1) == group and G.check_group(sc, f, K, B, group)
    local = sc["centre"] @ sc["rotation"]
    cols, owner = [], {}
    for k, p in enumerate(group):
        for t in sorted(items[p]):
            assert t not in owner
            owner[t] = k
            cols.append(t)
    label = {p: k + 1 for k, p in enumerate(group)}
    fig = plt.figure(figsize=(WIDTH, 3.9))
    ax = fig.add_axes([0.005, 0.15, 0.4, 0.73])
    bx = fig.add_axes([0.53, 0.15, 0.4, 0.73])
    ax.set_aspect("equal")
    ax.axis("off")
    xs, ys = local[:, 0], local[:, 1]
    x0, x1, y0, y1 = xs.min() - 4, xs.max() + 4, ys.min() - 7, ys.max() + 4
    tile(ax, x0, y0, x1 - x0, y1 - y0, "#f4f7f2", ec="#d5dccf", lw=0.8, r=3.0, z=0)
    for k, (px, py) in enumerate(local[:, :2]):
        if k in label:
            fc, ec, z = ORANGE, DORANGE, 4
        elif k in items:
            fc, ec, z = "#f9d9a0", AMBER, 3
        else:
            fc, ec, z = "#e3ecf4", "#a9bccb", 2
        ax.add_patch(Rectangle((px - 0.7, py - 0.6), 1.4, 1.2, fc=fc, ec=ec, lw=0.35, zorder=z))
    for p, k in label.items():
        ax.add_patch(Circle((local[p, 0], local[p, 1]), 1.9, fc="none", ec=DORANGE, lw=0.9, zorder=5))
        ax.text(local[p, 0] + 2.5, local[p, 1] + 0.1, str(k), fontsize=8, color=DORANGE, weight="bold",
                va="center", ha="left", zorder=6, bbox=dict(boxstyle="round,pad=0.12", fc=WHITE, ec="none", alpha=0.9))
    sx, sy = x1 - 24, y0 + 2.5
    ax.plot([sx, sx + 20], [sy, sy], color=INK, lw=1.6, solid_capstyle="butt")
    ax.text(sx + 10, sy + 0.9, "20 m", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xlim(x0 - 1, x1 + 1)
    ax.set_ylim(y0 - 1, y1 + 1)
    title(ax, "A", f"{int(x['size'])}-panel farm, {x.source} revoked", color=ORANGE, x=0.04, y=1.05)

    n, m = len(group), len(cols)
    bx.set_xlim(-0.5, m + 0.5)
    bx.set_ylim(n + 0.2, -0.3)
    bx.axis("off")
    for k, p in enumerate(group):
        tile(bx, -0.4, k - 0.02, m + 0.8, 0.86, "#f3f5f8" if k % 2 == 0 else WHITE, r=0.3, z=0)
        for t in sorted(items[p]):
            c = cols.index(t)
            bx.add_patch(Rectangle((c + 0.08, k + 0.1), 0.84, 0.62, fc=BLUE, ec="none", zorder=2))
        bx.text(-1.2, k + 0.41, f"panel {p}", ha="right", va="center", fontsize=8, color=INK)
        bx.annotate(f"{k + 1}", xy=(-1.2, k + 0.41), xytext=(-40, 0), textcoords="offset points", ha="right",
                    va="center", fontsize=8, color=DORANGE, weight="bold", annotation_clip=False)
        bx.text(m + 1.3, k + 0.41, str(len(items[p])), ha="left", va="center", fontsize=8, color=DBLUE)
    bx.text(m + 1.3, -0.75, "trips", ha="left", va="bottom", fontsize=8, color=DBLUE, weight="bold")
    bx.text(m / 2, n + 0.35, f"the {m} trips that could help a group panel, one column each", ha="center",
            va="top", fontsize=8.5, color=INK)
    note(bx, 4, n - 1.2, f"no column holds two blue cells:\nno trip helps two of these panels,\nso at least {n} "
         f"flights are needed\n(the exact count is {int(x.kstar)})", DORANGE, LORANGE, ha="left", va="bottom")
    title(bx, "B", f"A refusal group of {n} panels", color=ORANGE, x=-0.2, y=1.05)
    key(fig, [("tile", ORANGE, "panel in the group", DORANGE), ("tile", "#f9d9a0", "other panel that needs a trip", AMBER),
              ("tile", "#e3ecf4", "repaired without flying", "#a9bccb"), ("tile", BLUE, "trip can help the panel")],
        y=0.0)
    record = dict(farm=int(x.farm), size=int(x["size"]), source=x.source, group=group, kstar=int(x.kstar),
                  needing=int(x.needing), trips=m)
    return finish(fig, "groups"), record


# ----------------------------------------------------------------------------- release
REPORTS = C.REPORTS / STAGE
ORDER = ("framework", "flight_test", "farm4", "pairs", "budget", "scale", "groups")
CAPTIONS = {"framework": "Figure 1, the REFLY procedure", "flight_test": "Figure 2, the flight test on farm 4",
            "farm4": "Figure 3, farm 4 plan view", "pairs": "Figure 4, new flights for the same withdrawal",
            "budget": "Figure 5, the flight budget", "scale": "Figure 6, larger farms",
            "groups": "Figure 7, a refusal group"}


def sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_all():
    """Draw every manuscript figure; fail on overlapping labels or lettering under 8 pt."""
    import paper_figures as PF
    style()
    LABELS.clear()
    OVERLAPS.clear()
    case = PF.example_case()
    made, record = {}, {}
    made["framework"] = framework()
    made["flight_test"] = flight_test(case, PF.EXAMPLE)
    made["farm4"], record["farm4"] = farm4(case, PF.EXAMPLE)
    made["pairs"], record["pairs"] = pairs()
    made["budget"], record["budget_net"] = budget()
    made["scale"], record["scale"] = scale()
    made["groups"], record["groups"] = groups()
    bad = {k: v for k, v in OVERLAPS.items() if v}
    assert not bad, bad
    sizes = {name: dict(smallest_pt=round(lo, 2), largest_pt=round(hi, 2)) for name, lo, hi in LABELS}
    assert all(v["smallest_pt"] >= MIN_PT for v in sizes.values()), sizes
    record["lettering"] = dict(font=FONT, printed_width_in=WIDTH, dpi=DPI, sizes=sizes)
    record["manuscript"] = {name: CAPTIONS[name] for name in ORDER}
    return made, record


def publish(made, record):
    from agent import digest, save_text
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in ORDER:
        for ext in ("png", "pdf"):
            path = OUT / f"{name}.{ext}"
            path.write_bytes(made[name][ext])
            files[str(path.relative_to(C.REPO_DIR))] = sha(path)
    save_text(REPORTS / "figures.json", json.dumps(record, indent=1) + "\n")
    files[str((REPORTS / "figures.json").relative_to(C.REPO_DIR))] = sha(REPORTS / "figures.json")
    code = {p: sha(C.SRC / p) for p in ("house_figures.py", "paper_figures.py", "refusal_report.py")}
    body = dict(code=code, files=files)
    body["id"] = digest([body["code"], body["files"]])
    save_text(REPORTS / "checksums.json", json.dumps(body, indent=2) + "\n")
    return verify()


def verify():
    body = json.loads((REPORTS / "checksums.json").read_text())
    for rel, h in body["files"].items():
        assert sha(C.REPO_DIR / rel) == h, rel
    for p, h in body["code"].items():
        assert sha(C.SRC / p) == h, p
    return body


EVIDENCE_MARK = "<!-- figures-15 -->"
OLD_14 = ("the seven manuscript figures were redrawn from the committed releases (05, 06, 09, 11 and 13) with",
          "the seven manuscript figures were redrawn from the frozen planning design (04) and the committed releases "
          "(06, 09, 11 and 13) with")
SECTION = "## Later studies and the current manuscript figures"


def log_and_index(record):
    """Correct the notebook 14 design-log entry, add one for notebook 15, and rewrite the evidence-index section that
    maps the manuscript figures to files."""
    from agent import save_text
    old = C.DESIGN_LOG.read_text()
    text = old.replace(*OLD_14)
    if EVIDENCE_MARK not in text:
        note = f"""## Manuscript figures, second pass

{EVIDENCE_MARK}

[Figure record](../reports/{STAGE}/figures.json): after a review against the earlier figures, Figure 1 shows the paid products that are kept, the camera case and the algorithm numbers of the manuscript (1 option families, 2 flight test, 3 price search, 4 independent checks, 5 exact count and price, 6 refusal group, 7 acting on a plan); Figure 2A has its axis title again; Figure 5 shows the end values 432 and 431 and says that 431 is the count without a cap; Figure 6 has one key per panel and draws the counts without a limit as dashed lines; Figures 3 and 7 say "revoked" as the captions do. No number changed."""
        text = text.rstrip() + "\n\n" + note + "\n"
    if text != old:
        save_text(C.DESIGN_LOG, text)
    final = C.DESIGN_LOG.read_text()
    assert final.count(EVIDENCE_MARK) == 1 and OLD_14[0] not in final
    path = C.REPO_DIR / "docs" / "manuscript_evidence.md"
    doc = path.read_text()
    head = doc.split(SECTION)[0].rstrip()
    lines = [SECTION, "", EVIDENCE_MARK, "",
             "The list above follows the notebook 10 numbering. Notebooks 11 to 15 added these releases:", "",
             "- [Scale study (notebook 11)](../reports/11_scale/summary.md): 60 farms of 128 to 2,048 panels, "
             "timed REFLY, row scan and MILP calls.",
             "- [Paper figures (notebook 12)](../figures/12_paper/figures.json): first versions of the manuscript figures.",
             "- [Refusal groups (notebook 13)](../reports/13_refusal_groups/summary.md): a checkable reason for each "
             "refusal and the re-timed two-flight calls.",
             "- [Figures in the house style (notebook 14)](../reports/14_house/figures.json): first redraw.",
             f"- [Figures, second pass (notebook 15)](../reports/{STAGE}/figures.json): the figures below.", "",
             "The current manuscript uses these files:", ""]
    for k, name in enumerate(ORDER, 1):
        what = CAPTIONS[name].split(", ", 1)[1]
        lines.append(f"- **Figure {k}.** {what[0].upper() + what[1:]}. "
                     f"[PDF](../figures/{STAGE}/{name}.pdf) · [PNG](../figures/{STAGE}/{name}.png)")
    save_text(path, head + "\n\n" + "\n".join(lines) + "\n")
    out = path.read_text()
    assert out.count(EVIDENCE_MARK) == 1 and out.count(SECTION) == 1 and "reports/12_paper" not in out
    import re, os
    for target in re.findall(r"\]\((\.\./[^)]+)\)", out):
        assert os.path.exists(os.path.normpath(path.parent / target)), target
