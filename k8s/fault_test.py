"""Q7: supprime un Pod Inventory, attend la reconciliation, compare nom et IP."""
import json
import subprocess
import sys
import time


def kubectl(*args):
    r = subprocess.run(["kubectl", *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr)
        sys.exit(1)
    return r.stdout


def pods():
    data = json.loads(kubectl("get", "pods", "-l", "app=inventory-service", "-o", "json"))
    out = []
    for p in data["items"]:
        if p["metadata"].get("deletionTimestamp"):
            continue
        ready = any(c["type"] == "Ready" and c["status"] == "True"
                    for c in p["status"].get("conditions", []))
        out.append((p["metadata"]["name"], p["status"].get("podIP", "-"), ready))
    return sorted(out)


def show(title, rows):
    print(title)
    for name, ip, ready in rows:
        print(f"  {name:<40} {ip:<15} {'prêt' if ready else 'pas prêt'}")


print(kubectl("get", "deployment", "inventory-service"))
before = pods()
show("AVANT la panne:", before)
victim = before[0]
print(f"\nSuppression du Pod {victim[0]} (IP {victim[1]})...")
t0 = time.time()
kubectl("delete", "pod", victim[0])

while True:
    now = pods()
    if len(now) == 3 and all(r for _, _, r in now) and victim[0] not in [n for n, _, _ in now]:
        break
    if time.time() - t0 > 120:
        print("Timeout: verifie kubectl get pods")
        sys.exit(1)
    time.sleep(1)

print(f"Etat desire retabli en {time.time() - t0:.0f} s (3/3 Pods prets).\n")
show("APRES la reconciliation:", now)
new = [p for p in now if p[0] not in [n for n, _, _ in before]][0]
print(f"\nPod supprime : {victim[0]}  IP {victim[1]}")
print(f"Pod de remplacement : {new[0]}  IP {new[1]}")
print("Nom different:", victim[0] != new[0], "| IP differente:", victim[1] != new[1])
print("\nNGINX a encore l'ancienne IP dans nginx.conf: teste avec  python count_requests.py 30")
print("Puis corrige avec  python refresh_nginx.py  (et relance le port-forward).")
