# Rapport de réalisation : Supervision d'une API FastAPI avec Prometheus et Grafana

**Sujet 7 :** Prometheus et Grafana, supervision et visualisation des performances d'une application
**Application support :** API FastAPI développée durant les TP (dépôt `devops2`)

---

## 1. Présentation de la technologie

### 1.1 Qu'est-ce que la supervision (monitoring) ?

Une application en production peut tomber en panne, ralentir ou renvoyer des erreurs sans que personne
ne s'en rende compte. La **supervision** consiste à **collecter en continu des indicateurs** sur
l'application et l'infrastructure, à les **visualiser** et à **alerter** lorsqu'un problème survient.

Elle permet de répondre à des questions comme :

- L'API est-elle **disponible** en ce moment ?
- Combien de **requêtes par seconde** reçoit-elle, et sur quelles routes ?
- Quel est le **temps de réponse** ressenti par les utilisateurs ?
- Quel est le **taux d'erreurs** (4xx, 5xx) ?
- Que s'est-il passé **hier à 15 h**, quand les utilisateurs se sont plaints ?

Dans une démarche DevOps, la supervision boucle le cycle *Plan → Code → Build → Test → Release → Deploy →
Operate → **Monitor*** : les mesures récoltées en production guident les améliorations suivantes.

On distingue trois grands types de données d'observabilité :

