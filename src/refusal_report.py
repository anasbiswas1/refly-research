"""Tables, figures and release for the refusal groups. The engine records are read-only here."""
import json
from io import BytesIO
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import config as C
import scale_study as Z
import scale_report as R11
import retry_methods as RM
import refusal_groups as G
from agent import digest, save_text, lost_jobs
from baselines import blocked_for
from scene import LOSSES
from refusal_study import STAGE, REPORTS, FIGURES, PROTOCOL, METHODS, LIMIT, READ, BUDGET, SCALE, contract, sha

NAMES = dict(a="REFLY", scan="Row scan")
TEST = C.TESTS / "test_refusal_groups.py"
WIDTH, DPI = 6.48, 600
NAVY, TEAL, RUST, PALE, GREY, SAND, MID = "#12304A", "#0B6E69", "#B5441A", "#DCE8F0", "#EEF2F5", "#F6E6CC", "#5A6B78"
STYLE = {"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": MID, "axes.labelcolor": NAVY,
         "xtick.color": MID, "ytick.color": MID, "pdf.fonttype": 42}
BEYOND, MISSING = "more than two flights", "no legal pair"


# ----------------------------------------------------------------------------- records
def census_frame(planning, blocks):
    rows = []
    for x in planning:
        reason = None
        if x["status"] == "refused":
            reason = MISSING if x["missing"] else BEYOND
        rows.append(dict(study="planning", cause=x["cause"], size=x["size"], farm=x["farm"], source=x["source"],
                         status=x["status"], refusal=reason, kstar=x["kstar"], needing=x["needing"],
                         missing=len(x["missing"]), group=len(x["group"]), checked=x["checked"],
                         panels=" ".join(map(str, x["group"])), compile_s=x["compile_s"],
                         find_ms=1000 * x["find_s"], check_ms=1000 * x["check_s"]))
    w = pd.read_csv(SCALE / "withdrawals.csv").set_index(["farm", "source"])
    for b in blocks:
        s = b["spec"]
        for x in b["census"]:
            old = w.loc[(s["farm"], x["source"])]
            reason = {"two flights insufficient": BEYOND, "empty panel": MISSING}.get(old.a_refusal) \
                if isinstance(old.a_refusal, str) else None
            rows.append(dict(study="scale", cause="service", size=s["size"], farm=s["farm"], source=x["source"],
                             status=old.a_status, refusal=reason,
                             kstar=None if pd.isna(old.need) else int(old.need), needing=x["needing"],
                             missing=len(x["missing"]), group=len(x["group"]), checked=x["checked"],
                             panels=" ".join(map(str, x["group"])), compile_s=x["compile_s"],
                             find_ms=1000 * x["find_s"], check_ms=1000 * x["check_s"]))
    df = pd.DataFrame(rows)
    df["kstar"] = df.kstar.astype("Int64")
    return df


def check_census(df):
    """Counts must match the committed studies, and no group may exceed the proved count."""
    counts = pd.read_csv(C.REPORTS / "05_confirmation" / "method_counts.csv").set_index(["cause", "method"])
    p = df[df.study.eq("planning")]
    for cause in ("service", "camera"):
        g = p[p.cause.eq(cause)]
        assert (g.refusal == BEYOND).sum() == counts.loc[(cause, "a"), "beyond_two"], cause
        assert (g.refusal == MISSING).sum() == counts.loc[(cause, "a"), "impossible"], cause
    s = df[df.study.eq("scale")]
    t2 = pd.read_csv(SCALE / "two_flight.csv")
    assert (s.refusal == BEYOND).sum() == t2["REFLY refusals, more than two flights"].sum()
    issues = []
    for x in df.itertuples():
        if x.group and x.checked is not True:
            issues.append(f"{x.study} farm {x.farm} {x.source}: group of {x.group} failed the raw check")
        if x.missing and x.checked is not True:
            issues.append(f"{x.study} farm {x.farm} {x.source}: missing pair not confirmed")
        if not pd.isna(x.kstar) and x.group > x.kstar:
            issues.append(f"{x.study} farm {x.farm} {x.source}: group {x.group} above the proved count {x.kstar}")
        if x.refusal == MISSING and not x.missing:
            issues.append(f"{x.study} farm {x.farm} {x.source}: refusal for a missing pair without one")
    return issues


