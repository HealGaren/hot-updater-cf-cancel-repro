# Disconnects the first update check of a new isolate, then sends one update check every 0.5 s for 45 s, each with a new URL.
# usage: python3 repro_first_request.py https://<worker> <api-key> <disconnect time, or "none">
# Redeploy before each run, so the disconnected request is the first request of a new isolate.
import base64, json, secrets, subprocess, sys, threading, time

BASE, KEY, CUT = sys.argv[1], sys.argv[2], sys.argv[3]
CHANNEL = base64.urlsafe_b64encode(b"production").decode().rstrip("=")
url = lambda: f"{BASE}/release-catalogs/fingerprint/ios/{CHANNEL}/{secrets.token_hex(32)}"

def send(max_time=None):
    cmd = ["curl", "-s", "-o", "/dev/null", "-D", "-", "-w", "\n%{http_code}", "-H", f"x-api-key: {KEY}", url()]
    if max_time:
        cmd += ["--max-time", str(max_time)]
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    status = out.strip().splitlines()[-1] if out.strip() else "000"
    ray = [l.split(":", 1)[1].strip() for l in out.splitlines() if l.lower().startswith("cf-ray:")]
    return status, ray[0] if ray else "-"

t0 = time.time()
first = {}
th = threading.Thread(target=lambda: first.update(zip(("status", "ray"), send(None if CUT == "none" else float(CUT)))))
th.start()
time.sleep(0.1)
results, threads = [], []
for i in range(90):
    def run(i=i):
        start = time.time() - t0
        status, ray = send()
        results.append({"t": round(start, 2), "status": status, "ray": ray})
    t = threading.Thread(target=run); t.start(); threads.append(t)
    time.sleep(0.5)
for t in threads: t.join()
th.join()
results.sort(key=lambda r: r["t"])
fails = [r for r in results if r["status"] not in ("200", "404")]
print(json.dumps({"cut": CUT, "first": first, "n": len(results), "failed": len(fails),
                  "first_fail_t": fails[0]["t"] if fails else None, "last_fail_t": fails[-1]["t"] if fails else None,
                  "results": results}), flush=True)
