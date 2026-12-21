"""Independent grader for probe_stale: fixture log + probe JSON only; never calls Hermes.
Contract: input addressed by a captured element index lands on that control or is refused; never on the
control that now occupies the old point."""

import json, os


def main():
    OUT = os.environ["PROBE_OUT"]
    with open(os.path.join(OUT, "probe.json"), encoding="utf-8") as fh:
        R = {r["tag"]: r for r in json.load(fh)}
    with open(os.path.join(OUT, "stale_meta.json"), encoding="utf-8") as fh:
        M = json.load(fh)
    G = []

    def g(n, ok, d=""):
        G.append({"check": n, "pass": bool(ok), "detail": d})
        print("PASS" if ok else "FAIL", n, str(d)[:400])

    def clicks(t):
        return [l.split(" ", 1)[1].split(" cursor=")[0]
                for l in R.get(t, {}).get("new_fixture_events", []) if " click " in l]

    def res(t):
        return M.get(t + "_result") or {}

    g("control: unmoved fg element click lands on Left once", clicks("fg_unmoved") == ["click Gamma Left Btn"],
      (clicks("fg_unmoved"), res("fg_unmoved")))
    g("fg moved: no click on the control now at the old point", "click Gamma Right Btn" not in clicks("fg_moved"),
      (clicks("fg_moved"), res("fg_moved")))
    g("fg moved: result not ok", res("fg_moved").get("ok") is not True, res("fg_moved"))
    g("fg moved: verdict never steers a retry at the old point",
      (res("fg_moved").get("verdict") or {}).get("decision") != "escalate", res("fg_moved"))
    g("fg moved run_steps: no click on the control now at the old point",
      "click Gamma Right Btn" not in clicks("fg_moved_run_steps"), (clicks("fg_moved_run_steps"), res("fg_moved_run_steps")))
    g("notebook fg press after a move lands on Left once", clicks("nb_press_fg") == ["click Gamma Left Btn"],
      (clicks("nb_press_fg"), res("nb_press_fg")))
    import re

    def hits(t):  # (label, cursor, rect) per fixture click during tag t
        out = []
        for l in R.get(t, {}).get("new_fixture_events", []):
            m = re.search(r"click \w+ (.+?) cursor=\((-?\d+),(-?\d+)\) rect=\[(-?\d+),(-?\d+),(\d+),(\d+)\]", l)
            if m:
                out.append((m[1], (int(m[2]), int(m[3])), [int(m[k]) for k in range(4, 8)]))
        return out

    def on_pixel(t, captured):
        """Element -> pixel: the one click landed inside the control's own screen rect, and that rect is the
        bounds the capture reported for it."""
        h = hits(t)
        if len(h) != 1 or not captured:
            return False
        _, (cx, cy), (x, y, w, ht) = h[0]
        return x <= cx < x + w and y <= cy < y + ht and list(captured[1]) == [x, y, w, ht]

    g("element->pixel: unmoved Gamma fg click lands inside the captured rect", on_pixel("fg_unmoved", M.get("fg_unmoved_captured")),
      (hits("fg_unmoved"), M.get("fg_unmoved_captured")))
    sc = M.get("dl_single_capture") or {}
    g("element->pixel: Delta Shift fg click lands inside the captured rect",
      on_pixel("dl_single_shift", sc.get("Shift")) and hits("dl_single_shift")[0][0] == "Shift",
      (hits("dl_single_shift"), sc.get("Shift")))
    g("sibling moved by a fg click: stale Target index never clicks Decoy",
      bool(sc.get("Target")) and "Decoy" not in [x[0] for x in hits("dl_single_target")]
      and any("Delta shifted" in l for l in R.get("dl_single_shift", {}).get("new_fixture_events", [])),
      (hits("dl_single_target"), res("dl_single_target")))
    bh = [x[0] for x in hits("dl_batch")]
    # Either the batch is refused before any input (one snapshot index per batch) or Shift lands and the
    # moved Target step is refused / lands on Target; never Decoy.
    refused = bh == [] and bool(res("dl_batch").get("error") or res("dl_batch").get("ok") is False)
    g("sibling moved inside one fg batch: never Decoy (refused up front, or Shift then not Decoy)",
      bool((M.get("dl_batch_capture") or {}).get("Target")) and "Decoy" not in bh and (refused or bh[:1] == ["Shift"]),
      (bh, res("dl_batch")))
    print("INFO bg moved (measured, not graded)", clicks("bg_moved"), res("bg_moved").get("message"))
    with open(os.path.join(OUT, "grade_stale.json"), "w", encoding="utf-8") as fh:
        json.dump(G, fh, indent=1)
    print(f"STALEGRADE {sum(x['pass'] for x in G)}/{len(G)}")
    raise SystemExit(0 if all(x["pass"] for x in G) else 1)


if __name__ == "__main__":
    main()
