"""Tables, figure and release for the scale study. The engine records are read-only here."""
import json
from io import BytesIO
from pathlib import Path
import numpy as np
import pandas as pd
import config as C
from agent import digest, save_text
from scale_study import (STAGE, REPORTS, FIGURES, PROTOCOL, LAYOUTS, METHODS, CAPPED, LIMIT, READ,
                         contract, sha, outcome)

NAMES = dict(a="REFLY", scan="Row scan", binary="MILP", a_free="REFLY", c_free="Reassign-and-refly",
             d_free="Trip-aware greedy", binary_free="MILP")
TEST = C.TESTS / "test_scale.py"


def snapshot(row, deadline):
    seq = [x for x in row["trace"] if x["t"] <= deadline]
    kinds = lambda k: [x for x in seq if x["kind"] == k]
    valid, minimum, proof, opened = kinds("valid"), kinds("minimum"), kinds("proof"), kinds("open")
    done = not row["start_failed"] and not row["timeout"] and row["elapsed"] <= deadline
    cert = proof[-1]["value"] if proof else None
    if row["start_failed"]:
        status = "start failure"
    elif cert:
        status = cert["result"]
    elif valid:
        status = "verified"
    elif opened or not done:
        status = "open"
    else:
        status = "no plan"
    last = valid[-1]["value"] if valid else {}
    return dict(status=status, flights=last.get("flights"), cost100=last.get("cost100"),
                minimum=minimum[0]["value"] if minimum else None,
                answer_s=proof[-1]["t"] if proof else None,
                plan_s=valid[0]["t"] if valid else None,
                minimum_s=minimum[0]["t"] if minimum else None)


def records(blocks):
    rows = []
    for b in blocks:
        s = b["spec"]
        for r in b["rows"]:
            x = dict(farm=s["farm"], stratum=s["stratum"], rep=s["rep"], size=s["size"],
                     retention=s["retention"], assignment=s["assignment"], source=r["source"],
                     method=r["method"], arm="two-flight limit" if r["method"] in CAPPED else "no limit",
                     position=r["position"], uid=r["uid"], start_failed=r["start_failed"], error=bool(r.get("error")),
                     elapsed_s=r["elapsed"], timeout=r["timeout"], setup_s=b["setup_s"],
                     raws=b["scene"]["raws"], trips=b["scene"]["trips"], jobs=b["scene"]["jobs"])
            out = outcome(r)
            x["refusal"] = out[1] if out and out[0] == "refused" else None
            for d in READ:
                for k, v in snapshot(r, d).items():
                    x[f"{k}_{d}s"] = v
            rows.append(x)
    df = pd.DataFrame(rows)
    assert len(df) == len(df.uid.unique())
    return df


def withdrawals(df):
    """One row per farm and service, with every method side by side at the long limit."""
    L = f"_{LIMIT}s"
    out = []
    for (farm, source), g in df.groupby(["farm", "source"], sort=True):
        g = g.set_index("method")
        head = g.iloc[0]
        x = dict(farm=farm, size=head["size"], retention=head.retention, assignment=head.assignment,
                 source=source, start_failed=bool(head.start_failed))
        for m in METHODS:
            r = g.loc[m]
            x[m + "_status"] = r["status" + L]
            x[m + "_flights"] = r["flights" + L]
            x[m + "_cost100"] = r["cost100" + L]
            x[m + "_minimum"] = r["minimum" + L]
            x[m + "_answer_s"] = r["answer_s" + L]
            x[m + "_refusal"] = r.refusal
        out.append(x)
    w = pd.DataFrame(out)
    # The proved uncapped flight count is the reference for every flight comparison.
    # The count stage finishes before the price stage, so a count can be proved while the price is open.
    w["need"] = w.a_free_minimum.astype(float)
    w["refly_need"] = w.c_free_minimum.astype(float)
    w["shared"] = w.need.notna() & w.refly_need.notna()
    w["saved"] = np.where(w.shared, w.refly_need - w.need, np.nan)
    w["greedy_extra"] = np.where(w.need.notna() & w.d_free_flights.notna(), w.d_free_flights - w.need, np.nan)
    w["milp_extra"] = np.where(w.need.notna() & w.binary_free_flights.notna(), w.binary_free_flights - w.need, np.nan)
    return w


