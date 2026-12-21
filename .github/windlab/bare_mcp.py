"""Bare cua-driver checks with no Hermes code: CLI --version/manifest/doctor, then `<exe> mcp` stdio JSON-RPC
(initialize, tools/list, tools/call health_report). Usage: python bare_mcp.py <exe> <out_dir>. Stdlib only.
Prints BAREMCP summary lines; full raw responses go to <out_dir>/bare_mcp.json."""

import json, os, queue, subprocess, sys, threading, time

EXE, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
ENV = dict(os.environ, CUA_DRIVER_RS_TELEMETRY_ENABLED="0")
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
res = {"exe": EXE}


def cli(*args, timeout=60):
    t = time.time()
    try:
        p = subprocess.run([EXE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, env=ENV, stdin=subprocess.DEVNULL, creationflags=FLAGS)
        return {"rc": p.returncode, "stdout": p.stdout[-6000:], "stderr": p.stderr[-3000:], "secs": round(time.time() - t, 2)}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"error": f"{type(e).__name__}: {e}", "secs": round(time.time() - t, 2)}


res["version"] = cli("--version")
res["manifest"] = cli("manifest")
res["doctor_cli"] = cli("doctor", timeout=120)

p = subprocess.Popen([EXE, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                     encoding="utf-8", errors="replace", bufsize=1, env=ENV, creationflags=FLAGS)
lines: "queue.Queue[str]" = queue.Queue()
threading.Thread(target=lambda: [lines.put(ln) for ln in p.stdout], daemon=True).start()
err: list = []
threading.Thread(target=lambda: [err.append(ln) for ln in p.stderr], daemon=True).start()


def rpc(mid, method, params=None, timeout=60):
    msg = {"jsonrpc": "2.0", "method": method, **({"id": mid} if mid is not None else {}), **({"params": params} if params is not None else {})}
    t = time.time()
    p.stdin.write(json.dumps(msg) + "\n")
    p.stdin.flush()
    if mid is None:
        return None
    while time.time() - t < timeout:
        try:
            ln = lines.get(timeout=max(0.1, timeout - (time.time() - t)))
        except queue.Empty:
            break
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if r.get("id") == mid:
            r["_secs"] = round(time.time() - t, 2)
            return r
    return {"error": f"timeout after {timeout}s", "_secs": round(time.time() - t, 2)}


try:
    res["initialize"] = rpc(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                              "clientInfo": {"name": "windlab-bare", "version": "0"}})
    rpc(None, "notifications/initialized")
    tl = rpc(2, "tools/list")
    names = sorted(t["name"] for t in (tl.get("result") or {}).get("tools", []))
    res["tools"] = names
    res["health_report"] = rpc(3, "tools/call", {"name": "health_report", "arguments": {}}, timeout=120)
finally:
    p.stdin.close()
    try:
        p.wait(15)
    except subprocess.TimeoutExpired:
        p.kill()
    time.sleep(0.5)
    res["mcp_rc"] = p.returncode
    res["mcp_stderr_tail"] = "".join(err)[-3000:]

hr = (res.get("health_report") or {}).get("result") or {}
sc = hr.get("structuredContent") or {}
if not sc:
    for c in hr.get("content") or []:
        if c.get("type") == "text":
            try:
                sc = json.loads(c["text"])
                break
            except ValueError:
                pass
res["health_structured"] = sc
json.dump(res, open(os.path.join(OUT, "bare_mcp.json"), "w", encoding="utf-8"), indent=1)
srv = ((res.get("initialize") or {}).get("result") or {}).get("serverInfo")
print("BAREMCP version", res["version"].get("stdout", "").strip(), "| manifest rc", res["manifest"].get("rc"),
      "| doctor_cli rc", res["doctor_cli"].get("rc", res["doctor_cli"].get("error")))
print("BAREMCP initialize serverInfo", srv, "protocol", ((res.get("initialize") or {}).get("result") or {}).get("protocolVersion"))
print("BAREMCP tools", len(names), "health_report" in names)
print("BAREMCP health_report isError", hr.get("isError"), "overall", sc.get("overall"), "schema", sc.get("schema_version"),
      "driver_version", sc.get("driver_version"))
for c in sc.get("checks") or []:
    print("BAREMCP check", c.get("status"), c.get("name"), str(c.get("message", ""))[:160])
print("BAREMCP mcp_rc", res["mcp_rc"])
