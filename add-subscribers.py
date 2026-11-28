#!/usr/bin/env python3
"""Create test subscribers through the free5GC WebUI API (same as clicking "Create").

Usage: add-subscribers.py FIRST_IMSI COUNT     e.g. add-subscribers.py 208930000000010 5
Uses subscriber imsi-208930000000001 as the template (same keys / slices).
"""
import json
import sys
import urllib.error
import urllib.request

API = "http://localhost:5000/api"
TEMPLATE = "imsi-208930000000001"
PLMN = "20893"


def call(method, path, token=None, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", **({"Token": token} if token else {})})
    with urllib.request.urlopen(req) as r:
        data = r.read()
        return json.loads(data) if data else None


first, count = int(sys.argv[1]), int(sys.argv[2])
token = call("POST", "/login", body={"username": "admin", "password": "free5gc"})["access_token"]
tpl = call("GET", f"/subscriber/{TEMPLATE}/{PLMN}", token)

# keep one charging entry per (slice, dnn) and let the WebUI allocate new rating groups
seen, charging = set(), []
for c in tpl.get("ChargingDatas") or []:
    key = (c.get("snssai"), c.get("dnn"))
    if key not in seen:
        seen.add(key)
        charging.append({k: v for k, v in c.items() if k not in ("ratingGroup", "ueId")})
tpl["ChargingDatas"] = charging

for imsi in range(first, first + count):
    ue = f"imsi-{imsi:015d}"
    body = json.loads(json.dumps(tpl).replace(TEMPLATE, ue))
    try:
        call("POST", f"/subscriber/{ue}/{PLMN}", token, body)
        print("created", ue)
    except urllib.error.HTTPError as e:
        print("failed ", ue, e.code, e.read()[:120])
