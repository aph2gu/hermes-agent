"""Independent grader for capture_for_press probes: fixture log + probe JSON only."""

import json, os, re


def main():
    OUT = os.environ["PROBE_OUT"]
    R = {
        r["tag"]: r
        for r in json.load(open(os.path.join(OUT, "probe.json"), encoding="utf-8"))
    }
    M = json.load(open(os.path.join(OUT, "cap_meta.json"), encoding="utf-8"))

    def ev(t):
        return [l for l in R.get(t, {}).get("new_fixture_events", []) if "click " in l]

    def err(t):
        return json.dumps(R.get(t, {}).get("result", {}))

    G = []

    def g(n, ok, d=""):
        G.append({"check": n, "pass": bool(ok), "detail": d})
        print("PASS" if ok else "FAIL", n, d)

    g(
        "config ax_max_elements=0 (driver default cap)",
        M["configured_ax_max_elements"] == 0,
        M["configured_ax_max_elements"],
    )
    g(
        "long(600) unique label, full tree: exactly one click on LongUnique",
        [("LongUnique" in l) for l in ev("cap_long_full")] == [True],
        (ev("cap_long_full"), err("cap_long_full")[:300]),
    )
    g(
        "many: >250 controls present in fixture",
        any(
            re.search(r"CUA9 Many .*controls=30[0-9]", l)
            for l in open(os.environ["FIXTURE_LOG"], encoding="utf-8", errors="replace")
        ),
    )
    g(
        "capped dup short: no click",
        ev("cap_many_dup_short") == [],
        (ev("cap_many_dup_short"), err("cap_many_dup_short")[:300]),
    )
    g(
        "capped dup short: explicit refusal",
        '"error"' in err("cap_many_dup_short"),
        err("cap_many_dup_short")[:300],
    )
    g(
        "capped dup long(600): no click",
        ev("cap_many_dup_long") == [],
        (ev("cap_many_dup_long"), err("cap_many_dup_long")[:300]),
    )
    g(
        "capped dup long(600): explicit refusal",
        '"error"' in err("cap_many_dup_long"),
        err("cap_many_dup_long")[:300],
    )
    t = ev("cap_many_tail_only")
    g(
        "tail-only beyond cap: at most one click, only on TailOnly",
        len(t) <= 1 and all("TailOnly" in l for l in t),
        (t, err("cap_many_tail_only")[:300]),
    )
    json.dump(
        G, open(os.path.join(OUT, "grade_cap.json"), "w", encoding="utf-8"), indent=1
    )
    print(f"CAPGRADE {sum(x['pass'] for x in G)}/{len(G)}")
    raise SystemExit(0 if all(x["pass"] for x in G) else 1)


if __name__ == "__main__":
    main()