| Type | Exemple | Outil typique |
|---|---|---|
| **Métriques** (valeurs numériques dans le temps) | nombre de requêtes, latence, CPU | **Prometheus** |
| **Logs** (journaux texte) | `ERROR: division by zero` | Loki, ELK |
| **Traces** (parcours d'une requête) | appel API → base de données | Jaeger, Tempo |

Ce TP porte sur les **métriques**.

### 1.2 Prometheus

**Prometheus** est un système open source de supervision et une **base de données de séries
temporelles** (*time series database*). Il a été créé chez SoundCloud en 2012 et il est aujourd'hui un projet
« gradué » de la CNCF (Cloud Native Computing Foundation), comme Kubernetes.

**Principe de fonctionnement : le modèle « pull »**

Contrairement à beaucoup d'outils où l'application *envoie* ses données, c'est Prometheus qui
**va les chercher** : à intervalle régulier (par exemple toutes les 15 s), il fait une requête HTTP sur
l'URL `/metrics` de chaque application surveillée. Cette opération s'appelle le **scraping**.
L'application expose ses métriques dans un format texte simple :

```text
# HELP http_requests_total Total number of requests by method, status and handler.
# TYPE http_requests_total counter
http_requests_total{handler="/addition",method="GET",status="2xx"} 152.0
http_requests_total{handler="/secure",method="GET",status="4xx"} 12.0
```

Chaque métrique a un **nom** et des **labels** (étiquettes clé=valeur) qui permettent de filtrer et
de regrouper les données (par route, par code HTTP, etc.).

**Les types de métriques**

| Type | Description | Exemple |
|---|---|---|
| **Counter** | compteur qui ne fait qu'augmenter | nombre total de requêtes |
| **Gauge** | valeur qui monte et descend | mémoire utilisée, requêtes en cours |
| **Histogram** | répartition de valeurs dans des intervalles (*buckets*) | durée des requêtes |
| **Summary** | proche de l'histogramme, avec des quantiles calculés côté application | latence p95 |

**PromQL**

Prometheus possède son propre langage de requêtes, **PromQL**, qui sert à interroger et calculer les
données. Quelques exemples :

| Requête PromQL | Signification |
|---|---|
| `up` | la cible est-elle joignable (1) ou non (0) ? |
| `rate(http_requests_total[1m])` | nombre de requêtes par seconde, calculé sur 1 minute |
| `sum by (handler) (rate(http_requests_total[1m]))` | requêtes/s par route |
| `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))` | temps de réponse sous lequel se trouvent 95 % des requêtes |

**Les alertes**

Prometheus évalue en continu des **règles d'alerte** écrites en PromQL, par exemple
« si `up == 0` pendant 1 minute, alors l'API est arrêtée ». Les alertes déclenchées peuvent être
transmises à **Alertmanager**, qui envoie des notifications (e-mail, Slack…).

### 1.3 Grafana

**Grafana** est une plateforme open source de **visualisation** et de tableaux de bord (*dashboards*),
développée par Grafana Labs. Elle ne stocke pas les métriques elle-même : elle se connecte à des
**sources de données** (*data sources*) comme Prometheus, Loki, MySQL ou Elasticsearch, puis les affiche
sous forme de graphiques.

Ses fonctionnalités principales :

- **Dashboards** composés de **panneaux** (*panels*) : courbes, jauges, statistiques, tableaux…
- Requêtes PromQL directement dans l'éditeur de chaque panneau.
- **Variables** et filtres pour rendre un tableau de bord dynamique.
- **Alerting** intégré, avec des notifications.
- **Provisioning** : on décrit les sources de données et les dashboards dans des fichiers YAML/JSON,
  ce qui rend la configuration reproductible et versionnable dans Git (approche *as code*).

### 1.4 Pourquoi utiliser Prometheus et Grafana ensemble ?

Les deux outils sont complémentaires :

- **Prometheus** collecte, stocke, calcule et alerte.
- **Grafana** rend ces données lisibles pour les humains.

Ce couple est devenu un **standard de fait** de la supervision « cloud native ». Il est gratuit, open
source, léger, facile à lancer avec Docker et pris en charge par la plupart des langages et frameworks.

| Critère | Prometheus | Grafana |
|---|---|---|
| Rôle | collecte et stockage des métriques, alertes | visualisation, dashboards |
| Port par défaut | 9090 | 3000 |
| Langage de requête | PromQL | utilise celui de la source (PromQL ici) |
| Licence | Apache 2.0 | AGPL v3 |

### 1.5 Architecture mise en place dans ce TP

```mermaid
flowchart LR
    U[Utilisateur / script de trafic] -->|requêtes HTTP| API
    subgraph Docker Compose
        API["API FastAPI<br/>:8000<br/>expose /metrics"]
        P["Prometheus<br/>:9090<br/>scrape toutes les 15 s<br/>+ règles d'alerte"]
        G["Grafana<br/>:3000<br/>dashboard provisionné"]
        P -->|pull GET /metrics| API
        G -->|requêtes PromQL| P
    end
    A[Administrateur] -->|navigateur| G
```

1. L'**API FastAPI** est instrumentée avec la bibliothèque `prometheus-fastapi-instrumentator`, qui
   mesure automatiquement chaque requête et expose le résultat sur `/metrics`.
2. **Prometheus** lit `/metrics` toutes les 15 secondes, stocke les valeurs et évalue les règles d'alerte.
3. **Grafana** interroge Prometheus et affiche un tableau de bord : trafic, erreurs, latence, disponibilité.
4. Les trois services tournent dans des **conteneurs Docker**, orchestrés par **Docker Compose**.

---

## 2. Installation et configuration des outils

### 2.1 Prérequis

| Outil | Version utilisée | Rôle |
|---|---|---|
| Windows 11 + WSL 2 | — | système hôte ; Docker Desktop s'appuie sur WSL 2 |
| Docker Desktop | Docker 29.9.3 | exécution des conteneurs |
| Docker Compose | v5.7.0 | lancement des 3 services avec un seul fichier |
| Python | 3.12 | exécution locale de l'API et des tests |
| Git | — | gestion de versions, dépôt GitHub/GitLab |

Prometheus et Grafana n'ont **pas besoin d'être installés sur la machine** : ils tournent dans des
conteneurs Docker à partir des images officielles `prom/prometheus` et `grafana/grafana`.

**Vérification de Docker**

```powershell
docker --version
docker compose version
docker run --rm hello-world
```

Le conteneur `hello-world` affiche `Hello from Docker!`, ce qui confirme que le moteur Docker fonctionne.

> **[Capture 1]** Résultat des commandes `docker --version`, `docker compose version` et `docker run hello-world`.

**Création du dépôt Git du projet**

```powershell
cd C:\Users\ayoub\Desktop\devops2
git init -b main
```

Le fichier `.gitignore` exclut l'environnement virtuel (`.venv/`) et les caches Python, qui ne doivent
pas être versionnés.

### 2.2 Instrumentation de l'API FastAPI

Pour que Prometheus puisse lire des métriques, l'application doit les **exposer** sur une URL. On utilise
la bibliothèque **`prometheus-fastapi-instrumentator`** (version 8.1.1), qui s'appuie sur le client
officiel `prometheus_client`.

**1. Ajout de la dépendance** dans `requirements.txt`, puis installation :

```text
prometheus-fastapi-instrumentator
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

**2. Activation dans `app/main.py`**, juste après la création de l'application :

```python
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI()

Instrumentator(excluded_handlers=["/metrics"]).instrument(app).expose(
    app, include_in_schema=False
)
```

- `.instrument(app)` ajoute un **middleware** : chaque requête est interceptée, et la bibliothèque
  enregistre sa route, sa méthode, son code de réponse et sa durée.
- `.expose(app)` crée la route **`GET /metrics`**, qui renvoie les compteurs au format texte Prometheus.
- `excluded_handlers=["/metrics"]` évite de compter les lectures de Prometheus elles-mêmes, sinon elles
  fausseraient les statistiques.
- `include_in_schema=False` masque `/metrics` dans la documentation Swagger.

**Métriques principales obtenues :**

| Métrique | Type | Contenu |
|---|---|---|
| `http_requests_total` | Counter | nombre de requêtes, par `handler` (route), `method` et `status` (2xx, 4xx, 5xx) |
| `http_request_duration_seconds` | Histogram | durée des requêtes, par route |
| `http_request_size_bytes` / `http_response_size_bytes` | Summary | taille des requêtes et des réponses |
| `process_*`, `python_*` | Gauge/Counter | mémoire, CPU, ramasse-miettes Python |

**3. Test automatisé** ajouté dans `tests/test_main.py` :

```python
def test_metrics_endpoint():
    client.get("/addition", params={"a": 1, "b": 2})
    response = client.get("/metrics")
    body = response.text

    assert response.status_code == 200
    assert "http_requests_total" in body
    assert 'handler="/addition"' in body
    assert "http_request_duration_seconds" in body
    assert 'handler="/metrics"' not in body
```

Résultat : `29 passed`.

> **[Capture 2]** Résultat de `.venv\Scripts\python -m pytest` (29 tests réussis).

**4. Vérification manuelle**

On lance l'API, on appelle quelques routes, puis on ouvre http://127.0.0.1:8000/metrics :

```powershell
$env:API_KEY = "mysecretkey"; .venv\Scripts\python -m uvicorn app.main:app --reload
```

Extrait obtenu :

```text
http_requests_total{handler="/",method="GET",status="2xx"} 1.0
http_requests_total{handler="/addition",method="GET",status="2xx"} 1.0
http_requests_total{handler="/secure",method="GET",status="4xx"} 1.0
```

Chaque appel incrémente le compteur de la route concernée. L'appel à `/secure` avec une mauvaise clé
est bien compté en `4xx`.

> **[Capture 3]** Page http://127.0.0.1:8000/metrics dans le navigateur.

### 2.3 Conteneurisation de l'API (Dockerfile)

Pour que l'API, Prometheus et Grafana tournent ensemble dans le même environnement, l'API est placée dans
un **conteneur Docker**. Le `Dockerfile` décrit comment construire son image :

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

| Instruction | Rôle |
|---|---|
| `FROM python:3.12-slim` | image de base officielle et légère |
| `COPY requirements.txt` puis `RUN pip install` | les dépendances sont installées **avant** de copier le code : cette couche est réutilisée depuis le cache tant que `requirements.txt` ne change pas, ce qui accélère les reconstructions |
| `COPY app/` | copie du code de l'API |
| `USER appuser` | l'application ne tourne **pas en root** (bonne pratique de sécurité) |
| `EXPOSE 8000` | documente le port utilisé par l'API |
| `HEALTHCHECK` | Docker vérifie toutes les 15 s que l'API répond ; le conteneur passe à l'état `healthy` |
| `--host 0.0.0.0` | l'API écoute sur toutes les interfaces, sinon elle ne serait pas joignable depuis l'extérieur du conteneur (navigateur, Prometheus) |

Le fichier **`.dockerignore`** exclut de l'image ce qui est inutile pour l'exécution : `.venv/`, `.git/`,
les caches, les tests, la documentation et les fichiers de configuration de Prometheus et Grafana.

**Construction et test de l'image**

```powershell
docker build -t devops2-api .
docker run -d --name devops2-api-test -p 8001:8000 -e API_KEY=mysecretkey devops2-api
docker ps
```

- L'image `devops2-api` est construite (environ 54 Mo compressée).
- http://localhost:8001/ répond `{"message":"it works !"}`, et http://localhost:8001/metrics affiche les métriques.
- `docker ps` affiche l'état **`Up … (healthy)`**.
- `docker exec devops2-api-test whoami` renvoie `appuser` : le processus ne tourne pas en root.

> **[Capture 4]** Fin de la sortie de `docker build` et commande `docker image ls devops2-api`.
>
> **[Capture 5]** `docker ps` montrant le conteneur à l'état `healthy`.

Le conteneur de test est ensuite supprimé avec `docker rm -f devops2-api-test`. Dans la suite, l'API sera
lancée par Docker Compose.

### 2.4 Configuration de Prometheus

Prometheus est configuré avec deux fichiers, placés dans le dossier `prometheus/` du projet. Ils seront
montés dans le conteneur, dans `/etc/prometheus/`.

**`prometheus/prometheus.yml` : quoi surveiller, et à quelle fréquence**

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alert_rules.yml

scrape_configs:
  - job_name: "fastapi"
    metrics_path: /metrics
    static_configs:
      - targets: ["api:8000"]
        labels:
          app: "devops2-api"

  - job_name: "prometheus"
    static_configs:
      - targets: ["localhost:9090"]
```

| Paramètre | Signification |
|---|---|
| `scrape_interval: 15s` | Prometheus lit `/metrics` toutes les 15 secondes |
| `evaluation_interval: 15s` | les règles d'alerte sont évaluées toutes les 15 secondes |
| `rule_files` | emplacement du fichier de règles d'alerte |
| `job_name: "fastapi"` | nom du groupe de cibles ; il devient le label `job="fastapi"` sur chaque métrique |
| `targets: ["api:8000"]` | adresse de l'API. **`api` est le nom du service dans Docker Compose** : entre conteneurs, on utilise ce nom (résolu par le DNS interne de Docker), pas `localhost` |
| `labels: app` | label ajouté à toutes les métriques de cette cible |
| job `prometheus` | Prometheus surveille aussi sa propre santé |

**`prometheus/alert_rules.yml` : les règles d'alerte**

Chaque règle est une requête PromQL. Si la condition reste vraie pendant la durée `for`, l'alerte passe
de l'état *Pending* à l'état *Firing*.

| Alerte | Condition (PromQL simplifié) | Durée | Gravité |
|---|---|---|---|
| `ApiDown` | `up{job="fastapi"} == 0` : Prometheus n'arrive plus à lire l'API | 1 min | critical |
| `HighServerErrorRate` | plus de 5 % des requêtes en erreur `5xx` | 2 min | critical |
| `HighClientErrorRate` | plus de 20 % des requêtes en erreur `4xx` (mauvaise clé API, élément introuvable…) | 1 min | warning |
| `HighLatency` | temps de réponse p95 supérieur à 500 ms | 2 min | warning |

Exemple de règle complète :

```yaml
- alert: ApiDown
  expr: up{job="fastapi"} == 0
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "L'API FastAPI est arrêtée"
    description: "Prometheus n'arrive plus à lire {{ $labels.instance }} depuis plus d'1 minute."
```

**Validation avec `promtool`**

`promtool` est l'outil de vérification fourni avec Prometheus. On l'exécute depuis l'image Docker
officielle, sans rien installer :

```powershell
docker run --rm --entrypoint promtool -v "${PWD}\prometheus:/etc/prometheus" prom/prometheus check config /etc/prometheus/prometheus.yml
```

Résultat :

```text
Checking /etc/prometheus/prometheus.yml
  SUCCESS: 1 rule files found
 SUCCESS: /etc/prometheus/prometheus.yml is valid prometheus config file syntax

Checking /etc/prometheus/alert_rules.yml
  SUCCESS: 4 rules found
```

Version utilisée : **Prometheus 3.16.0**.

> **[Capture 6]** Résultat de la validation `promtool check config`.

### 2.5 Configuration de Grafana par fichiers (provisioning)

Au lieu de configurer Grafana à la main avec la souris (ajouter la source de données, créer chaque
graphique), on utilise le **provisioning** : Grafana lit au démarrage des fichiers YAML et JSON qui
décrivent sa configuration. C'est une approche *configuration as code* :

- la configuration est **versionnée dans Git** avec le reste du projet ;
- elle est **reproductible** : n'importe qui obtient le même Grafana avec `docker compose up` ;
- elle ne se **perd pas** si le conteneur est recréé.

Organisation des fichiers :

```text
grafana/
├── provisioning/
│   ├── datasources/
│   │   └── prometheus.yml        # la source de données Prometheus
│   └── dashboards/
│       └── dashboards.yml        # où trouver les dashboards
└── dashboards/
    └── fastapi-dashboard.json    # le dashboard de l'API
```

Le dossier `provisioning/` est monté dans `/etc/grafana/provisioning` du conteneur, et `dashboards/` dans
`/var/lib/grafana/dashboards`.

**Source de données : `grafana/provisioning/datasources/prometheus.yml`**

```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
    jsonData:
      timeInterval: 15s
```

| Paramètre | Signification |
|---|---|
| `uid: prometheus` | identifiant fixe, que le dashboard utilise pour désigner cette source |
| `access: proxy` | c'est le serveur Grafana (et non le navigateur) qui interroge Prometheus |
| `url: http://prometheus:9090` | `prometheus` est le nom du service dans Docker Compose |
| `timeInterval: 15s` | aligné sur le `scrape_interval` de Prometheus |

**Fournisseur de dashboards : `grafana/provisioning/dashboards/dashboards.yml`**

```yaml
apiVersion: 1
providers:
  - name: devops2
    folder: DevOps2
    type: file
    disableDeletion: true
    allowUiUpdates: true
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
```

Grafana charge tous les fichiers JSON du dossier `/var/lib/grafana/dashboards` dans le dossier
« DevOps2 », et les relit toutes les 30 secondes.

**Le dashboard : `grafana/dashboards/fastapi-dashboard.json`**

Le dashboard « API FastAPI - Supervision » contient 10 panneaux, organisés du plus général au plus
détaillé. Il s'actualise toutes les 10 secondes et affiche par défaut les 15 dernières minutes.

| # | Panneau | Type | Requête PromQL |
|---|---|---|---|
| 1 | Statut de l'API (UP / DOWN) | Stat | `up{job="fastapi"}` |
| 2 | Requêtes par seconde | Stat | `sum(rate(http_requests_total{job="fastapi"}[1m]))` |
| 3 | Taux d'erreurs (4xx + 5xx) | Stat | requêtes `4xx\|5xx` / total des requêtes, sur 5 min |
| 4 | Temps de réponse p95 | Stat | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))` |
| 5 | Requêtes par seconde, par route | Courbes | `sum by (handler) (rate(http_requests_total[1m]))` |
| 6 | Requêtes par seconde, par code HTTP | Courbes | `sum by (status) (rate(http_requests_total[1m]))` |
| 7 | Temps de réponse p50 / p95 / p99 | Courbes | `histogram_quantile(0.50 / 0.95 / 0.99, …)` |
| 8 | Erreurs par route | Courbes | `sum by (handler, status) (rate(http_requests_total{status=~"4xx\|5xx"}[1m]))` |
| 9 | Nombre de requêtes par route | Barres | `sum by (handler) (increase(http_requests_total[$__range]))` |
| 10 | Mémoire utilisée par l'API | Courbes | `process_resident_memory_bytes` |

Choix de présentation :

- **les 4 indicateurs clés en haut**, sous forme de tuiles colorées par seuils : vert si tout va bien,
  orange au-dessus de 5 % d'erreurs ou 200 ms, rouge au-dessus de 20 % d'erreurs ou 500 ms. Ces seuils sont
  alignés sur les règles d'alerte de Prometheus ;
- les codes HTTP ont des **couleurs fixes** : 2xx en vert, 4xx en orange, 5xx en rouge ;
- chaque graphique n'a **qu'une seule unité** (req/s, secondes ou octets) et une légende sous forme de
  tableau avec la moyenne, le maximum et la dernière valeur ;
- l'infobulle au survol affiche toutes les séries, et le curseur est partagé entre les graphiques.

> **[Capture 7]** Le dossier `grafana/` dans l'explorateur de fichiers ou dans l'éditeur de code.

Vérification : en lançant Grafana seul avec ces fichiers montés, l'API de Grafana (`/api/datasources` et
`/api/search`) liste bien la source `Prometheus` et le dashboard « API FastAPI - Supervision » dans le
dossier « DevOps2 », sans aucune configuration manuelle. Version utilisée : **Grafana 13.4.0**.

### 2.6 Orchestration avec Docker Compose

Le fichier `docker-compose.yml` décrit les trois services et les lance ensemble avec une seule commande.
Docker Compose crée un **réseau privé** dans lequel chaque conteneur est joignable par le nom de son
service (`api`, `prometheus`, `grafana`).

```yaml
services:
  api:
    build: .
    image: devops2-api
    container_name: devops2-api
    environment:
      API_KEY: ${API_KEY:-mysecretkey}
    ports:
      - "8081:8000"
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:latest
    container_name: devops2-prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=7d
      - --web.enable-lifecycle
    volumes:
      - ./prometheus:/etc/prometheus:ro
      - prometheus-data:/prometheus
    ports:
      - "9090:9090"
    depends_on:
      - api
    restart: unless-stopped

  grafana:
    image: grafana/grafana:latest
    container_name: devops2-grafana
    environment:
      GF_SECURITY_ADMIN_USER: ${GRAFANA_ADMIN_USER:-admin}
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:-admin}
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH: /var/lib/grafana/dashboards/fastapi-dashboard.json
    volumes:
      - ./grafana/provisioning:/etc/grafana/provisioning:ro
      - ./grafana/dashboards:/var/lib/grafana/dashboards:ro
      - grafana-data:/var/lib/grafana
    ports:
      - "3000:3000"
    depends_on:
      - prometheus
    restart: unless-stopped

