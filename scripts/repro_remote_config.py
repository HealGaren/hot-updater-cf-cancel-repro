# Disconnects one of several concurrent GET /remote-config, then sends 4 more.
# usage: python3 repro_remote_config.py https://<worker> <api-key> <disconnect times, e.g. 0.5,0.7,0.9> [--no-drop]
# Redeploy before each run. The script first sends 8 fetches without disconnecting, so the isolates they reach
# finish the schema check before any disconnect. Each attempt then waits 6 s, so the Worker's 5-second
# Remote Config cache has expired and the next fetch reads D1.
import json, subprocess, sys, threading, time

BASE, KEY = sys.argv[1], sys.argv[2]
CUTS = [float(x) for x in sys.argv[3].split(",")]
DROP = "--no-drop" not in sys.argv
URL = f"{BASE}/remote-config"

def get(max_time=None):
    cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "-H", f"x-api-key: {KEY}", URL]
    if max_time:
        cmd += ["--max-time", str(max_time)]
    return subprocess.run(cmd, capture_output=True, text=True).stdout

warm = [threading.Thread(target=get) for _ in range(8)]
for t in warm:
    t.start()
for t in warm:
    t.join()

for attempt in range(24):
    time.sleep(6)
    first = threading.Thread(target=get, args=(CUTS[attempt % len(CUTS)] if DROP else None,))
    first.start()
    time.sleep(0.1)
    during = []
    others = [threading.Thread(target=lambda: during.append(get())) for _ in range(4)]
    for t in others:
        t.start()
    for t in others:
        t.join()
    first.join()
    time.sleep(0.5)
    print(json.dumps({"during": sorted(during), "later": [get() for _ in range(4)]}), flush=True)
