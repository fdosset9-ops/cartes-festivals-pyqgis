"""
ÉTAPE 7 - AUTOMATISER : LA MÊME CHOSE POUR TOUS LES FESTIVALS
=============================================================
On refait les étapes 4, 5 et 6 (et l'habillage de l'étape 2) pour chaque festival
de la liste, avec une boucle « for ». Les mêmes fonctions servent : seul le festival change.

  7.1 Wikipédia + correction de l'emplacement (d'abord pour tous, car la carte
      doit être centrée sur le bon point)
  7.2 commune, photo, logo, fiche et habillage BD TOPO

Tout est rangé dans un dictionnaire « donnees » : une entrée par festival.
L'étape 8 n'a plus qu'à mettre en page.

Crée aussi la mise en page « Étape 7 - Tous les festivals ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('liste', 'festivals', etape="l'étape 01")
besoin('festival_unique', 'etoile_apercu', etape="l'étape 02")

# Si l'étape est relancée : on enlève les couches créées la fois d'avant
for d in globals().get('donnees', {}).values():
    retirer(d.get('couche_commune'), *d.get('habillage', []))

festivals.setSubsetString(filtre_selection)     # tous les festivals choisis
donnees = {}                                     # id du festival -> tout ce qu'on a trouvé


# -----------------------------------------------------------------------------
# 7.1 Wikipédia + emplacement exact, pour tous les festivals
# -----------------------------------------------------------------------------
print('7.1 Articles Wikipédia et emplacements')
corrections = {}
for f in liste:
    id_f, nom_f = val(f, 'id'), val(f, 'nom')
    resume = article_festival(f)
    lieu = emplacement_corrige(f, resume)
    donnees[id_f] = {'resume': resume, 'lieu': lieu[2] if lieu else ''}
    print(f'  {nom_f} : article « {resume.get("title") if resume else "aucun"} »', end='')
    if lieu:
        corrections[f.id()] = QgsGeometry.fromPointXY(QgsPointXY(lieu[1], lieu[0]))
        print(f'  📍 replacé : {lieu[3]}')
    else:
        print('  ✓ emplacement du ministère')

if corrections:
    festivals.dataProvider().changeGeometryValues(corrections)
    for couche in (festivals, festival_unique, etoile_apercu):
        couche.reload()
    liste = [festivals.getFeature(f.id()) for f in liste]   # on relit les nouvelles positions
    for couche in globals().get('copies_etapes', []):
        couche.reload()


# -----------------------------------------------------------------------------
# 7.2 Commune, photo, logo, fiche et habillage, pour tous les festivals
# -----------------------------------------------------------------------------
print('\n7.2 Commune, photo, logo, fiche, habillage')
for n, f in enumerate(liste, start=1):
    id_f = val(f, 'id')
    d = donnees[id_f]
    print(f'\n[{n}/{len(liste)}] {val(f, "nom")}')

    d['insee'] = insee_fiable(f)
    couche_commune, props = commune_api(d['insee'], id_f) if d['insee'] else (None, {})
    if couche_commune:
        couche_commune.setName('Commune du festival')
        couche_commune.renderer().setSymbol(symbole_surface('0,0,0,0', ROUGE, '0.6', 'dash'))
        project.addMapLayer(couche_commune, False)
    d['couche_commune'] = couche_commune
    d['commune'] = props.get('nom') or val(f, 'commune')
    d['population'] = props.get('population')

    d['photo'], d['credit_photo'], d['logo'] = photo_et_logo(f, d['resume'], d['commune'])
    d['fiche'] = fiche_festival(f, d['resume'], d['commune'], d['population'], d['lieu'])
    d['texte_wiki'] = couper(d['resume']['extract']) if d['resume'] else ''
    d['titre_wiki'] = d['resume'].get('title', '') if d['resume'] else ''
    d['habillage'] = charger_habillage(point_l93(f), id_f) if HABILLAGE else []
    time.sleep(0.3)   # on reste poli avec les APIs


# -----------------------------------------------------------------------------
# Mise en page « Étape 7 » : la série complète sur la carte de France
# -----------------------------------------------------------------------------
if PAGES_ETAPES:
    # Fond : la France en gris clair, limites des départements en blanc (comme à l'étape 1)
    fond_france = copie_figee(departements, 'Départements')
    fond_france.renderer().setSymbol(symbole_surface('#e3e7ec', 'white', '0.3'))

    # Les 20 festivals : une étoile rouge, sans halo
    serie = copie_figee(festival_unique, 'Festivals prêts', filtre=filtre_selection)
    serie.renderer().setSymbol(symbole_etoile(4, halo=False))

    # Les noms : plus petits, liseré blanc, posés autour du point sans se chevaucher
    pal = QgsPalLayerSettings()
    pal.fieldName = 'nom'
    pal.enabled = True
    fmt_nom, _ = format_texte(7, gras=True, couleur=BLEU_NUIT)
    tampon = QgsTextBufferSettings()
    tampon.setEnabled(True)
    tampon.setSize(0.8)
    tampon.setColor(QColor(255, 255, 255))
    fmt_nom.setBuffer(tampon)
    pal.setFormat(fmt_nom)
    try:
        pal.placement = Qgis.LabelPlacement.OrderedPositionsAroundPoint
    except AttributeError:
        pal.placement = QgsPalLayerSettings.OrderedPositionsAroundPoint
    pal.dist = 1.5
    serie.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    serie.setLabelsEnabled(True)

    page = page_france('Étape 7 - Tous les festivals', [serie, fond_france],
                       'Étape 7 - La même chose pour tous les festivals',
                       str(len(donnees)) + ' festivals prêts : article, photo, logo, fiche et habillage',
                       legende=[('#d62828', 'les ' + str(len(donnees)) + ' festivals cartographiés')])
    exporter_etape(page, 7)

print(f'\nÉtape 7 terminée : {len(donnees)} festivals prêts pour la mise en page.')
