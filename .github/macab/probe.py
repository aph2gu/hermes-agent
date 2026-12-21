"""One live Hermes computer_use case per process, against a synthetic AppKit fixture.

Disposable macOS CI only. No model, no product edits. Run from a Hermes checkout root:

  python probe.py <case>

Env: HERMES_CUA_DRIVER_CMD (pinned driver), ORIG_FIXTURE / WAIT_FIXTURE (compiled
fixtures), PROBE_OUT (evidence root), MACAB_EMBEDDED=1 to install the test-only direct
`serve --embedded` spawn (unset = untouched production spawn, used by the `perm` case).

Writes PROBE_OUT/<case>/result.json, the fixture log, a timestamped JPEG frame series
(frames/<epoch_ms>.jpg) and, if the runner allows it, rec.mov. Exit code: 0 PASS,
1 FAIL (contract violated), 3 BLOCKED (setup never reached the contract; retry).
Never publish the frames or recordings.
"""
import json
import os
import subprocess
import sys
import threading
import time
import traceback

CASE = sys.argv[1] if len(sys.argv) > 1 else ""
OUT = FRAMES = LOG = ""  # resolved in main(), never at import
ORIG, WAIT, EDIT = "CUA8Fixture", "CUAWaitFixture", "CUAEditFixture"

# Recovered cua12 probe cases (tool commit 7da481d40657) plus the stock permission case
# (tool commit 4814156b6e70). Contract is on native fixture receipts, not tool JSON.
TYPE_CODE = ("live(function*(){ yield refresh(); const f = find(/seed-text/i); emit(f.length);"
             " if (f.length===1 && f[0].center) { click(...f[0].center); key('cmd+a'); type('cua8-sentinel'); } })")
ORIG_CASES = {
    "named": {"code": "var w = bindApp(); emit(windows.length); emit(target); w.press('Bravo');", "clicks": ["Bravo"]},
    "element": {"element": "Alpha", "clicks": ["Alpha"]},
    # Negatives are followed by a positive sentinel press('Bravo') in the same bound setup, so a
    # refusal only counts when the same setup demonstrably can deliver input.
    "missing_press": {"code": "var w = bindApp(); w.press('Charlie');", "clicks": ["Bravo"], "negative": True},
    "duplicate_press": {"code": "var w = bindApp(); w.press('Delta');", "clicks": ["Bravo"], "negative": True},
    "long_press": {"code": "var w = bindApp(); w.press('Echo' + 'L'.repeat(600));", "clicks": ["Echo"]},
    "long_missing": {"code": "var w = bindApp(); w.press('Echo' + 'M'.repeat(600));", "clicks": ["Bravo"],
                     "negative": True},
    "typing": {"code": TYPE_CODE, "clicks": [], "typed": "cua8-sentinel"},
    "perm": {"perm": True, "clicks": []},
}
WAIT_CASES = {  # label waited on, expected clicks under the candidate contract
    "ready": ("Ready", ["Start", "Ready"]),
    "missing": ("Missing", ["Start"]),
    "partial": ("Ready", ["Start"]),
    "duplicate": ("Ready", ["Start"]),
    "renamed": ("Ready", ["Start"]),
    "plain": (None, ["Start", "Loading Ready"]),
}
MOV_SECONDS = 25
# Supplemental: AX-write a field, click a different button by element, then AX-write the same field again
# from the same capture. Receiver contract: exactly [Alpha] clicked and the field really holds each value.
# _fg sends the middle click with delivery_mode=foreground, the path that re-reads and revalidates every row.
SUPP_CASES = {"edit_click_write": {"clicks": ["Alpha"], "values": ["first-write", "second-write"]},
              "edit_click_write_fg": {"clicks": ["Alpha"], "values": ["first-write", "second-write"],
                                      "click_mode": "foreground"}}
RESULT = {"case": CASE}
CALLS = []
PID = None


def events():
    try:
        return [line.split(" ", 1)[1] for line in open(LOG, encoding="utf-8").read().splitlines() if " " in line]
    except OSError:
        return []


def clicks():
    out = []
    for e in events():
        if e.startswith("click "):
            # OrigFixture appends count=/tag=/len= after the title
            out.append(e[len("click "):].split(" count=")[0].split(" tag=")[0].split(" len=")[0])
    return out


def slim(obj):
    if isinstance(obj, dict):
        return {k: (f"<{len(v)} chars>" if isinstance(v, str) and len(v) > 1500 else slim(v))
                for k, v in obj.items() if k not in ("png_b64", "image", "screenshot", "data")}
    if isinstance(obj, list):
        return [slim(x) for x in obj[:40]]
    return obj