def capped_table(df):
    out = []
    for size, g in df[df.arm.eq("two-flight limit")].groupby("size"):
        x = dict(panels=size, withdrawals=g.groupby(["farm", "source"]).ngroups,
                 **{"failed starts": g[g.start_failed].groupby(["farm", "source"]).ngroups})
        g = g[~g.start_failed]
        for m in CAPPED:
            h = g[g.method.eq(m)]
            n = f"{NAMES[m]}"
            answered2 = h["answer_s_2s"].notna()
            answered = h[f"answer_s_{LIMIT}s"].notna()
            x[n + " answered in 2 s"] = int(answered2.sum())
            x[n + f" answered in {LIMIT} s"] = int(answered.sum())
            x[n + " median s"] = float(h[f"answer_s_{LIMIT}s"].fillna(LIMIT).median())
            x[n + " max s"] = float(h[f"answer_s_{LIMIT}s"].fillna(LIMIT).max())
            if m == "a":
                st = h[f"status_{LIMIT}s"]
                x["REFLY plans"] = int(st.eq("optimal").sum())
                x["REFLY refusals, more than two flights"] = int(h.refusal.eq("two flights insufficient").sum())
                x["REFLY refusals, no legal pair"] = int(h.refusal.eq("empty panel").sum())
        out.append(x)
    return pd.DataFrame(out)


def free_table(df, w):
    out = []
    for size, g in df[df.arm.eq("no limit")].groupby("size"):
        ws = w[w["size"].eq(size)]
        x = dict(panels=size, withdrawals=len(ws), **{"failed starts": int(ws.start_failed.sum())})
        g, ws = g[~g.start_failed], ws[~ws.start_failed]
        a = g[g.method.eq("a_free")]
        x["REFLY flight minimum in 2 s"] = int(a["minimum_2s"].notna().sum())
        x[f"REFLY flight minimum in {LIMIT} s"] = int(a[f"minimum_{LIMIT}s"].notna().sum())
        x["REFLY proved in 2 s"] = int(a["answer_s_2s"].notna().sum())
        x[f"REFLY proved in {LIMIT} s"] = int(a[f"status_{LIMIT}s"].eq("optimal").sum())
        x["REFLY price open"] = int((a[f"minimum_{LIMIT}s"].notna() & ~a[f"status_{LIMIT}s"].eq("optimal")).sum())
        x["REFLY refusals, no legal pair"] = int(a.refusal.eq("empty panel").sum())
        x["REFLY median s"] = float(a[f"answer_s_{LIMIT}s"].fillna(LIMIT).median())
        x["REFLY max s"] = float(a[f"answer_s_{LIMIT}s"].fillna(LIMIT).max())
        x["REFLY median s to the flight minimum"] = float(a[f"minimum_s_{LIMIT}s"].fillna(LIMIT).median())
        need = ws.need.dropna()
        x["mean flights needed"] = float(need.mean()) if len(need) else np.nan
        x["min flights needed"] = float(need.min()) if len(need) else np.nan
        x["max flights needed"] = float(need.max()) if len(need) else np.nan
        x["within two flights"] = int((need <= C.MAX_NEW_FLIGHTS).sum())
        x["flights needed per 100 panels"] = float(need.mean() * 100 / size) if len(need) else np.nan
        c = ws.refly_need.dropna()
        x["reassign-and-refly with a count"] = len(c)
        x["reassign-and-refly no legal pair"] = int(ws.c_free_refusal.eq("empty panel").sum())
        x["reassign-and-refly mean flights"] = float(c.mean()) if len(c) else np.nan
        sh = ws[ws.shared]
        x["shared"] = len(sh)
        x["flights saved"] = float(sh.saved.sum())
        x["mean flights saved"] = float(sh.saved.mean()) if len(sh) else np.nan
        ge = ws.greedy_extra.dropna()
        x["greedy plans"] = len(ge)
        x[f"greedy without a plan in {LIMIT} s"] = int(ws.d_free_flights.isna().sum())
        x["greedy more flights"] = int((ge > 0).sum())
        x["greedy extra flights"] = float(ge.sum())
        b = g[g.method.eq("binary_free")]
        x[f"MILP proved in {LIMIT} s"] = int(b[f"status_{LIMIT}s"].eq("optimal").sum())
        x[f"MILP plan in {LIMIT} s"] = int(b[f"flights_{LIMIT}s"].notna().sum())
        me = ws.milp_extra.dropna()
        x["MILP plans above the minimum"] = int((me > 0).sum())
        x["MILP mean extra flights"] = float(me.mean()) if len(me) else np.nan
        out.append(x)
    return pd.DataFrame(out)


