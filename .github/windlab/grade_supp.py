"""Grader for probe_supp (supplemental, separate from the frozen 71). Ground truth is only the fixture's receiver log
(which control got each click or value) plus probe JSON. A case the pinned driver cannot expose is reported NA with
the reason, never PASS."""

import json, os, re


def main():
    OUT = os.environ["PROBE_OUT"]
    with open(os.path.join(OUT, "probe.json"), encoding="utf-8") as fh:
        R = {r["tag"]: r for r in json.load(fh)}
    with open(os.path.join(OUT, "supp_meta.json"), encoding="utf-8") as fh:
        M = json.load(fh)
    log = open(os.environ["FIXTURE_LOG"], encoding="utf-8", errors="replace").read().splitlines()
    G = []

    def g(n, status, d=""):
        status = status if isinstance(status, str) else ("PASS" if status else "FAIL")
        G.append({"check": n, "status": status, "pass": status == "PASS", "detail": d})
        print(status, n, str(d)[:400])

    def ev(t):
        return R.get(t, {}).get("new_fixture_events", [])

    def clicks(t):  # receiving control per click; whether it was scrolled into view at receipt is reported separately
        return [m[1] for l in ev(t) if (m := re.search(r"click Omega (.+?) cursor=", l))]

    def onscreen(t):
        return [m[1] for l in ev(t) if (m := re.search(r"click Omega .* onscreen=(\d)", l))]

    def values(t):
        out = {}
        for l in ev(t):
            if m := re.search(r"value Omega (.+?)=(.*?) rect=", l):
                out[m[1]] = m[2]
        return out

    def refreshed(t):
        return clicks(t) == ["Refresh"] and any("sibling refreshed" in l for l in ev(t))

    shown = next((l for l in log if "shown CUA9 Omega" in l), "")
    g("fixture: Far Btn and Far Field are genuinely offscreen (clipped by their scrolling panel)",
      shown.count("onscreen=0") == 2, shown)

    def exposed(cap, name):
        row = (M.get(cap) or {}).get(name)
        return row if row and row.get("count") == 1 else None

    for cap, name in (("s1_capture", "Far Btn"), ("s3_capture", "Far Field")):
        row = exposed(cap, name)
        print("INFO", cap, name, "exposed" if row else "NOT EXPOSED by the pinned driver", row)

    def case(n, cap, name, tag, judge):
        if not exposed(cap, name):
            g(n, "NA", f"pinned driver capture did not expose {name!r} exactly once: {(M.get(cap) or {}).get(name)}")
            return
        if not refreshed(tag + "_refresh"):
            g(n, "FAIL", ("sibling refresh did not land", ev(tag + "_refresh")))
            return
        g(n, judge(tag), (clicks(tag), "onscreen_at_receipt=" + ",".join(onscreen(tag)), values(tag), M.get(tag)))

    case("S1 offscreen Far Btn after sibling refresh, background: lands once on Far Btn, nothing else", "s1_capture",
         "Far Btn", "s1_far_btn_bg", lambda t: clicks(t) == ["Far Btn"] and not values(t))
    # Foreground: landing on Far Btn or an explicit refusal is acceptable; a reported success with no input is not.
    case("S2 offscreen Far Btn after sibling refresh, foreground: Far Btn once, or refused with no input", "s2_capture",
         "Far Btn", "s2_far_btn_fg",
         lambda t: not values(t) and (clicks(t) == ["Far Btn"]
                                      or (clicks(t) == [] and (M.get(t) or {}).get("ok") is not True)))
    case("S3 offscreen Far Field after sibling refresh: value lands on Far Field only", "s3_capture", "Far Field",
         "s3_far_field", lambda t: values(t) == {"Far Field": "far-1"} and not clicks(t))
    s4 = M.get("s4_capture") or {}
    if not (s4.get("Name Field") and s4.get("Apply")):
        for n in ("S4a", "S4b", "S4c", "S4d"):
            g(n + " same-field edit/click/write", "NA", M.get("s4_skipped"))
    else:
        g("S4a first write lands on Name Field only", values("s4_write1") == {"Name Field": "one"} and not clicks("s4_write1"),
          (values("s4_write1"), M.get("s4_write1")))
        g("S4b foreground Apply after the edit: Apply once, sees 'one'",
          clicks("s4_apply") == ["Apply"] and any("apply Name Field=one" in l for l in ev("s4_apply")),
          (clicks("s4_apply"), M.get("s4_apply")))
        g("S4c second write with the same index lands on Name Field only",
          values("s4_write2") == {"Name Field": "two"} and not clicks("s4_write2"), (values("s4_write2"), M.get("s4_write2")))
        g("S4d foreground Apply again: Apply once, sees 'two'",
          clicks("s4_apply2") == ["Apply"] and any("apply Name Field=two" in l for l in ev("s4_apply2")),
          (clicks("s4_apply2"), M.get("s4_apply2")))
    s5 = M.get("s5_capture") or {}
    if not (s5.get("draft") and s5.get("Save")):
        for n in ("S5a", "S5b", "S5c", "S5d", "S5e"):
            g(n + " unnamed field (label = value) edit/click/write", "NA", M.get("s5_skipped"))
    else:
        print("INFO s5 unnamed field as captured", s5.get("draft"))
        g("S5a unnamed field: first write lands on Note Field only",
          values("s5_write1") == {"Note Field": "one"} and not clicks("s5_write1"), (values("s5_write1"), M.get("s5_write1")))
        g("S5b foreground Save after the edit: Save once, sees 'one'",
          clicks("s5_save") == ["Save"] and any("save Note Field=one" in l for l in ev("s5_save")), (clicks("s5_save"), M.get("s5_save")))
        g("S5c second write with the same index (label changed by the first) lands on Note Field only",
          values("s5_write2") == {"Note Field": "two"} and not clicks("s5_write2"), (values("s5_write2"), M.get("s5_write2")))
        g("S5d foreground Save again: Save once, sees 'two'",
          clicks("s5_save2") == ["Save"] and any("save Note Field=two" in l for l in ev("s5_save2")), (clicks("s5_save2"), M.get("s5_save2")))
        g("S5e pointer click by the old index: Note Field or refused, never another control, no value change",
          set(clicks("s5_pointer")) <= {"Note Field"} and not values("s5_pointer")
          and (clicks("s5_pointer") or (M.get("s5_pointer") or {}).get("ok") is not True),
          (clicks("s5_pointer"), M.get("s5_pointer")))
    with open(os.path.join(OUT, "grade_supp.json"), "w", encoding="utf-8") as fh:
        json.dump(G, fh, indent=1)
    n = {s: sum(x["status"] == s for x in G) for s in ("PASS", "FAIL", "NA")}
    print(f"SUPPGRADE {n['PASS']}/{len(G)} fail={n['FAIL']} na={n['NA']}")
    raise SystemExit(0 if n["FAIL"] == 0 else 1)


if __name__ == "__main__":
    main()
