"""
ÉTAPE 3 - LES LOGOS ET LA FLÈCHE DU NORD
========================================
  - télécharge les logos du master et de CY Cergy Paris Université
  - les recolore en noir (ils sont blancs à l'origine) en gardant la transparence
  - vérifie le dossier des logos de festivals déposés à la main (repLogos)
  - prépare la flèche du nord (dessin SVG)

Crée aussi la mise en page « Étape 3 - En-tête et habillage ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('repTravail', etape="l'étape 01")


# -----------------------------------------------------------------------------
# 3.1 Logos du master et de CY, passés en noir
# -----------------------------------------------------------------------------
logo1 = logo2 = None
if AJOUTER_LOGOS:
    try:
        logo1 = logo_colorie('https://j4binv.master-geomatique.org/images/img_site/logos/logo2021-blanc.png',
                             'logo_master')
        logo2 = logo_colorie('https://j4binv.master-geomatique.org/images/2023/03/13/CY-Cergy-Paris-172Blanc.png',
                             'logo_cyu')
        print('Logo du master :', logo1)
        print('Logo de CY     :', logo2)
    except Exception as ex:
        print('Logos non récupérés :', ex)


# Logos de festivals déposés à la main
if repLogos.is_dir():
    print(f"Logos de festivals : {len(list(repLogos.glob('*.*')))} fichiers dans {repLogos}")
else:
    print(f'⚠ Dossier des logos introuvable : {repLogos} (vérifier repLogos dans les PARAMÈTRES)')


# -----------------------------------------------------------------------------
# 3.2 Flèche du nord
# -----------------------------------------------------------------------------
chemin_nord = repTravail / 'fleche_nord.svg'
chemin_nord.write_text(FLECHE_NORD_SVG, encoding='utf-8')
print('Flèche du nord :', chemin_nord)


ouvrir(repTravail)


# -----------------------------------------------------------------------------
# Mise en page « Étape 3 » : en-tête, flèche du nord, échelle, pied de page
# -----------------------------------------------------------------------------
if PAGES_ETAPES and globals().get('couches_demo'):
    page = construire_page(festival_demo(), demo, niveau=3, nom_page='Étape 3 - En-tête et habillage',
                           couches=couches_demo)
    exporter_etape(page, 3)

print('\nÉtape 3 terminée : images prêtes.')
