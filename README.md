# VPN Gate Pool Gateway

Harvest and health-check volunteer relay nodes from the public
[VPN Gate](https://www.vpngate.net) server list, so you can maintain a
small pool of fallback exits instead of betting on a single node.
`harvest.py` pulls the public CSV API, filters by country / speed /
session count / uptime, and prints a ranked candidate list;
`healthcheck.sh` probes the survivors for reachability before you
connect anything.

## 中文简介

VPN Gate 志愿节点池收割与健康检查：拉公开 CSV 接口，按国家、速度、
会话数、在线时长过滤出候选节点，再逐个测连通性，维护一个可轮换的
备用出口池。志愿节点会漂移、随时下线——这是设计前提，不是故障；
银行与重要账号永远不要走志愿中继。

## Read this first: volunteer-node discipline

- **Nodes drift and vanish.** A volunteer relay is someone's home or
  office connection. Its IP changes, its owner reboots it, it disappears
  mid-session. Any design that assumes a node stays up is broken;
  re-harvest on a schedule and keep several candidates warm.
- **Never route sensitive accounts through a volunteer relay.** Banking,
  payment, primary email, anything with a session worth stealing stays
  on exits you control. The relay operator can see connection metadata
  and any non-TLS traffic.
- **Sanitise `.ovpn` files against an allowlist before use.** A config
  from the feed can carry directives that run local commands (`up`,
  `down`, `script-security`, `plugin`, `management`, …). Strip every
  directive you did not explicitly allow; never feed a raw downloaded
  config to a root-owned OpenVPN client.
- **Verify the exit, not the log.** "Connected" in a client log proves
  nothing. After connecting, `curl https://api.ipify.org` through the
  tunnel must print the node's IP, and DNS must resolve through the
  tunnel too, or you are leaking.

## Features

- Pure-standard-library harvester — no `pip install` step.
- Filters: country code, minimum speed (Mbps), maximum current
  sessions, minimum uptime in days (fresh nodes die young).
- Ranked output as a table or JSON for piping into other tooling.
- Health-check skeleton: TCP probe + ping per candidate, with the
  connect step deliberately left to you (OpenVPN client, network
  namespace, or proxy wrapper).
- No node IPs, passwords or downloaded configs are stored in this repo;
  `.gitignore` excludes harvest output and `*.ovpn` files.

## Install / Usage

```bash
# Ranked candidates, top 20 overall
python3 harvest.py

# Japanese nodes, at least 50 Mbps, not overloaded, alive > 7 days
python3 harvest.py --country JP --min-speed 50 --max-sessions 50 \
  --min-uptime-days 7 --top 10

# Machine-readable, then health-check the survivors
python3 harvest.py --country US --json > candidates.json
python3 -c "import json; [print(r['ip']) for r in json.load(open('candidates.json'))]" \
  > candidates.txt
bash healthcheck.sh candidates.txt
```

Typical pool loop: harvest every 30–60 minutes, health-check, keep the
best few, connect to one, verify the exit IP through the tunnel, and
rotate when it dies. Expect churn; log which nodes survived how long if
you want to learn your local pool's half-life.

## Repository structure

```
.
├── harvest.py       # VPN Gate CSV harvester + filters (stdlib only)
├── healthcheck.sh   # TCP/ping probe skeleton for candidates
├── LICENSE
└── .gitignore       # harvest output and *.ovpn stay out of git
```

## Roadmap

- `.ovpn` allowlist sanitiser as a standalone script with tests.
- Optional exit-IP + DNS-leak verification step after connecting.
- Pool state file (first seen / last alive / death count) for ranking
  by observed survival instead of advertised speed.
- Example systemd timer units for scheduled harvest + health-check.

## Contributing

Issues and pull requests are welcome. Keep the safety posture intact:
no committed node lists or credentials, no raw-config execution paths,
and the sensitive-account warning stays in the README.

## License

MIT — see [LICENSE](LICENSE).
