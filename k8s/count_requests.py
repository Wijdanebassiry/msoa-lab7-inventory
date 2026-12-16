"""Envoie N requetes a NGINX (localhost:8090) et compte les reponses par Pod
grace a l'en-tete X-Upstream. Usage: python count_requests.py [N]"""
import collections
import sys
import urllib.error
import urllib.request

URL = "http://localhost:8090/health"
n = int(sys.argv[1]) if len(sys.argv) > 1 else 60

served = collections.Counter()
failed_upstreams = collections.Counter()
codes = collections.Counter()

for _ in range(n):
    try:
        with urllib.request.urlopen(URL, timeout=15) as r:
            code, header = r.status, r.headers.get("X-Upstream", "?")
    except urllib.error.HTTPError as e:
        code, header = e.code, e.headers.get("X-Upstream", "?")
    except Exception as e:
        codes["erreur: " + type(e).__name__] += 1
        continue
    codes[code] += 1
    servers = [s.strip() for s in header.split(",")]
    for bad in servers[:-1]:
        failed_upstreams[bad] += 1          # essayes puis abandonnes par NGINX
    if code == 200:
        served[servers[-1]] += 1

print(f"\n{n} requetes envoyees. Codes HTTP: {dict(codes)}\n")
print("Reponses par Pod:")
for ip, c in sorted(served.items()):
    print(f"  {ip:<20} {c:>4}  ({100 * c / n:.0f} %)")
if failed_upstreams:
    print("\nServeurs en echec (NGINX a du reessayer ailleurs):")
    for ip, c in sorted(failed_upstreams.items()):
        print(f"  {ip:<20} {c:>4} echecs")
