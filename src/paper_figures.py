"""Manuscript figures rebuilt from the committed evidence at 600 dpi and 6.48 inches wide."""
from io import BytesIO
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.lines import Line2D
import config as C
from scene import LOSSES, CAMS
from repair import RepairIndex, bits, route_frontier
from retry_methods import compile_remaining, search
from agent import lost_jobs
from baselines import blocked_for

STAGE = "12_paper"
OUT = C.FIGURES / STAGE
WIDTH = 6.48
DPI = 600
NAVY, TEAL, RUST, PALE, GREY, SAND, MID = "#12304A", "#0B6E69", "#B5441A", "#DCE8F0", "#EEF2F5", "#F6E6CC", "#5A6B78"
MINT = "#BFE0DC"
STYLE = {"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": MID, "axes.labelcolor": NAVY,
         "xtick.color": MID, "ytick.color": MID, "pdf.fonttype": 42}
EXAMPLE = dict(farm=4, source="P0", panels=(15, 63), trips=(15, 52), cost100=11254)


def render(fig):
    out = {}
    for ext in ("png", "pdf"):
        buf = BytesIO()
        meta = {"Software": "REFLY"} if ext == "png" else {"Creator": "REFLY", "CreationDate": None, "ModDate": None}
        fig.savefig(buf, format=ext, dpi=DPI, facecolor="white", metadata=meta)
        out[ext] = buf.getvalue()
    plt.close(fig)
    return out


# ----------------------------------------------------------------------------- planning farm 4
def example_case():
    """Planning farm 4 after the P0 withdrawal, rebuilt from the frozen planning design."""
    from confirmation_engine import plan_for, scene_for
    order = pd.read_csv(C.P4_ORDER)
    entry = next(e for e in plan_for(order, C.NS_TEST_V3) if e["spec"]["farm"] == EXAMPLE["farm"])
    sc, paid, missing = scene_for(entry["spec"])
    assert not missing
    f = LOSSES.index(EXAMPLE["source"])
    loss = lost_jobs(sc, f)
    K, B = paid & ~loss, blocked_for(sc, paid, loss, "a")
    P = compile_remaining(sc, f, K, B)
    I = RepairIndex(P)
    parts, routes = route_frontier(I, K, B)
    need = {}
    for i, group in zip(I.deficits(K), parts):
        if 0 in group:
            continue
        single = sorted(m.bit_length() - 1 for m in group if m.bit_count() == 1)
        pairs = sorted(tuple(bits(m)) for m in group if m.bit_count() == 2)
        need[int(P["row_key"][i][0])] = dict(single=single, pairs=pairs)
    notes = []
    search(sc, paid, f, "a", lambda kind, value: notes.append((kind, value)))
    plan = [v for k, v in notes if k == "valid"][-1]
    proof = [v for k, v in notes if k == "proof"][-1]
    assert proof["result"] == "optimal" and plan["cost100"] == EXAMPLE["cost100"]
    flown = tuple(j for j in plan["jobs"] if sc["jobs"][j]["kind"] == "trip")
    assert flown == EXAMPLE["trips"]
    return dict(sc=sc, paid=paid, need=need, routes=[tuple(bits(m)) for m in routes], plan=plan, flown=flown)


