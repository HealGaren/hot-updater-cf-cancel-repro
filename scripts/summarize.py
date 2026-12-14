# Counts the failures in the output of the repro scripts.
# usage: python3 scripts/summarize.py <output file>...
# A status other than 200 or 404 is a failure.
import json, sys

attempts = attempts_with_failure = requests = 0
failures = {}
for path in sys.argv[1:]:
    for line in open(path):
        if not line.strip():
            continue
        attempt = json.loads(line)
        if "results" in attempt:
            statuses = [r["status"] for r in attempt["results"]]
        else:
            statuses = attempt["during"] + attempt["later"]
        failed = [s for s in statuses if s not in ("200", "404")]
        attempts += 1
        requests += len(statuses)
        attempts_with_failure += bool(failed)
        for status in failed:
            failures[status] = failures.get(status, 0) + 1

print(f"attempts: {attempts}, attempts with a failure: {attempts_with_failure}")
print(f"requests: {requests}, failed: {sum(failures.values())}", dict(sorted(failures.items())))