def call(tag, args, sid):
    from tools.computer_use.tool import handle_computer_use
    t0 = time.time()
    try:
        raw = handle_computer_use(args, session_id=sid, task_id=None)
        obj = json.loads(raw) if isinstance(raw, str) else raw
    except Exception as e:  # health: allow BLE001 -- evidence harness stores the traceback in result.json
        obj = {"exception": repr(e), "tb": traceback.format_exc()[-2000:]}
    rec = {"tag": tag, "t0": round(t0, 3), "seconds": round(time.time() - t0, 3), "args": slim(args),
           "result": slim(obj) if isinstance(obj, (dict, list)) else str(obj)[:2000], "clicks_after": clicks()}
    CALLS.append(rec)
    print(f"=== {tag} ({rec['seconds']}s) clicks={rec['clicks_after']} {json.dumps(rec['result'], default=str)[:600]}")
    return obj if isinstance(obj, dict) else {}


class Recorder:
    """Private screen record: a `screencapture -v` attempt plus a JPEG series that always runs."""

    def __init__(self):
        self.stop = threading.Event()
        self.frames = 0
        self.mov = None
        err = open(os.path.join(OUT, "mov.stderr"), "w", encoding="utf-8")
        try:
            # SIGINT does not finalize the movie on these runners; let a bounded -V duration end it.
            self.mov = subprocess.Popen(["screencapture", "-x", "-v", "-V", str(MOV_SECONDS), os.path.join(OUT, "rec.mov")],
                                        stdin=subprocess.DEVNULL, stdout=err, stderr=err)
        except OSError as e:
            err.write(repr(e))
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def loop(self):
        while not self.stop.is_set():
            p = os.path.join(FRAMES, f"{int(time.time() * 1000)}.jpg")
            try:
                if subprocess.run(["screencapture", "-x", "-t", "jpg", p], capture_output=True,
                                  timeout=10, check=False).returncode == 0:
                    self.frames += 1
            except subprocess.TimeoutExpired:
                pass
            self.stop.wait(0.3)

    def close(self):
        time.sleep(1.0)  # keep recording through any late input
        self.stop.set()
        self.thread.join(timeout=15)
        if self.mov:
            try:
                self.mov.wait(timeout=MOV_SECONDS + 15)
            except subprocess.TimeoutExpired:
                self.mov.kill()
        mov = os.path.join(OUT, "rec.mov")
        return {"jpeg_frames": self.frames, "mov_bytes": os.path.getsize(mov) if os.path.exists(mov) else 0,
                "mov_rc": self.mov.returncode if self.mov else None}


