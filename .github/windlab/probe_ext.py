"""Extra live probes: label wait, modeless owner, stale source, Chrome->Electron scale.
Synthetic fixtures on a disposable Windows runner only. No model is used; every input is scripted."""

import json, os, sys, time, traceback

sys.path.insert(0, os.path.dirname(__file__))
import probe as P


def els(o):
    return [e for e in (o.get("elements") or []) if isinstance(e, dict)]


def bind(tag, title):
    P.call(tag + "_shot0", {"action": "program", "code": "shot()"})
    P.call(tag + "_bind", {"action": "program", "code": P.bind_js(title)})
    return P.call(tag + "_shot", {"action": "program", "code": "shot()"})


WAIT = (
    "live(function*(){ var s=find(/^Start$/); emit(s.length); if(s.length===1 && s[0].center) click(...s[0].center); "
    "yield refresh(%s); var r=find(/^Ready$/); emit(r.length); if(r.length===1 && r[0].center) click(...r[0].center); })"
)


def wait_cases(M):
    for mode, label in (
        ("WaitReady", "Ready"),
        ("WaitPartial", "Ready"),
        ("WaitDup", "Ready"),
        ("WaitMissing", "Missing"),
    ):
        title = "CUA9 " + mode
        bind("w_" + mode, title)
        r = P.call(
            "wait_" + mode,
            {
                "action": "program",
                "delivery_mode": "foreground",
                "capture_after": False,
                "code": WAIT % json.dumps(label),
            },
        )
        M["wait_" + mode] = {
            k: r.get(k) for k in ("ok", "completed", "error", "output")
        }
        time.sleep(1.5)


def modeless(M):
    bind("ml_alpha", "CUA9 Alpha")
    P.call(
        "ml_open",
        {"action": "program", "code": "var w=bindApp(); w.press('Open Modeless');"},
    )
    time.sleep(1)
    lw = P.call("ml_list", {"action": "list_windows"})
    M["modeless_windows"] = [w.get("title") for w in lw.get("windows", [])]
    bind("ml_alpha2", "CUA9 Alpha")
    P.call(
        "ml_press_parent",
        {"action": "program", "code": "var w=bindApp(); w.press('Alpha Button');"},
    )
    P.call(
        "ml_press_tool_from_parent",
        {"action": "program", "code": "var w=bindApp(); w.press('Tool Apply');"},
    )
    t = bind("ml_tool", "CUA9 Tool")
    M["modeless_tool_bound_title"] = t.get("window_title")
    P.call(
        "ml_press_tool",
        {"action": "program", "code": "var w=bindApp(); w.press('Tool Apply');"},
    )


def stale(M):
    som = P.call("st_capture", {"action": "capture", "mode": "som", "app": "GammaApp"})
    left = [e for e in P.find_el(som, "Left Btn")]
    M["stale_left_found"] = len(left)
    M["stale_capture_bounds"] = {
        e.get("label"): e.get("bounds")
        for e in els(som)
        if "Btn" in str(e.get("label"))
    }
    M["stale_capture_indices"] = {
        e.get("label"): e.get("index") for e in els(som) if "Btn" in str(e.get("label"))
    }
    open(
        os.path.join(os.path.dirname(P.LOG), "swap.flag"), "w", encoding="utf-8"
    ).write("1")
    time.sleep(1.2)
    if left:
        r = P.call(
            "st_click_stale_index",
            {
                "action": "click",
                "element": left[0]["index"],
                "delivery_mode": "foreground",
                "bring_to_front": True,
            },
        )
        M["stale_click_input"] = P.results[-1]["args"]
        M["stale_click_utc"] = P.results[-1]["utc_start"]
        M["stale_click_result"] = {
            k: r.get(k) for k in ("ok", "message", "effect", "error")
        }
        after = P.call(
            "st_capture_after", {"action": "capture", "mode": "som", "app": "GammaApp"}
        )
        M["stale_after_bounds"] = {
            e.get("label"): e.get("bounds")
            for e in els(after)
            if "Btn" in str(e.get("label"))
        }
    bind("st_gamma", "CUA9 Gamma")
    P.call(
        "st_live_fresh",
        {
            "action": "program",
            "delivery_mode": "foreground",
            "code": "live(function*(){ yield refresh(); var l=find(/^Left Btn$/); emit(l.length); if(l.length===1 && l[0].center) click(...l[0].center); })",
        },
    )


def close_title(title):
    """Harness only: close a window outside Hermes (simulates the user closing it)."""
    import win32gui, win32con

    h = win32gui.FindWindow(None, title)
    if h:
        win32gui.PostMessage(h, win32con.WM_CLOSE, 0, 0)
        time.sleep(0.8)
    return bool(h)