def flight_test(case):
    """How the test reaches two flights on farm 4: no common trip, then a partner for the first trip."""
    need = case["need"]
    rows = sorted(need)
    first, second = case["flown"]
    cols = sorted({t for r in rows for t in need[r]["single"]} | {first, second})
    pos = {t: k for k, t in enumerate(cols)}
    a, b = EXAMPLE["panels"]
    joint = any(first in p for r in rows for p in need[r]["pairs"] if first not in need[r]["single"])
    with mpl.rc_context(STYLE):
        fig, axes = plt.subplots(2, 1, figsize=(WIDTH, 4.1))
        fig.subplots_adjust(left=0.1, right=0.985, top=0.94, bottom=0.135, hspace=0.6)
        for ax, stage in zip(axes, ("one", "two")):
            for y, r in enumerate(rows):
                alone = set(need[r]["single"])
                partner = {u for p in need[r]["pairs"] if first in p for u in p if u != first}
                done = stage == "two" and first in alone
                for t in cols:
                    x = pos[t]
                    if done:
                        fc = GREY
                    elif t in alone:
                        fc = TEAL
                    elif stage == "two" and t in partner:
                        fc = MINT
                    else:
                        fc = "white"
                    ax.add_patch(Rectangle((x, y), 0.92, 0.84, fc=fc, ec="#C9D3DB", lw=0.4))
                if done:
                    ax.text(len(cols) / 2, y + 0.43, f"repaired by trip {first}", ha="center", va="center",
                            fontsize=6.4, color=MID)
            ax.set_xlim(-0.2, len(cols) + 0.2)
            ax.set_ylim(len(rows) + 0.1, -0.25)
            ax.set_yticks([y + 0.42 for y in range(len(rows))])
            ax.set_yticklabels([f"Panel {r}" for r in rows], fontsize=6.8)
            ax.set_xticks([pos[t] + 0.46 for t in cols])
            ax.set_xticklabels([str(t) for t in cols], fontsize=5.6, rotation=90)
            ax.tick_params(length=0, pad=1.5)
            for s in ax.spines.values():
                s.set_visible(False)
            ax.set_xlabel("New trip that could be flown", fontsize=7, color=NAVY, labelpad=2)
            if stage == "one":
                for lab in ax.get_yticklabels():
                    if int(lab.get_text().split()[1]) in (a, b):
                        lab.set_color(RUST)
                        lab.set_fontweight("bold")
                for r in (a, b):
                    y = rows.index(r)
                    ax.add_patch(Rectangle((-0.12, y - 0.06), len(cols) + 0.04, 0.96, fc="none", ec=RUST, lw=1.0))
                ax.set_title("A   One flight: no trip repairs every row", loc="left", fontsize=8,
                             color=NAVY, fontweight="bold")
            else:
                for t in (first, second):
                    ax.add_patch(Rectangle((pos[t] - 0.06, -0.08), 1.04, len(rows) + 0.06, fc="none", ec=RUST, lw=1.2))
                ax.set_title(f"B   Two flights: trip {first} first, then trip {second}", loc="left", fontsize=8,
                             color=NAVY, fontweight="bold")
        handles = [Rectangle((0, 0), 1, 1, fc=TEAL), Rectangle((0, 0), 1, 1, fc=GREY),
                   Rectangle((0, 0), 1, 1, fc="none", ec=RUST, lw=1.2)]
        names = ["Trip repairs the panel by itself", "Panel already repaired", "Rows and trips named in the text"]
        if joint:
            handles.insert(1, Rectangle((0, 0), 1, 1, fc=MINT))
            names.insert(1, f"Repairs it together with trip {first}")
        fig.legend(handles, names, loc="lower center", ncol=len(names), frameon=False, fontsize=6.6,
                   handlelength=1.2, columnspacing=1.4)
        return render(fig)


