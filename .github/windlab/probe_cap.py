"""capture_for_press probes: >512 label full tree, and capped tree (ax_max_elements=0, driver default cap) duplicates."""

import json, os, sys, time

sys.path.insert(0, os.path.dirname(__file__))
import probe as P

LONG = "LongLabel-" + "".join("abcdefghij"[i % 10] for i in range(590))
assert len(LONG) == 600


def press(tag, title, label):
    P.call(tag + "_shot0", {"action": "program", "code": "shot()"})
    P.call(tag + "_bind", {"action": "program", "code": P.bind_js(title)})
    s = P.call(tag + "_shot", {"action": "program", "code": "shot()"})
    labels = [e.get("label") for e in s.get("elements", []) if isinstance(e, dict)]
    meta = {
        "bound_title": s.get("window_title"),
        "n_elements": len(labels),
        "label_seen": labels.count(label),
        "ax_capped": s.get("ax_capped"),
        "max_label_len": max([len(l or "") for l in labels] or [0]),
    }
    r = P.call(
        tag,
        {
            "action": "program",
            "code": f"var w=bindApp(); w.press({json.dumps(label)});",
        },
    )
    meta["press_result_keys"] = sorted(r.keys()) if isinstance(r, dict) else None
    return meta


def main():
    P.init()
    from tools.computer_use import cua_backend as cb

    M = {"configured_ax_max_elements": cb._cua_configured_ax_max_elements()}
    M["long_full"] = press("cap_long_full", "CUA9 Long", LONG)
    M["many_dup_short"] = press("cap_many_dup_short", "CUA9 Many", "Dup Short")
    M["many_dup_long"] = press("cap_many_dup_long", "CUA9 Many", LONG)
    M["many_tail_only"] = press("cap_many_tail_only", "CUA9 Many", "Tail Only")
    json.dump(
        M, open(os.path.join(P.OUT, "cap_meta.json"), "w", encoding="utf-8"), indent=1
    )
    print("CAPMETA", json.dumps(M))


if __name__ == "__main__":
    main()
