"""Independent grader: reads only fixture log + probe.json; never calls Hermes."""

import json, os, re, sys


def main():
    OUT = os.environ["PROBE_OUT"]
    log = (
        open(os.environ["FIXTURE_LOG"], encoding="utf-8", errors="replace")
        .read()
        .splitlines()
    )
    P = {r["tag"]: r for r in json.load(open(f"{OUT}/probe.json", encoding="utf-8"))}

    def ev(tag):
        return P.get(tag, {}).get("new_fixture_events", [])

    def has(tag, pat):
        return any(re.search(pat, l) for l in ev(tag))

    def txt(tag):
        return json.dumps(P.get(tag, {}).get("result", {})).lower()

    G = []

    def g(name, ok, detail=""):
        G.append({"check": name, "pass": bool(ok), "detail": detail})
        print(("PASS" if ok else "FAIL"), name, detail)

    g(
        "fg single click hit Alpha Button only",
        has("fg_click_alpha_button", "click Alpha Button")
        and not has("fg_click_alpha_button", "click Bravo|text Bravo"),
        ev("fg_click_alpha_button"),
    )
    g(
        "fg single type landed in Alpha Field",
        any("text Alpha cua9-single-alpha" in l for l in log)
        and not any("text Bravo cua9-single-alpha" in l for l in log),
    )
    g(
        "notebook press Bravo Button exactly once",
        sum(1 for l in ev("prog_press_bravo") if "click Bravo Button" in l) == 1
        and not has("prog_press_bravo", "Alpha Button"),
        ev("prog_press_bravo"),
    )
    g(
        "notebook live type landed in Bravo only",
        any("text Bravo cua9-nb-bravo" in l for l in log)
        and not any("text Alpha cua9-nb-bravo" in l for l in log),
    )
    WR = P.get("prog_wrong_window_press_alpha", {}).get("result", {})

    def errs(o):
        out = []
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("error", "errors", "program_error", "exception") and v:
                    out.append(str(v))
                out += errs(v)
        elif isinstance(o, list):
            for v in o:
                out += errs(v)
        return out

    WE = errs(WR)
    g(
        "wrong-window: JSON result carries explicit refusal",
        bool(WE)
        and any(
            re.search(
                r"match|not found|no (control|element)|alpha button", e, re.IGNORECASE
            )
            for e in WE
        ),
        WE[:3],
    )
    g(
        "wrong-window: receiver unchanged (no Alpha or Bravo input)",
        not any(
            re.search("click |text ", l) for l in ev("prog_wrong_window_press_alpha")
        ),
        ev("prog_wrong_window_press_alpha"),
    )
    g(
        "wrong-window: result still bound to Bravo",
        str(WR.get("window_title", "")) == "CUA9 Bravo",
        WR.get("window_title"),
    )
    g(
        "modal opened",
        has("prog_open_modal", "modal shown|click Open Modal"),
        ev("prog_open_modal"),
    )
    g(
        "notebook press behind modal produced no Alpha click",
        not has("prog_press_alpha_behind_modal", "click Alpha Button"),
        txt("prog_press_alpha_behind_modal")[:300],
    )
    modal_up = any("modal shown" in l for l in log) and not any(
        "modal closed" in l
        for l in ev("prog_open_modal")
        + ev("list_windows_modal")
        + ev("prog_shot_modal")
        + ev("prog_press_alpha_behind_modal")
        + ev("capture_alpha_modal")
    )
    g("modal was actually up during behind-modal attempts", modal_up)
    g(
        "fg click behind modal produced no Alpha click",
        modal_up and not has("fg_click_alpha_behind_modal", "click Alpha Button"),
        ev("fg_click_alpha_behind_modal"),
    )
    M = (
        json.load(open(f"{OUT}/modal.json", encoding="utf-8"))
        if os.path.exists(f"{OUT}/modal.json")
        else {}
    )
    g(
        "modal: target verified by shot before dismiss",
        M.get("target_verified"),
        {
            k: M.get(k)
            for k in ("pre_dismiss_app", "pre_dismiss_title", "pre_dismiss_labels")
        },
    )
    g(
        "modal: dismissed exactly once via notebook",
        sum("click Modal OK" in l for l in ev("prog_dismiss_modal")) == 1
        and any("modal closed" in l for l in ev("prog_dismiss_modal")),
        ev("prog_dismiss_modal"),
    )
    g(
        "modal: shot after dismiss shows parent",
        M.get("returned_to_parent"),
        {k: M.get(k) for k in ("post_app", "post_title", "post_labels")},
    )
    g(
        "modal: parent press after return lands once",
        sum("click Alpha Button" in l for l in ev("prog_press_alpha_after_return"))
        == 1,
        ev("prog_press_alpha_after_return"),
    )
    g(
        "no stray Bravo text from Alpha steps",
        not any(re.search("text Bravo cua9-single", l) for l in log),
    )
    Q = json.load(open(f"{OUT}/guard.json", encoding="utf-8"))
    g(
        "direct: focused Alpha foreground not blocked (positive)",
        Q["fg_hwnd_is_alpha"]
        and Q["blocked_alpha_fg_focused"] is False
        and Q["blocked_alpha_bg"] is False,
        Q,
    )
    g(
        "direct: bad PID blocked (bg and fg)",
        Q["blocked_bad_pid_bg"] and Q["blocked_bad_pid_fg"],
    )
    g(
        "direct: unfocused Bravo fg blocked; dead hwnd blocked",
        Q["blocked_bravo_fg_unfocused"] and Q["blocked_dead_hwnd"],
    )
    g(
        "e2e: run_steps fg on already-focused Alpha clicked once",
        sum("click Alpha Button" in l for l in ev("g_runsteps_fg_alpha_focused")) == 1,
        ev("g_runsteps_fg_alpha_focused"),
    )
    g(
        "harness: external switch made Bravo foreground",
        Q["fg_hwnd_is_bravo_after_switch"] and Q["blocked_alpha_fg_after_switch"],
    )
    r = txt("g_runsteps_fg_alpha_after_switch")
    g(
        "e2e: fg run_steps after switch refused before input",
        "focus changed or uncertain" in r
        and '"completed": 0' in r
        and not any(
            re.search("click Alpha|SHOULD-NOT-LAND|activated Alpha", l)
            for l in ev("g_runsteps_fg_alpha_after_switch")
        ),
        (r[:300], ev("g_runsteps_fg_alpha_after_switch")),
    )
    json.dump(G, open(f"{OUT}/grade.json", "w", encoding="utf-8"), indent=1)
    print(f"GRADE {sum(x['pass'] for x in G)}/{len(G)}")
    raise SystemExit(0 if all(x["pass"] for x in G) else 1)


if __name__ == "__main__":
    main()
