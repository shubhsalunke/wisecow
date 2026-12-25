#!/usr/bin/env python3
"""Application Health Checker (Problem Statement 2 - Objective 4).

Checks the availability and uptime of one or more HTTP/HTTPS endpoints by
inspecting HTTP status codes, handling network/TLS/timeout errors, and
reporting each target clearly as UP or DOWN.

Uses only the Python 3 standard library.

Exit codes:
  0 - All checked applications are UP
  1 - One or more checks reported DOWN
  2 - Invalid CLI arguments
"""

from __future__ import annotations

import argparse
import json
import ssl
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


@dataclass
class CheckResult:
    timestamp: str
    url: str
    status: str  # "UP" or "DOWN"
    http_code: Optional[int]
    response_time_ms: float
    attempts: int
    reason: str


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def parse_expected_codes(spec: str) -> set[int]:
    """Parse comma-separated status codes or inclusive ranges (e.g. '200,204,300-399')."""
    codes: set[int] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-", 1)
            try:
                start, end = int(bounds[0]), int(bounds[1])
            except ValueError as exc:
                raise ValueError(f"Invalid status code range: '{token}'") from exc
            if not (100 <= start <= end <= 599):
                raise ValueError(f"Status code range out of bounds (100-599): '{token}'")
            codes.update(range(start, end + 1))
        else:
            try:
                code = int(token)
            except ValueError as exc:
                raise ValueError(f"Invalid status code: '{token}'") from exc
            if not (100 <= code <= 599):
                raise ValueError(f"Status code out of bounds (100-599): '{token}'")
            codes.add(code)
    if not codes:
        raise ValueError("At least one expected HTTP status code must be provided.")
    return codes


def build_opener(follow_redirects: bool, insecure: bool) -> urllib.request.OpenerDirector:
    handlers: list[urllib.request.BaseHandler] = []
    if insecure:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        handlers.append(urllib.request.HTTPSHandler(context=ctx))
    if not follow_redirects:
        handlers.append(_NoRedirectHandler())
    return urllib.request.build_opener(*handlers)


def check_url(
    url: str,
    opener: urllib.request.OpenerDirector,
    expected_codes: set[int],
    timeout: float,
    retries: int,
    retry_delay: float,
) -> CheckResult:
    max_attempts = 1 + max(0, retries)
    last_http_code: Optional[int] = None
    last_reason = "Unknown error"
    last_latency_ms = 0.0

    for attempt in range(1, max_attempts + 1):
        req = urllib.request.Request(
            url,
            method="GET",
            headers={"User-Agent": "wisecow-app-health-checker/1.0"},
        )
        start = time.monotonic()
        try:
            with opener.open(req, timeout=timeout) as resp:
                elapsed_ms = (time.monotonic() - start) * 1000.0
                code = resp.status
                last_http_code = code
                last_latency_ms = round(elapsed_ms, 2)
                if code in expected_codes:
                    return CheckResult(
                        timestamp=utc_now_iso(),
                        url=url,
                        status="UP",
                        http_code=code,
                        response_time_ms=last_latency_ms,
                        attempts=attempt,
                        reason=resp.reason or "OK",
                    )
                last_reason = f"Unexpected HTTP status {code}"
        except urllib.error.HTTPError as err:
            elapsed_ms = (time.monotonic() - start) * 1000.0
            last_http_code = err.code
            last_latency_ms = round(elapsed_ms, 2)
            # Treat expected error/redirect codes (e.g. 301/302 with --no-follow-redirects) as UP.
            if err.code in expected_codes:
                return CheckResult(
                    timestamp=utc_now_iso(),
                    url=url,
                    status="UP",
                    http_code=err.code,
                    response_time_ms=last_latency_ms,
                    attempts=attempt,
                    reason=err.reason or "OK",
                )
            last_reason = f"HTTP {err.code}: {err.reason}"
        except urllib.error.URLError as err:
            elapsed_ms = (time.monotonic() - start) * 1000.0
            last_http_code = None
            last_latency_ms = round(elapsed_ms, 2)
            last_reason = f"Connection error: {err.reason}"
        except TimeoutError:
            elapsed_ms = (time.monotonic() - start) * 1000.0
            last_http_code = None
            last_latency_ms = round(elapsed_ms, 2)
            last_reason = f"Request timed out after {timeout}s"
        except Exception as err:  # pylint: disable=broad-except
            elapsed_ms = (time.monotonic() - start) * 1000.0
            last_http_code = None
            last_latency_ms = round(elapsed_ms, 2)
            last_reason = f"{type(err).__name__}: {err}"

        if attempt < max_attempts and retry_delay > 0:
            time.sleep(retry_delay)

    return CheckResult(
        timestamp=utc_now_iso(),
        url=url,
        status="DOWN",
        http_code=last_http_code,
        response_time_ms=last_latency_ms,
        attempts=max_attempts,
        reason=last_reason,
    )


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_result_line(res: CheckResult) -> str:
    code_str = str(res.http_code) if res.http_code is not None else "N/A"
    return (
        f"[{res.timestamp}] [{res.status:4s}] {res.url} "
        f"code={code_str} latency={res.response_time_ms:.1f}ms "
        f"attempts={res.attempts} reason={res.reason}"
    )