def farm_plan(case):
    """Plan view of the two-flight repair on farm 4."""
    sc, paid, plan = case["sc"], case["paid"], case["plan"]
    R = sc["rotation"]
    local = sc["centre"] @ R
    ymin = local[:, 1].min() - 1
    home = np.array([0., ymin - 5.])
    to_local = lambda p: (np.asarray(p) @ R)[:2]
    jobs = [sc["jobs"][j] for j in plan["jobs"]]
    processed = [q["raw"] for q in jobs if q["kind"] != "trip"]
    flown = case["flown"]
    paid_trips = {j for j in bits(paid) if sc["jobs"][j]["kind"] == "trip"}
    colours = {flown[0]: RUST, flown[1]: TEAL}
    with mpl.rc_context(STYLE):
        fig = plt.figure(figsize=(WIDTH, 3.3))
        ax = fig.add_axes([0.085, 0.13, 0.6, 0.84])
        for k, (x, y) in enumerate(local[:, :2]):
            dark = k in EXAMPLE["panels"]
            ax.add_patch(Rectangle((x - 0.5, y - 0.45), 1.0, 0.9, fc=NAVY if dark else PALE,
                                   ec=NAVY if dark else "#7E8F9C", lw=0.6, zorder=2))
            if dark:
                ax.text(x + 0.9, y, str(k), va="center", fontsize=9, color=NAVY, fontweight="bold")
        new_used, new_unused = [], []
        for t in flown:
            trip = sc["trips"][t]
            shots = [np.asarray(p)[:2] for p, _ in trip["shots"]]
            out = np.vstack([home] + shots)
            ax.plot(out[:, 0], out[:, 1], color=colours[t], lw=1.4, zorder=3)
            ax.plot([shots[-1][0], home[0]], [shots[-1][1], home[1]], color=colours[t], lw=1.2, ls="--", zorder=3)
            for s, p in enumerate(shots):
                raw = next(i for i, r in enumerate(sc["raws"]) if r["kind"] == "new" and r["trip"] == t
                           and r["uid"].endswith(f"/{s}"))
                (new_used if raw in processed else new_unused).append((p, colours[t]))
        for p, c in new_unused:
            ax.plot(*p, "o", ms=5.2, mfc="white", mec=c, mew=1.3, zorder=4)
        for p, c in new_used:
            ax.plot(*p, "o", ms=5.6, color=c, zorder=4)
        mission = [to_local(sc["raws"][r]["pos"]) for r in processed
                   if sc["raws"][r]["kind"] == "new" and sc["jobs"][sc["raws"][r]["trip"]]["kind"] == "trip"
                   and sc["raws"][r]["trip"] in paid_trips]
        historic = [to_local(sc["raws"][r]["pos"]) for r in processed if sc["raws"][r]["kind"] == "hist"]
        for p in mission:
            ax.plot(*p, "D", ms=5.4, color=NAVY, zorder=4)
        for p in historic:
            ax.plot(*p, "^", ms=6.0, color=NAVY, zorder=4)
        ax.plot(*home, "*", ms=10, color=NAVY, zorder=5)
        ax.text(home[0] - 1.3, home[1], "Home", ha="right", va="center", fontsize=8, color=NAVY, fontweight="bold")
        ax.set_aspect("equal")
        ax.set_xlabel("Local x (m)")
        ax.set_ylabel("Local y (m)")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        n_new = len(new_used) + len(new_unused)
        assert len(new_used) + len(mission) + len(historic) == len(processed)
        legend = [Line2D([], [], color=colours[t], lw=1.6, label=f"Trip {t}, camera {CAMS[sc['trips'][t]['cam']]}")
                  for t in sorted(flown, reverse=True)]
        legend += [Line2D([], [], color=NAVY, lw=1.2, ls="--", label="Return to home"),
                   Line2D([], [], ls="", marker="o", color=NAVY, ms=5, label=f"New, processed ({len(new_used)})"),
                   Line2D([], [], ls="", marker="o", mfc="white", mec=NAVY, ms=5, label=f"New, unused ({len(new_unused)})"),
                   Line2D([], [], ls="", marker="D", color=NAVY, ms=5, label=f"Mission replay ({len(mission)})"),
                   Line2D([], [], ls="", marker="^", color=NAVY, ms=5.5, label=f"Historic replay ({len(historic)})"),
                   Line2D([], [], ls="", marker="s", color=NAVY, ms=6, label="Panel in conflict")]
        fig.legend(handles=legend, loc="center left", bbox_to_anchor=(0.7, 0.55), frameon=False, fontsize=7.4,
                   labelspacing=0.9)
        assert n_new == sum(len(sc["trips"][t]["shots"]) for t in flown)
        return render(fig), dict(new_processed=len(new_used), new_unused=len(new_unused),
                                 mission=len(mission), historic=len(historic))


