# Cartes automatiques des festivals de musique avec PyQGIS

20 grands festivals de musique en France, 20 cartes au même modèle et à la même échelle (1/50 000), avec Musilac (Aix-les-Bains) comme exemple.

Le script va chercher les données tout seul sur Internet (API), construit une page A4 pour chaque festival dans QGIS et l'exporte en PDF.

## La vidéo

[![Regarder le tutoriel sur YouTube](https://img.youtube.com/vi/5M-GE1-qwq0/hqdefault.jpg)](https://youtu.be/5M-GE1-qwq0)

Le tutoriel complet sur YouTube : https://youtu.be/5M-GE1-qwq0

## Exemple : la carte de Musilac

![Carte de Musilac](apercu/musilac.png)

## Contenu du dépôt

```
cartes-festivals-pyqgis/
├── scripts/        les scripts PyQGIS (00 à 08) et tout_lancer.py
├── cartes/         les 20 cartes en PDF
├── donnees/        le tableau de synthèse (CSV et GeoPackage)
└── apercu/         l'image ci-dessus
```

## Les 20 cartes

| Festival | Commune | Département | Carte |
|---|---|---|---|
| Le Cabaret Vert | Charleville-Mézières | Ardennes | [PDF](cartes/2026-12-08-08-le-cabaret-vert-FEST_08105_1485.pdf) |
| Festival Beauregard | Hérouville-Saint-Clair | Calvados | [PDF](cartes/2026-12-08-14-festival-beauregard-FEST_14327_2573.pdf) |
| Les Francofolies | La Rochelle | Charente-Maritime | [PDF](cartes/2026-12-08-17-les-francofolies-FEST_17300_2832.pdf) |
| Le Printemps de Bourges Crédit Mutuel | Bourges | Cher | [PDF](cartes/2026-12-08-18-le-printemps-de-bourges-credit-mutuel-FEST_18033_994.pdf) |
| Lovely Brive Festival | Brive-la-Gaillarde | Corrèze | [PDF](cartes/2026-12-08-19-lovely-brive-festival-FEST_19031_1091.pdf) |
| Golden Coast | Dijon | Côte-d'Or | [PDF](cartes/2026-12-08-21-golden-coast-AJ_golden-coast.pdf) |
| Les Vieilles Charrues | Carhaix-Plouguer | Finistère | [PDF](cartes/2026-12-08-29-les-vieilles-charrues-FEST_29024_1267.pdf) |
| Rose Festival | Aussonne | Haute-Garonne | [PDF](cartes/2026-12-08-31-rose-festival-AJ_rose-festival.pdf) |
| Hellfest Open Air | Clisson | Loire-Atlantique | [PDF](cartes/2026-12-08-44-hellfest-open-air-FEST_44043_1700.pdf) |
| Garorock | Marmande | Lot-et-Garonne | [PDF](cartes/2026-12-08-47-garorock-FEST_47157_3667.pdf) |
| Papillons de Nuit | Saint-Laurent-de-Cuves | Manche | [PDF](cartes/2026-12-08-50-papillons-de-nuit-FEST_50499_5960.pdf) |
| V and B Fest' | Château-Gontier-sur-Mayenne | Mayenne | [PDF](cartes/2026-12-08-53-v-and-b-fest-FEST_53062_1531.pdf) |
| Fête du Bruit - Saint Nolff | Saint-Nolff | Morbihan | [PDF](cartes/2026-12-08-56-fete-du-bruit-saint-nolff-FEST_56231_6070.pdf) |
| Main Square Festival | Arras | Pas-de-Calais | [PDF](cartes/2026-12-08-62-main-square-festival-WD_Q2179177.pdf) |
| Les Déferlantes | Céret | Pyrénées-Orientales | [PDF](cartes/2026-12-08-66-les-deferlantes-FEST_66008_1374.pdf) |
| Musilac | Aix-les-Bains | Savoie | [PDF](cartes/2026-12-08-73-musilac-FEST_73008_77.pdf) |
| Solidays | Paris | Paris | [PDF](cartes/2026-12-08-75-solidays-FEST_75116_4869.pdf) |
| Eurockéennes de Belfort | Sermamagny | Territoire de Belfort | [PDF](cartes/2026-12-08-90-eurockeennes-de-belfort-FEST_90093_6334.pdf) |
| Rock en Seine | Saint-Cloud | Hauts-de-Seine | [PDF](cartes/2026-12-08-92-rock-en-seine-FEST_92064_5718.pdf) |
| We Love Green Festival | Paris | Val-de-Marne | [PDF](cartes/2026-12-08-94-we-love-green-festival-FEST_75112_4891.pdf) |

## Les étapes du script

| Script | Ce qu'il fait |
|---|---|
| `00_outils.py` | Les paramètres et les fonctions utilisées par toutes les étapes |
| `01_api.py` | Les données : festivals (data.gouv.fr), départements et régions (geo.api.gouv.fr, IGN) |
| `02_couleurs.py` | Le fond de carte, les styles et l'habillage BD TOPO (routes, gares, eau, végétation, mer) |
| `03_logos.py` | Les logos, la flèche du nord et l'échelle |
| `04_wikipedia.py` | Le résumé Wikipédia et la vérification de l'emplacement avec Wikidata |
| `05_photo.py` | La photo et le logo du festival |
| `06_infos.py` | La fiche du festival (ministère, geo.api.gouv.fr, Wikidata) |
| `07_automatisation.py` | La même chose pour les 20 festivals, avec une boucle |
| `08_mise_en_page.py` | Une page A4 par festival, l'export PDF et le tableau de synthèse |

## Lancer le script

1. Installer QGIS (version 3.x).
2. Copier le dossier `scripts` dans `Documents` et le renommer `scripts_festivals`
   (sinon, écrire son chemin dans `DOSSIER_SCRIPTS` en haut de chaque fichier).
3. Dans `00_outils.py`, choisir le dossier de sortie : `repExport`.
4. Dans QGIS : Extensions > Console Python > Afficher l'éditeur, puis ouvrir et lancer `tout_lancer.py`.
   On peut aussi lancer les étapes 01 à 08 une par une, dans l'ordre et dans la même session.

Il faut une connexion Internet. Les fichiers téléchargés sont gardés en cache dans le dossier de sortie : le deuxième lancement va beaucoup plus vite.

Pour ajouter un festival, il suffit d'ajouter son nom dans la liste `FESTIVALS_CIBLES` de `00_outils.py`.
Les photos et les logos déposés à la main (dossiers `photo_festival` et `logo_festival`) ne sont pas dans le dépôt : sans eux, le script prend ceux de Wikipédia et Wikidata.

## Sources des données

- Ministère de la Culture - Liste des festivals en France (2022), data.gouv.fr
- IGN - ADMIN EXPRESS et BD TOPO
- geo.api.gouv.fr
- Wikipédia et Wikidata
- Photos : Wikimedia Commons (auteur et licence sur la page de chaque fichier)

Outils : QGIS, PyQGIS

## Auteur

François DOSSET - M2 GAEUR, CY Cergy Paris Université, 2026