# Scale pairs: original (Chrome 1.5 -> Electron 1.25) and opposite (Chrome 1.25 -> Electron 1.5).
# Geometry is in DIPs and chosen so window*scale stays inside the 1024x720 work area.
PAIRS = (("orig", 1.5, 1.25), ("opp", 1.25, 1.5))


def win_rect(title):
    import win32gui

    h = win32gui.FindWindow(None, title)
    return list(win32gui.GetWindowRect(h)) if h else None


def launch_pair(pair, cs, es):
    import subprocess

    T = os.environ["RUNNER_TEMP"]
    start = len(P.lines())
    for image in ("chrome.exe", "electron.exe"):
        subprocess.run(
            ["taskkill", "/F", "/IM", image, "/T"],
            capture_output=True,
            check=False,
            timeout=30,
        )
    time.sleep(2)
    subprocess.Popen(
        [
            os.environ["CHROME_EXE"],
            f"--user-data-dir={T}\\chrome-{pair}",
            "--no-first-run",
            "--no-default-browser-check",
            "--force-renderer-accessibility",
            f"--force-device-scale-factor={cs}",
            "--window-position=10,10",
            "--window-size=300,280",
            "--app=http://127.0.0.1:8765/page.html?src=chrome",
        ]
    )
    env = dict(
        os.environ,
        CUA_ELECTRON_SCALE=str(es),
        CUA_ELECTRON_GEOM=f"{int(540 / es)},10,300,280",
    )
    subprocess.Popen([os.environ["ELECTRON_EXE"], os.environ["ELECTRON_APP"]], env=env)
    # Readiness, not a fixed sleep: a cold Chrome start can exceed 10 s. Wait (bounded) for both pages.
    want = {f"web chrome loaded dpr={cs}", f"web electron loaded dpr={es}"}
    for _ in range(90):
        time.sleep(0.5)
        if all(any(w in l for l in P.lines()[start:]) for w in want):
            break
    time.sleep(2)


def scale(M):
    M["closed_tool_window"] = close_title("CUA9 Tool")
    import win32gui

    for pair, cs, es in PAIRS:
        launch_pair(pair, cs, es)
        far_idx = None
        for src, title in (("chrome", "CUA9 Chrome"), ("electron", "CUA9 Electron")):
            k = f"{pair}_{src}"
            M[k + "_rect"] = win_rect(title)
            h = win32gui.FindWindow(None, title)
            if h:
                P.raise_external(h)  # harness: simulate the user focusing the app first
            M[k + "_user_raised_fg"] = bool(h) and P.fg() == h
            s = bind("sc_" + k, title)
            M[k + "_bound"] = s.get("window_title")
            P.call(
                f"sc_{k}_press",
                {
                    "action": "program",
                    "code": "var w=bindApp(); w.press('Scale Target');",
                },
            )
            som = P.call(
                f"sc_{k}_capture",
                {
                    "action": "capture",
                    "mode": "som",
                    "app": "chrome" if src == "chrome" else "electron",
                },
            )
            far = P.find_el(som, "Scale Far")
            M[k + "_far"] = far[:1]
            if far:
                P.call(
                    f"sc_{k}_click_far",
                    {
                        "action": "click",
                        "element": far[0]["index"],
                        "delivery_mode": "foreground",
                        "bring_to_front": True,
                    },
                )
            if src == "chrome":
                far_idx = far[0]["index"] if far else None
        if far_idx is not None:  # bound to Electron now; replay Chrome's index
            P.call(
                f"sc_{pair}_cross_stale",
                {"action": "click", "element": far_idx, "delivery_mode": "foreground"},
            )


def main():
    P.init()
    M = {}
    for name, fn in (
        ("wait", wait_cases),
        ("modeless", modeless),
        ("stale", stale),
        ("scale", scale),
    ):
        try:
            fn(M)
        except Exception as e:  # health: allow BLE001 -- section boundary: a harness crash is recorded with its traceback and graded as failed
            M[name + "_harness_error"] = repr(e)
            M[name + "_harness_traceback"] = traceback.format_exc()[-3000:]
        json.dump(
            M,
            open(os.path.join(P.OUT, "ext_meta.json"), "w", encoding="utf-8"),
            indent=1,
            default=str,
        )
    print("EXTMETA", json.dumps(M, default=str)[:4000])
    print("FINAL fixture log:\n" + "\n".join(P.lines()))


if __name__ == "__main__":
    main()
