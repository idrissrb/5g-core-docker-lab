# 5G Core Docker Lab

A complete 5G standalone network running on one Linux PC, built with open-source tools:

| Part | Tool |
|---|---|
| 5G Core (AMF, SMF, UPF, NRF, AUSF, UDM, UDR, PCF, NSSF, CHF) | [free5GC](https://free5gc.org) v4.3.0 |
| Radio access (gNB + UEs) | [UERANSIM](https://github.com/aligungr/UERANSIM) |
| Subscriber database | MongoDB + free5GC WebUI |
| Deployment | Docker Compose |
| Monitoring | Prometheus + Grafana |
| Traffic analysis | Wireshark |

Built for the *Réseaux large bande 2* lab: deploy a containerized 5G core, connect a simulated RAN, register UEs, establish PDU sessions, analyze signaling in Wireshark and monitor the network in Grafana.

```
 UE (nr-ue) ── gNB (nr-gnb) ──N2/NGAP──► AMF ─┐
                    │                          ├─ SBI (HTTP/2): NRF, AUSF, UDM, UDR, PCF, NSSF, CHF ── MongoDB
                    │                   SMF ───┘
                    │                    │ N4/PFCP
                    └──────N3/GTP-U───► UPF ──N6──► Internet
```

## Repository layout

| Path | What it is |
|---|---|
| `free5gc-compose/` | Docker Compose deployment of free5GC + UERANSIM (from [free5gc/free5gc-compose](https://github.com/free5gc/free5gc-compose)), with the changes below |
| `free5gc-compose/docker-compose-prometheus.yaml` | Monitoring stack: Prometheus, Grafana, container exporter |
| `free5gc-compose/monitoring/` | Grafana dashboard + datasource (auto-provisioned) and the container exporter |
| `gtp5g/` | GTP-U kernel module used by the UPF (from [free5gc/gtp5g](https://github.com/free5gc/gtp5g) v0.10.3), patched for Linux 7.0 |
| `demo-reset.sh` | Starts everything and resets to a clean state before a demo |
| `add-subscribers.py` | Creates test subscribers through the WebUI API |
| `demo-guide.pdf` | Step-by-step live demo guide |

## Changes from upstream

- **gtp5g on Linux 7.0**: `setup_udp_tunnel_sock()` now takes a `struct sock *` → patched in `gtp5g/src/gtpu/encap.c` (guarded by `LINUX_VERSION_CODE`).
- **UPF image**: `free5gc/upf:v4.3.0` only accepts gtp5g < 0.10.3, so `docker-compose.override.yaml` uses `free5gc/upf:latest`.
- **Metrics enabled** in every NF config (`config/*cfg.yaml`) for Prometheus.
- **UE config**: one PDU session (slice SST 1 / SD 010203) instead of two.
- **Container exporter**: cAdvisor cannot read containers with Docker 29's containerd image store, so a small Python exporter (`monitoring/container-exporter/exporter.py`) reports CPU / RAM / network per container from cgroup v2.

## Quick start

Requirements: Linux (tested on Ubuntu 24.04, kernel 7.0), Docker + Docker Compose, kernel headers.

```bash
# 1. Build and load the gtp5g module (once)
cd gtp5g && make && sudo make install && cd ..

# 2. Start the core, the monitoring and reset the demo state
./demo-reset.sh
```

- WebUI: http://localhost:5000 (admin / free5gc)
- Grafana: http://localhost:3001 (admin / admin)
- Prometheus: http://localhost:9090

```bash
# Start the gNB, then a UE
docker start ueransim
docker exec -it ueransim ./nr-ue -c ./config/uecfg.yaml -i imsi-208930000000001

# Ping the Internet through the 5G network
docker exec ueransim ping -c 4 -I uesimtun0 8.8.8.8
```

Wireshark: capture on the `br-free5gc` interface, filters `nas-5gs`, `ngap`, `pfcp`, `gtp && icmp`.
(Decode TCP port 8000 as HTTP2 for the SBI; enable *NAS-5GS → Try to detect and decode 5G-EA0 ciphered messages*.)

## Troubleshooting

| Problem | Fix |
|---|---|
| PDU session fails (`invalid argument to Intn` in SMF logs) | `docker restart smf` (the SMF started before the UPF) |
| PDU session slow / second session fails (CHF timeouts) | `docker restart chf` |
| UE still rejected after adding the subscriber | stop the UE (Ctrl+C) and start it again |

## Credits and licenses

- free5gc-compose — Apache License 2.0 (`free5gc-compose/LICENSE.txt`)
- gtp5g — GPL-2.0 (`gtp5g/LICENSE`)
- free5GC, UERANSIM, Prometheus, Grafana — see their respective projects