volumes:
  prometheus-data:
  grafana-data:
```

| Élément | Explication |
|---|---|
| `build: .` | l'image de l'API est construite à partir du `Dockerfile` |
| `ports: "8081:8000"` | l'API écoute sur 8000 dans le conteneur et est publiée sur le port **8081** de la machine. Les ports 8000 et 8080 étaient déjà utilisés sur le poste (uvicorn local et le listener Oracle), et entre conteneurs Prometheus continue d'utiliser `api:8000` |
| `${API_KEY:-mysecretkey}` | valeur lue dans le fichier `.env` (modèle : `.env.example`), avec une valeur par défaut |
| `./prometheus:/etc/prometheus:ro` | montage des fichiers de configuration, en lecture seule |
| `prometheus-data`, `grafana-data` | **volumes nommés** : les métriques et les réglages de Grafana sont conservés si les conteneurs sont recréés |
| `--storage.tsdb.retention.time=7d` | Prometheus garde 7 jours d'historique |
| `--web.enable-lifecycle` | permet de recharger la configuration sans redémarrer (`POST /-/reload`) |
| `GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH` | le dashboard de l'API s'affiche dès la connexion à Grafana |
| `depends_on` | ordre de démarrage : API, puis Prometheus, puis Grafana |
| `restart: unless-stopped` | les conteneurs redémarrent automatiquement en cas de plantage |

La syntaxe du fichier est vérifiée avec `docker compose config --quiet`.

## 3. Mise en œuvre pratique

### 3.1 Démarrage de la stack

```powershell
docker compose up -d --build
docker compose ps
```

```text
NAME                 STATUS                    PORTS
devops2-api          Up 27 seconds (healthy)   0.0.0.0:8081->8000/tcp
devops2-grafana      Up 26 seconds             0.0.0.0:3000->3000/tcp
devops2-prometheus   Up 26 seconds             0.0.0.0:9090->9090/tcp
```

Les trois conteneurs sont démarrés, et l'API est à l'état `healthy`.

> **[Capture 8]** Résultat de `docker compose up -d --build` et de `docker compose ps`.

### 3.2 Génération de trafic

Sans requêtes, les graphiques restent vides. Le script `scripts/generate_traffic.py` (bibliothèque
standard de Python uniquement) simule plusieurs utilisateurs simultanés :

- des **requêtes valides** sur toutes les routes : `/`, `/addition`, `/subtract`, `/greeting`,
  `/multiply`, `/divide`, `/update/1`, `/secure` avec la bonne clé ;
- une part réglable de **requêtes en erreur volontaire** :

| Requête | Code attendu |
|---|---|
| `GET /secure` avec une mauvaise clé | 401 Unauthorized |
| `PUT /update/99`, `DELETE /remove/99` | 404 Not Found |
| `POST /divide` avec `b = 0` | 400 Bad Request |
| `GET /addition?a=abc` | 422 Unprocessable Entity |

Options : `--duration` (secondes), `--workers` (utilisateurs simultanés), `--error-ratio` (part d'erreurs)
et `--url`.

Deux scénarios ont été joués :

```powershell
# Scénario 1 : trafic normal, 10 % d'erreurs, pendant 2 min 30
python scripts/generate_traffic.py --duration 150 --workers 5