def census_table(df):
    out = []
    keys = [("planning", "service"), ("planning", "camera")] + [("scale", n) for n in sorted(Z.LAYOUTS)]
    for study, part in keys:
        g = df[df.study.eq(study) & (df.cause.eq(part) if study == "planning" else df["size"].eq(part))]
        ref = g[g.refusal.eq(BEYOND)]
        grouped = ref[(ref.group > BUDGET) & ref.checked.eq(True)]
        known = ref[ref.kstar.notna()]
        miss = g[g.refusal.eq(MISSING)]
        ms = g.find_ms + g.check_ms
        out.append({"study": study, "withdrawals": part if study == "planning" else f"{part} panels",
                    "cases": len(g),
                    "refusals, more than two flights": len(ref),
                    "with a confirmed group of three or more": len(grouped),
                    "full check needed": len(ref) - len(grouped),
                    "refusals, no legal pair": len(miss),
                    "missing pair confirmed": int(miss.checked.eq(True).sum()),
                    "median group on refusals": float(ref.group.median()) if len(ref) else np.nan,
                    "group equals the proved count": int((known.group == known.kstar).sum()) if len(known) else np.nan,
                    "refusals with a proved count": len(known),
                    "group flights / proved flights": float(known.group.sum() / known.kstar.sum()) if len(known) else np.nan,
                    "median ms to find and check": float(ms.median()),
                    "max ms to find and check": float(ms.max())})
    return pd.DataFrame(out)


def timed_frame(blocks):
    old = pd.read_csv(SCALE / "records.csv").set_index("uid")
    rows = []
    for b in blocks:
        s = b["spec"]
        for r in b["timed"]:
            cert = next((x["value"] for x in r["trace"] if x["kind"] == "certificate"), None)
            plain = dict(r, trace=[x for x in r["trace"] if x["kind"] != "certificate"])
            out = Z.outcome(plain)
            x = dict(farm=s["farm"], size=s["size"], source=r["source"], method=r["method"], uid=r["uid"],
                     elapsed_s=r["elapsed"], timeout=r["timeout"], error=bool(r.get("error")),
                     answer=None if out is None else str(out),
                     certificate=None if cert is None else cert["kind"],
                     group=None if cert is None or cert["kind"] != "group" else len(cert["panels"]))
            for d in READ:
                for k, v in R11.snapshot(r, d).items():
                    x[f"{k}_{d}s"] = v
            o = old.loc[r["uid"]]
            for d in READ:
                x[f"old_status_{d}s"] = o[f"status_{d}s"]
                x[f"old_answer_s_{d}s"] = None if pd.isna(o[f"answer_s_{d}s"]) else float(o[f"answer_s_{d}s"])
            rows.append(x)
    return pd.DataFrame(rows)


def timing_table(t):
    out = []
    for size, g in t.groupby("size"):
        x = dict(panels=size, withdrawals=g.groupby(["farm", "source"]).ngroups)
        for m in METHODS:
            h = g[g.method.eq(m)]
            n = NAMES[m]
            for d in READ:
                x[f"{n} answered in {d} s"] = int(h[f"answer_s_{d}s"].notna().sum())
                x[f"{n} answered in {d} s before"] = int(h[f"old_answer_s_{d}s"].notna().sum())
            x[f"{n} median s"] = float(h[f"answer_s_{LIMIT}s"].fillna(LIMIT).median())
            x[f"{n} median s before"] = float(h[f"old_answer_s_{LIMIT}s"].fillna(LIMIT).median())
            x[f"{n} max s"] = float(h[f"answer_s_{LIMIT}s"].fillna(LIMIT).max())
            x[f"{n} max s before"] = float(h[f"old_answer_s_{LIMIT}s"].fillna(LIMIT).max())
            x[f"{n} refusals checked by a group"] = int(h.certificate.eq("group").sum())
            x[f"{n} refusals with the full check"] = int(h.certificate.eq("full check").sum())
            x[f"{n} refusals with a missing pair"] = int(h.certificate.eq("no legal pair").sum())
        out.append(x)
    return pd.DataFrame(out)


def summarize(planning, blocks):
    df = census_frame(planning, blocks)
    issues = check_census(df) + [text for b in blocks for text in b["issues"]]
    t = timed_frame(blocks)
    return dict(census=df, census_table=census_table(df), timed=t, timing=timing_table(t),
                issues=pd.DataFrame({"issue": issues}))


# ----------------------------------------------------------------------------- figures
def render(fig):
    out = {}
    for ext in ("png", "pdf"):
        buf = BytesIO()
        meta = {"Software": "REFLY"} if ext == "png" else {"Creator": "REFLY", "CreationDate": None, "ModDate": None}
        fig.savefig(buf, format=ext, dpi=DPI, facecolor="white", metadata=meta)
        out[ext] = buf.getvalue()
    plt.close(fig)
    return out


