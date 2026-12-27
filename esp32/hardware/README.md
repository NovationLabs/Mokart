# Montage matériel ESP32 Mokart

Prototype sur breadboard, alimenté par batterie rechargeable 1S. Le circuit a été
testé en **simulation** dans Zen Circuit Lab le 27 décembre 2026 ; le montage
physique et les pointes de courant restent à valider.

![Montage Mokart sur breadboard, export natif Zen Circuit Lab](wiring.png)

## Reproduire ou modifier la simulation

1. Télécharger [build.json](build.json).
2. Ouvrir [Zen Circuit Lab](https://zencircuitlab.com/).
3. Utiliser **Open a circuit file** pour importer le JSON, puis **Fit**.
4. Choisir **Bench** pour le câblage physique ou **Schematic** pour le schéma.
5. Après une modification, exporter le JSON via **Save this circuit to a file**
   et le PNG via **Diagram → Paper → As built → Download PNG**.
   Remplacer les deux fichiers dans le même commit.

`build.json` est la source modifiable ; `wiring.png` est un aperçu dérivé.
Le sketch inclus est uniquement un diagnostic de simulation : le firmware
réel est dans [../src/main.cpp](../src/main.cpp). Le point d'accès
`Benchtop-AP`, son mot de passe fictif et l'adresse `tracker.example`
sont réservés à la simulation. Ne pas enregistrer de vrais secrets dans le JSON.

## Matériel et connexions

- ESP32 DevKit WROOM-32 à 30 broches, OLED SSD1306 I²C 128×64, IMU MPU-6050/GY-521.
- Breadboard 830 points ; LiPo réelle 1S JS 105568, 3,7 V / 5 000 mAh.
- TP4056 USB-C avec protection, MT3608 réglable, interrupteur de charge/usage.
- Zen représente la LiPo par un modèle plat 2 500 mAh ; son autonomie
  estimée ne représente donc pas la batterie réelle.

| Origine | Destination |
| --- | --- |
| LiPo + / − | TP4056 B+ / B− |
| TP4056 OUT+ | Interrupteur puis MT3608 IN+ |
| TP4056 OUT− | MT3608 IN− |
| MT3608 OUT+ (5 V) | ESP32 VIN |
| MT3608 OUT− | ESP32 GND |
| ESP32 3V3 / GND | VCC / GND de l'OLED et de l'IMU |
| ESP32 D25 (GPIO25) | SDA des deux modules |
| ESP32 D26 (GPIO26) | SCL des deux modules |

Le TP4056 se recharge par son entrée USB-C 5 V ; le MB102 et la pile 9 V
ne font pas partie de ce prototype. L'OLED utilise l'adresse 0x3C, l'IMU
0x68 (ou 0x69 selon AD0).

## Résultats de simulation

| Mesure | Fonctionnement autonome |
| --- | --- |
| Sortie MT3608 | 4,996 V, ~116 mA |
| Courant prélevé sur la batterie | ~180 mA |
| Rail ESP32 / OLED / IMU | 3,29 V |
| Wi-Fi simulé, OLED, IMU | Fonctionnels |
| Défauts / avertissements | 0 / 0 |

Le mode recharge a été testé séparément, interrupteur ouvert : TP4056 à
1 A selon le modèle, ESP32 éteint, aucun défaut simulé.

## Précautions avant mise sous tension

- Vérifier la chimie 1S (charge maximale 4,2 V), la polarité, la protection et le
  courant de charge autorisé par la fiche de la batterie réelle.
- Mesurer et régler le MT3608 à 5,0 V avant de relier l'ESP32 ; vérifier ensuite
  sa tenue sous charge et pendant les pointes Wi-Fi, notamment en fin de décharge.
- Vérifier la continuité des rails de la breadboard, les masses, les broches
  et l'absence de court-circuit hors tension. Ne jamais appliquer 5 V ou 4,2 V
  directement aux GPIO / à la broche 3V3.
- Couper la charge du montage (interrupteur OFF) avant de brancher le chargeur ;
  un TP4056 standard n'est pas un véritable circuit de partage de puissance.
  Utiliser une seule alimentation de l'ESP32 à la fois.
- Ne pas charger sans surveillance. La simulation ne remplace pas les mesures
  et la validation de sécurité du montage physique.
