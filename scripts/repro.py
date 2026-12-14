# Disconnects one of several concurrent update checks for one URL, then sends 4 more.
# usage: python3 repro.py https://<worker> <api-key> <disconnect times, e.g. 0.5,0.7,0.9> [--no-drop]
# Redeploy before each run. The script first sends 8 update checks without disconnecting, so the isolates
# they reach finish the schema check before any disconnect (scenario 2 covers a cancel during that check).
import base64, json, secrets, subprocess, sys, threading, time

BASE, KEY = sys.argv[1], sys.argv[2]
CUTS = [float(x) for x in sys.argv[3].split(",")]
DROP = "--no-drop" not in sys.argv
CHANNEL = base64.urlsafe_b64encode(b"production").decode().rstrip("=")

def get(url, max_time=None):
    cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-H", f"x-api-key: {KEY}", url]
    if max_time:
        cmd += ["--max-time", str(max_time)]
    return subprocess.run(cmd, capture_output=True, text=True).stdout

warm = [threading.Thread(target=get, args=(f"{BASE}/release-catalogs/fingerprint/ios/{CHANNEL}/{secrets.token_hex(32)}",)) for _ in range(8)]
for t in warm:
    t.start()
for t in warm:
    t.join()
time.sleep(1)

for attempt in range(24):
    url = f"{BASE}/release-catalogs/fingerprint/ios/{CHANNEL}/{secrets.token_hex(32)}"
    first = threading.Thread(target=get, args=(url, CUTS[attempt % len(CUTS)] if DROP else None))
    first.start()
    time.sleep(0.1)
    during = []
    others = [threading.Thread(target=lambda: during.append(get(url))) for _ in range(4)]
    for t in others:
        t.start()
    for t in others:
        t.join()
    first.join()
    time.sleep(0.5)
    print(json.dumps({"during": sorted(during), "later": [get(url) for _ in range(4)]}), flush=True)
