"""
ÉTAPE 8 - UNE PAGE A4 PAR FESTIVAL ET EXPORT PDF
================================================
La fonction construire_page() (dans 00_outils.py) est celle qui a servi aux pages
d'étape : ici elle va jusqu'au bout pour chaque festival.
  - carte principale au 1/50 000 + légende en rubriques
  - en-tête (titre, commune, département, région, logos), flèche du nord, échelle
  - colonne de droite : situation en France, fiche, résumé Wikipédia et logo
  - photo du festival, sources et pied de page
Puis chaque page est exportée en PDF dans « _cartes_festivals », et un tableau de
synthèse (GeoPackage + CSV) est écrit dans le dossier d'export.
Crée aussi la mise en page « Étape 8 - Page finale ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('donnees', etape="l'étape 07")
besoin('logo1', 'chemin_nord', etape="l'étape 03")

for pdf in repCartes.glob('*.pdf'):       # on repart d'un dossier de PDF vide
    try:
        pdf.unlink()
    except PermissionError:
        print(f'  (PDF ouvert ailleurs, non supprimé : {pdf.name})')

pdfs = {}                                 # id du festival -> chemin du PDF
for n, feat in enumerate(liste, start=1):
    id_fest, nom = val(feat, 'id'), val(feat, 'nom')
    print(f'[{n}/{len(liste)}] {nom}')
    layout = construire_page(feat, donnees[id_fest])
    chemin_pdf = repCartes / f'{aujourdhui_en}-{val(feat, CHAMP_DEP)}-{slug(nom)}-{id_fest}.pdf'
    print('  PDF : OK !' if exporter_pdf(layout, chemin_pdf) else '  Erreur export PDF')
    pdfs[id_fest] = chemin_pdf

# Export de synthèse (GeoPackage + CSV) : le tableau qui accompagne les cartes
exporter_synthese(liste, donnees, pdfs)


# -----------------------------------------------------------------------------
# On finit avec un joli canevas : la France et les festivals choisis
# -----------------------------------------------------------------------------
festivals.setSubsetString(filtre_selection)
festivals.setName('Festivals sélectionnés')
iface.mapCanvas().setExtent(EMPRISE_FRANCE)
iface.mapCanvas().refresh()
ouvrir(repCartes)

# -----------------------------------------------------------------------------
# Mise en page « Étape 8 » : la page finale du festival de démo
# -----------------------------------------------------------------------------
if PAGES_ETAPES:
    feat = festival_demo()
    id_d = val(feat, 'id')
    page = construire_page(feat, donnees[id_d], niveau=8, nom_page='Étape 8 - Page finale',
                           couches=couches_de_demo(feat))
    exporter_etape(page, 8)
    ouvrir(repEtapes)

print(f'\nÉtape 8 terminée : {len(liste)} cartes dans {repCartes}')
