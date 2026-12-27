# Référence API V1

L’API FastAPI du tableau de bord est disponible sur `http://localhost:8081` avec Docker Compose, sur `https://api-dev.mokart.fr` et sur `https://api.mokart.fr`. Le proxy du tableau de bord ajoute le préfixe `/api` aux chemins de cette page. En développement, `/docs`, `/redoc` et `/openapi.json` exposent le contrat généré par FastAPI.

Les requêtes avec corps utilisent `Content-Type: application/json`. Les routes protégées utilisent `Authorization: Bearer <access_token>` avec le jeton obtenu par connexion ou inscription. Le JWT expire après 12 heures. Pour les comptes classiques, l’API vérifie l’état du compte et lit le rôle courant en base. Les écritures autorisées et le périmètre de lecture par rôle sont détaillés dans [Rôles et permissions](Roles_and_permissions.md).

Sauf indication contraire, les succès renvoient HTTP 200. Les erreurs métier ont la forme `{"detail":"…"}`. Les erreurs de validation FastAPI (422) renvoient une liste dans `detail`, avec la localisation et le motif de chaque erreur. Sur les routes protégées, un jeton absent, expiré ou invalide donne 401, un rôle insuffisant donne 403. Le middleware peut retourner 408 après 120 s. Une exception imprévue peut produire 500, selon la route avec ou sans enveloppe JSON.

## Santé et authentification

| Route | Entrée | Réponse et erreurs propres à la route |
| --- | --- | --- |
| `GET /` | Publique | `{"message":"Mokart API","status":"running"}` |
| `GET /health` | Publique | `{"status":"ok","database":"connected"}` ou 503 avec `{"status":"error","database":"unavailable"}` |
| `POST /auth/register` | `email`, `password`, `confirm_password`, `kart` facultatif | `Auth` avec un compte `driver`. 400 si mot de passe différent, hors plage 10–256 caractères, adresse rejetée ou compte impossible à créer. 429 après trop de tentatives. |
| `POST /auth/login` | `email`, `password` | `Auth`. 401 si les identifiants ou le compte sont invalides. 403 pour le compte démo si le mode est désactivé. 429 après trop de tentatives. |

`Auth` contient `message`, `user` (`id`, `email`, `username`, `role`, `first_name`, `last_name`, `user_metadata.kart` et, pour les comptes classiques, `phone` et `created_at`) et `session` (`access_token`, `token_type` égal à `bearer`, `expires_at` en secondes Unix).

## Sessions et télémétrie

Les identifiants de session, de circuit et d’utilisateur désignent des UUID. Pour les lectures par session, les membres du staff ont accès à toutes les sessions et les autres comptes uniquement aux leurs. Les lectures protégées par session répondent 404 si la session appartient à un autre compte.

| Route | Paramètres et accès | Réponse et erreurs propres à la route |
| --- | --- | --- |
| `GET /sessions/` | Bearer | Tableau de `Session`, filtré sur le compte hors staff. |
| `POST /sessions/` | Bearer. Corps JSON, champ utile `kart` facultatif. `user_id` est pris en compte pour le staff et le rôle `device_kart` s’il est fourni. | `Session`. Le serveur génère l’identifiant et la date. Le champ `circuit_id` du corps n’est pas enregistré par cette route. 403 en démo. |
| `GET /sessions/user/{user_id}/circuit/{circuit_id}` | Bearer, deux UUID. | Tableau de `Session` par date décroissante. 403 si le compte non staff demande un autre utilisateur. |
| `GET /sessions/{session_id}/sensor-data` | Bearer. `limit` de 1 à 5 000, défaut 5 000. `offset` entier ≥ 0, défaut 0. | Tableau de `PointCapteur` par timestamp croissant. 404 si la session ou la page est vide ou inaccessible. |
| `POST /sessions/{session_id}/sensor-data` | Bearer, rôle `admin` ou `device_kart`. Corps `PointCapteur`. L’UUID de l’URL fait foi. | `PointCapteur` enregistré. 404 si l’UUID de l’URL est mal formé. Un doublon de `(session_id, timestamp)` ou une référence inexistante peut rendre 500. |
| `GET /sessions/{session_id}/stats` | Bearer. `limit` de 1 à 20 000, défaut 10 000. | `session_id`, `total_points`, `duration_ms`, `limited` (nombre de points lus égal à la limite), `uwb_coverage`, `imu_coverage`, `steering_coverage` et `bounds`. 404 sans données ou accès. |
| `GET /sessions/{session_id}/trajectory` | Bearer | Tableau de `{x, y, timestamp, steering_angle}` ordonné par timestamp et filtré sur les points XY complets. 404 sans points capteurs ou accès. |
| `GET /sessions/{session_id}/hud-frames` | Route publique du replay. `dt_s` dans ]0, 1], défaut 0,1. `g_scale` dans ]0, 10], défaut 1. `limit` de 1 à 20 000, défaut 20 000. | `session_id`, `kart`, `circuit_id`, `dt_s`, `bounds`, `best_lap`, `track` et `frames`. 404 si UUID mal formé ou sans points. L’accès est recensé dans la [dette technique](technical-debt.md). |