# ----------------------------------------------------------------------------- method overview
def framework():
    def box(ax, x, y, w, h, fc, title, body, tc="white", size=7.0):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012",
                                    fc=fc, ec="none", transform=ax.transAxes))
        ax.text(x + 0.012, y + h - 0.03, title, transform=ax.transAxes, color=tc, fontsize=8.2,
                fontweight="bold", va="top")
        ax.text(x + 0.012, y + h - 0.085, body, transform=ax.transAxes, color=tc, fontsize=size,
                va="top", linespacing=1.35)

    def arrow(ax, x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), xycoords="axes fraction",
                    arrowprops=dict(arrowstyle="-|>", color=MID, lw=1.1, mutation_scale=9))

    with mpl.rc_context(STYLE):
        fig = plt.figure(figsize=(WIDTH, 3.6))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")
        for y, lab in [(0.83, "Inputs"), (0.52, "REFLY"), (0.13, "Outputs")]:
            ax.text(0.012, y, lab, transform=ax.transAxes, rotation=90, va="center", ha="center",
                    color=MID, fontsize=7.5, fontweight="bold")
        box(ax, 0.035, 0.73, 0.45, 0.22, PALE, "Paid inspection record",
            "Raw frames, processed products, camera poses,\npaid trips and jobs; two trusted views per panel", NAVY)
        box(ax, 0.52, 0.73, 0.465, 0.22, SAND, "Registry update and flight budget",
            "A processing service is revoked: its products are\ndiscarded and new calls to it are blocked. The\noperator sets the number of new flights allowed", NAVY)
        steps = [
            (0.035, "1  List legal pairs", "Keep trusted raw frames\nand paid work. List view\npairs for every panel:\ntwo cameras, 20 to 75\u00b0\napart", NAVY),
            (0.278, "2  Count flights", "0: stored images only\n1: one trip common to\n    every remaining panel\n2: partner trips (Alg. 1)\nMore: exact count (Alg. 3)", TEAL),
            (0.521, "3  Price search", "Cheapest product per\nframe, forced jobs,\nindependent components,\nbranch and bound; shared\njobs paid once (Alg. 2)", TEAL),
            (0.764, "4  Verify", "Rebuild every pair from\ncorner geometry, job\nprerequisites and the\nregistry version before\nreporting", NAVY),
        ]
        for x, t, b, c in steps:
            box(ax, x, 0.3, 0.221, 0.37, c, t, b)
        for x in (0.256, 0.499, 0.742):
            arrow(ax, x, 0.485, x + 0.022, 0.485)
        arrow(ax, 0.26, 0.73, 0.26, 0.675)
        arrow(ax, 0.75, 0.73, 0.75, 0.675)
        box(ax, 0.035, 0.03, 0.36, 0.22, SAND, "Refusal with a reason",
            "No legal pair for a panel, or more\nflights needed than the budget\nallows, with the proved count", NAVY)
        box(ax, 0.425, 0.03, 0.56, 0.22, "#DDEFEC", "Verified recovery plan",
            "Fewest new flights, then the lowest price. The price is reported\nas proved, or with its bounds if the search reaches the\ndeadline", NAVY)
        arrow(ax, 0.33, 0.3, 0.27, 0.255)
        arrow(ax, 0.875, 0.3, 0.82, 0.255)
        return render(fig)


# ----------------------------------------------------------------------------- planning study results
def pairs():
    d = pd.read_csv(C.REPORTS / "06_confirmation" / "flight_pairs.csv")
    d = d[d.cause == "service"]
    order = ["0", "1", "2", "no plan"]
    labels = ["0", "1", "2", "No plan"]
    with mpl.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.55))
        total = None
        for ax, (right, title) in zip(axes, [("c", "A   Reassign-and-refly"), ("d", "B   Trip-aware greedy")]):
            m = d[d.right == right].pivot_table(index="refly", columns="rival", values="events",
                                                aggfunc="sum", fill_value=0)
            m = m.reindex(index=order, columns=order, fill_value=0)
            total = int(m.values.sum()) if total is None else total
            assert int(m.values.sum()) == total
            for i, r in enumerate(order):
                for j, c in enumerate(order):
                    v = int(m.loc[r, c])
                    if i == j:
                        fc, tc = PALE, NAVY
                    elif v > 0 and c == "no plan":
                        fc, tc = RUST, "white"
                    elif v > 0 and j > i:
                        fc, tc = TEAL, "white"
                    else:
                        fc, tc = GREY, "#8A99A5"
                    ax.add_patch(Rectangle((j, 3 - i), 0.96, 0.92, fc=fc, ec="white"))
                    ax.text(j + 0.48, 3 - i + 0.46, str(v), ha="center", va="center", color=tc,
                            fontsize=9, fontweight="bold" if v else "normal")
            ax.set_xlim(-0.05, 4)
            ax.set_ylim(-0.05, 4.35)
            ax.set_xticks([j + 0.48 for j in range(4)])
            ax.set_xticklabels(labels, fontsize=7.5, color=NAVY, fontweight="bold")
            ax.xaxis.tick_top()
            ax.tick_params(length=0, pad=1)
            ax.set_yticks([3 - i + 0.46 for i in range(4)])
            ax.set_yticklabels(labels, fontsize=7.5, color=NAVY, fontweight="bold")
            for s in ax.spines.values():
                s.set_visible(False)
            ax.set_title(title, color=NAVY, fontsize=9, fontweight="bold", pad=14)
        handles = [Rectangle((0, 0), 1, 1, fc=c) for c in (TEAL, RUST, PALE)]
        fig.legend(handles, ["REFLY used fewer flights", "REFLY alone found a plan", "Same outcome"],
                   loc="lower center", ncol=3, frameon=False, fontsize=7.5, handlelength=1.1)
        fig.subplots_adjust(left=0.1, right=0.99, top=0.84, bottom=0.12, wspace=0.30)
        fig.text(0.008, 0.5, "REFLY new flights", rotation=90, va="center", color=NAVY, fontsize=7.5,
                 fontweight="bold")
        return render(fig), total


