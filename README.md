# Association Green Sédhiou — Plateforme de Suivi des Projets & WebSIG

Application web Flask + PostgreSQL/PostGIS de suivi-évaluation des projets, budgets, bénéficiaires, partenaires et cartographie interactive de l'Association **Green Sédhiou** (2022–2026).

## Fonctionnalités
- **Tableau de bord KPIs & Graphiques** : bilans annuels consolidés 2022–2026, budgets prévus/décaissés, hectares de mangroves restaurés, propagules, plants, foyers améliorés, poubelles de tri.
- **Carte WebSIG Interactive (Leaflet + PostGIS)** : couches vectorielles reprojetées de `EPSG:32628` vers `WGS84 (EPSG:4326)` dans PostgreSQL/PostGIS (limites régionales/départementales, routes de Casamance, zones d'intervention 2025 et 2026, polygone Zone Bouno), sur fond OpenStreetMap (OSM) et Satellite.
- **Gestion Projets, Activités & Partenaires (CRUD)** : création, édition, suppression, fiches détaillées, ajout d'activités et partenaires.
- **Authentification & Rôles (RBAC)** : `admin`, `equipe`, `partenaire`.
- **Exports** : Excel multi-onglets (`.xlsx`), CSV (`.csv`), Fiches et Bilans PDF imprimables.

## Installation locale (Flask ou Streamlit)
```bash
pip install -r requirements.txt
python import_vectors.py
python seed_projects.py

# Lancer la version Streamlit :
streamlit run streamlit_app.py

# Ou lancer la version Flask :
python app.py
```
Par défaut, la configuration locale se place dans `.env` (non suivi par Git, voir `.env.example`) avec `DATABASE_URL`, `SECRET_KEY` et les mots de passe initiaux (`ADMIN_INITIAL_PASSWORD`, `PARTENAIRE_INITIAL_PASSWORD`). Si PostgreSQL n'est pas joignable (ex. sur Streamlit Community Cloud sans base distante), `streamlit_app.py` bascule automatiquement sur le mode autonome (`SQLite` + couches `data/*.geojson` reprojetées en WGS84).

## Déploiement Streamlit Community Cloud
1. Connecter le dépôt GitHub `25Bassirou/green-sedhiou-suivi` sur [share.streamlit.io](https://share.streamlit.io).
2. Sélectionner la branche `main` et le fichier principal **`streamlit_app.py`**.
3. *(Optionnel)* Ajouter `DATABASE_URL = "postgresql://..."` dans **Advanced settings → Secrets** pour connecter une base PostGIS distante.

## Déploiement Render (Flask + PostgreSQL/PostGIS)
Le fichier `render.yaml` configure automatiquement la base PostgreSQL/PostGIS gratuite (`green-sedhiou-db`) et le service web Flask (`green-sedhiou-suivi` avec `requirements-render.txt`).
- Lien Blueprint 1-clic : `https://render.com/deploy?repo=https://github.com/25Bassirou/green-sedhiou-suivi`
