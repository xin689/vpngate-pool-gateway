#!/usr/bin/env python3
"""Harvest candidate nodes from the VPN Gate public server list.

VPN Gate (https://www.vpngate.net) publishes its volunteer relay servers
as a public CSV. This script downloads that list, filters it, and prints
a ranked candidate table. It only *lists* candidates — it does not
connect to anything, and it writes no credentials anywhere.

Standard library only. Examples:

    python3 harvest.py                      # top 20 overall
    python3 harvest.py --country JP --top 10
    python3 harvest.py --country US --min-speed 50 --max-sessions 50
    python3 harvest.py --json > candidates.json

Volunteer nodes drift and disappear without notice. Treat every row as
ephemeral: re-harvest before use, health-check before trusting, and
never route banking or important accounts through a volunteer relay.
"""

import argparse
import csv
import io
import json
import sys
import urllib.request

API_URL = "https://www.vpngate.net/api/iphone/"


def fetch_rows(url: str = API_URL, timeout: int = 30) -> list[dict]:
    """Download the VPN Gate CSV and return it as a list of dicts.

    The feed wraps the CSV in comment lines starting with '*' and a
    header line starting with '#'. Both are stripped before parsing.
    """
    request = urllib.request.Request(
        url, headers={"User-Agent": "vpngate-pool-gateway/harvest.py"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        text = response.read().decode("utf-8", errors="replace")

    lines = []
    for line in text.splitlines():
        if line.startswith("*"):
            continue
        if line.startswith("#"):
            line = line[1:]
        if line.strip():
            lines.append(line)

    reader = csv.DictReader(io.StringIO("\n".join(lines)))
    return list(reader)


def to_int(value: str, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def filter_rows(
    rows: list[dict],
    country: str | None,
    min_speed_mbps: float,
    max_sessions: int | None,
    min_uptime_days: float,
) -> list[dict]:
    """Keep rows matching the filters, normalised to plain fields.

    Speed in the feed is bits/sec; uptime is milliseconds. Both are
    converted here so the rest of the script (and its output) speaks
    Mbps and days.
    """
    kept = []
    for row in rows:
        code = (row.get("CountryShort") or "").strip().upper()
        if country and code != country.upper():
            continue
        speed_mbps = to_int(row.get("Speed")) / 1_000_000
        if speed_mbps < min_speed_mbps:
            continue
        sessions = to_int(row.get("NumVpnSessions"))
        if max_sessions is not None and sessions > max_sessions:
            continue
        uptime_days = to_int(row.get("Uptime")) / 86_400_000
        if uptime_days < min_uptime_days:
            continue
        kept.append(
            {
                "host": (row.get("HostName") or "").strip(),
                "ip": (row.get("IP") or "").strip(),
                "country": code,
                "country_name": (row.get("CountryLong") or "").strip(),
                "speed_mbps": round(speed_mbps, 1),
                "ping_ms": to_int(row.get("Ping"), default=-1),
                "sessions": sessions,
                "uptime_days": round(uptime_days, 1),
                "operator": (row.get("Operator") or "").strip(),
                "has_openvpn_config": bool(
                    (row.get("OpenVPN_ConfigData_Base64") or "").strip()
                ),
            }
        )
    # Fastest first; ping breaks ties (unknown ping sorts last).
    kept.sort(key=lambda r: (-r["speed_mbps"], r["ping_ms"] < 0, r["ping_ms"]))
    return kept


def print_table(rows: list[dict]) -> None:
    header = f"{'HOST':<28} {'COUNTRY':<8} {'MBPS':>7} {'PING':>6} {'SESS':>5} {'UPTIME_D':>9}"
    print(header)
    print("-" * len(header))
    for r in rows:
        ping = str(r["ping_ms"]) if r["ping_ms"] >= 0 else "-"
        print(
            f"{r['host']:<28} {r['country']:<8} {r['speed_mbps']:>7} "
            f"{ping:>6} {r['sessions']:>5} {r['uptime_days']:>9}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--country", help="two-letter country code, e.g. JP, US")
    parser.add_argument(
        "--min-speed", type=float, default=0.0, help="minimum speed in Mbps"
    )
    parser.add_argument(
        "--max-sessions",
        type=int,
        default=None,
        help="drop nodes with more current sessions than this",
    )
    parser.add_argument(
        "--min-uptime-days",
        type=float,
        default=0.0,
        help="drop nodes younger than this (fresh nodes die young)",
    )
    parser.add_argument("--top", type=int, default=20, help="rows to print")
    parser.add_argument("--json", action="store_true", help="emit JSON instead")
    args = parser.parse_args(argv)

    try:
        rows = fetch_rows()
    except Exception as exc:  # network, HTTP, decode — all fatal here
        print(f"Failed to fetch VPN Gate list: {exc}", file=sys.stderr)
        return 1

    candidates = filter_rows(
        rows,
        country=args.country,
        min_speed_mbps=args.min_speed,
        max_sessions=args.max_sessions,
        min_uptime_days=args.min_uptime_days,
    )[: args.top]

    if not candidates:
        print("No candidates matched. Loosen the filters and retry.",
              file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(candidates, indent=2, ensure_ascii=False))
    else:
        print_table(candidates)
        print(
            f"\n{len(candidates)} candidate(s). Volunteer nodes drift and "
            "vanish — health-check before use (see healthcheck.sh), and "
            "never route banking or important accounts through them."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
