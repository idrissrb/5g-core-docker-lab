#!/usr/bin/env bash
# Step 0 - prepare the demo: start everything and reset to a clean state.
# Usage: ~/Documents/tp5G/demo-reset.sh
set -u
cd "$(dirname "$(readlink -f "$0")")/free5gc-compose" || exit 1
DEMO_IMSI="imsi-208930000000002"

echo "== 1/7 gtp5g kernel module"
if lsmod | grep -q '^gtp5g'; then echo "   OK"; else
  echo "   NOT LOADED -> loading (sudo)"; sudo modprobe gtp5g || exit 1; fi

echo "== 2/7 Starting 5G core (free5GC + MongoDB + WebUI)"
docker compose up -d 2>&1 | grep -iE "error" ; sleep 10

echo "== 3/7 Restarting AMF, SMF, CHF (clears old UEs + avoids known issues)"
docker restart amf smf chf >/dev/null; sleep 5

echo "== 4/7 Starting monitoring (Prometheus + Grafana)"
docker compose -f docker-compose-prometheus.yaml up -d 2>&1 | grep -iE "error"

echo "== 5/7 Stopping gNB/UEs (they are started live during the demo)"
docker stop ueransim >/dev/null

echo "== 6/7 Removing demo subscriber $DEMO_IMSI (so it is rejected first)"
docker exec mongodb mongo free5gc --quiet --eval "
  db.getCollectionNames().forEach(function(c){ db[c].deleteMany({ueId:'$DEMO_IMSI'}) })" >/dev/null

echo "== 7/7 Bonus subscribers for the load test (imsi-...0010 to ...0014)"
n=$(docker exec mongodb mongo free5gc --quiet --eval "db.subscriptionData.authenticationData.authenticationSubscription.count({ueId:/^imsi-20893000000001[0-4]$/})")
if [ "$n" = "5" ]; then echo "   OK (already exist)"; else
  docker exec mongodb mongo free5gc --quiet --eval "db.getCollectionNames().forEach(function(c){ db[c].deleteMany({ueId:/^imsi-20893000000001[0-4]$/}) })" >/dev/null
  python3 ../add-subscribers.py 208930000000010 5 | sed 's/^/   /'; fi

echo
up=$(curl -s 'localhost:9090/api/v1/query?query=count(up%7Bjob%3D%22free5gc%22%7D%3D%3D1)' | grep -o '"[0-9]*"\]' | tr -d '"]')
echo "Core NFs UP: ${up:-?}/9   (may need ~10 s after a fresh start)"
echo "WebUI:   http://localhost:5000  (admin / free5gc)"
echo "Grafana: http://localhost:3001  (admin / admin)"
echo "Ready for the demo."
