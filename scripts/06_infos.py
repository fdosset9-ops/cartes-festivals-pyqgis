"""
ÉTAPE 6 - LES INFOS DE LA FICHE
===============================
Pour le festival de démo, on croise trois sources :
  - geo.api.gouv.fr   : nom officiel et population de la commune (étape 2)
  - le ministère      : saison, création, envergure, site
  - Wikidata          : dates de la dernière édition, genre, fréquentation,
                        organisateur, site officiel à jour
La fiche garde au plus 9 lignes.

Crée aussi la mise en page « Étape 6 - Fiche et situation ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('demo', etape="l'étape 02")
besoin('resume_demo', etape="l'étape 04")

feat = festival_demo()
print(f'Festival : {val(feat, "nom")}\n')

demo['fiche'] = fiche_festival(feat, resume_demo, demo['commune'], demo['population'], demo.get('lieu', ''))
print('FICHE FESTIVAL')
afficher_fiche(demo['fiche'])


# -----------------------------------------------------------------------------
# Mise en page « Étape 6 » : carte de situation et fiche -> la page est complète
# -----------------------------------------------------------------------------
if PAGES_ETAPES and globals().get('couches_demo') and 'logo1' in globals():
    page = construire_page(feat, demo, niveau=6, nom_page='Étape 6 - Fiche et situation',
                           couches=couches_demo)
    exporter_etape(page, 6)

print('\nÉtape 6 terminée.')
