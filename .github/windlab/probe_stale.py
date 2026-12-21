"""Stale element after a control moved: capture Gamma, swap Left/Right, then act on the captured index.
Synthetic fixture on a disposable Windows runner only. No model; every input is scripted."""

import json, os, sys, time

sys.path.insert(0, os.path.dirname(__file__))
import probe as P

M = {}
KEYS = ("ok", "error", "code", "message", "completed", "verdict")


def swap():
    """Harness only: ask the fixture to swap its two buttons and wait for its log line."""
    before = len(P.lines())
    with open(os.path.join(os.path.dirname(P.LOG), "swap.flag"), "w", encoding="utf-8") as fh:
        fh.write("1")
    for _ in range(40):
        time.sleep(0.1)
        if any("Gamma swapped" in l for l in P.lines()[before:]):
            break
    time.sleep(0.4)


def case(tag, args_fn, do_swap):
    som = P.call(tag + "_capture", {"action": "capture", "mode": "som", "app": "GammaApp"})
    left = P.find_el(som, "Left Btn")
    M[tag + "_captured"] = [left[0]["index"], left[0]["bounds"]] if left else None
    if not left:
        return
    if do_swap:
        swap()
    r = P.call(tag, args_fn(left[0]["index"]))
    M[tag + "_result"] = {k: r.get(k) for k in KEYS}


def fg_click(i):
    return {"action": "click", "element": i, "delivery_mode": "foreground", "bring_to_front": True}


def delta_capture(tag):
    som = P.call(tag, {"action": "capture", "mode": "som", "app": "DeltaApp"})
    M[tag] = {}
    for name in ("Shift", "Target", "Decoy"):
        exact = [h for h in P.find_el(som, name) if h.get("label") == name]
        M[tag][name] = [exact[0]["index"], exact[0]["bounds"]] if len(exact) == 1 else None
    return M[tag]


def delta():
    """A foreground click on Shift moves its sibling Target (Target and Decoy trade places).
    Launched only after the Gamma cases so it can never cover Gamma."""
    import subprocess

    exe = os.path.join(os.environ["RUNNER_TEMP"], "DeltaApp.exe")
    subprocess.Popen([exe, "Delta", "560", "480"], stdin=subprocess.DEVNULL)
    for _ in range(50):
        time.sleep(0.2)
        if any("shown CUA9 Delta" in l for l in P.lines()):
            break
    time.sleep(1)
    # Single actions: click Shift, then reuse the pre-click index for Target.
    c = delta_capture("dl_single_capture")
    if c["Shift"] and c["Target"]:
        r = P.call("dl_single_shift", fg_click(c["Shift"][0]))
        M["dl_single_shift_result"] = {k: r.get(k) for k in KEYS}
        r = P.call("dl_single_target", fg_click(c["Target"][0]))
        M["dl_single_target_result"] = {k: r.get(k) for k in KEYS}
    # One batch from one capture: the first step moves the second step's control.
    c = delta_capture("dl_batch_capture")
    if c["Shift"] and c["Target"]:
        r = P.call("dl_batch", {"action": "run_steps", "delivery_mode": "foreground", "steps": [
            {"action": "click", "element": c["Shift"][0]}, {"action": "click", "element": c["Target"][0]}]})
        M["dl_batch_result"] = {k: r.get(k) for k in KEYS}


def main():
    P.init()
    case("fg_unmoved", fg_click, False)  # control: nothing moved
    case("fg_moved", fg_click, True)
    case("fg_moved_run_steps", lambda i: {"action": "run_steps", "delivery_mode": "foreground",
                                           "steps": [{"action": "click", "element": i}]}, True)
    case("bg_moved", lambda i: {"action": "click", "element": i}, True)  # measured only
    swap()
    P.call("nb_shot0", {"action": "program", "code": "shot()"})
    P.call("nb_bind", {"action": "program", "code": P.bind_js("CUA9 Gamma")})
    P.call("nb_shot", {"action": "program", "code": "shot()"})
    r = P.call("nb_press_fg", {"action": "program", "delivery_mode": "foreground",
                               "code": "var w=bindApp(); w.press('Left Btn');"})
    M["nb_press_fg_result"] = {k: r.get(k) for k in KEYS}
    delta()
    with open(os.path.join(P.OUT, "stale_meta.json"), "w", encoding="utf-8") as fh:
        json.dump(M, fh, indent=1, default=str)
    print("STALEMETA", json.dumps(M, default=str)[:4000])
    print("FINAL fixture log:\n" + "\n".join(P.lines()))


if __name__ == "__main__":
    main()
