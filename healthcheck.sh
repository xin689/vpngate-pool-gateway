#!/usr/bin/env bash
# Health-check skeleton for VPN Gate candidate nodes.
#
# Reads candidate IPs (one per line) from a file or stdin and reports,
# for each: TCP reachability on the OpenVPN port and ICMP latency.
# It deliberately does NOT connect a tunnel or change any routing —
# wire your own connect step (OpenVPN client, namespace, proxy) around
# the survivors, then verify the exit IP through the tunnel with:
#     curl https://api.ipify.org
#
# Usage:
#   python3 harvest.py --country JP --json | jq -r '.[].ip' > candidates.txt
#   bash healthcheck.sh candidates.txt
#   bash healthcheck.sh < candidates.txt
#
# Environment:
#   PORT     TCP port to probe (default 1194, OpenVPN)
#   TIMEOUT  per-probe timeout in seconds (default 3)
set -uo pipefail

PORT="${PORT:-1194}"
TIMEOUT="${TIMEOUT:-3}"
INPUT="${1:-/dev/stdin}"

probe_tcp() {
  local ip="$1"
  timeout "$TIMEOUT" bash -c "exec 3<>/dev/tcp/${ip}/${PORT}" 2>/dev/null
}

probe_ping() {
  local ip="$1"
  ping -c 1 -W "$TIMEOUT" "$ip" 2>/dev/null \
    | awk -F'time=' '/time=/{split($2, a, " "); print a[1]}'
}

printf '%-18s %-10s %-10s\n' "IP" "TCP:${PORT}" "PING_MS"
alive=0
total=0
while IFS= read -r ip || [ -n "$ip" ]; do
  # Trim whitespace; skip blanks and comments.
  ip="$(printf '%s' "$ip" | tr -d '[:space:]')"
  [ -z "$ip" ] && continue
  case "$ip" in \#*) continue ;; esac
  total=$((total + 1))

  if probe_tcp "$ip"; then
    tcp="open"
    alive=$((alive + 1))
  else
    tcp="closed"
  fi
  ms="$(probe_ping "$ip")"
  [ -z "$ms" ] && ms="-"
  printf '%-18s %-10s %-10s\n' "$ip" "$tcp" "$ms"
done < "$INPUT"

echo "---"
echo "${alive}/${total} candidate(s) reachable on TCP ${PORT}."
echo "Reminder: reachable now != alive in an hour. Re-check before use,"
echo "verify the tunnel exit IP after connecting, and keep banking and"
echo "important accounts off volunteer relays entirely."