def summarize(blocks):
    df = records(blocks)
    w = withdrawals(df)
    issues = pd.DataFrame([dict(farm=b["spec"]["farm"], size=b["spec"]["size"], source=s, issue=text)
                           for b in blocks for s, found in b["issues"].items() for text in found],
                          columns=["farm", "size", "source", "issue"])
    failed = pd.DataFrame([dict(farm=b["spec"]["farm"], size=b["spec"]["size"], missing=len(b["missing"]))
                           for b in blocks if b["missing"]], columns=["farm", "size", "missing"])
    return dict(records=df, withdrawals=w, two_flight=capped_table(df), no_limit=free_table(df, w),
                issues=issues, failed_starts=failed)


def chart(tables):
    import matplotlib as mpl
    import matplotlib.pyplot as plt
    df, w = tables["records"], tables["withdrawals"]
    df, w = df[~df.start_failed], w[~w.start_failed]
    sizes = sorted(LAYOUTS)
    teal, rust, navy, amber, muted = "#006F67", "#B54B1D", "#173854", "#B07A00", "#425A6D"
    series = [("a", "REFLY, two-flight limit", teal, "-", "o"),
              ("a_free", "REFLY, no limit", teal, "--", "o"),
              ("scan", "Row scan, two-flight limit", navy, "-", "s"),
              ("binary", "MILP, two-flight limit", amber, "-", "D"),
              ("binary_free", "MILP, no limit", amber, "--", "D")]
    with mpl.rc_context({"font.family": "DejaVu Sans", "font.size": 8, "pdf.fonttype": 42,
                         "axes.spines.top": False, "axes.spines.right": False}):
        fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.48, 3.05))
        fig.subplots_adjust(left=.085, right=.99, top=.9, bottom=.32, wspace=.3)
        for m, label, color, ls, mk in series:
            med = [df[(df.method == m) & (df["size"] == n)][f"answer_s_{LIMIT}s"].fillna(LIMIT).median()
                   for n in sizes]
            ax.plot(sizes, med, ls=ls, marker=mk, ms=3.6, lw=1.3, color=color, label=label)
        for y in (C.P4_SECONDS, LIMIT):
            ax.axhline(y, color=muted, lw=.6, ls=":")
            ax.text(1.01, y, f"{y} s", color=muted, fontsize=6.3, va="center",
                    transform=ax.get_yaxis_transform())
        ax.set(xscale="log", yscale="log", xticks=sizes, xticklabels=[str(n) for n in sizes],
               ylim=(.01, LIMIT * 2), xlabel="Panels on the farm", ylabel="Median time to a proved answer (s)")
        ax.minorticks_off()
        ax.set_title("A", loc="left", weight="bold")
        # Both policies are compared on the same withdrawals: those where each flight count was proved.
        shared = w[w.shared]
        for col, label, color, mk in (("need", "REFLY", teal, "o"),
                                      ("refly_need", "Reassign-and-refly", rust, "s")):
            mean = [shared[shared["size"].eq(n)][col].mean() for n in sizes]
            bx.plot(sizes, mean, marker=mk, ms=3.6, lw=1.3, color=color, label=label)
        bx.axhline(C.MAX_NEW_FLIGHTS, color=muted, lw=.6, ls=":")
        bx.text(sizes[-1], C.MAX_NEW_FLIGHTS + 1, "two-flight limit", color=muted, fontsize=6.3, ha="right", va="bottom")
        bx.set(xscale="log", xticks=sizes, xticklabels=[str(n) for n in sizes], ylim=(0, None),
               xlabel="Panels on the farm", ylabel="Mean new flights per withdrawal")
        bx.minorticks_off()
        bx.set_title("B", loc="left", weight="bold")
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = bx.get_legend_handles_labels()
        fig.legend(h1, l1, loc="lower left", bbox_to_anchor=(.0, 0), ncol=2, frameon=False, fontsize=6.8)
        fig.legend(h2, l2, loc="lower right", bbox_to_anchor=(1, 0), ncol=1, frameon=False, fontsize=6.8)
        result = {}
        for ext in ("png", "pdf"):
            buf = BytesIO()
            meta = {"Software": "REFLY"} if ext == "png" else {"Creator": "REFLY", "CreationDate": None, "ModDate": None}
            fig.savefig(buf, format=ext, dpi=600, metadata=meta, facecolor="white")
            result["scale." + ext] = buf.getvalue()
        plt.close(fig)
    return result


def markdown(df):
    def cell(v):
        if isinstance(v, (float, np.floating)):
            return "" if np.isnan(v) else (f"{v:.0f}" if float(v).is_integer() else f"{v:.2f}")
        return str(v)
    head = "| " + " | ".join(df.columns) + " |"
    rule = "|" + "|".join("---" for _ in df.columns) + "|"
    body = ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, rule, *body])


