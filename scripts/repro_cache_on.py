# python3 repro_cache_on.py https://<worker> <api-key> <disconnect times, e.g. 0.35,0.45,0.55> [--no-drop]
# Redeploy before each run to get new isolates.
import base64, json, secrets, subprocess, sys, threading, time

BASE, KEY = sys.argv[1], sys.argv[2]
CUTS = [float(x) for x in sys.argv[3].split(",")]
DROP = "--no-drop" not in sys.argv
CHANNEL = base64.urlsafe_b64encode(b"production").decode().rstrip("=")

def send(url, max_time=None):
    cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-H", f"x-api-key: {KEY}", url]
    if url.endswith("/events"):
        cmd += ["-X", "POST", "-H", "content-type: application/json", "--data", "{}"]
    if max_time:
        cmd += ["--max-time", str(max_time)]
    return subprocess.run(cmd, capture_output=True, text=True).stdout

check = lambda: f"{BASE}/release-catalogs/fingerprint/ios/{CHANNEL}/{secrets.token_hex(32)}"

for attempt in range(2):
    first = threading.Thread(target=send, args=(f"{BASE}/events", CUTS[attempt % len(CUTS)] if DROP else None))
    first.start()
    time.sleep(0.1)
    during = []
    others = [threading.Thread(target=lambda: during.append(send(check()))) for _ in range(4)]
    for t in others:
        t.start()
    for t in others:
        t.join()
    first.join()
    time.sleep(0.5)
    print(json.dumps({"during": sorted(during), "later": [send(check()) for _ in range(4)]}), flush=True)
