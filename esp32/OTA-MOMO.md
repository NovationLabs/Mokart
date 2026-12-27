# Déléguer les publications OTA Mokart dev à Momo

## Principe et sécurité

L'ESP32 conserve la clé publique propriétaire actuelle et accepte par défaut une
seconde clé publique ECDSA P-256 dédiée à Momo, volontairement provisionnée dans
`esp32/src/ota_momo_key.h` pour que les cartes Mokart puissent recevoir des OTA
signées par l'agent. Le format du manifeste et les vérifications de version,
signature et empreinte du firmware ne changent pas.

Le backend n'autorise le jeton Momo que dans l'environnement Railway `dev`,
avec activation explicite, jeton différent du propriétaire et clé publique
configurée. Il vérifie la signature Momo sur le contenu/version exacts avant
d'annoncer le firmware. L'ancien jeton propriétaire continue à fonctionner.

La clé privée Momo ne doit JAMAIS être dans Git, une conversation ou un artefact.
Pour fonctionner quand le Mac est éteint, utiliser un service Railway isolé
dont les deux secrets sont saisis manuellement comme variables scellées.
Momo pourra déclencher ce service via son accès Railway, sans lire ses secrets.
En l'absence de cette configuration, seules les publications depuis le Mac sont possibles.
Le service additionnel peut induire un coût Railway, notamment au build de
PlatformIO. **Ne pas commencer ce provisionnement si ce coût n'est pas accepté.**
Aucun workflow GitHub Actions supplémentaire n'est ajouté.

## 1. Mac : générer les clés et publier exclusivement la clé publique

Depuis le checkout Mokart habituel (qui contient déjà `esp32/.ota/signing.pem`
et `esp32/.ota/publish-token`), vérifier d'abord que les changements locaux sont sauvegardés.

```bash
git status --short
git fetch origin
git switch --track origin/feat/esp32-delegated-ota
python3 esp32/tools/provision_momo_ota.py
git status --short
git add esp32/src/ota_momo_key.h
git diff --cached --stat
git commit -m "feat(esp32): trust Mokart dev delegate public key"
git push origin HEAD
```

Si la branche locale existe déjà, utiliser `git switch feat/esp32-delegated-ota`
et vérifier que son contenu correspond au remote. Ne jamais écraser des fichiers
existants ou régénérer les clés en cas de message d'arrêt. Le script crée :

- `esp32/.ota/momo-signing.pem` : clé privée distincte (0600).
- `esp32/.ota/momo-publish-token` : jeton aléatoire distinct (0600).
- `esp32/.ota/momo-public.pem` : clé publique.
- `esp32/src/ota_momo_key.h` : clé publique SEULE à versionner.

Le dossier `.ota` est ignoré par Git et Docker. Ne pas publier ou envoyer son
contenu. Garder une copie sécurisée des clés propriétaires et de délégation.

## 2. Mac : migration de la carte avec la clé propriétaire actuelle

Le recâblage D25/D26 a été confirmé par Léo. La branche contient déjà cette
modification et l'affichage OLED. Avant de publier, vérifier les versions actuelles
et l'heure de réception de la télémétrie :

```bash
curl -fsS https://api-dev.mokart.fr/esp32-test/data | python3 -c 'import json,sys; s=json.load(sys.stdin).get("sample") or {}; print("Installée:",s.get("firmware_version"),"Reçue:",s.get("received_at"))'
curl -fsS https://api-dev.mokart.fr/esp32-ota/manifest | head -n 1
```