def readable(manifest, tables):
    t2, nl = tables["two_flight"].set_index("panels"), tables["no_limit"].set_index("panels")
    big = max(LAYOUTS)
    started = int(t2.loc[big, "withdrawals"] - t2.loc[big, "failed starts"])
    lines = [f"# Scale study ({STAGE})", "",
             f"Engine contract `{manifest['key']}`. {len(tables['records']):,} timed calls on "
             f"{tables['records'].farm.nunique()} farms of {', '.join(map(str, sorted(LAYOUTS)))} panels, "
             f"three service withdrawals per farm, one solver thread, {LIMIT} seconds per call. "
             f"Failed nominal starts: {len(tables['failed_starts'])}. Issues found by the checks: {len(tables['issues'])}.", "",
             "## Two-flight limit", "", markdown(tables["two_flight"]), "",
             "## No flight limit", "", markdown(tables["no_limit"]), "",
             "## Main numbers", "",
             f"At {big} panels REFLY answered {t2.loc[big, 'REFLY answered in 2 s']} of "
             f"{started} started withdrawals within two seconds under the two-flight limit, "
             f"with {t2.loc[big, 'REFLY plans']} plans and "
             f"{t2.loc[big, 'REFLY refusals, more than two flights']} refusals needing more than two flights. "
             f"Without the limit it proved the flight minimum for {nl.loc[big, f'REFLY flight minimum in {LIMIT} s']} "
             f"and the price as well for {nl.loc[big, f'REFLY proved in {LIMIT} s']} within {LIMIT} seconds "
             f"(median {nl.loc[big, 'REFLY median s']:.2f} s to both), and the minimum averaged "
             f"{nl.loc[big, 'mean flights needed']:.1f} flights. On the {nl.loc[big, 'shared']} withdrawals that "
             f"reassign-and-refly could also serve, REFLY needed {nl.loc[big, 'flights saved']:.0f} fewer flights "
             f"({nl.loc[big, 'mean flights saved']:.1f} per withdrawal). "
             f"The MILP without a limit proved {nl.loc[big, f'MILP proved in {LIMIT} s']} of the {started}.", ""]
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


def publish(manifest, tables, figures):
    assert manifest == contract()
    texts = {REPORTS / "manifest.json": json.dumps(manifest, indent=1) + "\n",
             REPORTS / "summary.md": readable(manifest, tables) + "\n"}
    for name in ("records", "withdrawals", "two_flight", "no_limit", "issues", "failed_starts"):
        texts[REPORTS / (name + ".csv")] = tables[name].to_csv(index=False, lineterminator="\n", float_format="%.12g")
    for path, text in texts.items():
        write_once(path, text)
    for name, data in figures.items():
        path = FIGURES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    files = {str(p.relative_to(C.REPO_DIR)): sha(p) for p in sorted(texts) + [FIGURES / n for n in sorted(figures)]}
    body = dict(key=manifest["key"], analysis=source_hashes(), files=files)
    body["id"] = digest([body["key"], body["analysis"], body["files"]])
    save_text(REPORTS / "checksums.json", json.dumps(body, indent=2) + "\n")
    return verify(manifest)


def log_results(manifest, tables):
    marker = "<!-- scale-" + manifest["key"] + " -->"
    old = C.DESIGN_LOG.read_text()
    if marker not in old:
        t2, nl = tables["two_flight"].set_index("panels"), tables["no_limit"].set_index("panels")
        big = max(LAYOUTS)
        refused = int(t2.loc[big, "REFLY refusals, more than two flights"])
        started = int(t2.loc[big, "withdrawals"] - t2.loc[big, "failed starts"])
        note = f"""## Scale study

{marker}

[Scale results](../reports/11_scale/summary.md) use {tables['records'].farm.nunique()} new farms of {min(LAYOUTS)} to {big} panels in the `{manifest['plan']['namespace']}` namespace, three service withdrawals each and {LIMIT} seconds per call. At {big} panels the two-flight limit refused {refused} of {started} started withdrawals because more flights were needed. Without the limit REFLY proved {int(nl.loc[big, f'REFLY flight minimum in {LIMIT} s'])} flight minima (mean {nl.loc[big, 'mean flights needed']:.1f} flights) and {int(nl.loc[big, f'REFLY proved in {LIMIT} s'])} prices and saved {nl.loc[big, 'flights saved']:.0f} flights against reassign-and-refly on {int(nl.loc[big, 'shared'])} shared withdrawals. The MILP without a limit proved {int(nl.loc[big, f'MILP proved in {LIMIT} s'])}.
"""
        save_text(C.DESIGN_LOG, old.rstrip() + "\n\n" + note)
    assert C.DESIGN_LOG.read_text().count(marker) == 1
