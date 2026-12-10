"""
ÉTAPE 4 - WIKIPÉDIA
===================
Pour le festival de démo (FESTIVAL_DEMO) :
  - cherche l'article : d'abord le titre exact (« Musilac »), sinon une recherche
  - vérifie que c'est bien un festival (pas une page d'homonymie ou la ville)
  - récupère le résumé (début de l'article) et l'identifiant Wikidata
  - vérifie l'emplacement : sans adresse, le ministère place le festival au centre
    de la commune -> on cherche le vrai lieu (LIEUX_CORRIGES ou Wikidata)

Crée aussi la mise en page « Étape 4 - Wikipédia ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('liste', etape="l'étape 01")
besoin('demo', etape="l'étape 02")
couches_demo = globals().get('couches_demo', {})

feat = festival_demo()
print(f'Festival : {val(feat, "nom")} ({val(feat, "commune")})\n')

resume_demo = article_festival(feat)
if resume_demo:
    page_wiki = resume_demo.get('content_urls', {}).get('desktop', {}).get('page', '')
    print(f'Article trouvé : « {resume_demo.get("title")} »  {page_wiki}')
    print(f'Wikidata       : {resume_demo.get("wikibase_item")}\n')
    print(couper(resume_demo['extract']))
else:
    print("Pas d'article Wikipédia trouvé pour ce festival.")
demo['resume'] = resume_demo
demo['texte_wiki'] = couper(resume_demo['extract']) if resume_demo else ''
demo['titre_wiki'] = resume_demo.get('title', '') if resume_demo else ''

lieu_demo = emplacement_corrige(feat, resume_demo)
demo['lieu'] = lieu_demo[2] if lieu_demo else ''
if lieu_demo:
    print(f'\n📍 Emplacement corrigé ({lieu_demo[3]}) : {lieu_demo[0]:.4f}, {lieu_demo[1]:.4f}')
    # on déplace le point, puis on recharge l'habillage autour du bon endroit
    festivals.dataProvider().changeGeometryValues(
        {feat.id(): QgsGeometry.fromPointXY(QgsPointXY(lieu_demo[1], lieu_demo[0]))})
    for couche in [festivals, festival_unique, etoile_apercu] + list(couches_demo.values()):
        couche.reload()
    feat = festival_demo()
    if HABILLAGE:
        retirer(*demo['habillage'])
        demo['habillage'] = charger_habillage(point_l93(feat), val(feat, 'id'))
else:
    print('\nEmplacement : le point du ministère est cohérent avec la commune.')


# -----------------------------------------------------------------------------
# Mise en page « Étape 4 » : le bloc Wikipédia
# -----------------------------------------------------------------------------
if PAGES_ETAPES and couches_demo and 'logo1' in globals():
    page = construire_page(feat, demo, niveau=4, nom_page='Étape 4 - Wikipédia', couches=couches_demo)
    exporter_etape(page, 4)

print('\nÉtape 4 terminée.')
