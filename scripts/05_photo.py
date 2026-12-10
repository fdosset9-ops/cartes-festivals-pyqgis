"""
ÉTAPE 5 - LA PHOTO ET LE LOGO DU FESTIVAL
=========================================
Pour le festival de démo :
  1. l'image affichée en tête de la page Wikipédia (choisie par les contributeurs,
     en général la plus à jour), sauf si c'est le logo ;
  2. sinon la photo enregistrée sur Wikidata ;
  3. (option PHOTO_COMMUNE_SI_RIEN) sinon une photo de la ville.
Le logo du festival : d'abord le dossier repLogos (logos déposés à la main),
puis Wikidata, l'article Wikipédia, et enfin le site officiel du festival.

Une photo déposée dans repPhotos passe avant toutes les autres.
Crée aussi la mise en page « Étape 5 - Photo et logo ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('demo', etape="l'étape 02")
besoin('resume_demo', etape="l'étape 04")

feat = festival_demo()
print(f'Festival : {val(feat, "nom")}\n')

demo['photo'], demo['credit_photo'], demo['logo'] = photo_et_logo(feat, resume_demo, demo['commune'])
print('Photo :', demo['photo'] or 'aucune')
print('Logo  :', demo['logo'] or 'aucun')
ouvrir(demo['photo'] or repTravail)


# -----------------------------------------------------------------------------
# Mise en page « Étape 5 » : photo et logo
# -----------------------------------------------------------------------------
if PAGES_ETAPES and globals().get('couches_demo') and 'logo1' in globals():
    page = construire_page(feat, demo, niveau=5, nom_page='Étape 5 - Photo et logo', couches=couches_demo)
    exporter_etape(page, 5)

print('\nÉtape 5 terminée.')
