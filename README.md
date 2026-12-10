# DevOps2 : Supervision d'une API FastAPI avec Prometheus et Grafana

Projet du **sujet 7, Prometheus et Grafana** : supervision et visualisation des performances de
l'API FastAPI développée durant les TP.

```text
Utilisateurs / script de trafic ──► API FastAPI (:8081) ── expose /metrics
                                         ▲
                                         │ lecture toutes les 15 s
                               Prometheus (:9090) ── règles d'alerte
                                         ▲
                                         │ requêtes PromQL
                                   Grafana (:3000) ── dashboard provisionné
```

Le rapport complet se trouve dans [docs/rapport.md](docs/rapport.md).

## Contenu du dépôt

| Chemin | Rôle |
|---|---|
| `app/main.py` | l'API FastAPI, instrumentée avec `prometheus-fastapi-instrumentator` (route `/metrics`) |
| `tests/test_main.py` | tests unitaires pytest (29 tests) |
| `Dockerfile`, `.dockerignore` | image Docker de l'API |
| `docker-compose.yml` | lance l'API, Prometheus et Grafana |
| `prometheus/prometheus.yml` | configuration de Prometheus (cibles et fréquence de lecture) |
| `prometheus/alert_rules.yml` | 4 règles d'alerte |
| `grafana/provisioning/` | source de données Prometheus et fournisseur de dashboards, chargés automatiquement |
| `grafana/dashboards/fastapi-dashboard.json` | le dashboard « API FastAPI - Supervision » |
| `scripts/generate_traffic.py` | génère du trafic (avec des erreurs) pour alimenter les graphiques |
| `docs/rapport.md` | rapport de réalisation |

## Prérequis

- Docker Desktop (démarré) et Docker Compose
- Python 3.12, seulement pour les tests et le script de trafic

## Démarrage

```powershell
docker compose up -d --build
docker compose ps
```

| Service | URL | Identifiants |
|---|---|---|
| API | http://localhost:8081 (métriques sur http://localhost:8081/metrics) | en-tête `api-key: mysecretkey` pour `/secure` |
| Prometheus | http://localhost:9090 | — |
| Grafana | http://localhost:3000 | `admin` / `admin` |

Les valeurs par défaut peuvent être changées en copiant `.env.example` en `.env`.

## Générer du trafic

```powershell
python scripts/generate_traffic.py                      # 2 min, 5 utilisateurs, 10 % d'erreurs
python scripts/generate_traffic.py --error-ratio 0.5    # 50 % d'erreurs : déclenche HighClientErrorRate
```

## Tests unitaires

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

## Alertes configurées

| Alerte | Condition |
|---|---|
| `ApiDown` | l'API ne répond plus depuis 1 min |
| `HighServerErrorRate` | plus de 5 % d'erreurs 5xx pendant 2 min |
| `HighClientErrorRate` | plus de 20 % d'erreurs 4xx pendant 1 min |
| `HighLatency` | temps de réponse p95 supérieur à 500 ms pendant 2 min |

Pour tester `ApiDown` : lancer `docker compose stop api`, attendre environ 1 min 30, ouvrir
http://localhost:9090/alerts, puis relancer l'API avec `docker compose start api`.

## Arrêt

```powershell
docker compose down        # arrête les conteneurs et garde les données
docker compose down -v     # supprime aussi les données de Prometheus et Grafana
```