def example(df):
    """A scale refusal whose group equals the proved count; the largest such count on 512-panel farms."""
    c = df[df.study.eq("scale") & df.refusal.eq(BEYOND) & df.checked.eq(True) & (df.group == df.kstar)]
    for size in (512, 1024, 256, 2048, 128):
        g = c[c["size"].eq(size)]
        if len(g):
            return g.sort_values(["kstar", "farm", "source"], ascending=[False, True, True]).iloc[0]
    raise AssertionError("No refusal group equals its proved count.")


def group_figure(df):
    x = example(df)
    entry = next(e for e in Z.design() if e["spec"]["farm"] == x.farm)
    sc, paid, _ = Z.scene_for(entry["spec"])
    f = LOSSES.index(x.source)
    loss = lost_jobs(sc, f)
    K, B = paid & ~loss, blocked_for(sc, paid, loss, "a")
    trips = {t["job"] for t in sc["trips"]}
    P = RM.compile_remaining(sc, f, K, B)
    items = dict(G.supports(P, trips, K))
    group = [int(p) for p in x.panels.split()]
    assert G.find_group(list(items.items()), BUDGET + 1) == group and G.check_group(sc, f, K, B, group)
    local = sc["centre"] @ sc["rotation"]
    cols, owner = [], {}
    for k, p in enumerate(group):
        for t in sorted(items[p]):
            assert t not in owner
            owner[t] = k
            cols.append(t)
    label = {p: k + 1 for k, p in enumerate(group)}
    with mpl.rc_context(STYLE):
        fig = plt.figure(figsize=(WIDTH, 3.55))
        ax = fig.add_axes([0.088, 0.15, 0.3, 0.76])
        bx = fig.add_axes([0.478, 0.15, 0.507, 0.76])
        for k, (px, py) in enumerate(local[:, :2]):
            if k in label:
                fc, ec = NAVY, NAVY
            elif k in items:
                fc, ec = SAND, "#C9A56A"
            else:
                fc, ec = PALE, "#9AAAB6"
            ax.add_patch(Rectangle((px - 0.5, py - 0.5), 1.0, 1.0, fc=fc, ec=ec, lw=0.25, zorder=2))
        for p, k in label.items():
            ax.text(local[p, 0] + 1.6, local[p, 1], str(k), fontsize=5.6, color=RUST, fontweight="bold",
                    va="center", zorder=3)
        ax.set_aspect("equal")
        ax.autoscale_view()
        ax.set_xlabel("Local x (m)")
        ax.set_ylabel("Local y (m)")
        ax.tick_params(labelsize=6.5)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.set_title(f"A   {int(x['size'])}-panel farm, {x.source} revoked", loc="left", fontsize=8,
                     color=NAVY, fontweight="bold")
        for k, p in enumerate(group):
            for t in sorted(items[p]):
                bx.add_patch(Rectangle((cols.index(t), k), 0.9, 0.82, fc=TEAL, ec="none"))
        bx.set_xlim(-0.5, len(cols) + 0.4)
        bx.set_ylim(len(group) + 0.1, -0.2)
        bx.set_yticks([k + 0.41 for k in range(len(group))])
        bx.set_yticklabels([f"{k + 1}  Panel {p}" for k, p in enumerate(group)], fontsize=6.2)
        bx.set_xticks([])
        bx.set_xlabel(f"New trips that could help these panels ({len(cols)}, one column each)", fontsize=7,
                      color=NAVY)
        for s in bx.spines.values():
            s.set_visible(False)
        bx.tick_params(length=0, pad=1.5)
        bx.set_title(f"B   No trip helps two of them: at least {len(group)} flights", loc="left",
                     fontsize=8, color=NAVY, fontweight="bold")
        handles = [Rectangle((0, 0), 1, 1, fc=NAVY), Rectangle((0, 0), 1, 1, fc=SAND, ec="#C9A56A", lw=0.5),
                   Rectangle((0, 0), 1, 1, fc=PALE, ec="#9AAAB6", lw=0.5), Rectangle((0, 0), 1, 1, fc=TEAL)]
        names = ["Panel in the group", "Other panel that needs a new trip", "Panel repaired without flying",
                 "Trip can help the panel"]
        fig.legend(handles, names, loc="lower center", ncol=4, frameon=False, fontsize=6.6, handlelength=1.1,
                   columnspacing=1.2)
        record = dict(farm=int(x.farm), size=int(x["size"]), source=x.source, group=group, kstar=int(x.kstar),
                      needing=int(x.needing), trips=len(cols))
        return render(fig), record


