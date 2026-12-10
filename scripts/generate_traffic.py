"""Génère du trafic sur l'API pour alimenter Prometheus et Grafana.

Utilisation :
    python scripts/generate_traffic.py                       # 2 min, 10 % d'erreurs
    python scripts/generate_traffic.py --duration 300 --workers 8
    python scripts/generate_traffic.py --error-ratio 0.5     # beaucoup d'erreurs 4xx
                                                             # (déclenche HighClientErrorRate)

Le script n'utilise que la bibliothèque standard de Python.
"""

import argparse
import json
import random
import threading
import time
import urllib.error
import urllib.request
from collections import Counter

API_KEY = "mysecretkey"

# Requêtes qui réussissent (méthode, chemin, corps JSON, en-têtes)
SUCCESS = [
    ("GET", "/", None, {}),
    ("GET", "/addition?a={a}&b={b}", None, {}),
    ("GET", "/subtract?a={a}&b={b}", None, {}),
    ("GET", "/greeting?name=Ayoub", None, {}),
    ("POST", "/multiply?a={a}&b={b}", None, {}),
    ("POST", "/divide", {"a": "{a}", "b": "{b}"}, {}),
    ("PUT", "/update/1", {"name": "Item {a}"}, {}),
    ("GET", "/secure", None, {"api-key": API_KEY}),
]

# Requêtes qui provoquent volontairement une erreur 4xx
ERRORS = [
    ("GET", "/secure", None, {"api-key": "mauvaise-cle"}),       # 401
    ("PUT", "/update/99", {"name": "x"}, {}),                     # 404
    ("DELETE", "/remove/99", None, {}),                           # 404
    ("POST", "/divide", {"a": 1, "b": 0}, {}),                    # 400
    ("GET", "/addition?a=abc&b=1", None, {}),                     # 422
]

lock = threading.Lock()
stats = Counter()


def fill(value, a, b):
    """Remplace {a} et {b} par des nombres aléatoires."""
    if isinstance(value, str):
        filled = value.format(a=a, b=b)
        return int(filled) if filled.lstrip("-").isdigit() and value in ("{a}", "{b}") else filled
    if isinstance(value, dict):
        return {k: fill(v, a, b) for k, v in value.items()}
    return value


def send(base_url, method, path, body, headers):
    """Envoie une requête et renvoie son code HTTP."""
    a, b = random.randint(-100, 100), random.randint(1, 100)
    data = None
    headers = dict(headers)
    if body is not None:
        data = json.dumps(fill(body, a, b)).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base_url + fill(path, a, b), data=data,
                                 headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code
    except urllib.error.URLError:
        return "injoignable"


def worker(base_url, stop_at, error_ratio):
    while time.time() < stop_at:
        pool = ERRORS if random.random() < error_ratio else SUCCESS
        code = send(base_url, *random.choice(pool))
        with lock:
            stats[code] += 1
        time.sleep(random.uniform(0.05, 0.3))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:8081", help="adresse de l'API")
    parser.add_argument("--duration", type=int, default=120, help="durée en secondes")
    parser.add_argument("--workers", type=int, default=5, help="utilisateurs simultanés")
    parser.add_argument("--error-ratio", type=float, default=0.10,
                        help="part de requêtes en erreur (0 à 1)")
    args = parser.parse_args()

    print(f"Trafic vers {args.url} pendant {args.duration} s, "
          f"{args.workers} utilisateurs, {args.error_ratio:.0%} d'erreurs...")
    stop_at = time.time() + args.duration
    threads = [threading.Thread(target=worker, args=(args.url, stop_at, args.error_ratio))
               for _ in range(args.workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    total = sum(stats.values())
    print(f"\nTerminé : {total} requêtes envoyées")
    for code, count in sorted(stats.items(), key=lambda kv: str(kv[0])):
        print(f"  {code} : {count}")


if __name__ == "__main__":
    main()