Une réponse HTTP 204 au manifeste signifie qu'aucun paquet n'est annoncé actuellement,
pas que la carte est vierge. Choisir une version supérieure à celle installée,
annoncée, ET à la dernière jamais distribuée (consulter les dossiers
`esp32/.ota/<version>` et l'historique). Si inconnu ou télémétrie ancienne, arrêter.

```bash
read -r "VERSION?Version de migration (strictement supérieure aux précédentes) : "
ESP32_OTA_PUBLISH_KEY="$(cat esp32/.ota/publish-token)" python3 esp32/tools/package_ota.py "$VERSION" --signer owner --publish
```

Le script vérifie la correspondance de la clé propriétaire et la taille du binaire.
La carte doit se reconnecter, télécharger, vérifier et redémarrer. Attendre une
télémétrie fraîche qui affiche exactement la version choisie avant d'autoriser Momo.
La migration peut être publiée avec l'API existante : elle reste signée par Léo.
Si la carte ne rejoint pas le réseau ou les capteurs ne fonctionnent pas, arrêter
et diagnostiquer avant toute autre OTA.

## 3. Railway : activer le token dédié uniquement sur API dev

Faire intégrer la branche avec le header public dans dev via le processus d'équipe.
Le déploiement dev doit inclure `api/esp32_ota/routes.py` et les Dockerfiles modifiés,
qui installent OpenSSL. Attention : une fusion sur dev déclenchera les workflows
existants si activés ; vérifier le quota GitHub Actions avant de la faire. Ne pas
modifier la production, le jeton propriétaire ni les règles de branche.

Dans Railway > Mokart > environnement dev > service api > Variables :

1. `ESP32_OTA_MOMO_ENABLED=1`
2. `ESP32_OTA_MOMO_PUBLIC_KEY` : copier la clé **publique** avec
   `pbcopy < esp32/.ota/momo-public.pem`, coller telle quelle.
3. `ESP32_OTA_MOMO_PUBLISH_KEY` : créer cette variable en mode scellé (secret).
   Copier localement avec `tr -d '\n' < esp32/.ota/momo-publish-token | pbcopy`, coller.
   Le token doit être sans retour à la ligne final ; ne jamais le transmettre en chat.
   Vider le presse-papiers après : `pbcopy < /dev/null`.

Vérifier `RAILWAY_ENVIRONMENT_NAME` fourni par Railway : il doit être `dev`. Ne pas
forcer la valeur en production. Déployer uniquement API dev au moment choisi par Léo.

## 4. Railway : service de publication Momo sans dépendance au Mac

Cette étape est optionnelle tant que Momo n'a pas encore besoin de publier seul,
mais nécessaire pour qu'il puisse le faire sans Mac et sans transmettre de secrets.

- Créer un service isolé **mokart-ota-momo** dans l'environnement **dev** du projet Mokart.
- Source : dépôt privé NovationLabs/Mokart, branche de délégation contenant le header
  public. Racine du dépôt ; définir `RAILWAY_DOCKERFILE_PATH=esp32/Dockerfile.ota`. Ne connecter que la branche contrôlée et les commits approuvés, car le code de déploiement peut accéder aux variables scellées.
- Aucun domaine public. Politique de redémarrage **Never** (job de publication ponctuel).
- Dans les variables du nouveau service, ajouter en mode scellé :
  - `ESP32_OTA_MOMO_SIGNING_PEM` : `pbcopy < esp32/.ota/momo-signing.pem`, coller
    le PEM multiligne exact.
  - `ESP32_OTA_MOMO_PUBLISH_KEY` : même jeton Momo que l'API, sans saut de ligne
    final (`tr -d '\n' < esp32/.ota/momo-publish-token | pbcopy`).
- Laisser `MOKART_OTA_REQUEST` ABSENT. Vider le presse-papiers (`pbcopy < /dev/null`).
- Déployer manuellement à un moment choisi. Le premier build PlatformIO
  télécharge des outils volumineux ; ne pas déclencher de build avant accord sur
  le coût. Sans demande armée, le service affiche `OTA job unarmed; no action`
  et se termine sans compiler ni publier. Ce service n'a pas besoin de rendre
  ses secrets accessibles au plugin.

Une fois la migration physique confirmée et le service prêt, Momo peut préparer
une nouvelle version sur une branche approuvée. Pour une publication explicitement
autorisée, il armera le service avec une valeur JSON **non secrète** :

```json
{"version":9,"previous_max":8,"commit":"SHA_COMPLET_DU_COMMIT_APPROUVE","expires_at":"DATE_UTC_A_MOINS_DE_45_MINUTES"}
```

Les nombres sont des exemples, pas des versions à publier. Le commit doit
correspondre exactement à `RAILWAY_GIT_COMMIT_SHA` de la source du service.
Le job vérifie la version de la carte et la version annoncée avant et après la
compilation, refuse une télémétrie ancienne, un manifeste illisible, un identifiant
de commit différent ou une demande expirée, et exige un historique de version
`previous_max` confirmé. Le service ne publie qu'avec le jeton et la clé Momo.
Une approbation de release ne vaut que pour le commit et la version demandés.
Après le run, désarmer `MOKART_OTA_REQUEST` et vérifier indépendamment le manifeste et
la télémétrie. Ne pas relancer en boucle en cas de réponse incertaine.

## Révoquer l'accès Momo

Désactiver `ESP32_OTA_MOMO_ENABLED` sur API dev, retirer son jeton, puis supprimer
ou mettre hors service le job après vérification. Cela coupe la publication via
cette API. La clé publique déjà installée reste toutefois une autorité firmware
sur la carte : pour la retirer réellement, publier une version plus récente
signée par la clé propriétaire, avec `OTA_MOMO_PUBLIC_KEY` vide, ou reflasher par
USB. Ne jamais perdre la clé propriétaire. Une clé déléguée a intrinsèquement
le pouvoir de signer du firmware ; ce n'est pas une permission matérielle
restreinte aux seuls écrans ou capteurs.

Documentation Railway : [variables scellées](https://docs.railway.com/variables), [Dockerfile personnalisé](https://docs.railway.com/builds/dockerfiles), [politique de redémarrage](https://docs.railway.com/deployments/restart-policy).