# Scénario 2 : incident simulé, 50 % d'erreurs, pendant 3 min
python scripts/generate_traffic.py --duration 180 --workers 5 --error-ratio 0.5
```

Résultats obtenus :

| Code HTTP | Scénario 1 (10 % d'erreurs) | Scénario 2 (50 % d'erreurs) |
|---|---|---|
| 200 OK | 3 659 | 2 440 |
| 400 Bad Request | 62 | 505 |
| 401 Unauthorized | 80 | 458 |
| 404 Not Found | 149 | 985 |
| 422 Unprocessable Entity | 69 | 456 |
| **Total** | **4 019 requêtes en 150 s** (environ 27 req/s) | **4 844 requêtes en 180 s** |

Chaque erreur volontaire a bien renvoyé le code HTTP attendu.

> **[Capture 9]** Exécution du script de trafic et résumé des codes HTTP obtenus.

## 4. Tests et vérification

### 4.1 Tests unitaires

```powershell
.venv\Scripts\python -m pytest
```

Résultat : **29 tests réussis**. Les 28 tests d'origine de l'API passent toujours, et le nouveau test
`test_metrics_endpoint` vérifie la route `/metrics`.

> **[Capture 10]** Résultat de `pytest`.

### 4.2 Prometheus lit bien l'API

Sur http://localhost:9090/targets (menu **Status → Target health**) :

| Job | Adresse | État |
|---|---|---|
| `fastapi` | `http://api:8000/metrics` | **UP** |
| `prometheus` | `http://localhost:9090/metrics` | **UP** |

