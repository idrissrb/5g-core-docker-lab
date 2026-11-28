"""Tiny Prometheus exporter: CPU / RAM / network per Docker container.

Replaces cAdvisor, which cannot read containers with Docker 29's containerd
image store. Reads cgroup v2 files and /proc/<pid>/net/dev directly.
"""
import http.client
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CGROUP = "/host/sys/fs/cgroup/system.slice/docker-{id}.scope"
PROC_NET = "/host/proc/{pid}/net/dev"


class DockerConn(http.client.HTTPConnection):
    def __init__(self):
        super().__init__("localhost")

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect("/var/run/docker.sock")


def docker_get(path):
    c = DockerConn()
    c.request("GET", path)
    data = json.loads(c.getresponse().read())
    c.close()
    return data


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def collect():
    out = [
        "# TYPE container_cpu_usage_seconds_total counter",
        "# TYPE container_memory_bytes gauge",
        "# TYPE container_network_receive_bytes_total counter",
        "# TYPE container_network_transmit_bytes_total counter",
        "# TYPE container_up gauge",
    ]
    for c in docker_get("/containers/json"):
        cid, name = c["Id"], c["Names"][0].lstrip("/")
        lbl = f'{{name="{name}"}}'
        out.append(f"container_up{lbl} 1")
        cg = CGROUP.format(id=cid)
        cpu = read(cg + "/cpu.stat")
        if cpu:
            usec = int(cpu.split("usage_usec ")[1].split()[0])
            out.append(f"container_cpu_usage_seconds_total{lbl} {usec / 1e6}")
        mem = read(cg + "/memory.current")
        if mem:
            out.append(f"container_memory_bytes{lbl} {int(mem)}")
        pid = docker_get(f"/containers/{cid}/json")["State"]["Pid"]
        net = read(PROC_NET.format(pid=pid))
        if net:
            rx = tx = 0
            for line in net.splitlines()[2:]:
                iface, vals = line.split(":", 1)
                if iface.strip() == "lo":
                    continue
                v = vals.split()
                rx, tx = rx + int(v[0]), tx + int(v[8])
            out.append(f"container_network_receive_bytes_total{lbl} {rx}")
            out.append(f"container_network_transmit_bytes_total{lbl} {tx}")
    return "\n".join(out) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = collect().encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", 9200), Handler).serve_forever()
