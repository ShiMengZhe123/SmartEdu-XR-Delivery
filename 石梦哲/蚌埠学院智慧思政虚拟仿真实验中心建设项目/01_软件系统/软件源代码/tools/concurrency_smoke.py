"""Small local HTTP concurrency smoke test; not a production load test."""

from __future__ import annotations

import argparse
import concurrent.futures
import time
import urllib.request


parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8010/api/v1/health/")
parser.add_argument("--requests", type=int, default=40)
parser.add_argument("--workers", type=int, default=8)
args = parser.parse_args()


def request_once():
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(args.url, timeout=10) as response:
            body = response.read()
            return response.status, len(body), time.perf_counter() - started
    except Exception as error:
        return type(error).__name__, 0, time.perf_counter() - started


with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
    results = list(pool.map(lambda _: request_once(), range(args.requests)))

success = [item for item in results if item[0] == 200]
latencies = sorted(item[2] for item in results)
report = {
    "url": args.url,
    "requests": args.requests,
    "workers": args.workers,
    "success": len(success),
    "failed": len(results) - len(success),
    "min_seconds": round(min(latencies), 4),
    "p50_seconds": round(latencies[len(latencies) // 2], 4),
    "max_seconds": round(max(latencies), 4),
    "scope": "single-process local smoke; not production capacity validation",
}
print(report)
raise SystemExit(0 if len(success) == len(results) else 1)
