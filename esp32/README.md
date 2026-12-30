# Firmware ESP32 Mokart

Carte cible `esp32dev`, ESP32 classique avec 4 Mio de flash. Le firmware utilise
Arduino sous PlatformIO. Le canal de mise à jour et la télémétrie ciblent
l’environnement de développement Mokart.

| Fichier | Rôle |
| --- | --- |
| `esp32/src/main.cpp` | Wi-Fi, télémétrie, IMU, OLED, diagnostics I²C et LED |
| `esp32/src/ota.cpp` | Téléchargement HTTPS, vérification du manifeste et installation OTA |
| `esp32/src/ota_key.h` | Clé publique de vérification installée dans le firmware |
| `esp32/tools/package_ota.py` | Compilation, création du manifeste signé et publication |
| `api/esp32_ota/routes.py` | API de publication et de téléchargement sur Mokart dev |

## Modifier et compiler

Depuis la racine du dépôt, avec PlatformIO installé.

```bash
pio run -d esp32
```

Le binaire est généré dans `esp32/.pio/build/esp32dev/firmware.bin`. Le script de
publication fixe `MOKART_OTA_VERSION` à la compilation et exige une image qui
tient dans un emplacement OTA de **1 310 720 octets**. Un agent cloud peut
modifier, compiler et pousser le code avec le seul accès au dépôt. Le push
GitHub ne publie pas de firmware OTA.

## Signer et publier sur Mokart dev

1. Vérifier la version installée dans [la télémétrie](https://api-dev.mokart.fr/esp32/data)
   (`sample.firmware_version`), puis la version annoncée dans
   [le manifeste](https://api-dev.mokart.fr/esp32-ota/manifest). Le premier nombre
   du manifeste est la version. Utiliser un numéro supérieur aux deux et au
   dernier numéro déjà distribué.
2. Depuis le Mac qui détient la clé et le jeton locaux, lancer la commande
   suivante. Ici, `11` est un exemple pour une carte en V9 ou V10. Conserver chaque paquet numéroté dans `.ota/` et incrémenter la version à chaque firmware distribué.

   ```bash
   ESP32_OTA_PUBLISH_KEY="$(cat esp32/.ota/publish-token)" python3 esp32/tools/package_ota.py 11 --publish
   ```

3. Vérifier que la télémétrie revient après redémarrage et que
   `sample.firmware_version` correspond au numéro publié.

Depuis V10, la carte consulte le manifeste **une seule fois par démarrage**, dès que le réseau et l’horloge sont prêts, pendant les 60 premières secondes. Elle ne cherche ni n’installe aucune nouvelle OTA en cours d’utilisation (même après une reconnexion Wi-Fi). Si le réseau n’est pas prêt, si le manifeste est indisponible ou si l’installation échoue, elle attend le prochain redémarrage. Si une version plus récente est annoncée au démarrage, elle vérifie la signature et l’empreinte, l’écrit dans l’emplacement OTA libre, puis redémarre.

La **clé privée de signature** est `esp32/.ota/signing.pem`. Elle doit
correspondre à la clé publique déjà installée sur la carte. Le **jeton de
publication** est un secret distinct, transmis à l’outil via
`ESP32_OTA_PUBLISH_KEY`. Un environnement cloud peut signer et publier
uniquement si ces deux secrets lui sont fournis via un gestionnaire de
secrets. Le dépôt contient la clé publique. La clé privée, le jeton et les
identifiants Wi-Fi restent hors de Git. Aucune publication automatique par
GitHub Actions n’est configurée.

L’API dev garde le dernier paquet en mémoire. Après un redémarrage Railway, le
manifeste peut répondre HTTP 204 tant qu’aucun paquet n’a été republié.

## OTA sur le réseau local

1. Générer un paquet signé de version supérieure, par exemple
   `python3 esp32/tools/package_ota.py 11` sans `--publish`.
2. Servir uniquement le dossier `esp32/.ota/11` sur un hôte HTTPS accessible à la
   carte, limité à celle-ci. Le nom doit correspondre au certificat, et sa
   chaîne doit être reconnue par le bundle de la carte. Prévoir l’accès NTP.
3. Envoyer `OTA_LOCAL` puis l’URL de base HTTPS sur deux lignes via le port
   série à 115 200 bauds. Elle prend effet au prochain démarrage et est effacée après installation.
   Une ligne vide après `OTA_LOCAL` rétablit aussi le canal HTTPS Mokart.

## Carte, Wi-Fi et diagnostic USB

- Le flash initial par USB installe la fonction OTA. Un flash de l’application
  seule conserve les identifiants Wi-Fi et la clé de télémétrie en NVS.
- Au démarrage et après une coupure, la carte essaie les profils **3, 1, 2**.
  Depuis un autre Wi-Fi, elle recherche le partage iPhone toutes les 60 secondes.
- Les commandes série `CONFIG`, `CONFIG2` et `CONFIG3` enregistrent respectivement
  les profils Wi-Fi 1, 2 et iPhone. Envoyer la commande, le SSID puis le mot de
  passe sur trois lignes. `KEY` suivi de la clé configure l’accès à la télémétrie.
- `SCAN` liste les réseaux Wi-Fi. `I2C_SCAN` liste les adresses I²C. Le bus utilise
  **SDA GPIO19 (D19)** et **SCL GPIO18 (D18)** (banc OLED V8 ; le câblage V1/V2 précédent utilisait D25/D26), partagés par l’IMU
  MPU-6050 (généralement à `0x68` ou `0x69`) et l’OLED (`0x3C`).
  Relier les deux modules au même bus, avec une masse commune et des niveaux
  I²C compatibles 3,3 V. Confirmer le recâblage avant toute publication OTA.
  Le pilote SSD1306 128×64 affiche uniquement la version installée. Lors d'une OTA, il affiche le numéro cible, le pourcentage et une barre de progression fondée sur les octets écrits. 100 % apparaît uniquement après vérification du SHA-256 et validation de l'installation, avant redémarrage. En cas d'échec, il revient à la version installée. L'IMU reste facultative ; si l'écran est absent, le firmware continue normalement et retente sa détection toutes les cinq secondes. La barre sera visible lors des OTA lancées depuis V8 ou une version ultérieure. Depuis V9, la page /esp32 affiche la version transmise et le miroir des 1024 octets effectivement écrits sur l’OLED (128 × 64 pixels). Les images pendant une OTA sont envoyées au mieux, selon la mémoire disponible ; l'absence d'image récente n'est pas simulée. Depuis V11, la page affiche également le nom Wi-Fi et l'adresse IP locale privée transmis par la carte, plus la date de dernière réception serveur. Aucune adresse globale, MAC ou SSID n’est exposé. Les anciens firmwares conservent l’alias /esp32-test/data, sans redirection des requêtes de télémétrie.
- La **LED rouge** est le témoin matériel d’alimentation. La **LED bleue** est
  pilotée par le firmware sur GPIO2. Elle reste allumée quand l’accès Internet
  est vérifié, et s’éteint brièvement après chaque envoi de télémétrie réussi.

## Délégation OTA Mokart dev

Voir [la procédure Momo](OTA-MOMO.md) pour la migration propriétaire, la clé dédiée et le service de publication isolé.