def append_log(log_file: Optional[Path], line: str) -> None:
    if log_file is None:
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check application HTTP/HTTPS health and uptime."
    )
    parser.add_argument(
        "urls",
        nargs="*",
        help="Target application URL(s) to check.",
    )
    parser.add_argument(
        "--url",
        dest="extra_urls",
        action="append",
        default=[],
        help="Additional target URL (can be passed multiple times).",
    )
    parser.add_argument(
        "--expected-status",
        default="200-399",
        help="Allowed HTTP status codes/ranges for UP state (default: 200-399).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Per-request timeout in seconds (default: 5.0).",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=1,
        help="Number of retries after a failed attempt (default: 1).",
    )
    parser.add_argument(
        "--retry-delay",
        type=float,
        default=1.0,
        help="Seconds to wait between retries (default: 1.0).",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.0,
        help="Seconds between check rounds (0 runs once and exits; default: 0).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=0,
        help="Number of check rounds when --interval > 0 (0 = run until Ctrl+C).",
    )
    parser.add_argument(
        "--no-follow-redirects",
        action="store_true",
        help="Do not automatically follow HTTP 3xx redirects.",
    )
    parser.add_argument(
        "-k",
        "--insecure",
        action="store_true",
        help="Skip TLS certificate verification (useful for self-signed certs).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON.",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Optional path to append timestamped check results.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    targets = list(dict.fromkeys([*args.urls, *args.extra_urls]))
    if not targets:
        print("Error: Provide at least one URL to check.", file=sys.stderr)
        return 2

    if args.timeout <= 0 or args.retries < 0 or args.retry_delay < 0 or args.interval < 0 or args.count < 0:
        print("Error: Numeric options must be non-negative (and --timeout > 0).", file=sys.stderr)
        return 2

    for url in targets:
        if not (url.startswith("http://") or url.startswith("https://")):
            print(f"Error: URL must start with http:// or https:// (got '{url}')", file=sys.stderr)
            return 2

    try:
        expected_codes = parse_expected_codes(args.expected_status)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    opener = build_opener(follow_redirects=not args.no_follow_redirects, insecure=args.insecure)
    stats: dict[str, dict[str, int]] = {u: {"checks": 0, "up": 0, "down": 0} for u in targets}
    all_results: list[CheckResult] = []
    any_down = False

    rounds_limit = args.count if args.interval > 0 else 1
    round_num = 0

    try:
        while rounds_limit == 0 or round_num < rounds_limit:
            round_num += 1
            round_results: list[CheckResult] = []
            for url in targets:
                res = check_url(
                    url=url,
                    opener=opener,
                    expected_codes=expected_codes,
                    timeout=args.timeout,
                    retries=args.retries,
                    retry_delay=args.retry_delay,
                )
                stats[url]["checks"] += 1
                if res.status == "UP":
                    stats[url]["up"] += 1
                else:
                    stats[url]["down"] += 1
                    any_down = True
                round_results.append(res)
                all_results.append(res)

                line = format_result_line(res)
                append_log(args.log_file, line)
                if not args.json:
                    stream = sys.stdout if res.status == "UP" else sys.stderr
                    print(line, file=stream, flush=True)

            if rounds_limit == 0 or round_num < rounds_limit:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        if not args.json:
            print("\nMonitoring interrupted by user.", file=sys.stderr)

    summary = {
        url: {
            **data,
            "uptime_pct": round((data["up"] / data["checks"]) * 100.0, 2) if data["checks"] else 0.0,
        }
        for url, data in stats.items()
    }

    if args.json:
        print(json.dumps({"results": [asdict(r) for r in all_results], "summary": summary}, indent=2))
    elif round_num > 1:
        print("\n--- Uptime Summary ---")
        for url, data in summary.items():
            print(
                f"{url}: {data['up']}/{data['checks']} UP "
                f"({data['uptime_pct']:.2f}% uptime)"
            )

    return 1 if any_down else 0


if __name__ == "__main__":
    sys.exit(main())