def framework():
    """Figure 1 of the manuscript with the refusal group named in the refusal box."""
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
        fig = plt.figure(figsize=(WIDTH, 3.75))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")
        for y, lab in [(0.84, "Inputs"), (0.53, "REFLY"), (0.13, "Outputs")]:
            ax.text(0.012, y, lab, transform=ax.transAxes, rotation=90, va="center", ha="center",
                    color=MID, fontsize=7.5, fontweight="bold")
        box(ax, 0.035, 0.745, 0.45, 0.215, PALE, "Paid inspection record",
            "Raw frames, processed products, camera poses,\npaid trips and jobs; two trusted views per panel", NAVY)
        box(ax, 0.52, 0.745, 0.465, 0.215, SAND, "Registry update and flight budget",
            "A processing service is revoked: its products are\ndiscarded and new calls to it are blocked. The\noperator sets the number of new flights allowed", NAVY)
        steps = [
            (0.035, "1  List legal pairs", "Keep trusted raw frames\nand paid work. List view\npairs for every panel:\ntwo cameras, 20 to 75\u00b0\napart", NAVY),
            (0.278, "2  Count flights", "0: stored images only\n1: one trip common to\n    every remaining panel\n2: partner trips (Alg. 1)\nMore: exact count (Alg. 3)", TEAL),
            (0.521, "3  Price search", "Cheapest product per\nframe, forced jobs,\nindependent components,\nbranch and bound; shared\njobs paid once (Alg. 2)", TEAL),
            (0.764, "4  Verify", "Rebuild every pair from\ncorner geometry, job\nprerequisites and the\nregistry version before\nreporting", NAVY),
        ]
        for x, t, b, c in steps:
            box(ax, x, 0.33, 0.221, 0.36, c, t, b)
        for x in (0.256, 0.499, 0.742):
            arrow(ax, x, 0.51, x + 0.022, 0.51)
        arrow(ax, 0.26, 0.745, 0.26, 0.695)
        arrow(ax, 0.75, 0.745, 0.75, 0.695)
        box(ax, 0.035, 0.025, 0.39, 0.265, SAND, "Refusal with a reason",
            "No legal pair for a panel; or more flights\nthan the budget allows, shown by a group of\npanels that no single trip can help together", NAVY)
        box(ax, 0.455, 0.025, 0.53, 0.265, "#DDEFEC", "Verified recovery plan",
            "Fewest new flights, then the lowest price. The price is\nreported as proved, or with its bounds if the search\nreaches the deadline", NAVY)
        arrow(ax, 0.33, 0.33, 0.27, 0.295)
        arrow(ax, 0.875, 0.33, 0.82, 0.295)
        return render(fig)


def scale_chart(t):
    """The notebook 11 scale figure with REFLY and the row scan timed with the refusal groups."""
    records = pd.read_csv(SCALE / "records.csv")
    w = pd.read_csv(SCALE / "withdrawals.csv")
    new = t.set_index("uid")[f"answer_s_{LIMIT}s"]
    mask = records.method.isin(METHODS) & ~records.start_failed
    assert set(records.loc[mask, "uid"]) == set(new.index)
    records.loc[mask, f"answer_s_{LIMIT}s"] = records.loc[mask, "uid"].map(new).astype(float)
    figures = R11.chart(dict(records=records, withdrawals=w))
    return {"png": figures["scale.png"], "pdf": figures["scale.pdf"]}


def figures(tables):
    made, record = {}, {}
    made["groups"], record["groups"] = group_figure(tables["census"])
    made["framework"] = framework()
    made["scale"] = scale_chart(tables["timed"])
    out = {f"{name}.{ext}": blob for name, data in made.items() for ext, blob in data.items()}
    return out, record


# ----------------------------------------------------------------------------- release
def markdown(df):
    return R11.markdown(df)


