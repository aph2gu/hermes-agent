"""Separate, unscored check: Hermes `computer-use doctor` and the driver's bare vs legacy MCP surfaces.

Disposable macOS CI only. No model, no permission changes (read-only MCP calls). Run from the arm checkout root:

  python doctor_probe.py

Env: HERMES_CUA_DRIVER_CMD (pinned driver), PROBE_OUT. Writes PROBE_OUT/doctor/doctor.json plus raw outputs.
"""
import json
import os
import select
import subprocess
import sys
import time

READ_ONLY_CALLS = ("health_report", "check_permissions", "list_apps")


def run(cmd, timeout=60):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return {"cmd": cmd, "rc": p.returncode, "stdout": p.stdout[-20000:], "stderr": p.stderr[-4000:]}
    except (OSError, subprocess.SubprocessError) as e:
        return {"cmd": cmd, "error": repr(e)}


def rpc(proc, msg_id, method, params, timeout=20.0):
    msg = {"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params}
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    end = time.time() + timeout
    while time.time() < end:
        ready, _, _ = select.select([proc.stdout], [], [], max(0.0, end - time.time()))
        if not ready:
            break
        line = proc.stdout.readline()
        if not line:
            return {"error": "eof"}
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if obj.get("id") == msg_id:
            return obj
    return {"error": f"timeout after {timeout}s"}


def summarize_call(resp):
    res = resp.get("result") or {}
    sc = res.get("structuredContent")
    text = " ".join(c.get("text", "") for c in res.get("content") or [] if isinstance(c, dict))[:1500]
    return {"isError": res.get("isError"), "error": resp.get("error"), "structured_keys": sorted(sc) if isinstance(sc, dict)
            else None, "overall": sc.get("overall") if isinstance(sc, dict) else None,
            "structured": sc if isinstance(sc, dict) and len(json.dumps(sc)) < 6000 else None, "text": text}


def mcp_surface(driver, args):
    out = {"argv": [driver, *args]}
    try:
        proc = subprocess.Popen([driver, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, bufsize=1)
    except OSError as e:
        return {**out, "error": repr(e)}
    try:
        init = rpc(proc, 1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                           "clientInfo": {"name": "macab-doctor-probe", "version": "1"}})
        out["server_info"] = (init.get("result") or {}).get("serverInfo") or init.get("error")
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        tools = rpc(proc, 2, "tools/list", {})
        names = sorted(t.get("name") for t in (tools.get("result") or {}).get("tools") or [])
        out["tools"] = names
        out["tools_error"] = tools.get("error")
        out["calls"] = {}
        for i, name in enumerate(READ_ONLY_CALLS, start=3):
            resp = rpc(proc, i, "tools/call", {"name": name, "arguments": {}}, timeout=30.0)
            out["calls"][name] = {"listed": name in names, **summarize_call(resp)}
    finally:
        proc.kill()
        proc.wait(timeout=10)
    return out


def main():
    driver = os.environ["HERMES_CUA_DRIVER_CMD"]
    out_dir = os.path.join(os.environ["PROBE_OUT"], "doctor")
    os.makedirs(out_dir, exist_ok=True)
    head = run(["git", "rev-parse", "HEAD"], timeout=30).get("stdout", "").strip()
    report = {"head": head, "expected": os.environ.get("PR_SHA"), "driver": driver,
              "version": run([driver, "--version"], timeout=30)}
    man = run([driver, "manifest"], timeout=30)
    try:
        manifest = json.loads(man.get("stdout") or "null")
    except ValueError:
        manifest = None
    report["manifest_rc"] = man.get("rc")
    report["manifest_binary_version"] = (manifest or {}).get("binary_version")
    report["manifest_mcp_invocation"] = (manifest or {}).get("mcp_invocation")
    report["bare_mcp"] = mcp_surface(driver, ["mcp"])
    report["legacy_mcp"] = mcp_surface(driver, ["mcp", "--legacy-mcp"])
    bare, legacy = set(report["bare_mcp"].get("tools") or []), set(report["legacy_mcp"].get("tools") or [])
    report["only_in_legacy"], report["only_in_bare"] = sorted(legacy - bare), sorted(bare - legacy)
    sys.path.insert(0, os.getcwd())
    from tools.computer_use import cua_backend_driver as drv
    report["hermes_resolved_mcp_invocation"] = list(drv._resolve_mcp_invocation(driver))
    report["hermes_module"] = drv.__file__
    # Hermes's own doctor, both as a library call and through the real CLI entry (report only).
    report["doctor_cli_json"] = run([sys.executable, "-m", "hermes_cli.main", "computer-use", "doctor", "--json"], timeout=180)
    report["doctor_cli_text"] = run([sys.executable, "-m", "hermes_cli.main", "computer-use", "doctor"], timeout=180)
    report["status_cli"] = run([sys.executable, "-m", "hermes_cli.main", "computer-use", "status"], timeout=120)
    try:
        report["doctor_json_parsed"] = json.loads(report["doctor_cli_json"].get("stdout") or "null")
    except ValueError:
        report["doctor_json_parsed"] = None
    with open(os.path.join(out_dir, "doctor.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, default=str)
    d = report["doctor_json_parsed"] or {}
    print("DOCTOR_SUMMARY", json.dumps({
        "head": head[:12], "version": report["version"].get("stdout", "").strip(),
        "mcp_invocation": report["manifest_mcp_invocation"], "hermes_invocation": report["hermes_resolved_mcp_invocation"],
        "bare_tools": len(bare), "legacy_tools": len(legacy), "only_in_legacy": report["only_in_legacy"][:40],
        "only_in_bare": report["only_in_bare"][:40],
        "bare_calls": {k: (v.get("isError"), v.get("overall")) for k, v in (report["bare_mcp"].get("calls") or {}).items()},
        "doctor_rc": report["doctor_cli_json"].get("rc"), "doctor_overall": d.get("overall") if isinstance(d, dict) else None,
    }, default=str)[:3000])


if __name__ == "__main__":
    main()
