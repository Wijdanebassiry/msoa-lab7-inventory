"""Genere nginx.conf avec les IP actuelles des Pods Inventory (poids 1, 2, 3),
recree le ConfigMap et redemarre NGINX. A relancer apres chaque changement d'IP."""
import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
WEIGHTS = [1, 2, 3]  # serveurs B (8 coeurs), D (16 coeurs), E (24 coeurs)

TEMPLATE = """events {}

http {
  upstream inventory_backend {
UPSTREAMS
  }

  log_format lb '$remote_addr -> $upstream_addr [$status]';
  access_log /dev/stdout lb;

  server {
    listen 80;
    location / {
      proxy_pass http://inventory_backend;
      add_header X-Upstream $upstream_addr always;
    }
  }
}
"""


def kubectl(*args, check=True):
    r = subprocess.run(["kubectl", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        print("ERREUR kubectl", " ".join(args))
        print(r.stderr)
        sys.exit(1)
    return r


def ready_pods():
    data = json.loads(kubectl("get", "pods", "-l", "app=inventory-service", "-o", "json").stdout)
    pods = []
    for p in data["items"]:
        if p["metadata"].get("deletionTimestamp"):
            continue
        ip = p["status"].get("podIP")
        ready = any(c["type"] == "Ready" and c["status"] == "True"
                    for c in p["status"].get("conditions", []))
        if ip and ready:
            pods.append((p["metadata"]["name"], ip))
    return sorted(pods)


def main():
    print("Attente de 3 Pods Inventory prets...")
    pods = []
    for _ in range(30):
        pods = ready_pods()
        if len(pods) >= 3:
            break
        time.sleep(2)
    if len(pods) < 3:
        print(f"Seulement {len(pods)} Pod(s) pret(s). Verifie: kubectl get pods")
        sys.exit(1)
    pods = pods[:3]

    lines = []
    for (name, ip), w in zip(pods, WEIGHTS):
        lines.append(f"    server {ip}:8083 weight={w};")
        print(f"  {name}  {ip}  poids {w}")
    conf = TEMPLATE.replace("UPSTREAMS", "\n".join(lines))
    path = HERE / "nginx.conf"
    path.write_text(conf, encoding="utf-8", newline="\n")
    print("nginx.conf ecrit:", path)

    kubectl("delete", "configmap", "nginx-config", "--ignore-not-found")
    kubectl("create", "configmap", "nginx-config", f"--from-file=nginx.conf={path}")
    kubectl("apply", "-f", str(HERE / "nginx-deployment.yaml"))
    kubectl("apply", "-f", str(HERE / "nginx-service.yaml"))
    kubectl("rollout", "restart", "deployment", "nginx-lb")
    print("Redemarrage de NGINX...")
    kubectl("rollout", "status", "deployment", "nginx-lb", "--timeout=180s")
    print("\nOK. Relance le port-forward:  kubectl port-forward service/nginx-lb 8090:80")


if __name__ == "__main__":
    main()