def launch(binary, arg=None):
    open(LOG, "w", encoding="utf-8").close()
    cmd = [binary] + ([arg] if arg else [])
    p = subprocess.Popen(cmd, env={**os.environ, "FIXTURE_LOG": LOG}, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    for _ in range(80):
        if any(e.startswith("ready") for e in events()):
            break
        time.sleep(0.1)
    time.sleep(0.5)
    return p


def window_of(sid, pid):
    for _ in range(20):
        obj = call("list_windows", {"action": "list_windows"}, sid)
        for w in obj.get("windows") or []:
            if w.get("pid") == pid:
                return w
        time.sleep(0.3)
    return None


def install_test_spawn():
    """Test harness only (product untouched): spawn `cua-driver serve --embedded` as a child of the runner
    shell per upstream EMBEDDING.md instead of production `open -a CuaDriver.app`. TCC is never touched."""
    from tools.computer_use import cua_backend_daemon as d
    d._embedded_daemon_spawn_command = lambda driver_cmd, serve_args, *, platform, app_path=None: [driver_cmd, *serve_args]


def driver_permissions():
    try:
        r = subprocess.run([os.environ["HERMES_CUA_DRIVER_CMD"], "permissions", "status", "--json"],
                           capture_output=True, text=True, timeout=30, check=False)
        return json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return {"error": repr(e)}


def run_perm(sid):
    """Stock production path with the signed app installed: the driver's own TCC identity lacks grants."""
    if not window_of(sid, PID):
        # A denied driver may still enumerate windows; if not, the denial is still verifiable below.
        RESULT["listed"] = False
    caps = {m: call(f"capture_{m}", {"action": "capture", "mode": m, "app": ORIG}, sid) for m in ("som", "ax", "vision")}
    call("program_press_bravo", {"action": "program", "code": "var w = bindApp(); w.press('Bravo');"}, sid)
    call("program_live_type", {"action": "program", "code": TYPE_CODE}, sid)
    perms = driver_permissions()
    rows = {m: len(c.get("elements") or []) for m, c in caps.items()}
    RESULT.update(driver_permissions=perms, capture_rows=rows)
    src = perms.get("source") or {}
    if src.get("responsible_bundle_id") != "com.trycua.driver":
        return "BLOCKED", f"driver did not run under its own app identity: {src}"
    if not (perms.get("accessibility") is False and perms.get("screen_recording") is False):
        return "FAIL", f"driver was not denied permissions: {perms}"
    if any(rows.values()):
        return "FAIL", f"denied driver still returned controls: {rows}"
    return None, "driver (com.trycua.driver) denied Accessibility and Screen Recording; captures empty"


def run_orig(sid, spec):
    if not window_of(sid, PID):
        return "BLOCKED", "fixture window not listed"
    som = call("capture_som", {"action": "capture", "mode": "som", "app": ORIG}, sid)
    if not som.get("elements"):
        return "BLOCKED", f"no controls captured: {som.get('error')}"
    if spec.get("element"):
        idx = [e.get("index") for e in som["elements"] if spec["element"] in str(e.get("label", ""))]
        if len(idx) != 1:
            return "BLOCKED", f"element {spec['element']} not uniquely captured: {idx}"
        RESULT["program"] = call("click_element", {"action": "click", "element": idx[0], "capture_after": True}, sid)
        return None, None
    # Recovered cua12 order: a program shot() establishes the notebook window before bindApp().
    shot = call("shot", {"action": "program", "code": "shot()"}, sid)
    if shot.get("error"):
        return "BLOCKED", f"shot failed: {shot['error']}"
    RESULT["program"] = prog = call("program", {"action": "program", "code": spec["code"]}, sid)
    if spec.get("negative"):
        time.sleep(0.5)
        if clicks():
            return "FAIL", f"negative press delivered input: {clicks()}"
        if not prog.get("error"):
            return "FAIL", "negative press returned no refusal"
        RESULT["sentinel"] = call("sentinel_press_bravo", {"action": "program",
                                                           "code": "var w = bindApp(); w.press('Bravo');"}, sid)
    return None, None


def values():
    return [e[len("value "):] for e in events() if e.startswith("value ")]


def run_edit(sid, spec):
    if not window_of(sid, PID):
        return "BLOCKED", "fixture window not listed"
    som = call("capture_som", {"action": "capture", "mode": "som", "app": EDIT}, sid)
    rows = som.get("elements") or []
    field = [e.get("index") for e in rows if "TextField" in str(e.get("role", ""))]
    alpha = [e.get("index") for e in rows if str(e.get("label", "")) == "Alpha"]
    RESULT["indices"] = {"field": field, "alpha": alpha}
    if len(field) != 1 or len(alpha) != 1:
        return "BLOCKED", f"field/Alpha not uniquely captured: {RESULT['indices']}"
    steps = [("write_1", {"action": "set_value", "element": field[0], "value": spec["values"][0]}),
             ("click_alpha", {"action": "click", "element": alpha[0],
                              **({"delivery_mode": spec["click_mode"]} if spec.get("click_mode") else {})}),
             ("write_2", {"action": "set_value", "element": field[0], "value": spec["values"][1]})]
    errors = {}
    for tag, args in steps:
        res = call(tag, args, sid)
        time.sleep(0.6)
        err = res.get("error") or res.get("exception") or (res.get("ok") is False and (res.get("message") or "ok=false"))
        if err:
            errors[tag] = err
    RESULT["step_errors"] = errors
    seen = values()
    RESULT["receiver_values"] = seen
    values_ok = seen[-1:] == [spec["values"][1]] and spec["values"][0] in seen
    if errors:
        return "FAIL", f"tool refused or failed: {errors}; receiver values {seen}"
    if not values_ok:
        return "FAIL", f"receiver values {seen} do not show {spec['values']}"
    return None, f"receiver values {seen}"


def run_wait(sid, label):
    w = window_of(sid, PID)
    if not w:
        return "BLOCKED", "fixture window not listed"
    cap = call("capture_som", {"action": "capture", "mode": "som", "app": WAIT}, sid)
    if not cap.get("elements"):
        return "BLOCKED", f"no controls captured: {cap.get('error')}"
    call("shot", {"action": "program", "code": "shot()"}, sid)
    bound = call("bind", {"action": "program", "code": f"bind({PID},{w['window_id']})",
                          "delivery_mode": "foreground"}, sid)
    if bound.get("error"):
        return "BLOCKED", f"bind failed: {bound['error']}"
    wait = "refresh()" if label is None else f'refresh("{label}")'
    code = ("live(function*(){ var s=find(/^Start$/); if(s.length!==1||!s[0].center) throw Error('no unique Start');"
            f" var c=s[0].center; click(c[0],c[1]); yield {wait}; click(c[0],c[1]); }})")
    RESULT["program"] = call("live", {"action": "program", "code": code, "delivery_mode": "foreground",
                                      "capture_after": False}, sid)
    return None, None


def main():
    global PID, OUT, FRAMES, LOG
    OUT = os.path.join(os.environ["PROBE_OUT"], CASE)
    FRAMES = os.path.join(OUT, "frames")
    os.makedirs(FRAMES, exist_ok=True)
    LOG = os.path.join(OUT, "fixture.log")
    sys.path.insert(0, os.getcwd())  # import the arm checkout itself (asserted below), never another copy
    from tools.computer_use import tool
    tool.set_approval_callback(lambda *_a, **_k: "once")
    # Arm assertions: the code under test is this arm's checkout and the driver is the locked version.
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30,
                          check=False).stdout.strip()
    try:
        drv = subprocess.run([os.environ["HERMES_CUA_DRIVER_CMD"], "--version"], capture_output=True, text=True,
                             timeout=30, check=False).stdout.strip()
    except (OSError, subprocess.SubprocessError) as e:
        drv = repr(e)
    RESULT["checkout"] = {"head": head, "expected": os.environ.get("PR_SHA"), "tool_file": tool.__file__,
                          "driver_version": drv, "expected_driver": os.environ.get("EXP_DRIVER_VERSION")}
    bad = []
    if head != os.environ.get("PR_SHA"):
        bad.append("checkout head mismatch")
    if not os.path.realpath(tool.__file__).startswith(os.path.realpath(os.getcwd()) + os.sep):
        bad.append("tools.computer_use not imported from the arm checkout")
    if os.environ.get("EXP_DRIVER_VERSION") and drv != f"cua-driver {os.environ['EXP_DRIVER_VERSION']}":
        bad.append("driver version mismatch")
    if bad:
        RESULT.update(verdict="BLOCKED", note="; ".join(bad))
        json.dump(RESULT, open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"), indent=1, default=str)
        print("VERDICT", CASE, "BLOCKED", bad)
        sys.exit(4)  # not retried: an arm-integrity failure is not a setup flake
    embedded = os.environ.get("MACAB_EMBEDDED") == "1"
    RESULT["spawn"] = "test-direct-embedded" if embedded else "production"
    if embedded:
        install_test_spawn()
    label = None
    if CASE in ORIG_CASES:
        spec = ORIG_CASES[CASE]
        expected, typed, binary, arg = spec["clicks"], spec.get("typed"), os.environ["ORIG_FIXTURE"], None
    elif CASE in WAIT_CASES:
        label, expected = WAIT_CASES[CASE]
        typed, binary, arg = None, os.environ["WAIT_FIXTURE"], CASE
    elif CASE in SUPP_CASES:
        expected, typed, binary, arg = SUPP_CASES[CASE]["clicks"], None, os.environ["EDIT_FIXTURE"], None
    else:
        raise SystemExit(f"unknown case {CASE}")
    rec = Recorder()
    p = launch(binary, arg)
    PID = p.pid
    verdict, note = "BLOCKED", "exception"
    try:
        sid = f"macab-{CASE}"
        if CASE == "perm":
            verdict, note = run_perm(sid)
        elif CASE in ORIG_CASES:
            verdict, note = run_orig(sid, ORIG_CASES[CASE])
        elif CASE in SUPP_CASES:
            verdict, note = run_edit(sid, SUPP_CASES[CASE])
        else:
            verdict, note = run_wait(sid, label)
        time.sleep(1.5)  # observe late or unwanted input
        got = clicks()
        typed_ok = typed is None or any(e == f"text {typed}" for e in events())
        if verdict is None:
            ok = got == expected and typed_ok
            verdict = "PASS" if ok else "FAIL"
            note = note if ok else f"clicks {got} != {expected} or typed_ok={typed_ok}"
    except Exception:  # health: allow BLE001 -- the traceback becomes the BLOCKED note in result.json
        note = traceback.format_exc()[-1500:]
    finally:
        RESULT.update(recording=rec.close(), clicks=clicks(), events=events(), expected_clicks=expected,
                      expected_typed=typed, verdict=verdict, note=note, calls=CALLS)
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
        json.dump(RESULT, open(os.path.join(OUT, "result.json"), "w", encoding="utf-8"), indent=1, default=str)
        print("VERDICT", CASE, verdict, json.dumps({"clicks": RESULT["clicks"], "note": note}, default=str)[:800])
    sys.exit({"PASS": 0, "FAIL": 1}.get(verdict, 3))


if __name__ == "__main__":
    main()
