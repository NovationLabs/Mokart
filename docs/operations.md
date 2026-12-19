# Exploitation Mokart

## Déployer et vérifier

1. Ouvrir une PR de la branche de travail vers `dev`. Après revue et succès des vérifications requises, fusionner. Railway suit la branche `dev` pour les services de cet environnement.
2. Dans Railway, sélectionner `dev`, vérifier le SHA déployé et l’état de `db`, `api`, `app` et `web`. Contrôler les adresses publiques et tester le parcours connexion → session → lecture sur des données de test. Les domaines et variables par service figurent dans [la configuration Railway](railway.md).
3. Ouvrir une PR de promotion de `dev` vers `production`, puis attendre les vérifications requises avant fusion. Vérifier le SHA et les services de production. La situation de la base doit être prise en compte à chaque changement de schéma. `api/init.sql` est exécuté sur volume vide et une évolution d’une base existante exige une migration explicite.

```bash
curl -fsS https://api-dev.mokart.fr/health
curl -fsS -o /dev/null https://app-dev.mokart.fr/
curl -fsS -o /dev/null https://dev.mokart.fr/
```

En production, utiliser `api.mokart.fr`, `app.mokart.fr` et `mokart.fr`. `/health` vérifie la connexion PostgreSQL avec `SELECT 1`. La validation du parcours applicatif est distincte de ce contrôle. [Vérifications GitHub Actions](ci.md)

## Logs, redémarrage et retour arrière

- Dans Railway, sélectionner l’environnement et le service, puis **Deployments → View logs**. Utiliser les logs de build pour un échec de construction et les logs de déploiement pour une erreur au démarrage ou en cours de fonctionnement. Relever l’heure UTC, le SHA, le service et l’erreur, sans copier de secrets ou de jetons. Pour un échec interservices, corréler les logs de l’API et de `db`.
- **Restart** redémarre le processus du déploiement. **Redeploy** recrée le déploiement sélectionné avec la même source et configuration de build. En cas de régression, **Rollback** sur un déploiement précédent disponible rétablit l’image et les variables associées. Vérifier la compatibilité du schéma déjà en base avant ce retour arrière, puis vérifier `/health` et le parcours impacté. [Actions de déploiement Railway](https://docs.railway.com/deployments/deployment-actions)
- En local, utiliser `docker compose ps`, `docker compose logs --tail=100 api db` et `docker compose restart api` pour un redémarrage simple. Après changement de `.env`, recréer le service avec `docker compose up -d api`. Ajouter `--build` si son image a changé. Pour la stack de production locale, ajouter `-f docker-compose.prod.yml` à chaque commande.

## Sauvegarder PostgreSQL

Le service `backup` utilise `pg_dump` au format custom. Il contrôle le catalogue avec `pg_restore --list`, compare une empreinte logique au dernier dump, envoie les changements vers Cloudflare R2 et applique la rétention. La configuration versionnée décrit une exécution les mercredis et samedis à 02:00 UTC et deux dumps distincts conservés par base et environnement. Une exécution qui journalise `unchanged` conserve le dernier dump. [Paramètres Railway et R2](railway.md#sauvegardes-postgresql)

Pour valider une exécution, consulter son code de sortie et ses logs, puis vérifier la présence de l’objet sous `<préfixe>/<base>/<base>-<date UTC>.dump` ou l’existence de l’objet conservé. Pour un essai local avec les identifiants d’un bucket de test renseignés dans `.env`, lancer `docker compose --profile backup run --rm backup`. Le contrôle du catalogue est suivi d’un exercice de restauration pour valider la récupérabilité.

## Restaurer PostgreSQL

1. Identifier le dump par environnement, base et date UTC. Préparer un serveur PostgreSQL isolé avec une base de même nom que la source. Le script utilise le nom de la base cible pour trouver l’archive dans R2. Vérifier `PGHOST`, `PGPORT`, le nom de la base et `BACKUP_PREFIX` avant l’exécution.
2. Lancer une tâche ponctuelle, avec l’image `backup` et les paramètres R2 de la source, mais des identifiants PostgreSQL de la cible isolée. Spécifier l’archive à restaurer. Sans le second argument, le script choisit le dernier dump pour le préfixe et la base demandés.

   ```sh
   mokart-restore mokart mokart-20261017T020000Z.dump
   ```

   Depuis Compose, utiliser `docker compose --profile backup run --rm --no-deps` et fournir à la tâche les variables PostgreSQL de la cible isolée, lues depuis un fichier dédié via `-e PGHOST -e PGPORT -e PGUSER -e PGPASSWORD` après les avoir exportées dans le shell. Fournir aussi `-e BACKUP_PREFIX` si l’archive est dans un préfixe différent de `local`. Terminer la commande par `backup mokart-restore <base> <dump>`. La cible doit être joignable depuis le conteneur.

3. Le script applique `pg_restore --clean --if-exists --single-transaction` sur la cible. Après succès, vérifier les tables, quelques volumes de données et un couple session/télémétrie attendu, puis faire le test applicatif contre la base restaurée. Le dump est créé sans propriétaires ni privilèges. Vérifier séparément les comptes, droits et dépendances d’environnement. Consigner le dump choisi, la durée et le résultat de l’exercice.
4. Pour une reprise réelle, prévoir une fenêtre d’intervention, suspendre les écritures, conserver un export de l’état courant si possible, puis appliquer la restauration validée. Vérifier les données et les lectures avant de réactiver les écritures. Avec une base de remplacement, mettre à jour la connexion de l’API et celle des services qui utilisent effectivement la base.

## Incidents courants

| Symptôme | Vérification ou action |
| --- | --- |
| `/health` renvoie 503 | Confirmer le démarrage et l’espace disque de `db`, puis contrôler l’hôte privé, le port, le nom de base et les références PostgreSQL de `DATABASE_URL`. |
| Le tableau de bord répond, ses appels API échouent | Tester `/health` directement et via le proxy `/api/health`. Sur une origine différente, vérifier `ALLOWED_ORIGINS`. |
| Les sessions utilisateur expirent après un redémarrage | Chercher l’avertissement `SECRET_KEY` dans les logs. Vérifier que la clé stable du bon environnement est disponible, puis se reconnecter. |
| L’API répond 500 après une évolution du schéma | Examiner l’erreur PostgreSQL et comparer le schéma du volume à la version attendue. Préparer la migration ou revenir à un déploiement compatible. Préserver le volume. |
| Une session créée ne contient pas de télémétrie | Vérifier le résultat de l’import GNSS/IMU ou de l’écriture API, le rôle d’écriture et l’ID de la session. Vérifier la présence des timestamps dans la base de l’environnement ciblé. |
| La tâche backup est en erreur ou aucun dump attendu n’est visible | Vérifier l’heure UTC, les logs, les noms de base, le préfixe, les autorisations du bucket et la connectivité PostgreSQL/R2. Vérifier le dernier dump avant toute relance. |
| L’agent IA redémarre ou le chat ne répond plus | Vérifier les logs de l’interface et de l’agent, `AGENT_API_URL` côté interface et les paramètres `LLM_*` côté agent. |
