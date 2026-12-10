"""
ÉTAPE 1 - ALLER CHERCHER LES DONNÉES AVEC DES API
=================================================
  - geo.api.gouv.fr : noms des départements et des régions
  - IGN (WFS)       : contours des départements
  - data.gouv.fr    : la liste des festivals du ministère de la Culture (~7 300)
  - intersection    : chaque festival récupère son département
  - jointure        : chaque festival récupère le nom de son département et de sa région
  - sélection       : on ne garde que les festivals de FESTIVALS_CIBLES

Crée aussi la mise en page « Étape 1 - Les données ».
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08
exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))


# -----------------------------------------------------------------------------
# 1.1 On repart d'un projet vide et on prépare les dossiers
# -----------------------------------------------------------------------------
# On vide d'abord le projet : sous Windows, une couche encore ouverte verrouille son fichier.
project = QgsProject.instance()
project.removeAllMapLayers()
project.clear()
for l in project.layoutManager().printLayouts():
    project.layoutManager().removeLayout(l)
QgsApplication.processEvents()
project.setCrs(QgsCoordinateReferenceSystem('EPSG:2154'))    # Lambert-93 : distances en mètres
crs_l93 = project.crs()

repCache = repExport / '_festivals_cache'          # données déjà téléchargées (gardées)
repCache.mkdir(parents=True, exist_ok=True)

racineTravail = repExport / '_festivals_travail'   # fichiers temporaires (un dossier par lancement)
racineTravail.mkdir(parents=True, exist_ok=True)
for ancien in racineTravail.iterdir():
    shutil.rmtree(ancien, ignore_errors=True)
repTravail = racineTravail / datetime.datetime.now().strftime('run_%Y%m%d_%H%M%S')
repTravail.mkdir(parents=True)

repCartes = repExport / '_cartes_festivals'        # les PDF
repCartes.mkdir(parents=True, exist_ok=True)


# -----------------------------------------------------------------------------
# 1.2 Départements et régions
# -----------------------------------------------------------------------------
# Appel de l'API geo.api.gouv.fr
response = requests.get("https://geo.api.gouv.fr/departements")
my_depts = json.loads(response.text)

noms_depts = {}
region_du_dept = {}
for myDept in my_depts:
    myCode = myDept["code"]
    noms_depts[myCode] = myDept["nom"]
    region_du_dept[myCode] = myDept["codeRegion"]

response = requests.get("https://geo.api.gouv.fr/regions")
my_regions = json.loads(response.text)

noms_regions = {}
for myRegion in my_regions:
    noms_regions[myRegion["code"]] = myRegion["nom"]

print(len(noms_depts), "départements et", len(noms_regions), "régions")

chemin_depts = repCache / 'departements.geojson'
if not chemin_depts.exists():
    try:
        r = get_reponse(URL_DEPTS_IGN, timeout=180, essais=3)
        print('Contours des départements : WFS IGN')
    except Exception as ex:
        print('WFS IGN indisponible, source de secours :', ex)
        r = get_reponse(URL_DEPTS_SECOURS, timeout=120, essais=3)
    chemin_depts.write_bytes(r.content)

departements = QgsVectorLayer(str(chemin_depts), 'Départements', 'ogr')
if not departements.crs().isValid():
    departements.setCrs(QgsCoordinateReferenceSystem('EPSG:4326'))
# Sécurité : si les coordonnées sont en lat/lon inversées, on les remet dans l'ordre
if departements.crs().authid() == 'EPSG:4326' and departements.extent().xMinimum() > 30:
    chemin_swap = str(repCache / 'departements_xy.gpkg')
    processing.run('native:swapxy', {'INPUT': departements, 'OUTPUT': chemin_swap})
    departements = QgsVectorLayer(chemin_swap, 'Départements', 'ogr')

CHAMP_CODE_DEP = next(c for c in ('code_insee', 'insee_dep', 'code') if c in departements.fields().names())


# -----------------------------------------------------------------------------
# 1.3 Les festivals (API tabulaire de data.gouv.fr, gardée en cache)
# -----------------------------------------------------------------------------
chemin_cache_fest = repCache / 'festivals.json'
if chemin_cache_fest.exists():
    lignes = json.loads(chemin_cache_fest.read_text(encoding='utf-8'))
    print(f'{len(lignes)} festivals lus dans le cache')
else:
    # Reprise : les pages déjà téléchargées sont gardées dans un cache partiel,
    # donc si l'API plante en route, il suffit de relancer l'étape.
    chemin_partiel = repCache / 'festivals_partiel.json'
    if chemin_partiel.exists():
        etat = json.loads(chemin_partiel.read_text(encoding='utf-8'))
        print(f'Reprise du téléchargement à la page {etat["page"]}')
    else:
        etat = {'page': 1, 'lignes': []}
    try:
        while True:
            data = get_json(URL_FESTIVALS, {'page': etat['page'], 'page_size': 50})
            etat['lignes'] += data['data']
            total = data['meta']['total']
            fini = not data['data'] or len(etat['lignes']) >= total
            etat['page'] += 1
            chemin_partiel.write_text(json.dumps(etat, ensure_ascii=False), encoding='utf-8')
            if etat['page'] % 20 == 0:
                print(f'  … {len(etat["lignes"])} / {total} festivals')
            if fini:
                break
            time.sleep(0.2)
        lignes = etat['lignes']
    except Exception as ex:
        # Secours : le fichier CSV complet du jeu de données, en une seule requête
        print(f'API tabulaire indisponible ({ex}) -> téléchargement du CSV complet')
        jeu = get_json('https://www.data.gouv.fr/api/1/datasets/liste-des-festivals-en-france/')
        res_csv = next(r for r in jeu['resources'] if r.get('format') == 'csv')
        texte = get_reponse(res_csv['url'], timeout=120).content.decode('utf-8-sig')
        dialecte = csv.Sniffer().sniff(texte.splitlines()[0], delimiters=';,\t')
        lignes = list(csv.DictReader(io.StringIO(texte), dialect=dialecte))
    chemin_cache_fest.write_text(json.dumps(lignes, ensure_ascii=False), encoding='utf-8')
    if chemin_partiel.exists():
        chemin_partiel.unlink()
    print(f'{len(lignes)} festivals téléchargés')

# Chaque ligne du tableau devient un point dans une couche QGIS
CHAMPS = [('id', 'Identifiant'),
          ('nom', 'Nom du festival'),
          ('commune', 'Commune principale de déroulement'),
          ('insee', 'Code Insee commune'),
          ('discipline', 'Discipline dominante'),
          ('periode', 'Période principale de déroulement du festival'),
          ('creation', 'Année de création du festival'),
          ('envergure', 'Envergure territoriale'),
          ('site', 'Site internet du festival'),
          ('adresse', 'Adresse postale'),
          ('genre_min', 'Sous-catégorie musique'),
          ('departement', 'Département principal de déroulement')]

festivals_api = QgsVectorLayer('Point?crs=EPSG:4326', 'festivals_api', 'memory')
festivals_api.dataProvider().addAttributes([QgsField(c, QVariant.String) for c, _ in CHAMPS])
festivals_api.updateFields()

entites = []
for ligne in lignes:
    # Nettoyage des noms de colonnes : data.gouv ajoute parfois un caractère invisible
    # (BOM « \ufeff ») devant la première colonne, « Nom du festival » n'était plus trouvée
    ligne = {str(k).replace('\ufeff', '').strip(): v for k, v in ligne.items()}
    try:   # « Géocodage xy » = "lat, lon"
        lat, lon = [float(v) for v in ligne['Géocodage xy'].split(',')]
    except (AttributeError, ValueError, KeyError):
        continue
    f = QgsFeature(festivals_api.fields())
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
    f.setAttributes([str(ligne.get(cle) or '').strip() for _, cle in CHAMPS])
    entites.append(f)
festivals_api.dataProvider().addFeatures(entites)
festivals_api.updateExtents()


# -----------------------------------------------------------------------------
# 1.4 Intersection festivals x départements (comme sommets x IRIS dans le script de cours)
# -----------------------------------------------------------------------------
#Intersect festivals and départements
festivals_dep_path = str(repTravail) + '/festivals_departements.gpkg'

processing.run('native:intersection', { \
"INPUT": festivals_api, \
"OVERLAY": departements, \
"INPUT_FIELDS": [], \
"OVERLAY_FIELDS": [CHAMP_CODE_DEP], \
"OVERLAY_FIELDS_PREFIX": "dep_", \
"OUTPUT": festivals_dep_path})

# Open the new intersected layer
CHAMP_DEP = 'dep_' + CHAMP_CODE_DEP
festivals = QgsVectorLayer(festivals_dep_path, "Festivals", "ogr")
print(festivals.featureCount(), "festivals dans un département")


# -----------------------------------------------------------------------------
# 1.4 bis Jointure : le nom du département et de la région pour chaque festival
# -----------------------------------------------------------------------------
# Une table sans géométrie avec ce que geo.api.gouv.fr nous a donné (1.2)
table_dep = QgsVectorLayer("None?field=code_dep:string&field=nom_dep:string&field=nom_region:string",
                           "Départements (geo.api)", "memory")
liste_lignes = []
for code in noms_depts:
    ligne = QgsFeature(table_dep.fields())
    ligne.setAttributes([code, noms_depts[code], noms_regions.get(region_du_dept[code], '')])
    liste_lignes.append(ligne)
table_dep.dataProvider().addFeatures(liste_lignes)

#Join festivals and départements
festivals_join_path = str(repTravail) + '/festivals_jointure.gpkg'

processing.run('native:joinattributestable', { \
"INPUT": festivals, \
"FIELD": CHAMP_DEP, \
"INPUT_2": table_dep, \
"FIELD_2": "code_dep", \
"FIELDS_TO_COPY": ["nom_dep", "nom_region"], \
"METHOD": 1, \
"DISCARD_NONMATCHING": False, \
"PREFIX": "", \
"OUTPUT": festivals_join_path})

# Open the new joined layer
festivals = QgsVectorLayer(festivals_join_path, "Festivals", "ogr")
print("Jointure faite :", festivals.fields().names()[-2:])


# -----------------------------------------------------------------------------
# 1.5 On ne garde que les festivals choisis
# -----------------------------------------------------------------------------
liste = []
indice_wiki = {}        # id du festival -> nom tel qu'écrit dans FESTIVALS_CIBLES
if FESTIVALS_CIBLES:
    # On cherche chaque nom demandé : tous ses mots doivent être dans le nom du festival
    tous = list(festivals.getFeatures())
    for cible in FESTIVALS_CIBLES:
        titre_affiche = None
        if '|' in cible:                                  # « Nom affiché|nom cherché »
            titre_affiche, cible = (x.strip() for x in cible.split('|', 1))
        mots_cible = mots(cible) - MOTS_IGNORES
        trouves = [f for f in tous if mots_cible and mots_cible <= mots(val(f, 'nom'))]
        # on ne garde que les festivals de musique (évite « Rose » -> un festival de roses)
        trouves = [f for f in trouves if normaliser(val(f, 'discipline')).startswith('musique')]
        if not trouves:
            # Absent de la base (festival récent…) : on tente Wikipédia + Wikidata
            attrs = festival_hors_base(cible)
            if not attrs:
                print(f'  ✗ « {cible} » : introuvable (ni dans la base du ministère, ni sur Wikipédia)')
                continue
            nouveau = QgsFeature(festivals.fields())
            nouveau.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(attrs['lon'], attrs['lat'])))
            for champ, valeur in attrs.items():
                if champ in festivals.fields().names():
                    nouveau[champ] = valeur
            nouveau[CHAMP_DEP] = attrs['code_dep']
            ok, ajoutes = festivals.dataProvider().addFeatures([nouveau])
            if not ok:
                print(f'  ✗ « {cible} » : ajout impossible dans la couche')
                continue
            festivals.updateExtents()
            choix = festivals.getFeature(ajoutes[0].id())
            liste.append(choix)
            indice_wiki[val(choix, 'id')] = cible
            source = 'lieu indiqué à la main' if 'AJ_' in attrs['id'] else 'Wikipédia/Wikidata'
            print(f'  ✓ « {cible} » -> {attrs["nom"]} ({attrs["commune"]}) '
                  f'ajouté depuis {source} (absent de la base du ministère)')
            continue
        # plusieurs résultats -> le plus « gros » (envergure), puis le nom le plus court
        trouves.sort(key=lambda f: (RANG_ENVERGURE.get(normaliser(val(f, 'envergure')).strip(), 9),
                                    len(val(f, 'nom'))))
        choix = trouves[0]
        if titre_affiche:                                 # on affiche le nom actuel du festival
            festivals.dataProvider().changeAttributeValues(
                {choix.id(): {festivals.fields().indexOf('nom'): titre_affiche}})
            choix = festivals.getFeature(choix.id())
        if val(choix, 'id') not in [val(x, 'id') for x in liste]:
            liste.append(choix)
            indice_wiki[val(choix, 'id')] = cible
            print(f'  ✓ « {cible} » -> {val(choix, "nom")} ({val(choix, "commune")})')
else:
    # Sans liste : filtres automatiques (discipline, envergure, départements)
    for f in festivals.getFeatures():
        code_dep = val(f, CHAMP_DEP)
        if METROPOLE_SEULE and code_dep.startswith('97'):
            continue
        if CODES_DEPTS and code_dep not in CODES_DEPTS:
            continue
        if DISCIPLINES and val(f, 'discipline') not in DISCIPLINES:
            continue
        if ENVERGURES and val(f, 'envergure') not in ENVERGURES:
            continue
        liste.append(f)
    if TRIER_PAR_ENVERGURE:
        liste.sort(key=lambda f: RANG_ENVERGURE.get(normaliser(val(f, 'envergure')).strip(), 9))
    if NB_CARTES:
        liste = liste[:NB_CARTES]
if not liste:
    raise Exception('Aucun festival sélectionné : vérifier FESTIVALS_CIBLES ou les filtres.')

ids_selection = ', '.join(QgsExpression.quotedValue(val(f, 'id')) for f in liste)
filtre_selection = f'"id" IN ({ids_selection})'
festivals.setSubsetString(filtre_selection)
festivals.setName('Festivals sélectionnés')


# -----------------------------------------------------------------------------
# Affichage dans QGIS
# -----------------------------------------------------------------------------
project.addMapLayer(departements)
project.addMapLayer(festivals)
iface.mapCanvas().setExtent(EMPRISE_FRANCE)
iface.mapCanvas().refresh()


# -----------------------------------------------------------------------------
# Mise en page « Étape 1 » : ce que les API nous donnent
# -----------------------------------------------------------------------------
copies_etapes = []
if PAGES_ETAPES:
    # Fond : la France en gris clair, limites des départements en blanc
    fond_france = copie_figee(departements, 'Départements')
    fond_france.renderer().setSymbol(symbole_surface('#e3e7ec', 'white', '0.3'))

    # Tous les festivals de la base : petits points gris-bleu
    tous = copie_figee(festivals, 'Tous les festivals de la base', filtre='')
    tous.renderer().setSymbol(QgsMarkerSymbol.createSimple(
        {'name': 'circle', 'color': '#7f93a8', 'outline_style': 'no', 'size': '0.9'}))

    # Les festivals choisis : gros points rouges avec un contour blanc
    choisis = copie_figee(festivals, 'Festivals sélectionnés')
    choisis.renderer().setSymbol(QgsMarkerSymbol.createSimple(
        {'name': 'circle', 'color': '#d62828', 'outline_color': 'white',
         'outline_width': '0.5', 'size': '3.2'}))

    nb_tous = tous.featureCount()
    page = page_france('Étape 1 - Les données', [choisis, tous, fond_france],
                       'Étape 1 - Les données par API',
                       str(nb_tous) + ' festivals dans la base du ministère, '
                       + str(len(liste)) + ' sélectionnés',
                       legende=[('#7f93a8', 'les ' + str(nb_tous) + ' festivals de la base'),
                                ('#d62828', 'les ' + str(len(liste)) + ' festivals sélectionnés')])
    exporter_etape(page, 1)

print(f'\nÉtape 1 terminée : {len(liste)} festivals sélectionnés.')