def budget():
    b = pd.read_csv(C.REPORTS / "09_sensitivity" / "budget.csv")
    with mpl.rc_context(STYLE):
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(WIDTH, 2.75))
        a1.axvspan(1.65, 2.35, color=PALE, zorder=0)
        a1.step(b["limit"], b["a"], where="post", color=TEAL, lw=1.6)
        a1.plot(b["limit"], b["a"], "o", color=TEAL, ms=4, label="REFLY")
        a1.step(b["limit"], b["other"], where="post", color=RUST, lw=1.6)
        a1.plot(b["limit"], b["other"], "s", color=RUST, ms=3.5, label="Reassign-and-refly")
        top = int(b["limit"].max())
        at2 = b.set_index("limit").loc[2]
        last = b.set_index("limit").loc[top]
        for x, y, c, dy in [(2, at2["a"], TEAL, 14), (2, at2["other"], RUST, -26),
                            (top, last["a"], TEAL, 7), (top, last["other"], RUST, -15)]:
            a1.annotate(str(int(y)), (x, y), xytext=(-14 if x == top else 4, dy), textcoords="offset points",
                        color=c, fontsize=7.5, fontweight="bold")
        a1.set_xticks(range(top + 1))
        a1.set_ylim(0, 470)
        a1.set_xlim(-0.5, top + 0.8)
        a1.set_xlabel("Maximum new flights")
        a1.set_ylabel("Cases (of 432 withdrawals)")
        a1.set_title("A   Cases with a verified plan", loc="left", color=NAVY, fontsize=8.5, fontweight="bold")
        a1.legend(frameon=False, fontsize=7, loc="lower right")
        cols = [NAVY if l == 2 else TEAL for l in b["limit"]]
        a2.bar(b["limit"], b["net_on_unlimited_matches"], color=cols, width=0.75)
        for x, v in zip(b["limit"], b["net_on_unlimited_matches"]):
            a2.text(x, v + 4, str(int(v)), ha="center", fontsize=6.8, color=NAVY,
                    fontweight="bold" if x == 2 else "normal")
        a2.set_xticks(range(top + 1))
        a2.set_ylim(0, 225)
        a2.set_xlabel("Maximum new flights")
        a2.set_ylabel("Cases (431 solved by both without a cap)")
        a2.set_title("B   Extra plans from REFLY", loc="left", color=NAVY, fontsize=8.5, fontweight="bold")
        for a in (a1, a2):
            a.spines["top"].set_visible(False)
            a.spines["right"].set_visible(False)
        fig.subplots_adjust(left=0.08, right=0.99, top=0.88, bottom=0.17, wspace=0.28)
        return render(fig), int(b["net_on_unlimited_matches"].sum())


def build():
    """Write every manuscript figure and return a short record of what each one shows."""
    from agent import save_text
    import json
    import hashlib
    OUT.mkdir(parents=True, exist_ok=True)
    case = example_case()
    made, record = {}, {}
    made["framework"] = framework()
    made["flight_test"] = flight_test(case)
    made["farm4"], record["farm4"] = farm_plan(case)
    made["pairs"], record["pairs_cases"] = pairs()
    made["budget"], record["budget_net"] = budget()
    record["flight_test"] = {str(r): v["single"] for r, v in sorted(case["need"].items())}
    record["two_flight_routes"] = len(case["routes"])
    record["plan_cost100"] = case["plan"]["cost100"]
    files = {}
    for name, data in made.items():
        for ext, blob in data.items():
            path = OUT / f"{name}.{ext}"
            path.write_bytes(blob)
            files[str(path.relative_to(C.REPO_DIR))] = hashlib.sha256(blob).hexdigest()
    record["files"] = files
    save_text(OUT / "figures.json", json.dumps(record, indent=1) + "\n")
    return record