- `Session` contient `id`, `user_id`, `kart`, `circuit_id`, `created_at`. Les dates sont en ISO 8601.
- `PointCapteur` exige `session_id` (chaîne) et `timestamp` (entier en millisecondes). Les champs numériques `uwb_x/y/z`, `imu_ax/ay/az`, `imu_gx/gy/gz` et `steering_angle` sont facultatifs et peuvent être nuls.
- Les statistiques de couverture de données sont les pourcentages de points renseignés pour `uwb_x`, `imu_ax` et `steering_angle`. `bounds` contient `min_x`, `max_x`, `min_y`, `max_y`.
- Chaque frame HUD contient `t`, `speed` (km/h), `gx`, `gy`, `delta`, `lap`, `lap_time`, `sector`, `x` et `y`. Les temps du HUD sont exprimés en secondes. `dt_s` fixe l’intervalle de calcul, `g_scale` le facteur IMU. `track` est une liste de paires `[x, y]` et `best_lap` peut être nul.

### Exemple local

Avec un compte déjà inscrit et `jq` installé, obtenir un jeton et créer une session.

```bash
API=http://localhost:8081
read -r -s PASSWORD
TOKEN=$(jq -n --arg email 'pilote@example.com' --arg password "$PASSWORD" \
  '{email: $email, password: $password}' |
  curl -fsS "$API/auth/login" -H 'Content-Type: application/json' --data-binary @- |
  jq -er '.session.access_token')
unset PASSWORD
SESSION_ID=$(curl -fsS "$API/sessions/" -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"kart":"Kart 01"}' | jq -er '.id')
curl -fsS "$API/sessions/" -H "Authorization: Bearer $TOKEN"
```

Un jeton d’écriture autorisé permet d’ajouter des points. Une session doit contenir des points avant que ses statistiques soient disponibles.

```bash
jq -n --arg id "$SESSION_ID" '{session_id: $id, timestamp: 1000, uwb_x: 2, uwb_y: 5}' |
  curl -fsS "$API/sessions/$SESSION_ID/sensor-data" -H "Authorization: Bearer $WRITER_TOKEN" \
    -H 'Content-Type: application/json' --data-binary @-
curl -fsS "$API/sessions/$SESSION_ID/stats?limit=500" -H "Authorization: Bearer $TOKEN"
```

## Circuits

Toutes ces routes exigent un Bearer. Les bordures et les trajectoires ont des coordonnées `x` et `y` dans le repère du circuit.

| Route | Entrée | Réponse et erreurs propres à la route |
| --- | --- | --- |
| `GET /circuits/` | Aucune | Liste de `{id, name, description, created_at}`. |
| `GET /circuits/{circuit_id}/boundaries` | UUID du circuit | Liste de `{id, circuit_id, side, point_order, x, y}`, triée par côté puis ordre. Liste vide sans bordures. |
| `GET /circuits/{circuit_id}/optimal-trajectory` | UUID du circuit | Liste de `{id, circuit_id, point_order, x, y, created_at}`. 404 si aucune trajectoire calculée. |
| `POST /circuits/{circuit_id}/optimal-trajectory` | UUID du circuit, sans corps | Calcule, enregistre et renvoie la liste au même format. 400 si un côté manque, 403 en démo, 404 si l’UUID est invalide ou sans bordures, 429 si trop de calculs hors staff. |
| `GET /circuits/{circuit_id}/trajectory-comparison/{session_id}` | UUID du circuit et de la session | `{session_id, optimal_trajectory, actual_trajectory, deviation_stats}`. La trajectoire réelle ajoute `timestamp` aux coordonnées. Les statistiques donnent les écarts moyen, min, max et l’écart-type. 404 si session inaccessible, trajectoire optimale absente ou pas de points XY. |
| `GET /circuits/week-circuit/simulation-data` | Aucune | `{circuit, boundaries, optimal_trajectory}` pour `Week Circuit`. Calcule la trajectoire en mémoire si absente. 400 si bordures incomplètes et calcul nécessaire, 404 si le circuit est absent. |

