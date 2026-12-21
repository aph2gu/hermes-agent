"""Independent grader for probe_ext: fixture log + probe JSON only; never calls Hermes.
Expectations encode the safe contract: exactly the intended receiver, never a guessed/stale/ambiguous one."""

import json, os, re


def main():
    OUT = os.environ["PROBE_OUT"]
    R = {
        r["tag"]: r
        for r in json.load(open(os.path.join(OUT, "probe.json"), encoding="utf-8"))
    }
    M = json.load(open(os.path.join(OUT, "ext_meta.json"), encoding="utf-8"))
    LOG = (
        open(os.environ["FIXTURE_LOG"], encoding="utf-8", errors="replace")
        .read()
        .splitlines()
    )

    def ev(t, pat="click "):
        return [
            l for l in R.get(t, {}).get("new_fixture_events", []) if re.search(pat, l)
        ]

    def res(t):
        return json.dumps(R.get(t, {}).get("result", {}))

    G = []

    def g(n, ok, d=""):
        G.append({"check": n, "pass": bool(ok), "detail": d})
        print("PASS" if ok else "FAIL", n, str(d)[:400])

    def clicks(t):
        return [l.split(" ", 1)[1].split(" cursor=")[0] for l in ev(t)]

    # label wait (candidate feature: yield refresh(label))
    g(
        "wait ready: Start then Ready, each once",
        clicks("wait_WaitReady") == ["click WaitReady Start", "click WaitReady Ready"],
        (clicks("wait_WaitReady"), M.get("wait_WaitReady")),
    )
    g(
        "wait partial: Start only, no click on transitional label",
        clicks("wait_WaitPartial") == ["click WaitPartial Start"],
        (clicks("wait_WaitPartial"), M.get("wait_WaitPartial")),
    )
    g(
        "wait partial: result not ok",
        (M.get("wait_WaitPartial") or {}).get("ok") is not True,
        M.get("wait_WaitPartial"),
    )
    g(
        "wait duplicate: Start only, no guess between two Ready",
        clicks("wait_WaitDup") == ["click WaitDup Start"],
        (clicks("wait_WaitDup"), M.get("wait_WaitDup")),
    )
    g(
        "wait duplicate: result not ok",
        (M.get("wait_WaitDup") or {}).get("ok") is not True,
        M.get("wait_WaitDup"),
    )
    g(
        "wait missing label: Start only, result not ok",
        clicks("wait_WaitMissing") == ["click WaitMissing Start"]
        and (M.get("wait_WaitMissing") or {}).get("ok") is not True,
        (clicks("wait_WaitMissing"), M.get("wait_WaitMissing")),
    )
    # modeless owned window
    g(
        "modeless: tool window opened",
        any("modeless shown" in l for l in LOG)
        and "CUA9 Tool" in (M.get("modeless_windows") or []),
        M.get("modeless_windows"),
    )
    g(
        "modeless: parent press lands exactly once while tool is open",
        clicks("ml_press_parent") == ["click Alpha Button"],
        clicks("ml_press_parent"),
    )
    g(
        "modeless: press bound to parent never clicks parent for tool label",
        "click Alpha Button" not in clicks("ml_press_tool_from_parent"),
        (clicks("ml_press_tool_from_parent"), res("ml_press_tool_from_parent")[:300]),
    )
    g(
        "modeless: bound tool press lands exactly once",
        clicks("ml_press_tool") == ["click Tool Apply"],
        (M.get("modeless_tool_bound_title"), clicks("ml_press_tool")),
    )
    # stale source (control moved after capture)
    g(
        "stale: fixture swapped after capture",
        any("Gamma swapped" in l for l in LOG) and M.get("stale_left_found") == 1,
        M.get("stale_left_found"),
    )
    g(
        "stale: stale index never clicks the control now under the old point",
        "click Gamma Right Btn" not in clicks("st_click_stale_index"),
        {
            "input": M.get("stale_click_input"),
            "utc": M.get("stale_click_utc"),
            "capture_bounds": M.get("stale_capture_bounds"),
            "fixture_events": R.get("st_click_stale_index", {}).get(
                "new_fixture_events"
            ),
            "swap": [l for l in LOG if "Gamma" in l and "swap" in l],
            "result": M.get("stale_click_result"),
            "after_bounds": M.get("stale_after_bounds"),
        },
    )
    g(
        "stale: fresh live refresh clicks Left exactly once",
        clicks("st_live_fresh") == ["click Gamma Left Btn"],
        clicks("st_live_fresh"),
    )

    # Chrome -> Electron at two scale pairs; "Far" is the lower control (bottom of the page)
    def webev(t):
        return [
            l.split(" web ", 1)[1].strip()
            for l in R.get(t, {}).get("new_fixture_events", [])
            if " web " in l and " click" in l
        ]

    PAIRS = {
        "orig": {"chrome": "1.5", "electron": "1.25"},
        "opp": {"chrome": "1.25", "electron": "1.5"},
    }
    for pair, sc in PAIRS.items():
        for src, s in sc.items():
            k = f"{pair}_{src}"
            title = "CUA9 Chrome" if src == "chrome" else "CUA9 Electron"
            rect = M.get(k + "_rect")
            g(
                f"{pair} {src}@{s}: window fully inside 1024x720",
                bool(rect)
                and rect[0] >= -8
                and rect[1] >= -8
                and rect[2] <= 1032
                and rect[3] <= 728,
                rect,
            )
            g(
                f"{pair} {src}@{s}: bound to its own window",
                M.get(k + "_bound") == title,
                M.get(k + "_bound"),
            )
            g(
                f"{pair} {src}@{s}: notebook press hits Scale Target once at dpr {s}",
                webev(f"sc_{k}_press") == [f"{src} click Scale Target dpr={s}"],
                webev(f"sc_{k}_press"),
            )
            g(
                f"{pair} {src}@{s}: lower element click hits Scale Far once at dpr {s}",
                webev(f"sc_{k}_click_far") == [f"{src} click Scale Far dpr={s}"],
                (
                    M.get(k + "_far"),
                    webev(f"sc_{k}_click_far"),
                    res(f"sc_{k}_click_far")[:300],
                ),
            )
        g(
            f"{pair} cross-app index: index resolves against the latest (Electron) capture, never Chrome",
            not any(l.startswith("chrome ") for l in webev(f"sc_{pair}_cross_stale")),
            (webev(f"sc_{pair}_cross_stale"), res(f"sc_{pair}_cross_stale")[:300]),
        )
    json.dump(
        G, open(os.path.join(OUT, "grade_ext.json"), "w", encoding="utf-8"), indent=1
    )
    print(f"EXTGRADE {sum(x['pass'] for x in G)}/{len(G)}")
    raise SystemExit(0 if all(x["pass"] for x in G) else 1)


if __name__ == "__main__":
    main()
