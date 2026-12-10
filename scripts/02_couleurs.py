"""
ÉTAPE 2 - LES BONNES COULEURS
=============================
  - le fond : par défaut aucune image, un fond « papier » clair + les noms de lieux
  - les styles : étoile rouge pour le festival, limites départementales en pointillés,
    France grise pour la carte de situation
  - l'habillage BD TOPO (IGN) autour du festival de démo : routes, voies ferrées, gares,
    eau (mer comprise), végétation, et le contour de sa commune

Crée aussi la mise en page « Étape 2 - Carte et légende ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))
besoin('festivals', 'departements', 'liste', etape="l'étape 01")

# Si l'étape est relancée : on enlève ce qu'elle avait ajouté la fois d'avant
for nom_var in ('festival_unique', 'etoile_apercu', 'dep_fond', 'dep_select', 'fond', 'etiquettes_fond'):
    if nom_var in globals():
        retirer(globals()[nom_var])
if 'demo' in globals():
    retirer(demo.get('couche_commune'), *demo.get('habillage', []))
root = project.layerTreeRoot()
for g in root.findGroups():
    if g.name().startswith('Démo'):
        root.removeChildNode(g)


# -----------------------------------------------------------------------------
# 2.1 Le fond de carte
# -----------------------------------------------------------------------------
if FOND == 'aucun' and not HABILLAGE:
    print('FOND = "aucun" sans HABILLAGE : la carte serait vide, on prend le fond gris')
    FOND = 'gris'

# Un fond image est toujours préparé : c'est le fond demandé, ou un fond de secours
# si l'habillage BD TOPO ne répond pas pour un festival.
fond = None
credit_raster = ''
for cle in dict.fromkeys(([FOND] if FOND in FONDS else []) + ['gris', 'planign', 'osm']):
    url_t, nom_c, zmax, credit_raster, _ = FONDS[cle]
    if tuile_ok(url_t):
        fond = couche_xyz(url_t, nom_c, zmax)
        if cle == 'planign':          # Plan IGN en gris pâle pour rester sobre
            fond.hueSaturationFilter().setGrayscaleMode(QgsHueSaturationFilter.GrayscaleLuminosity)
            fond.setOpacity(0.6)
        break
    print(f'  fond « {cle} » indisponible, essai du suivant…')
if fond is None and FOND != 'aucun':
    raise Exception('Aucun fond de plan ne répond : vérifier la connexion internet.')

# Noms de lieux : tuiles transparentes posées par-dessus l'habillage
etiquettes_fond = None
if ETIQUETTES_LIEUX and FOND in ('aucun', 'gris') and tuile_ok(FONDS['gris'][4]):
    etiquettes_fond = couche_xyz(FONDS['gris'][4], 'Noms de lieux', 16)

if FOND == 'aucun':
    credit_fond = 'Noms de lieux : Esri' if etiquettes_fond else ''
    project.setBackgroundColor(COULEUR_PAPIER)
    print('Fond : habillage vectoriel BD TOPO' + (' + noms de lieux' if etiquettes_fond else ''))
else:
    credit_fond = credit_raster
    print(f'Fond de plan : {fond.name()}')

if fond:
    project.addMapLayer(fond, FOND != 'aucun')       # fond de secours : hors du panneau des couches
if etiquettes_fond:
    project.addMapLayer(etiquettes_fond)


# -----------------------------------------------------------------------------
# 2.2 Les styles
# -----------------------------------------------------------------------------
festival_unique = festivals.clone()       # le festival présenté (étoile rouge)
etoile_apercu = festivals.clone()         # étoile plus petite pour la carte de situation
dep_fond = departements.clone()           # France grisée (carte de situation)
dep_select = departements.clone()         # département du festival (carte de situation)
project.addMapLayer(festival_unique)
for couche in (etoile_apercu, dep_fond, dep_select):   # hors du panneau des couches
    project.addMapLayer(couche, False)

departements.setName('Limite départementale')
festival_unique.setName('Site du festival')
departements.renderer().setSymbol(symbole_surface('0,0,0,0', '#1d3557', '0.6', 'dash'))
dep_fond.renderer().setSymbol(symbole_surface('#e3e7ec', 'white', '0.2'))
dep_select.renderer().setSymbol(symbole_surface('#a8c5da', 'white', '0.2'))
festival_unique.renderer().setSymbol(symbole_etoile(7))
etoile_apercu.renderer().setSymbol(symbole_etoile(5, halo=False))

# Étiquette du festival présenté : SON nom, en gras, avec un liseré blanc
pal = QgsPalLayerSettings()
pal.fieldName = 'nom'
pal.enabled = True
fmt_etiq, _ = format_texte(10, gras=True, couleur=BLEU_NUIT)
tampon = QgsTextBufferSettings()
tampon.setEnabled(True)
tampon.setSize(1.2)
tampon.setColor(QColor(255, 255, 255, 235))
fmt_etiq.setBuffer(tampon)
pal.setFormat(fmt_etiq)
try:
    pal.placement = Qgis.LabelPlacement.OrderedPositionsAroundPoint
except AttributeError:
    pal.placement = QgsPalLayerSettings.OrderedPositionsAroundPoint
try:
    pal.dist = 4
except AttributeError:
    pass
festival_unique.setLabeling(QgsVectorLayerSimpleLabeling(pal))
festival_unique.setLabelsEnabled(True)

# Les autres festivals de la sélection : petits points bleu nuit
festivals.renderer().setSymbol(QgsMarkerSymbol.createSimple(
    {'name': 'circle', 'color': '#1d3557', 'outline_color': 'white',
     'outline_width': '0.3', 'size': '1.8'}))
festivals.setLabelsEnabled(False)


# -----------------------------------------------------------------------------
# 2.3 Démo : l'habillage BD TOPO autour d'un festival
# -----------------------------------------------------------------------------
feat = festival_demo()
id_demo, nom_demo = val(feat, 'id'), val(feat, 'nom')
print(f'\nDémo sur : {nom_demo}')
filtre = QgsExpression.createFieldEqualityExpression('id', id_demo)
festival_unique.setSubsetString(filtre)
festivals.setSubsetString(f'{filtre_selection} AND "id" <> {QgsExpression.quotedValue(id_demo)}')

pt = point_l93(feat)
demo = {}                      # tout ce qu'on trouve sur le festival de démo, étape après étape
demo['insee'] = insee_fiable(feat)
commune_demo, props_demo = commune_api(demo['insee'], id_demo) if demo['insee'] else (None, {})
if commune_demo:
    commune_demo.setName('Commune du festival')
    commune_demo.renderer().setSymbol(symbole_surface('0,0,0,0', ROUGE, '0.6', 'dash'))
    project.addMapLayer(commune_demo, False)
demo['couche_commune'] = commune_demo
demo['commune'] = props_demo.get('nom') or val(feat, 'commune')
demo['population'] = props_demo.get('population')
demo['habillage'] = charger_habillage(pt, id_demo) if HABILLAGE else []

groupe = root.insertGroup(0, f'Démo : {nom_demo}')
for c in ([commune_demo] if commune_demo else []) + demo['habillage']:
    groupe.addLayer(c)

root.setHasCustomLayerOrder(True)
root.setCustomLayerOrder([festival_unique, festivals]
                         + ([commune_demo] if commune_demo else [])
                         + [departements]
                         + ([etiquettes_fond] if etiquettes_fond else [])
                         + demo['habillage']
                         + ([fond] if fond and FOND != 'aucun' else []))
for couche in [departements, festivals, festival_unique] + demo['habillage']:
    couche.triggerRepaint()
    iface.layerTreeView().refreshLayerSymbology(couche.id())


# -----------------------------------------------------------------------------
# Zoom de la carte QGIS sur le festival de démo
# -----------------------------------------------------------------------------
canevas = iface.mapCanvas()
canevas.setExtent(QgsRectangle(pt.x() - 500, pt.y() - 500, pt.x() + 500, pt.y() + 500))
canevas.zoomScale(ECHELLE)
canevas.refresh()


# -----------------------------------------------------------------------------
# Mise en page « Étape 2 » : la carte principale et sa légende
# -----------------------------------------------------------------------------
if PAGES_ETAPES:
    couches_demo = couches_de_demo(feat)
    page = construire_page(feat, demo, niveau=2, nom_page='Étape 2 - Carte et légende',
                           couches=couches_demo)
    exporter_etape(page, 2)

print('\nÉtape 2 terminée : couleurs et habillage en place.')
