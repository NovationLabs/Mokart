# Mises à jour OTA Mokart (dev)

La carte démarre avec un firmware OTA chargé une fois par USB. Le flash de ce
bootstrap conserve les identifiants Wi-Fi et la clé de télémétrie en NVS.
Chaque version doit être strictement supérieure à celle qui tourne sur la carte.

## Test sur le réseau local

1. Créer le paquet signé avec `python3 esp32/tools/package_ota.py 2`.
2. Servir uniquement le dossier `esp32/.ota/2` via HTTPS sur le LAN.
   Utiliser un nom DNS local correspondant au certificat et une chaîne reconnue
   par le bundle CA de la carte. Prévoir un accès NTP pour régler son horloge.
3. Pendant la configuration initiale, envoyer `OTA_LOCAL` puis
   `https://ota.example.org:8443` sur le port série à 115200 bauds, sur deux lignes.
   Maintenir la carte alimentée. Elle interroge cette adresse toutes les minutes
   et reprend le canal HTTPS après l’installation. Une ligne vide après
   `OTA_LOCAL` rétablit également le canal HTTPS.

Le réseau local doit permettre les connexions entre la carte et le Mac.
La signature du manifeste et l’empreinte du binaire sont vérifiées avant
la sélection du nouveau firmware.

## Test depuis Internet

Avec `ESP32_OTA_PUBLISH_KEY` disponible dans l’environnement local, lancer
`python3 esp32/tools/package_ota.py 3 --publish`. Le firmware interroge
`https://api-dev.mokart.fr/esp32-ota/manifest` chaque minute. La version
installée apparaît dans `/esp32-test/data`, dans le champ `firmware_version`.

L’API de développement conserve un paquet en mémoire. Après un redémarrage
Railway, republier le paquet si une carte doit encore l’installer. La clé de
signature privée reste dans `esp32/.ota/signing.pem`, sur le Mac. Le jeton
de publication Railway et la clé de signature sont deux secrets distincts.
