"""Supplemental Windows probe (kept separate from the frozen 71): offscreen button/field after a sibling refresh,
and same-field edit -> click -> write. Synthetic "CUA9 Omega" fixture on a disposable runner; no model."""

import json, os, sys, time

sys.path.insert(0, os.path.dirname(__file__))
import probe as P

M = {}
KEYS = ("ok", "error", "code", "message", "completed", "verdict")
NAMES = ("Refresh", "Status", "Name Field", "Apply", "Near Btn", "Far Btn", "Far Field", "Save", "draft")


def keep(tag, r):
    M[tag] = {k: r.get(k) for k in KEYS}
    return r


def capture(tag):
    som = P.call(tag, {"action": "capture", "mode": "som", "app": "OmegaApp"})
    rows = {}
    for n in NAMES:
        exact = [h for h in P.find_el(som, n) if str(h.get("label", "")).startswith(n)]
        rows[n] = {"index": exact[0]["index"], "bounds": exact[0].get("bounds"), "role": exact[0].get("role"),
                   "label": exact[0].get("label"), "count": len(exact)} if exact else None
    M[tag] = rows
    return rows


def fg_click(i, **kw):
    return {"action": "click", "element": i, "delivery_mode": "foreground", "bring_to_front": True, **kw}


def refresh_then(tag, c, args_fn, target):
    if not (c.get("Refresh") and c.get(target)):
        M[tag + "_skipped"] = f"capture did not expose {target}"
        return
    keep(tag + "_refresh", P.call(tag + "_refresh", fg_click(c["Refresh"]["index"])))
    keep(tag, P.call(tag, args_fn(c[target]["index"])))


def main():
    P.init()
    for _ in range(50):
        time.sleep(0.2)
        if any("shown CUA9 Omega" in l for l in P.lines()):
            break
    time.sleep(1)
    # S1 offscreen button after a sibling refresh, default (background) delivery.
    refresh_then("s1_far_btn_bg", capture("s1_capture"), lambda i: {"action": "click", "element": i}, "Far Btn")
    # S2 the same with foreground delivery.
    refresh_then("s2_far_btn_fg", capture("s2_capture"), lambda i: fg_click(i), "Far Btn")
    # S3 offscreen field after a sibling refresh.
    refresh_then("s3_far_field", capture("s3_capture"),
                 lambda i: {"action": "set_value", "element": i, "value": "far-1"}, "Far Field")
    # S4 same-field edit -> foreground click -> write again with the same capture's index.
    c = capture("s4_capture")
    if c.get("Name Field") and c.get("Apply"):
        idx = c["Name Field"]["index"]
        keep("s4_write1", P.call("s4_write1", {"action": "set_value", "element": idx, "value": "one"}))
        keep("s4_apply", P.call("s4_apply", fg_click(c["Apply"]["index"])))
        keep("s4_write2", P.call("s4_write2", {"action": "set_value", "element": idx, "value": "two"}))
        keep("s4_apply2", P.call("s4_apply2", fg_click(c["Apply"]["index"])))
    else:
        M["s4_skipped"] = "capture did not expose Name Field / Apply"
    # S5 the same on an unnamed field whose accessible label is its value ("draft"): the write changes the label.
    c = capture("s5_capture")
    if c.get("draft") and c.get("Save"):
        idx = c["draft"]["index"]
        keep("s5_write1", P.call("s5_write1", {"action": "set_value", "element": idx, "value": "one"}))
        keep("s5_save", P.call("s5_save", fg_click(c["Save"]["index"])))
        keep("s5_write2", P.call("s5_write2", {"action": "set_value", "element": idx, "value": "two"}))
        keep("s5_save2", P.call("s5_save2", fg_click(c["Save"]["index"])))
        # A pointer action by the old label must not land elsewhere (refusal or the Note field itself).
        keep("s5_pointer", P.call("s5_pointer", fg_click(idx)))
    else:
        M["s5_skipped"] = f"capture did not expose the unnamed field by its value/Save: {c.get('draft')} {c.get('Save')}"
    with open(os.path.join(P.OUT, "supp_meta.json"), "w", encoding="utf-8") as fh:
        json.dump(M, fh, indent=1, default=str)
    print("SUPPMETA", json.dumps(M, default=str)[:6000])
    print("FINAL fixture log:\n" + "\n".join(P.lines()))


if __name__ == "__main__":
    main()
