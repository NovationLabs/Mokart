<div align="center">
  <a href="https://mokart.fr"><img src=".github/mokart-logo.png" alt="Mokart" width="360" /></a>
</div>

<div align="center">

  ![Docker](https://img.shields.io/badge/Docker-required-2496ED?logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)

</div>

<div align="center">

[![Reliability Rating](https://sonarcloud.io/api/project_badges/measure?project=mokart&metric=reliability_rating)](https://sonarcloud.io/summary/overall?id=mokart&branch=dev)
[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=mokart&metric=coverage)](https://sonarcloud.io/summary/new_code?id=mokart)
[![Quality gate status](https://sonarcloud.io/api/project_badges/measure?project=mokart&metric=alert_status)](https://sonarcloud.io/project/activity?id=mokart)
[![Duplicated Lines (%)](https://sonarcloud.io/api/project_badges/measure?project=mokart&metric=duplicated_lines_density)](https://sonarcloud.io/component_measures?id=mokart&metric=duplicated_lines_density&view=list)
[![Lines of code](https://sonarcloud.io/api/project_badges/measure?project=mokart&metric=ncloc)](https://sonarcloud.io/code?id=mokart)
[![CodeRabbit](https://img.shields.io/badge/CodeRabbit-Code%20Review-FF570A?logo=coderabbit&logoColor=white)](https://www.coderabbit.ai/)

</div>

<div align="center">

[![Mokart Dev CI](https://github.com/novationlabs/mokart/actions/workflows/build_dev.yml/badge.svg)](https://github.com/novationlabs/mokart/actions)
[![Mokart Prod CI](https://github.com/novationlabs/mokart/actions/workflows/build_prod.yml/badge.svg)](https://github.com/novationlabs/mokart/actions)
[![Mokart Lint & Build](https://github.com/novationlabs/mokart/actions/workflows/lint.yml/badge.svg)](https://github.com/novationlabs/mokart/actions/workflows/lint.yml)
[![Mokart Security CI](https://github.com/novationlabs/mokart/actions/workflows/security-ci.yml/badge.svg)](https://github.com/novationlabs/mokart/actions/workflows/security-ci.yml)
[![Mokart Security CD](https://github.com/novationlabs/mokart/actions/workflows/security-cd.yml/badge.svg)](https://github.com/novationlabs/mokart/actions/workflows/security-cd.yml)

</div>

## Architecture

Mokart enregistre les sessions de karting et restitue la télémétrie dans le tableau de bord. PostgreSQL conserve les utilisateurs, circuits, sessions et points capteurs. Le tableau de bord lit ces données via FastAPI. Le HUD téléphone peut rejouer une session enregistrée. Le Raspberry Pi et l’assistant IA ont leurs propres points d’entrée.

| Dossier | Rôle |
| --- | --- |
| `web/` | Site vitrine React |
| `app/` | Tableau de bord et HUD React |
| `api/` | API FastAPI, schéma initial `init.sql` et tests |
| `db/` | Image PostgreSQL 15 utilisée sur Railway |
| `rpi/`, `data_test/` | Acquisition, import GNSS/IMU et données de démonstration |
| `.agent/ai-backend/`, `.agent/ai-front/` | Agent conversationnel et interface web |
| `backup/`, `.nocodb/` | Sauvegarde et restauration PostgreSQL, interface d’administration facultative |
| `.github/workflows/`, `security/`, `docs/` | CI/CD, contrôles de sécurité et documentation |

## Démarrage local

Prérequis pour la stack conteneurisée : Git, Docker démarré, le plugin Docker Compose v2 et OpenSSL. Python 3.12 sert aux tests exécutés depuis l’hôte et Node.js 24 aux commandes frontend hors Docker.

```bash
git clone https://github.com/NovationLabs/Mokart.git
cd Mokart
test -f .env || cp .env.example .env
openssl rand -base64 48
```

Reporter la clé générée dans `SECRET_KEY` dans `.env`, puis démarrer la stack principale.

```bash
docker compose up --build -d db api app web
docker compose ps
curl -fsS http://localhost:8081/health
docker compose logs -f --tail=100 api
docker compose down
```

PostgreSQL exécute `api/init.sql` au premier démarrage sur un volume vide. Si l’API signale une indisponibilité lors de l’initialisation, attendre que PostgreSQL soit prêt puis relancer le contrôle. Pour essayer la configuration de production en local, arrêter d’abord la stack de développement, puis utiliser `docker compose -f docker-compose.prod.yml up --build -d`. Les deux stacks utilisent les mêmes ports HTTP. Arrêter la seconde avec `docker compose -f docker-compose.prod.yml down`.

| Service | Accès local |
| --- | --- |
| Site vitrine | http://localhost:8080 |
| Tableau de bord | http://localhost:8000 |
| API | http://localhost:8081 |
| Swagger / OpenAPI en développement | http://localhost:8081/docs et http://localhost:8081/openapi.json |
| PostgreSQL en développement | `127.0.0.1:5432` |
| Agent et interface IA facultatifs | http://localhost:8002 et http://localhost:8003 après `docker compose up --build -d ai-backend ai-front` |

### Configuration

| Variables | Usage |
| --- | --- |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Identifiants PostgreSQL utilisés pour construire `DATABASE_URL` dans Compose. Hors Compose, fournir `DATABASE_URL` ou les trois variables et `DB_HOST` (défaut `localhost`). |
| `SECRET_KEY` | Clé JWT persistante par environnement, au moins 32 caractères et sans préfixe `change-me`. Avec une valeur absente ou invalide, l’API génère une clé temporaire au démarrage. |
| `DEMO_MODE` | Active le compte de démonstration si `true`. Valeur par défaut `false`. |
| `ALLOWED_ORIGINS`, `API_DOCS` | Origines CORS séparées par des virgules et exposition de Swagger, ReDoc et OpenAPI. Compose dev force `API_DOCS=true`. |
| `REACT_APP_API_URL` | URL choisie par le frontend à la compilation ou au démarrage du serveur dev. Compose dev fournit `http://localhost:8081`. Les Dockerfiles de production compilent avec `/api` derrière Nginx. |
| `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | Clé, modèle et URL de base du fournisseur IA. `AGENT_API_URL` pointe vers l’agent et est fourni par Compose à l’interface. |
| `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | Pour le profil de sauvegarde local. Compose fournit les deux identifiants au conteneur sous les noms `AWS_ACCESS_KEY_ID` et `AWS_SECRET_ACCESS_KEY`. |
| `NC_*`, `PGADMIN_*` | Paramètres des services d’administration dont les blocs Compose sont commentés. |

Conserver les secrets dans `.env` en local et dans les variables Railway pour les environnements hébergés. La [configuration Railway](docs/railway.md) détaille les variables par service et les domaines.

### Commandes de développement et tests

Dans `app/` ou `web/`, exécuter `npm install`, puis `npm start`, `npx tsc --noEmit` ou `npm run build` selon le besoin. Depuis la racine, `ruff check` lance le lint Python.

La suite API utilise une base PostgreSQL 15 dédiée nommée `mokart_test`. Depuis la racine, préparer une instance jetable avec le schéma du dépôt.

```bash
docker run --rm -d --name mokart-test-db -p 127.0.0.1:55432:5432 \
  -e POSTGRES_USER=mokart_test -e POSTGRES_PASSWORD=mokart_test \
  -e POSTGRES_DB=mokart_test \
  -v "$PWD/api/init.sql:/docker-entrypoint-initdb.d/01-init.sql:ro" postgres:15-alpine
docker exec mokart-test-db pg_isready -h 127.0.0.1 -U mokart_test -d mokart_test
```

Une fois PostgreSQL prêt, lancer la suite et générer les rapports.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r api/requirements-test.txt
export PYTHONPATH=api
export MOKART_TEST_DATABASE_URL=postgresql://mokart_test:mokart_test@127.0.0.1:55432/mokart_test
python -m coverage run --rcfile=api/.coveragerc -m pytest api/tests --junitxml=api/junit.xml
python -m coverage report --rcfile=api/.coveragerc
python -m coverage xml --rcfile=api/.coveragerc
docker stop mokart-test-db
```

Pour le seul test de calcul HUD, lancer `PYTHONPATH=api python -m pytest api/tests/test_hud.py` depuis la racine après l’installation des dépendances de test. Voir [les workflows et le rapport SonarCloud](docs/ci.md).

## Documentation

- [Référence de l’API](docs/api.md)
- [Exploitation et reprise](docs/operations.md)
- [CI/CD et couverture](docs/ci.md)
- [Dette technique](docs/technical-debt.md)
- [Rôles et permissions](docs/Roles_and_permissions.md)
- [Installation Raspberry Pi](rpi/rpi_install.md)

## Benchmarks consommation

| Board | Durée | Conso | Python | SSH | Display | Temp | Ventilo |
|---|---|---|---|---|---|---|---|
| RPi Zero 2W | 5 min | 60 mWh | ✅ 1x | ❌ | ❌ | — | ❌ |
| RPi Zero 2W | 50 min | 685 mWh | ✅ 1x | ❌ | ❌ | — | ❌ |
| RPi Zero 2W | 5 min | 155 mWh | ✅ 2x | ✅ 3x | ✅ (blanc) | — | ❌ |
| RPi Zero 2W | 25 min | 745 mWh | ✅ 1x | ✅ 2x + btop | ✅ | 65°C | ❌ |
| RPi Zero 2W | 25 min | 860 mWh | ✅ 1x | ✅ 2x + btop | ✅ | 45°C | ✅ |
| RPi 4 | 24 min | 1000 mWh | ❌ | — | ✅ | — | ❌ |

## Team

- **Léo GREGORI**
- **Clément DORGE**
- **Selim BOUASKER**
- **Anthony COLOMBANI-GAILLEUR**
- **Tom CLERC**
