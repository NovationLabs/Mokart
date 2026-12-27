# CI/CD Mokart

GitHub Actions exécute les contrôles du dépôt. Dans ce tableau, les branches d’une PR sont les **branches cibles** et les heures de planification sont en UTC. Railway suit les branches protégées `dev` et `production` dans leurs environnements respectifs. [Procédure de déploiement et de vérification](operations.md#déployer-et-vérifier)

| Workflow | Déclencheur | Vérifications et sorties |
| --- | --- | --- |
| Docker Build Dev (`build_dev.yml`) | Push et PR sur `dev` | Construit les images Docker de développement et de backup, puis vérifie `pg_restore --restrict-key`. |
| Docker Build Prod (`build_prod.yml`) | Push et PR sur `production` | Construit et démarre la stack Compose de production, vérifie l’API et les deux fronts, puis supprime les conteneurs et volumes de la CI. Vérifie aussi `pg_restore --restrict-key`. |
| Lint & Build (`lint.yml`) | Push sur `dev` ou `production`, PR toutes cibles | Ruff, typecheck et build de `app` et `web` sous Node 24. |
| API Tests (`api-tests.yml`) | Push sur `dev`, `production` ou `test/**`, PR vers `dev` ou `production` | Pytest sous Python 3.12 avec PostgreSQL 15 initialisé depuis `api/init.sql`. Publie l’artefact `api-test-reports`. |
| Security CI (`security-ci.yml`) | Push et PR sur `dev` ou `production`, lundi à 05:17, lancement manuel | Gitleaks, audits de dépendances, CodeQL, Trivy et score de conformité minimum 60. |
| Security CD (`security-cd.yml`) | Push sur `dev` ou `production`, événement `deployment_status`, tous les jours à 06:43, lancement manuel | Le job `porte` tourne sur push. Le job de vérification en ligne tourne après un déploiement signalé réussi, selon le cron ou sur demande. Il ouvre une issue si un écart est détecté. |
| SonarQube Discord (`sonar-discord.yml`) | Push sur `dev`, lancement manuel | Lit les résultats SonarCloud et publie le résumé sur Discord. |
| SonarCloud Issues Export (`sonar-issues-export.yml`) | Push sur `dev`, PR vers `dev` pour le workflow ou le script d’export, lancement manuel, quotidien à 13:30 et 14:30 | Filtre les exécutions programmées selon l’heure de New York pour viser 09:30. Exporte les issues SonarCloud en artefact. |

Le job `porte` et les tests sont définis dans GitHub Actions. La condition d’attente de Railway et les vérifications de fusion requises dépendent de la configuration des services et des règles GitHub.

## Preuves de tests et de couverture

La suite vérifie le parcours inscription/connexion → création contrôlée de session → ingestion → lecture des points et des statistiques, les refus d’accès, l’état de la base et un cas de calcul HUD. Le rapport JUnit `api/junit.xml` contient les résultats. Le rapport Cobertura `api/coverage.xml` mesure la couverture des lignes et branches du code Python d’`api/`. Le workflow les joint à l’exécution sous `api-test-reports`. Aucun seuil de couverture n’est ajouté par ce workflow. [Lancement local des tests](../README.md#commandes-de-développement-et-tests)

## Import SonarCloud

Les deux workflows historiques lisent des résultats existants. L’étape d’import dans `api-tests.yml` analyse le projet `novationlabs/mokart` après les tests et lit le XML via `sonar.python.coverage.reportPaths`. L’étape n’attend pas le verdict d’un nouveau Quality Gate et se limite aux push sur `dev` et aux PR internes vers `dev` hors Dependabot. Toutes les PR visées par le workflow produisent leurs rapports de tests indépendamment du scanner.

Pour activer l’import avec un compte administrateur du projet et du dépôt :

1. Vérifier que le secret GitHub `SONAR_TOKEN` permet **Execute Analysis** sur le projet `mokart`. Si le projet utilise Automatic Analysis dans SonarCloud, désactiver ce mode et basculer vers l’analyse par CI au même moment que l’activation GitHub.
2. Définir la variable GitHub Actions `SONAR_CI_ANALYSIS=true` dans le dépôt. Exécuter le workflow par un push sur `dev` ou par une PR interne vers `dev`.
3. Vérifier dans le log de l’étape **Import coverage into SonarCloud** que le capteur Python lit `api/coverage.xml` et résout les chemins. Comparer le SHA dans SonarCloud à celui de l’exécution et consulter la mesure de couverture. Vérifier ensuite que le check Sonar attendu remonte dans GitHub. [Documentation SonarCloud sur la couverture Python](https://docs.sonarsource.com/sonarqube-cloud/analyzing-source-code/test-coverage/python-test-coverage) · [Projet Mokart dans SonarCloud](https://sonarcloud.io/summary/overall?id=mokart&branch=dev)