> **[Capture 11]** Page *Target health* avec les deux cibles UP.

### 4.3 Requêtes PromQL

Dans l'onglet **Query** de Prometheus, on exécute par exemple :

```promql
sum by (status) (rate(http_requests_total{job="fastapi"}[1m]))
```

Prometheus renvoie le débit de requêtes par code HTTP (`2xx`, `4xx`). Sur les 15 minutes de test, la
requête `sum by (status) (increase(http_requests_total{job="fastapi"}[15m]))` donne environ **6 300
requêtes 2xx et 2 800 requêtes 4xx**, ce qui correspond aux deux scénarios joués.

> **[Capture 12]** Une requête PromQL exécutée dans Prometheus, en vue *Table* ou *Graph*.

### 4.4 Dashboard Grafana en fonctionnement normal

Pendant le scénario 1, le dashboard (http://localhost:3000, compte `admin`) affiche :

- **Statut de l'API : UP**, en vert ;
- **Requêtes par seconde : environ 13 req/s** ;
- **Taux d'erreurs : environ 12 %**, en orange, car supérieur au seuil de 5 % ;
- les courbes par route et par code HTTP se remplissent en temps réel.

> **[Capture 13]** Dashboard complet pendant le trafic normal.

**Remarque sur le temps de réponse.** Le p95 affiché est d'environ 95 ms, alors que l'API répond en
réalité en quelques millisecondes. Les intervalles de mesure par défaut de la bibliothèque commencent à
0,1 s : toutes les requêtes tombent dans le premier intervalle, et `histogram_quantile` estime alors le p95
par interpolation à 95 % de 0,1 s. Pour une mesure plus fine, il faudrait définir des intervalles plus
petits (5 ms, 10 ms, 25 ms…).

### 4.5 Test d'alerte : taux d'erreurs élevé

Pendant le scénario 2 (50 % d'erreurs) :

- la tuile **Taux d'erreurs** passe au **rouge**, au-dessus de 20 % ;
- la courbe **4xx** monte au niveau de la courbe 2xx ;
- dans Prometheus, l'alerte **`HighClientErrorRate`** passe à l'état **Firing**.

> **[Capture 14]** Dashboard pendant l'incident (taux d'erreurs en rouge).
>
> **[Capture 15]** Page http://localhost:9090/alerts avec `HighClientErrorRate` à l'état Firing.

### 4.6 Test d'alerte : panne de l'API

On simule une panne en arrêtant le conteneur de l'API :

```powershell
docker compose stop api
```

| Moment | Observation |
|---|---|
| quelques secondes | la cible `fastapi` passe à **DOWN** dans Prometheus (`lookup api … no such host`) |
| 15 à 30 s | la tuile Grafana **Statut de l'API** passe à **DOWN**, en rouge |
| 40 s | l'alerte `ApiDown` est à l'état **Pending** (condition vraie, mais depuis moins d'1 min) |
| 95 s | l'alerte `ApiDown` passe à l'état **Firing** : « L'API FastAPI est arrêtée » |

Remise en service :

```powershell
docker compose start api
```

Après environ 30 s, l'API est de nouveau `healthy`, la cible revient à **UP**, la tuile repasse au vert
et l'alerte disparaît. Les compteurs de l'API repartent de zéro après le redémarrage, mais la fonction
`rate()` de Prometheus gère automatiquement cette remise à zéro.

> **[Capture 16]** Tuile « Statut de l'API » à l'état DOWN dans Grafana.
>
> **[Capture 17]** Alerte `ApiDown` à l'état Firing dans Prometheus.
>
> **[Capture 18]** Retour à la normale : cible UP et tuile UP.

### 4.7 Bilan des vérifications

| Vérification | Résultat |
|---|---|
| 29 tests unitaires | réussis |
| `/metrics` expose les métriques | OK |
| Configuration Prometheus validée par `promtool` | OK |
| 3 conteneurs démarrés, API `healthy` | OK |
| Cibles Prometheus | UP |
| Source de données et dashboard Grafana chargés automatiquement | OK |
| Dashboard alimenté en temps réel | OK |
| Alerte `HighClientErrorRate` (50 % d'erreurs) | déclenchée |
| Alerte `ApiDown` (API arrêtée) | déclenchée après 1 min, puis résolue |

## 5. Conclusion

Ce TP a permis de mettre en place une **chaîne de supervision complète** pour l'API FastAPI des TP
précédents :

- l'API **expose ses métriques** sur `/metrics` grâce à `prometheus-fastapi-instrumentator`, sans
  modifier ses routes ;
- **Prometheus** collecte ces métriques toutes les 15 secondes, les conserve 7 jours et évalue
  **4 règles d'alerte** (disponibilité, erreurs 4xx et 5xx, latence) ;
- **Grafana** présente un **dashboard de 10 panneaux** (disponibilité, trafic, erreurs, temps de
  réponse, mémoire), entièrement **provisionné par fichiers** ;
- l'ensemble est **conteneurisé** et démarre avec une seule commande, `docker compose up -d --build`.

Les tests ont montré que la supervision remplit son rôle : un taux d'erreurs anormal et une panne de
l'API sont **détectés, visibles dans Grafana et signalés par une alerte** en moins de deux minutes.

**Difficultés rencontrées :**

- les ports 8000 et 8080 étaient déjà utilisés sur le poste (uvicorn local et le listener Oracle) :
  l'API a été publiée sur le port 8081, ce qui ne change rien pour Prometheus, qui passe par le réseau
  interne Docker (`api:8000`) ;
- les intervalles de mesure par défaut sont trop larges pour une API très rapide, d'où un p95 estimé
  autour de 95 ms.

**Améliorations possibles :**

- ajouter **Alertmanager** pour envoyer les alertes par e-mail ou sur Slack ;
- définir des **intervalles de latence plus fins** pour mesurer précisément le temps de réponse ;
- ajouter des **métriques métier** (par exemple le nombre d'éléments modifiés ou supprimés) ;
- compléter la supervision avec **cAdvisor** ou **node-exporter** (CPU et mémoire des conteneurs et
  de la machine), et avec **Grafana Loki** pour les logs ;
- intégrer le build Docker et les tests dans un **pipeline CI/CD** (GitLab CI ou GitHub Actions).