## Utilisateurs et tableau de bord

| Route | Entrée | Réponse et erreurs propres à la route |
| --- | --- | --- |
| `GET /users/profile` | Bearer | `Profil` du compte courant, 404 si absent. |
| `PUT /users/profile` | Bearer. `first_name`, `last_name`, `phone`, `email` facultatifs. Les valeurs nulles sont ignorées. | `Profil`, 400 sans champ à mettre à jour ou si l’écriture échoue, 403 en démo, 404 si le compte est absent. |
| `GET /users/notifications` | Bearer. `unread_only` booléen, défaut `false`. | Tableau de `{id, title, message, type, read, created_at}`. |
| `PUT /users/notifications/{notification_id}/read` | Bearer, UUID d’une notification du compte | `{message}`, 404 si absente ou hors périmètre. |
| `PUT /users/notifications/read-all` | Bearer, sans corps | `{message}` contenant le nombre de notifications marquées comme lues. |
| `GET /dashboard/data` | Bearer | `user_role` et blocs optionnels selon le rôle, dont `user_stats`, `karts_status`, `electrical_modules`, `circuit_info`, `system_status`, classement, météo et alertes. Les données du tableau de bord proviennent de générateurs de démonstration. |

`Profil` contient `id`, `username`, `email`, `first_name`, `last_name`, `phone`, `created_at`.

Les routes suivantes exigent le rôle `admin`. Elles renvoient `Utilisateur` (`Profil` et `kart`, `role`, `is_active`, `license_number`, `license_expiry`, `updated_at`, `last_login` optionnel) ou l’objet indiqué.

| Route | Entrée | Réponse et erreurs propres à la route |
| --- | --- | --- |
| `GET /admin/users` ou `/admin/users/` | Aucune | Liste d’utilisateurs. |
| `GET /admin/users/stats` | Aucune | `{total, active, inactive, by_role, new_users_this_month}`. |
| `GET /admin/users/{user_id}` | UUID | Utilisateur, 404 si absent. |
| `POST /admin/users` ou `/admin/users/` | `username`, `email`, `password`, `role`. `first_name`, `last_name`, `phone`, `kart`, `license_number`, `license_expiry` facultatifs. | Utilisateur. 400 pour un rôle ou un mot de passe rejeté ou si le nom/adresse est déjà utilisé. |
| `PUT /admin/users/{user_id}` | UUID. Champs de création facultatifs, valeurs nulles ignorées. | Utilisateur. 400 pour un rôle ou un mot de passe rejeté, 404 si absent. |
| `PUT /admin/users/{user_id}/toggle-status` | UUID, sans corps | `{message}`. 400 si l’admin se cible lui-même, 404 si absent. |
| `DELETE /admin/users/{user_id}` | UUID, sans corps | `{message}`. Supprime aussi les sessions et notifications associées. 400 si l’admin se cible lui-même, 404 si absent. |

## Interface et API de l’assistant IA

Ces routes appartiennent à des services distincts de l’API de télémétrie. En local, l’interface écoute sur `8003` et l’agent sur `8002`. Sur Railway, l’interface est publique et l’agent est accessible sur le réseau privé.

| Service et route | Entrée | Sortie |
| --- | --- | --- |
| Interface `GET /` | Aucune | Page HTML du chat. |
| Interface `POST /api/chat` | `{"messages":[{"role":"user","content":"Bonjour"}]}` | Flux SSE relayé depuis l’agent. 400 si corps invalide, 413 au-delà de 64 Kio, 429 si la limite de chat est atteinte. Une erreur HTTP amont peut être encodée dans un événement SSE. |
| Agent `GET /health` | Aucune | `{status, agent}`, avec `agent` booléen. |
| Agent `GET /v1/models` | Aucune | Liste de modèles indiquant `mokart-agent`. |
| Agent `POST /v1/chat/completions` | Tableau `messages`, avec `role` (`user` ou `assistant`) et `content`. Le dernier message retenu doit venir de l’utilisateur. | SSE au format `chat.completion.chunk`, terminé par `data: [DONE]`. 400 si requête invalide, 413 au-delà de 64 Kio. |
