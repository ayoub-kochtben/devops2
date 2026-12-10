# Image de base légère avec Python 3.12
FROM python:3.12-slim

# Pas de fichiers .pyc, logs affichés immédiatement
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

# Installer d'abord les dépendances (couche mise en cache tant que
# requirements.txt ne change pas)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copier le code de l'application
COPY app/ ./app/

# Exécuter l'application avec un utilisateur non root (bonne pratique de sécurité)
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Docker vérifie régulièrement que l'API répond
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/')" || exit 1

# 0.0.0.0 : l'API doit écouter sur toutes les interfaces pour être joignable
# depuis l'extérieur du conteneur (navigateur, Prometheus)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