def readable(manifest, tables, record):
    ct, tt = tables["census_table"], tables["timing"].set_index("panels")
    sc = ct[ct.study.eq("scale")]
    pl = ct[ct.study.eq("planning")]
    big = max(Z.LAYOUTS)
    g = record["groups"]
    c = tables["census"]
    ref = c[c.study.eq("scale") & c.refusal.eq(BEYOND) & c.kstar.notna()]
    share = float(ref.group.sum() / ref.kstar.sum())
    lines = [f"# Refusal groups ({STAGE})", "",
             f"Engine contract `{manifest['key']}`. Census of {len(tables['census']):,} withdrawals "
             f"({int(pl.cases.sum()):,} planning, {int(sc.cases.sum())} scale) and {len(tables['timed'])} timed "
             f"two-flight calls on the scale farms, {LIMIT} seconds per call. Issues found: {len(tables['issues'])}.", "",
             "## Census", "", markdown(ct), "",
             "## Timed calls under the two-flight limit", "", markdown(tables["timing"]), "",
             "## Main numbers", "",
             f"A confirmed group of three or more panels was found for {int(sc['with a confirmed group of three or more'].sum())} "
             f"of the {int(sc['refusals, more than two flights'].sum())} scale refusals and for "
             f"{int(pl['with a confirmed group of three or more'].sum())} of the "
             f"{int(pl['refusals, more than two flights'].sum())} planning refusals. "
             f"On the scale refusals the groups add up to {share:.3f} of the proved flights. "
             f"At {big} panels REFLY now answered "
             f"{tt.loc[big, f'REFLY answered in 2 s']} of {tt.loc[big, 'withdrawals']} withdrawals within two seconds "
             f"({tt.loc[big, f'REFLY answered in 2 s before']} before), with a median of "
             f"{tt.loc[big, 'REFLY median s']:.2f} s ({tt.loc[big, 'REFLY median s before']:.2f} s before).", "",
             f"Example figure: scale farm {g['farm']} ({g['size']} panels) after {g['source']} loss, "
             f"a group of {len(g['group'])} panels and a proved count of {g['kstar']}.", ""]
    return "\n".join(lines)


def source_hashes():
    return {str(p.relative_to(C.REPO_DIR)): sha(p) for p in (Path(__file__), TEST, PROTOCOL)}


def write_once(path, text):
    if path.exists():
        assert path.read_text() == text, f"Different existing file at {path}"
    else:
        save_text(path, text)


def verify(manifest):
    idx = json.loads((REPORTS / "checksums.json").read_text())
    assert idx["key"] == manifest["key"] and idx["analysis"] == source_hashes()
    assert idx["id"] == digest([idx["key"], idx["analysis"], idx["files"]])
    assert json.loads((REPORTS / "manifest.json").read_text()) == json.loads(json.dumps(manifest))
    for rel, h in idx["files"].items():
        assert sha(C.REPO_DIR / rel) == h, rel
    return idx


def publish(manifest, tables, figs, record):
    assert manifest == contract()
    assert tables["issues"].empty, tables["issues"]
    texts = {REPORTS / "manifest.json": json.dumps(manifest, indent=1) + "\n",
             REPORTS / "summary.md": readable(manifest, tables, record) + "\n",
             REPORTS / "figures.json": json.dumps(record, indent=1) + "\n"}
    for name in ("census", "census_table", "timed", "timing", "issues"):
        texts[REPORTS / (name + ".csv")] = tables[name].to_csv(index=False, lineterminator="\n", float_format="%.12g")
    for path, text in texts.items():
        write_once(path, text)
    for name, data in figs.items():
        path = FIGURES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    files = {str(p.relative_to(C.REPO_DIR)): sha(p) for p in sorted(texts) + [FIGURES / n for n in sorted(figs)]}
    body = dict(key=manifest["key"], analysis=source_hashes(), files=files)
    body["id"] = digest([body["key"], body["analysis"], body["files"]])
    save_text(REPORTS / "checksums.json", json.dumps(body, indent=2) + "\n")
    return verify(manifest)


def log_results(manifest, tables):
    marker = "<!-- groups-" + manifest["key"] + " -->"
    old = C.DESIGN_LOG.read_text()
    if marker not in old:
        ct, tt = tables["census_table"], tables["timing"].set_index("panels")
        sc, pl = ct[ct.study.eq("scale")], ct[ct.study.eq("planning")]
        big = max(Z.LAYOUTS)
        note = f"""## Refusal groups

{marker}

[Refusal-group results](../reports/13_refusal_groups/summary.md): a group of panels whose trip supports share no trip proves that at least that many new flights are needed, and its check rebuilds only those panels' pairs from raw frames. A confirmed group of three or more was found for {int(sc['with a confirmed group of three or more'].sum())} of {int(sc['refusals, more than two flights'].sum())} scale refusals and {int(pl['with a confirmed group of three or more'].sum())} of {int(pl['refusals, more than two flights'].sum())} planning refusals; the rest use the full check. Under the two-flight limit at {big} panels, REFLY answered {tt.loc[big, 'REFLY answered in 2 s']} withdrawals within two seconds ({tt.loc[big, 'REFLY answered in 2 s before']} with the full check), median {tt.loc[big, 'REFLY median s']:.2f} s.
"""
        save_text(C.DESIGN_LOG, old.rstrip() + "\n\n" + note)
    assert C.DESIGN_LOG.read_text().count(marker) == 1
