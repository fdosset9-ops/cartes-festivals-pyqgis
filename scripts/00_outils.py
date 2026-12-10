"""
00 - OUTILS ET PARAMÈTRES (fichier partagé par toutes les étapes)
=================================================================
Ce fichier ne fait rien tout seul : il contient
  - les PARAMÈTRES (la seule partie à modifier),
  - les FONCTIONS (les « recettes ») utilisées par les étapes 01 à 08,
  - la fonction construire_page() : la page A4 d'un festival, construite plus ou moins
    loin selon le paramètre niveau (2 à 8).

Chaque étape commence par charger ce fichier. Les étapes se lancent DANS L'ORDRE,
dans la même session QGIS (console Python > éditeur > Exécuter) :

  01_api.py              aller chercher les données (ministère, IGN, geo.api)
  02_couleurs.py         fond de carte, habillage BD TOPO et couleurs
  03_logos.py            logos du master / de CY et flèche du nord
  04_wikipedia.py        article Wikipédia du festival de démo
  05_photo.py            photo et logo du festival de démo
  06_infos.py            fiche d'infos du festival de démo
  07_automatisation.py   la même chose pour TOUS les festivals
  08_mise_en_page.py     une page A4 par festival + export PDF

  tout_lancer.py         enchaîne les étapes 01 à 08 d'un coup

Chaque étape crée une mise en page « Étape N - … » (Projet > Mises en page)
et l'enregistre en PNG dans le dossier « _etapes ».
Les variables créées par une étape (ex. « festivals », « liste ») restent en mémoire
dans la console QGIS : l'étape suivante les réutilise.
"""


import csv
import datetime
import io
import json
import re
import shutil
import time
import unicodedata
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urljoin

import requests

from qgis.core import *
from qgis.PyQt.QtCore import Qt, QUrl, QVariant
from qgis.PyQt.QtGui import QColor, QDesktopServices, QFont, QImage, QPainter
import processing


# =============================================================================
# PARAMÈTRES
# =============================================================================
# --- Festival utilisé pour la démonstration des étapes 02 à 06 (doit être dans la liste ci-dessous)
FESTIVAL_DEMO = 'Musilac'
OUVRIR_DOSSIERS = True      # ouvrir le dossier des fichiers créés à la fin de certaines étapes
PAGES_ETAPES = True         # une page « Étape N - … » par étape dans Projet > Mises en page (+ image PNG)

# --- Mode 1 : une liste de festivals choisis par leur nom (prioritaire si non vide)
#     La recherche est souple : « Hellfest » trouve « Hellfest Open Air Festival ».
#     Un festival absent de la base (créé après 2019, comme Rose Festival ou Golden Coast)
#     est cherché sur Wikipédia / Wikidata et ajouté automatiquement.
FESTIVALS_CIBLES = [
    'Hellfest', 'Vieilles Charrues', 'We Love Green', 'Musilac', 'Eurockéennes',
    'Rock en Seine', 'Solidays', 'Main Square', 'Francofolies', 'Garorock',
    'Printemps de Bourges', 'Cabaret Vert', 'Beauregard', 'Papillons de nuit',
    'Fête du Bruit', 'Rose Festival', 'Déferlantes', 'V and B Fest', 'Golden Coast',
    'Lovely Brive Festival|Brive Festival',
]
# Astuce : « Nom affiché|nom cherché » quand le festival a changé de nom
# (Lovely Brive Festival s'appelait Brive Festival dans la base du ministère).

# Festivals absents de la base ET sans article Wikipédia : on indique leur lieu,
# le script le géolocalise (OpenStreetMap, sinon Base Adresse Nationale).
#   'nom du festival': 'lieu, commune'
FESTIVALS_AJOUTES = {
    'Rose Festival': 'MEETT, Aussonne',                       # parc des expositions de Toulouse
    'Golden Coast': 'Parc de la Combe à la Serpent, Dijon',
}
MOTS_IGNORES = {'les', 'la', 'le', 'de', 'du', 'des', 'a', 'and', 'et', 'festival', 'fest'}

# --- Mode 2 (si FESTIVALS_CIBLES = []) : filtres automatiques
NB_CARTES = 10              # nombre de cartes (None = tous les festivals filtrés)
CODES_DEPTS = None          # None = toute la France, ou ex. ['44', '35', '73']
DISCIPLINES = ['Musique']   # None = toutes, ou ex. ['Musique', 'Cinéma, audiovisuel']
ENVERGURES = ['Internationale', 'Nationale']   # les « gros » festivals
TRIER_PAR_ENVERGURE = True  # les festivals internationaux/nationaux d'abord (plus d'articles Wikipédia)
METROPOLE_SEULE = True      # Lambert-93 ne convient pas aux DROM
ECHELLE = 50000             # 1/50 000 : on voit la ville et les accès ; 25000 pour zoomer plus
FOND = 'aucun'              # 'aucun' = pas d'image de fond, seulement l'habillage vectoriel (le plus sobre)
                            # ou 'gris' (Esri Light Gray), 'planign' (Plan IGN v2), 'osm'
                            # si le fond choisi ne répond pas, le script passe au suivant
HABILLAGE = True            # couches vectorielles BD TOPO (IGN) : routes, eau, végétation
ETIQUETTES_LIEUX = True     # noms de lieux (tuiles transparentes Esri) par-dessus l'habillage
AJOUTER_LOGOS = True        # logos du master et de CY (passés en noir)
LOGO_FESTIVAL = True        # logo du festival en bas du bloc Wikipédia, s'il est trouvé
# Logos ajoutés à la main : déposer le fichier (png, jpg ou svg) dans repLogos,
# nommé comme le festival en minuscules et tirets, ex. « hellfest.png », « we-love-green.png ».
# Ils passent avant les logos trouvés automatiquement.
PHOTO_COMMUNE_SI_RIEN = False   # photo de la ville si le festival n'a aucune photo

# --- Emplacement exact des festivals
# La base du ministère place au CENTRE DE LA COMMUNE les festivals sans adresse postale
# (à Paris : vers l'île de la Cité). Pour ceux-là, le script cherche le lieu sur Wikidata
# (propriété « lieu »). Sinon, ou pour forcer un lieu, on l'indique ici à la main :
#   'nom tel qu'écrit dans FESTIVALS_CIBLES': (latitude, longitude, 'nom du lieu')
LIEUX_CORRIGES = {
    # exemple : 'Lollapalooza': (48.8566, 2.2340, 'Hippodrome de Longchamp'),
}
CHERCHER_LIEU_WIKIDATA = True

repExport = Path.home() / 'Documents' / 'cartes_festivals'   # dossier de sortie, à adapter
repLogos = repExport / 'logo_festival'               # logos déposés à la main
repPhotos = repExport / 'photo_festival'             # photos déposées à la main (remplacent Wikipédia)
# Crédit affiché sous une photo déposée à la main : 'nom du fichier sans extension': 'crédit'
PHOTOS_CREDITS = {
    'printemps-de-bourges': 'Photo : Printemps de Bourges',
}
USER_AGENT = 'CartesFestivals/1.0 (projet etudiant M2 GAEUR)'   # nom du programme envoyé aux API

URL_FESTIVALS = ('https://tabular-api.data.gouv.fr/api/resources/'
                 '47ac11c2-8a00-46a7-9fa8-9b802643f975/data/')
URL_DEPTS_IGN = ('https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature'
                 '&TYPENAMES=ADMINEXPRESS-COG-CARTO.LATEST:departement&OUTPUTFORMAT=application/json')
URL_DEPTS_SECOURS = ('https://raw.githubusercontent.com/gregoiredavid/france-geojson/'
                     'master/departements-version-simplifiee.geojson')

# Emprise de la France métropolitaine en Lambert-93 (carte de situation)
EMPRISE_FRANCE = QgsRectangle(60000, 6030000, 1270000, 7130000)

PALETTE = ['#e4572e', '#7b2cbf', '#2a9d8f', '#f4a261', '#3a86ff',
           '#8d6e63', '#ef476f', '#06d6a0', '#e9c46a', '#118ab2']
BLEU_NUIT = QColor(29, 53, 87)
ROUGE = '#d62828'

MM = QgsUnitTypes.LayoutMillimeters
date = datetime.date.today()
aujourdhui_en = str(date)
aujourdhui_fr = date.strftime('%d/%m/%Y')


# =============================================================================
# OUTILS
# =============================================================================
SESSION = requests.Session()
SESSION.headers.update({'User-Agent': USER_AGENT})


def get_reponse(url, params=None, timeout=60, essais=5):
    """GET avec nouvelles tentatives si le serveur est surchargé ou coupe la connexion
    (429, 5xx, timeout, « Connection aborted »)."""
    for essai in range(1, essais + 1):
        try:
            r = SESSION.get(url, params=params, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504) and essai < essais:
                raise requests.exceptions.HTTPError(f'{r.status_code}', response=r)
            r.raise_for_status()
            return r
        except (requests.exceptions.HTTPError, requests.exceptions.ConnectionError,
                requests.exceptions.Timeout) as ex:
            code = getattr(getattr(ex, 'response', None), 'status_code', None)
            if essai == essais or (code and code < 500 and code != 429):
                raise
            attente = 3 * essai
            print(f'  serveur indisponible ({code or ex.__class__.__name__}), '
                  f'nouvel essai dans {attente} s…')
            time.sleep(attente)


def get_json(url, params=None, timeout=60, essais=5):
    return get_reponse(url, params, timeout, essais).json()


def val(feat, champ):
    """Valeur d'un champ en texte ('' si vide/NULL/absent)."""
    try:
        v = feat[champ]
    except KeyError:
        return ''
    return '' if v is None or v == NULL else str(v).strip()


def normaliser(texte):
    texte = unicodedata.normalize('NFKD', texte).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]', ' ', texte)


MOTS_VIDES = {'festival', 'festivals', 'les', 'des', 'de', 'du', 'la', 'le',
              'et', 'en', 'au', 'aux', 'sur', 'the', 'of', 'and', 'edition'}


def mots_cles(texte):
    return {m for m in normaliser(texte).split() if len(m) > 2 and m not in MOTS_VIDES}


def slug(texte):
    return re.sub(r'[^a-z0-9]+', '-', normaliser(texte)).strip('-')[:60]


def couper(texte, max_car=520):
    """Coupe un texte proprement à la fin d'une phrase."""
    if len(texte) <= max_car:
        return texte
    coupe = texte[:max_car]
    i = coupe.rfind('. ')
    return coupe[:i + 1] if i > 200 else coupe.rstrip() + '…'


def format_texte(taille, gras=False, italique=False, couleur=QColor(0, 0, 0)):
    police = QFont('Verdana')
    police.setBold(gras)
    police.setItalic(italique)
    fmt = QgsTextFormat()
    fmt.setFont(police)
    fmt.setSize(taille)
    fmt.setSizeUnit(QgsUnitTypes.RenderPoints)
    fmt.setColor(couleur)
    return fmt, police


def ajouter_texte(layout, texte, x, y, larg, haut, taille=9, gras=False, italique=False,
                  couleur=QColor(0, 0, 0), align=Qt.AlignLeft, fond=False):
    item = QgsLayoutItemLabel(layout)
    item.setText(texte)
    fmt, police = format_texte(taille, gras, italique, couleur)
    try:                                   # QGIS >= 3.24
        item.setTextFormat(fmt)
    except AttributeError:
        police.setPointSizeF(taille)
        item.setFont(police)
        item.setFontColor(couleur)
    item.setHAlign(align)
    item.setVAlign(Qt.AlignTop)
    if fond:
        item.setBackgroundEnabled(True)
        item.setBackgroundColor(QColor(255, 255, 255, 235))
    layout.addLayoutItem(item)
    item.attemptMove(QgsLayoutPoint(x, y, MM))
    item.attemptResize(QgsLayoutSize(larg, haut, MM))
    return item


def styler_legende(legende):
    """Légende sobre : petits titres de rubrique en capitales bleu nuit,
    libellés gris foncé, symboles de taille identique, espacements réguliers."""
    for style, taille, gras, couleur in ((QgsLegendStyle.Title, 8, True, BLEU_NUIT),
                                         (QgsLegendStyle.Group, 6.5, True, BLEU_NUIT),
                                         (QgsLegendStyle.Subgroup, 6.5, True, BLEU_NUIT),
                                         (QgsLegendStyle.SymbolLabel, 6.5, False, QColor(60, 60, 60))):
        fmt, police = format_texte(taille, gras, couleur=couleur)
        try:
            legende.rstyle(style).setTextFormat(fmt)
        except AttributeError:
            police.setPointSizeF(taille)
            legende.rstyle(style).setFont(police)
    legende.setSymbolWidth(6)
    legende.setSymbolHeight(3)
    legende.setBoxSpace(3)
    legende.rstyle(QgsLegendStyle.Group).setMargin(QgsLegendStyle.Top, 2.8)
    legende.rstyle(QgsLegendStyle.Group).setMargin(QgsLegendStyle.Bottom, 0.6)
    for style in (QgsLegendStyle.Symbol, QgsLegendStyle.SymbolLabel):
        legende.rstyle(style).setMargin(QgsLegendStyle.Top, 1.2)
    legende.rstyle(QgsLegendStyle.SymbolLabel).setMargin(QgsLegendStyle.Left, 2)


def symbole_legende_route():
    """Les routes en légende : un peu plus épaisses qu'à l'écran pour rester visibles."""
    sym = QgsLineSymbol.createSimple({'line_color': '#b5bbc2', 'line_width': '1.1'})
    sym.appendSymbolLayer(QgsSimpleLineSymbolLayer.create({'line_color': '#ffffff', 'line_width': '0.75'}))
    return sym


def symbole_surface(couleur, contour, epaisseur='0.3', style='solid'):
    return QgsFillSymbol.createSimple({'color': couleur, 'outline_color': contour,
                                       'outline_width': epaisseur, 'outline_style': style})


def symbole_etoile(taille, halo=True):
    """Étoile rouge, avec un halo léger et serré juste autour."""
    sym = QgsMarkerSymbol.createSimple({'name': 'star', 'color': ROUGE, 'outline_color': 'white',
                                        'outline_width': '0.5', 'size': str(taille)})
    if halo:
        cercle = QgsSimpleMarkerSymbolLayer.create({
            'name': 'circle', 'color': '214,40,40,40', 'outline_style': 'no',
            'size': str(round(taille * 1.6, 1))})
        sym.insertSymbolLayer(0, cercle)
    return sym


try:                                    # QGIS 3.30+ / anciennes versions
    PROP_LARGEUR = QgsSymbolLayer.Property.StrokeWidth
except AttributeError:
    PROP_LARGEUR = QgsSymbolLayer.PropertyStrokeWidth


def symbole_voie_ferree():
    """Symbole classique du chemin de fer : trait gris foncé coupé de tirets blancs."""
    sym = QgsLineSymbol.createSimple({'line_color': '#6f757d', 'line_width': '0.6'})
    tirets = QgsSimpleLineSymbolLayer.create({
        'line_color': '#ffffff', 'line_width': '0.32', 'use_custom_dash': '1',
        'customdash': '2;2', 'customdash_unit': 'MM'})
    sym.appendSymbolLayer(tirets)
    return sym


def symbole_gare():
    """Gare (polygone BD TOPO) dessinée comme un petit carré à son centre."""
    centre = QgsCentroidFillSymbolLayer()
    centre.setSubSymbol(QgsMarkerSymbol.createSimple({
        'name': 'square', 'color': '#1d3557', 'outline_color': 'white',
        'outline_width': '0.3', 'size': '2.2'}))
    centre.setPointOnAllParts(False)
    return QgsFillSymbol([centre])


def etiqueter_gares(couche):
    """Nom de la gare en petit italique, avec un liseré blanc."""
    reglages = QgsPalLayerSettings()
    reglages.fieldName = 'toponyme'
    reglages.enabled = True
    fmt, _ = format_texte(6.5, italique=True, couleur=QColor(29, 53, 87))
    tampon = QgsTextBufferSettings()
    tampon.setEnabled(True)
    tampon.setSize(0.8)
    tampon.setColor(QColor(255, 255, 255, 230))
    fmt.setBuffer(tampon)
    reglages.setFormat(fmt)
    try:
        reglages.placement = Qgis.LabelPlacement.OverPoint
    except AttributeError:
        reglages.placement = QgsPalLayerSettings.OverPoint
    reglages.yOffset = -2.5          # au-dessus du carré
    couche.setLabeling(QgsVectorLayerSimpleLabeling(reglages))
    couche.setLabelsEnabled(True)


def symbole_routes():
    """Routes blanches bordées de gris, plus larges pour les grands axes (champ « importance »)."""
    largeur = ("CASE WHEN \"importance\" IN ('1','2') THEN {a} "
               "WHEN \"importance\" = '3' THEN {b} ELSE {c} END")
    sym = QgsLineSymbol.createSimple({'line_color': '#c3c8ce', 'line_width': '0.6',
                                      'capstyle': 'round', 'joinstyle': 'round'})
    interieur = QgsSimpleLineSymbolLayer.create({'line_color': '#ffffff', 'line_width': '0.4',
                                                 'capstyle': 'round', 'joinstyle': 'round'})
    sym.appendSymbolLayer(interieur)
    sym.symbolLayer(0).setDataDefinedProperty(PROP_LARGEUR, QgsProperty.fromExpression(
        largeur.format(a=1.0, b=0.75, c=0.5)))
    sym.symbolLayer(1).setDataDefinedProperty(PROP_LARGEUR, QgsProperty.fromExpression(
        largeur.format(a=0.75, b=0.5, c=0.3)))
    return sym


FLECHE_NORD_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 130" width="100" height="130">
  <path d="M41.5 44 V20 H45.6 L54.4 36 V20 H58.5 V44 H54.4 L45.6 28 V44 Z" fill="#000"/>
  <g stroke="#000" stroke-width="1.6" stroke-linecap="round">
    <line x1="65.00" y1="96.00" x2="73.00" y2="96.00"/>
    <line x1="60.61" y1="85.39" x2="66.26" y2="79.74"/>
    <line x1="39.39" y1="85.39" x2="33.74" y2="79.74"/>
    <line x1="35.00" y1="96.00" x2="27.00" y2="96.00"/>
    <line x1="39.39" y1="106.61" x2="33.74" y2="112.26"/>
    <line x1="50.00" y1="111.00" x2="50.00" y2="119.00"/>
    <line x1="60.61" y1="106.61" x2="66.26" y2="112.26"/>
  </g>
  <path d="M50 58 L58.6 95 A9 9 0 1 1 41.4 95 Z" fill="#000"/>
  <circle cx="50" cy="96.5" r="3.4" fill="#fff"/>
</svg>
"""


def rectangle(layout, x, y, larg, haut, couleur):
    """Petit rectangle plein (barres d'accent, filets)."""
    r = QgsLayoutItemShape(layout)
    r.setShapeType(QgsLayoutItemShape.Rectangle)
    r.setSymbol(QgsFillSymbol.createSimple({'color': couleur, 'outline_style': 'no'}))
    layout.addLayoutItem(r)
    r.attemptMove(QgsLayoutPoint(x, y, MM))
    r.attemptResize(QgsLayoutSize(larg, haut, MM))
    return r


def titre_section(layout, texte, x, y, larg):
    """Titre de section avec un fin trait rouge à gauche."""
    ajouter_texte(layout, texte.upper(), x, y, larg, 5, taille=8.5, gras=True, couleur=BLEU_NUIT)


def raccourcir(texte, n):
    return texte if len(texte) <= n else texte[:n - 1].rstrip() + '…'


def logo_colorie(url, nom, couleur=QColor(0, 0, 0)):
    """Télécharge un logo (blanc sur transparent) et le recolore d'une seule couleur,
    en gardant sa transparence : un logo noir sur le fond blanc de la page."""
    r = SESSION.get(url, timeout=30)
    r.raise_for_status()
    brut = repTravail / f'{nom}_brut.png'
    brut.write_bytes(r.content)
    img = QImage(str(brut)).convertToFormat(QImage.Format_ARGB32)
    p = QPainter(img)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)   # ne colore que les pixels opaques
    p.fillRect(img.rect(), couleur)
    p.end()
    sortie = repTravail / f'{nom}.png'
    img.save(str(sortie))
    return str(sortie)


# ---------- Wikipédia / Wikidata ----------
def resume_wikipedia(titre):
    """Résumé d'un article (suit les redirections). None si absent ou page d'homonymie."""
    try:
        d = get_json('https://fr.wikipedia.org/api/rest_v1/page/summary/'
                     + quote(titre.replace(' ', '_'), safe=''), essais=2)
    except Exception:
        return None
    if d.get('type') == 'disambiguation' or not d.get('extract'):
        return None
    return d


def titres_proches(titre, nom, indice):
    """Le titre de l'article et le nom du festival partagent-ils l'essentiel de leurs mots ?"""
    kt = mots_cles(titre)
    for ref in (indice, nom):
        kr = mots_cles(ref or '')
        commun = kt & kr
        if commun and (len(commun) / len(kt) >= 0.6 or len(commun) / len(kr) >= 0.6):
            return True
    return False


def pertinent(resume, commune):
    n = normaliser(resume.get('extract', ''))
    return any(m in n for m in ('festival', 'concert', 'musique', 'rock', 'metal')) \
        or normaliser(commune) in n


def trouver_article(nom, commune, indice=None):
    """Cherche l'article du festival :
    1) titre direct (« We Love Green », « Hellfest »…), 2) recherche Wikipédia."""
    for titre in dict.fromkeys(t for t in (indice, nom) if t):
        d = resume_wikipedia(titre)
        if d and pertinent(d, commune):
            return d
    for requete in dict.fromkeys((f'{indice or nom} festival', f'{nom} {commune}', nom)):
        res = get_json('https://fr.wikipedia.org/w/api.php', {
            'action': 'query', 'list': 'search', 'srsearch': requete,
            'srlimit': 8, 'format': 'json'})
        titres = [r['title'] for r in res['query']['search'] if titres_proches(r['title'], nom, indice)]
        # l'article général passe avant celui d'une édition (« Hellfest 2019 »)
        titres.sort(key=lambda t: bool(re.search(r'\b(19|20)\d{2}\b', t)))
        for titre in titres:
            d = resume_wikipedia(titre)
            if d and pertinent(d, commune):
                return d
    return None


_CACHE_WD = {}


def entite_wd(qid):
    """Élément Wikidata complet (gardé en mémoire pour ne pas le redemander)."""
    if qid not in _CACHE_WD:
        d = get_json(f'https://www.wikidata.org/wiki/Special:EntityData/{qid}.json')
        _CACHE_WD[qid] = next(iter(d['entities'].values()))
    return _CACHE_WD[qid]


def declarations(entite, prop):
    """Valeurs d'une propriété (sans les valeurs dépréciées), avec leur déclaration complète."""
    sortie = []
    for decl in entite.get('claims', {}).get(prop, []):
        if decl.get('rank') == 'deprecated':
            continue
        try:
            sortie.append((decl['mainsnak']['datavalue']['value'], decl))
        except (KeyError, TypeError):
            pass
    return sortie


def libelles_wd(qids):
    """Noms français (sinon anglais) d'une liste d'éléments Wikidata."""
    if not qids:
        return []
    d = get_json('https://www.wikidata.org/w/api.php', {
        'action': 'wbgetentities', 'ids': '|'.join(qids), 'props': 'labels',
        'languages': 'fr|en', 'format': 'json'})
    sortie = []
    for q in qids:
        lab = d.get('entities', {}).get(q, {}).get('labels', {})
        v = (lab.get('fr') or lab.get('en') or {}).get('value')
        if v:
            sortie.append(v)
    return sortie


MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']


def periode_edition(debut, fin):
    """'2025-06-19', '2025-06-22' -> '19 – 22 juin 2025'."""
    a1, m1, j1 = int(debut[:4]), int(debut[5:7]), int(debut[8:10])
    if not fin:
        return f'{j1} {MOIS[m1 - 1]} {a1}'
    a2, m2, j2 = int(fin[:4]), int(fin[5:7]), int(fin[8:10])
    if (a1, m1) == (a2, m2):
        return f'{j1} – {j2} {MOIS[m2 - 1]} {a2}'
    return f'{j1} {MOIS[m1 - 1]} – {j2} {MOIS[m2 - 1]} {a2}'


def derniere_edition(qid):
    """Dates de la dernière édition connue sur Wikidata (éléments « Hellfest 2025 »…
    rattachés au festival), seulement si elles sont précises au jour près."""
    requete = f"""SELECT ?debut ?pd ?fin ?pf WHERE {{
      ?ed wdt:P179|wdt:P361 wd:{qid} .
      ?ed p:P580/psv:P580 [ wikibase:timeValue ?debut ; wikibase:timePrecision ?pd ] .
      OPTIONAL {{ ?ed p:P582/psv:P582 [ wikibase:timeValue ?fin ; wikibase:timePrecision ?pf ] }}
    }} ORDER BY DESC(?debut) LIMIT 1"""
    d = get_json('https://query.wikidata.org/sparql', {'query': requete, 'format': 'json'})
    b = d['results']['bindings']
    if not b or int(b[0]['pd']['value']) < 11:          # 11 = précision au jour
        return ''
    fin = b[0].get('fin', {}).get('value', '')
    if fin and int(b[0].get('pf', {}).get('value', 0)) < 11:
        fin = ''
    return periode_edition(b[0]['debut']['value'][:10], fin[:10] if fin else '')


def infos_wikidata(qid):
    """Infos de la fiche venant de Wikidata : genre, fréquentation, création,
    organisateur, site officiel, dernière édition. Chaque info est facultative."""
    e = entite_wd(qid)
    infos = {}
    genres = [v['id'] for v, _ in declarations(e, 'P136')][:3]
    if genres:
        infos['genre'] = ', '.join(libelles_wd(genres))
    orga = [v['id'] for v, _ in declarations(e, 'P664')][:1]
    if orga:
        infos['organisateur'] = ', '.join(libelles_wd(orga))
    creation = declarations(e, 'P571')
    if creation:
        infos['creation'] = creation[0][0]['time'][1:5]
    # fréquentation (P1174) : on garde la valeur la plus récente (qualificatif « date », P585)
    freqs = []
    for v, decl in declarations(e, 'P1174'):
        try:
            annee = decl['qualifiers']['P585'][0]['datavalue']['value']['time'][1:5]
        except (KeyError, IndexError):
            annee = ''
        freqs.append((annee, int(float(v['amount']))))
    if freqs:
        annee, n = max(freqs)
        infos['public'] = f'{n:,}'.replace(',', ' ') + (f' ({annee})' if annee else '')
    site = declarations(e, 'P856')
    if site:
        infos['site'] = re.sub(r'^https?://(www\.)?', '', site[0][0]).rstrip('/')
    try:
        infos['edition'] = derniere_edition(qid)
    except Exception as ex:
        print('  dates d\'édition indisponibles :', ex)
    return infos


def saison_lisible(texte):
    """Rend lisible la période du ministère (3 grandes saisons, pas des dates)."""
    n = normaliser(texte).strip()
    if n.startswith('avant'):
        return 'entre janvier et le 20 juin'
    if n.startswith('apres'):
        return 'entre le 6 sept. et décembre'
    if n.startswith('saison'):
        return 'été (21 juin – 5 sept.)'
    return texte


def wikidata_fichiers(qid):
    """Photo (P18) et logo (P154) de l'élément Wikidata."""
    entite = entite_wd(qid)
    sortie = {}
    for prop, cle in (('P18', 'photo'), ('P154', 'logo')):
        try:
            sortie[cle] = entite['claims'][prop][0]['mainsnak']['datavalue']['value']
        except (KeyError, IndexError):
            pass
    return sortie


def coordonnees_wd(entite):
    """(lat, lon) d'un élément Wikidata (propriété P625), ou None."""
    try:
        c = entite['claims']['P625'][0]['mainsnak']['datavalue']['value']
        return c['latitude'], c['longitude']
    except (KeyError, IndexError, TypeError):
        return None


def candidats_wikidata(qid):
    """Emplacements possibles du festival sur Wikidata, du plus précis au moins précis :
    1) son lieu (P276 : hippodrome, parc…), sauf si ce lieu est une commune ;
    2) les coordonnées du festival lui-même (P625).
    Renvoie une liste de (lat, lon, nom du lieu)."""
    entite = entite_wd(qid)
    candidats = []
    for decl in entite.get('claims', {}).get('P276', []):
        try:
            lieu = entite_wd(decl['mainsnak']['datavalue']['value']['id'])
        except (KeyError, TypeError):
            continue
        if 'P374' in lieu.get('claims', {}):              # une commune : pas plus précis que le ministère
            continue
        c = coordonnees_wd(lieu)
        if c:
            candidats.append((c[0], c[1], lieu.get('labels', {}).get('fr', {}).get('value', '')))
    c = coordonnees_wd(entite)
    if c:
        candidats.append((c[0], c[1], ''))
    return candidats


URL_WFS = 'https://data.geopf.fr/wfs/ows'
# emprise téléchargée = emprise de la carte (190 x 163 mm à l'échelle choisie) + 10 % de marge
DEMI_LARGEUR = 0.190 / 2 * ECHELLE * 1.1
DEMI_HAUTEUR = 0.163 / 2 * ECHELLE * 1.1


def telecharger_bdtopo(typename, bbox, dest, cql=None):
    """Télécharge une couche BD TOPO (WFS IGN) sur une emprise, en Lambert-93.
    1er essai : filtre CQL (emprise + attributs) ; 2e essai : simple BBOX."""
    xmin, ymin, xmax, ymax = (round(v) for v in bbox)
    base = {'SERVICE': 'WFS', 'VERSION': '2.0.0', 'REQUEST': 'GetFeature',
            'TYPENAMES': typename if ':' in typename else f'BDTOPO_V3:{typename}',
            'OUTPUTFORMAT': 'application/json',
            'SRSNAME': 'EPSG:2154', 'COUNT': 5000}
    filtre_bbox = f"BBOX(geometrie,{xmin},{ymin},{xmax},{ymax},'EPSG:2154')"
    essais = [dict(base, CQL_FILTER=f'{filtre_bbox} AND {cql}' if cql else filtre_bbox),
              dict(base, BBOX=f'{xmin},{ymin},{xmax},{ymax},urn:ogc:def:crs:EPSG::2154')]
    for params in essais:
        try:
            entites = []
            for page in range(6):                     # 5 000 objets par page, 30 000 max
                params['STARTINDEX'] = page * 5000
                d = get_json(URL_WFS, params, timeout=90, essais=2)
                entites += d.get('features', [])
                if len(d.get('features', [])) < 5000:
                    break
            collection = {'type': 'FeatureCollection',
                          'crs': {'type': 'name', 'properties': {'name': 'urn:ogc:def:crs:EPSG::2154'}},
                          'features': entites}
            dest.write_text(json.dumps(collection), encoding='utf-8')
            return True
        except Exception as ex:
            print(f'    {typename} : échec ({ex.__class__.__name__}), autre méthode…')
    return False


def charger_habillage(pt, id_fest):
    """Routes, cours d'eau, plans d'eau et végétation autour du festival.
    Renvoie les couches dans l'ordre d'affichage (du dessus vers le dessous)."""
    bbox = (pt.x() - DEMI_LARGEUR, pt.y() - DEMI_HAUTEUR, pt.x() + DEMI_LARGEUR, pt.y() + DEMI_HAUTEUR)
    rep_bd = repCache / 'bdtopo'
    rep_bd.mkdir(exist_ok=True)
    # la position fait partie du nom du fichier : si l'emplacement est corrigé, on retélécharge
    cle = f'{id_fest}_{ECHELLE}_{round(pt.x() / 100)}_{round(pt.y() / 100)}'
    specs = [
        # (couche BD TOPO, nom affiché, filtre côté serveur, filtre local, symbole)
        ('equipement_de_transport', 'Gare', "nature LIKE 'Gare%'",
         "\"nature\" LIKE 'Gare%'", symbole_gare()),
        ('troncon_de_voie_ferree', 'Voie ferrée',
         "etat_de_l_objet = 'En service' AND position_par_rapport_au_sol <> 'Souterrain' "
         "AND nature <> 'Voie de service'",
         "\"etat_de_l_objet\" = 'En service' AND \"position_par_rapport_au_sol\" <> 'Souterrain' "
         "AND \"nature\" <> 'Voie de service'", symbole_voie_ferree()),
        ('troncon_de_route', 'Routes principales', "importance IN ('1','2','3','4')",
         "\"importance\" IN ('1','2','3','4')", symbole_routes()),
        ('troncon_hydrographique', "Cours d'eau", None,
         "\"fictif\" IS NULL OR \"fictif\" = 0",
         QgsLineSymbol.createSimple({'line_color': '#9fc2da', 'line_width': '0.35'})),
        ('surface_hydrographique', 'Eau', None, None,
         QgsFillSymbol.createSimple({'color': '#d4e5f0', 'outline_color': '#a9c8dd',
                                     'outline_width': '0.15'})),
        ('zone_de_vegetation', 'Végétation', None, "\"nature\" <> 'Haie'",
         QgsFillSymbol.createSimple({'color': '#e3ebd8', 'outline_style': 'no'})),
    ]
    couches = []
    for typename, nom_c, cql, filtre_local, sym in specs:
        dest = rep_bd / f'{cle}_{typename}.geojson'
        if not dest.exists() and not telecharger_bdtopo(typename, bbox, dest, cql):
            print(f'  ⚠ {nom_c} : BD TOPO indisponible')
            continue
        couche = QgsVectorLayer(str(dest), nom_c, 'ogr')
        if not couche.isValid() or couche.renderer() is None or couche.featureCount() == 0:
            continue                                    # rien de ce type autour du festival
        couche.setCrs(QgsCoordinateReferenceSystem('EPSG:2154'))
        if filtre_local:
            couche.setSubsetString(filtre_local)        # sans effet si le filtre n'est pas compris
        couche.renderer().setSymbol(sym)
        if typename == 'equipement_de_transport':
            etiqueter_gares(couche)
        project.addMapLayer(couche, False)
        couches.append(couche)
    # La mer n'est pas dans les surfaces d'eau de la BD TOPO : on la reconstruit
    mer = couche_mer(bbox, cle, rep_bd)
    if mer:
        noms = [c.name() for c in couches]
        couches.insert(noms.index('Eau') + 1 if 'Eau' in noms else len(couches), mer)
    if couches:
        print(f'  habillage : {", ".join(c.name() for c in couches)}')
    return couches


def couche_mer(bbox, cle, rep_bd):
    """Mer = emprise de la carte MOINS les terres (communes IGN précises),
    seulement si un trait de côte (limite terre-mer BD TOPO) passe dans l'emprise.
    On ne garde que les morceaux qui touchent la côte (évite de colorier un trou
    entre deux communes ou un pays voisin loin de la mer)."""
    f_cote = rep_bd / f'{cle}_limite_terre_mer.geojson'
    if not f_cote.exists() and not telecharger_bdtopo('limite_terre_mer', bbox, f_cote):
        return None
    cote = QgsVectorLayer(str(f_cote), 'cote', 'ogr')
    if not cote.isValid() or cote.featureCount() == 0:
        return None                                      # pas de côte : festival à l'intérieur des terres

    f_terre = rep_bd / f'{cle}_communes_precises.geojson'
    if not f_terre.exists() and not telecharger_bdtopo('ADMINEXPRESS-COG.LATEST:commune', bbox, f_terre):
        return None
    terre = QgsVectorLayer(str(f_terre), 'terre', 'ogr')
    if not terre.isValid() or terre.featureCount() == 0:
        return None

    def propre(g):
        return g.makeValid() if hasattr(g, 'makeValid') else g.buffer(0, 4)

    cadre = QgsGeometry.fromRect(QgsRectangle(*bbox))
    toutes_terres = QgsGeometry.unaryUnion([propre(f.geometry()) for f in terre.getFeatures()])
    zone_cote = QgsGeometry.unaryUnion([f.geometry() for f in cote.getFeatures()]).buffer(150, 4)
    morceaux = [m for m in cadre.difference(toutes_terres).asGeometryCollection()
                if m.type() == QgsWkbTypes.PolygonGeometry and m.area() > 10000 and m.intersects(zone_cote)]
    if not morceaux:
        return None

    couche = QgsVectorLayer('MultiPolygon?crs=EPSG:2154', 'Mer', 'memory')
    entite = QgsFeature()
    entite.setGeometry(QgsGeometry.collectGeometry(morceaux))
    couche.dataProvider().addFeatures([entite])
    couche.updateExtents()
    couche.renderer().setSymbol(QgsFillSymbol.createSimple(
        {'color': '#d4e5f0', 'outline_color': '#a9c8dd', 'outline_width': '0.2'}))
    project.addMapLayer(couche, False)
    return couche


def fichier_depuis_url(url):
    """Nom du fichier Commons à partir d'une URL upload.wikimedia.org."""
    morceaux = url.split('/')
    return unquote(morceaux[-2] if '/thumb/' in url else morceaux[-1])


def image_commune(insee):
    requete = f'SELECT ?img WHERE {{ ?c wdt:P374 "{insee}" ; wdt:P18 ?img . }} LIMIT 1'
    d = get_json('https://query.wikidata.org/sparql', {'query': requete, 'format': 'json'})
    b = d['results']['bindings']
    return unquote(b[0]['img']['value'].split('/')[-1]) if b else None


def telecharger_commons(nom_fichier, dest_sans_ext=None):
    """Télécharge une image de Wikimedia Commons (sinon de fr.wikipedia), en PNG/JPG 800 px.
    Les images déjà téléchargées sont gardées en cache : Wikimedia limite le nombre
    de téléchargements, et un refus (erreur 429) faisait disparaître la photo.
    Renvoie le chemin de l'image (dans le cache)."""
    rep_images = repCache / 'images'
    rep_images.mkdir(parents=True, exist_ok=True)
    cle = slug(nom_fichier) or 'image'
    for deja in rep_images.glob(cle + '.*'):
        return str(deja)
    nom_url = quote(nom_fichier.replace(' ', '_'))
    derniere_erreur = None
    for base in ('https://commons.wikimedia.org', 'https://fr.wikipedia.org'):
        for essai in range(4):
            try:
                r = SESSION.get(f'{base}/wiki/Special:FilePath/{nom_url}?width=800', timeout=30)
            except requests.exceptions.RequestException as ex:
                derniere_erreur = ex
                time.sleep(2 * (essai + 1))
                continue
            if r.status_code in (429, 500, 502, 503, 504):        # trop de demandes : on patiente
                derniere_erreur = f'erreur {r.status_code}'
                time.sleep(int(r.headers.get('Retry-After', 0) or 0) or 3 * (essai + 1))
                continue
            if r.ok and r.headers.get('Content-Type', '').startswith('image'):
                ext = '.png' if 'png' in r.headers['Content-Type'] else '.jpg'
                chemin = rep_images / (cle + ext)
                chemin.write_bytes(r.content)
                return str(chemin)
            derniere_erreur = f'erreur {r.status_code}'
            break                                                 # absent ici : on essaie l'autre site
    raise Exception(f'image « {nom_fichier} » non téléchargée ({derniere_erreur})')


def commune_api(insee, id_fest):
    """Contour + population de la commune du festival (geo.api.gouv.fr)."""
    try:
        r = get_reponse(f'https://geo.api.gouv.fr/communes/{insee}',
                        params={'fields': 'nom,population', 'format': 'geojson',
                                'geometry': 'contour'}, timeout=30, essais=4)
        chemin = repTravail / f'commune_{id_fest}.geojson'
        chemin.write_bytes(r.content)
        props = r.json().get('properties', {})
        couche = QgsVectorLayer(str(chemin), 'Commune du festival', 'ogr')
        return (couche if couche.isValid() else None), props
    except Exception as ex:
        print('Contour de commune indisponible :', ex)
        return None, {}



# =============================================================================
# FONDS DE PLAN
# =============================================================================
def couche_xyz(url_tuiles, nom, zmax=19):
    # dans l'URI QGIS, l'URL des tuiles doit être encodée (sauf les {z}/{x}/{y})
    uri = f'type=xyz&url={quote(url_tuiles, safe=":/{}")}&zmax={zmax}&zmin=0'
    return QgsRasterLayer(uri, nom, 'wms')


ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/'
FONDS = {
    # nom : (url des tuiles, nom de couche, zoom max, crédit, url des étiquettes ou None)
    'gris': (ESRI + 'World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}', 'Fond gris clair', 16,
             'Fond : Esri, HERE, Garmin, © contributeurs OpenStreetMap',
             ESRI + 'World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}'),
    'planign': ('https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0'
                '&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM'
                '&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/png',
                'Plan IGN v2', 19, 'Fond : Plan IGN v2 © IGN', None),
    'osm': ('https://tile.openstreetmap.org/{z}/{x}/{y}.png', 'OpenStreetMap', 19,
            'Fond : © contributeurs OpenStreetMap', None),
}
COULEUR_PAPIER = QColor(245, 244, 240)     # fond de carte quand il n'y a pas d'image


def tuile_ok(url_tuiles):
    """Teste une vraie tuile (Paris, zoom 10) : le serveur répond-il avec une image ?"""
    try:
        r = SESSION.get(url_tuiles.format(z=10, x=518, y=352), timeout=15)
        return r.status_code == 200 and r.headers.get('Content-Type', '').startswith('image')
    except Exception:
        return False


# =============================================================================
# FONCTIONS DES ÉTAPES
# (les mêmes servent pour la démo sur un festival et pour l'automatisation)
# =============================================================================
RANG_ENVERGURE = {'internationale': 0, 'nationale': 1, 'regionale': 2,
                  'departementale': 3, 'locale': 4}


def mots(texte):
    return set(normaliser(texte).split())


def ouvrir(chemin):
    """Ouvre un fichier ou un dossier dans l'explorateur (si OUVRIR_DOSSIERS)."""
    if OUVRIR_DOSSIERS and chemin:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(chemin)))


def retirer(*couches):
    """Enlève des couches du projet sans planter si elles n'existent plus."""
    for c in couches:
        try:
            if c is not None:
                QgsProject.instance().removeMapLayer(c.id())
        except (RuntimeError, AttributeError):
            pass


def point_l93(feat):
    """Position du festival en Lambert-93 (mètres)."""
    transfo = QgsCoordinateTransform(festivals.crs(), crs_l93, QgsProject.instance())
    return transfo.transform(feat.geometry().centroid().asPoint())


def article_festival(feat):
    """Résumé de l'article Wikipédia du festival (ou None)."""
    try:
        return trouver_article(val(feat, 'nom'), val(feat, 'commune'), indice_wiki.get(val(feat, 'id')))
    except Exception as ex:
        print(f"  Wikipédia indisponible pour {val(feat, 'nom')} :", ex)
        return None


RAYON_MAX_KM = 25        # un emplacement à plus de 25 km du centre de sa commune est jugé faux
_CACHE_COMMUNES = {}


def distance_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau entre deux points (formule de haversine)."""
    import math
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def reference_commune(feat):
    """Centre officiel de la commune du festival (geo.api.gouv.fr) : (lat, lon, nom, code INSEE).
    Vérifie que le code INSEE du ministère correspond bien au nom de la commune ;
    sinon cherche la commune par son nom dans son département."""
    id_f = val(feat, 'id')
    if id_f in _CACHE_COMMUNES:
        return _CACHE_COMMUNES[id_f]
    insee, nom_c = val(feat, 'insee').zfill(5), val(feat, 'commune')
    ref = None
    try:
        d = get_json(f'https://geo.api.gouv.fr/communes/{insee}', {'fields': 'nom,centre'}, essais=3)
        if not nom_c or normaliser(d['nom']).replace(' ', '') == normaliser(nom_c).replace(' ', ''):
            ref = (d['centre']['coordinates'][1], d['centre']['coordinates'][0], d['nom'], insee)
    except Exception:
        pass
    if ref is None and nom_c:          # code INSEE faux : recherche par le nom
        try:
            code_dep = {normaliser(n): c for c, n in noms_depts.items()}.get(
                normaliser(val(feat, 'departement')), '')
            params = {'nom': nom_c, 'fields': 'nom,centre,code,codeDepartement', 'boost': 'population', 'limit': 10}
            res = get_json('https://geo.api.gouv.fr/communes', params, essais=3)
            res = [r for r in res if not code_dep or r.get('codeDepartement') == code_dep] or res
            if res:
                r = res[0]
                ref = (r['centre']['coordinates'][1], r['centre']['coordinates'][0], r['nom'], r['code'])
                print(f"  code INSEE corrigé : {insee} -> {r['code']} ({r['nom']})")
        except Exception as ex:
            print('  commune introuvable sur geo.api :', ex)
    _CACHE_COMMUNES[id_f] = ref
    return ref


def insee_fiable(feat):
    """Code INSEE vérifié (voir reference_commune), sinon celui du ministère."""
    ref = reference_commune(feat)
    return ref[3] if ref else val(feat, 'insee')


def geocoder(texte):
    """Coordonnées (lat, lon) d'un lieu écrit en toutes lettres :
    OpenStreetMap (Nominatim), sinon la Base Adresse Nationale."""
    try:
        res = get_json('https://nominatim.openstreetmap.org/search',
                       {'q': texte, 'format': 'json', 'limit': 1, 'countrycodes': 'fr'}, essais=2)
        if res:
            return float(res[0]['lat']), float(res[0]['lon'])
    except Exception:
        pass
    try:
        res = get_json('https://api-adresse.data.gouv.fr/search/', {'q': texte, 'limit': 1}, essais=2)
        if res.get('features'):
            lon, lat = res['features'][0]['geometry']['coordinates']
            return lat, lon
    except Exception:
        pass
    return None


def attributs_festival(nom, lat, lon, lieu=''):
    """Attributs d'un festival ajouté à la main (mêmes champs que la base du ministère)."""
    communes = get_json('https://geo.api.gouv.fr/communes',
                        {'lat': lat, 'lon': lon, 'fields': 'nom,code,codeDepartement'}, essais=3)
    if not communes:
        print(f'    « {nom} » : emplacement hors de France')
        return None
    c = communes[0]
    return {'id': 'AJ_' + slug(nom), 'nom': nom, 'commune': c['nom'], 'insee': c['code'],
            'departement': noms_depts.get(c['codeDepartement'], ''), 'discipline': 'Musique',
            'adresse': lieu, 'code_dep': c['codeDepartement'], 'lat': lat, 'lon': lon,
            'creation': '', 'periode': '', 'envergure': '', 'site': '', 'genre_min': ''}


def festival_hors_base(cible):
    """Festival absent de la base du ministère :
      1) lieu donné à la main dans FESTIVALS_AJOUTES -> géolocalisé ;
      2) sinon article Wikipédia + emplacement Wikidata.
    La commune est retrouvée avec geo.api.gouv.fr.
    Renvoie un dictionnaire d'attributs (mêmes champs que la base) ou None."""
    for nom_aj, lieu in FESTIVALS_AJOUTES.items():
        if normaliser(nom_aj).strip() == normaliser(cible).strip():
            coords = geocoder(lieu)
            if not coords:
                print(f'    lieu « {lieu} » introuvable sur OpenStreetMap / BAN')
                return None
            return attributs_festival(cible, coords[0], coords[1], lieu.split(',')[0].strip())
    try:
        resume = trouver_article(cible, 'festival', cible)
    except Exception as ex:
        print('    Wikipédia indisponible :', ex)
        return None
    if not resume or 'festival' not in normaliser(resume.get('extract', '')) \
            or not resume.get('wikibase_item'):
        return None
    qid = resume['wikibase_item']
    candidats = candidats_wikidata(qid)
    if not candidats:
        print(f'    « {resume["title"]} » trouvé, mais sans coordonnées sur Wikidata')
        return None
    lat, lon, nom_lieu = candidats[0]
    communes = get_json('https://geo.api.gouv.fr/communes',
                        {'lat': lat, 'lon': lon, 'fields': 'nom,code,codeDepartement'}, essais=3)
    if not communes:
        print(f'    « {resume["title"]} » : emplacement hors de France')
        return None
    c = communes[0]
    return {'id': f'WD_{qid}', 'nom': resume['title'], 'commune': c['nom'], 'insee': c['code'],
            'departement': noms_depts.get(c['codeDepartement'], ''), 'discipline': 'Musique',
            'adresse': nom_lieu, 'code_dep': c['codeDepartement'], 'lat': lat, 'lon': lon,
            'creation': '', 'periode': '', 'envergure': '', 'site': '', 'genre_min': ''}


def emplacement_corrige(feat, resume):
    """Choisit le meilleur emplacement du festival, dans cet ordre :
      1) LIEUX_CORRIGES (correction à la main)
      2) Wikidata : le lieu du festival, puis ses coordonnées
      3) le point du ministère
      4) le centre de la commune
    Garde-fou : un point n'est accepté que s'il est à moins de RAYON_MAX_KM du centre
    officiel de la commune (évite « France » sur Wikidata ou une erreur de géocodage).
    Renvoie (lat, lon, nom du lieu, explication) si le point doit bouger, sinon None."""
    nom_f = val(feat, 'nom')
    for cle, valeur in LIEUX_CORRIGES.items():
        if mots(cle) - {'les', 'la', 'le', 'de', 'du', 'des'} <= mots(nom_f):
            return valeur[0], valeur[1], valeur[2], 'correction manuelle'

    ref = reference_commune(feat)

    def ecart(lat, lon):
        return distance_km(lat, lon, ref[0], ref[1]) if ref else 0

    pt = feat.geometry().asPoint()                 # point du ministère (lon, lat)
    point_ok = ecart(pt.y(), pt.x()) <= RAYON_MAX_KM
    if not point_ok:
        print(f'  ⚠ point du ministère à {ecart(pt.y(), pt.x()):.0f} km de {ref[2]} : faux')

    if CHERCHER_LIEU_WIKIDATA and (not val(feat, 'adresse') or not point_ok) \
            and resume and resume.get('wikibase_item'):
        try:
            for lat, lon, nom_lieu in candidats_wikidata(resume['wikibase_item']):
                if ecart(lat, lon) <= RAYON_MAX_KM:
                    return lat, lon, nom_lieu, f'Wikidata ({nom_lieu or "coordonnées du festival"})'
                print(f'  ✗ emplacement Wikidata « {nom_lieu or "festival"} » ignoré : '
                      f'à {ecart(lat, lon):.0f} km de la commune')
        except Exception as ex:
            print(f'  lieu Wikidata indisponible pour {nom_f} :', ex)

    if point_ok:
        return None                                  # le point du ministère est bon
    if ref:
        return ref[0], ref[1], '', f'centre de {ref[2]}'
    return None


NAVIGATEUR = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                             '(KHTML, like Gecko) Chrome/124.0 Safari/537.36'}


class _ChercheurLogo(HTMLParser):
    """Lit la page d'accueil d'un site et repère les images qui ressemblent à un logo :
    une balise <img> dont le nom, le texte alternatif ou la classe contient « logo »,
    ou une image placée dans un bloc « logo » ; plus l'icône « apple-touch-icon »."""
    def __init__(self):
        super().__init__()
        self.logos, self.icones, self.attente = [], [], 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        texte = ' '.join(a.get(k, '') for k in ('src', 'data-src', 'alt', 'class', 'id', 'title')).lower()
        if tag == 'img':
            src = a.get('src') or a.get('data-src') or ''
            if src and not src.startswith('data:') and ('logo' in texte or self.attente > 0):
                self.logos.append(src)
                self.attente = 0           # une seule image par bloc « logo »
                return
        elif tag == 'link' and 'apple-touch-icon' in a.get('rel', '').lower() and a.get('href'):
            self.icones.append(a['href'])
        elif 'logo' in (a.get('class', '') + ' ' + a.get('id', '')).lower():
            self.attente = 4               # les 4 balises suivantes sont « dans » le bloc logo
            return
        self.attente = max(0, self.attente - 1)


def enregistrer_image(contenu, type_mime, dest_sans_ext, taille_min=40):
    """Enregistre une image téléchargée (SVG gardé tel quel, le reste converti en PNG).
    Refuse les images trop petites (pictos, pixels de suivi)."""
    if 'svg' in type_mime:
        chemin = Path(str(dest_sans_ext) + '.svg')
        chemin.write_bytes(contenu)
        return str(chemin)
    img = QImage()
    if not img.loadFromData(contenu) or min(img.width(), img.height()) < taille_min:
        return None
    chemin = str(dest_sans_ext) + '.png'
    img.save(chemin)
    return chemin


def logo_depuis_site(site, dest_sans_ext):
    """Logo trouvé sur le site officiel du festival (balise <img> « logo », sinon l'icône)."""
    url = site if site.startswith('http') else 'https://' + site.lstrip('/')
    r = requests.get(url, headers=NAVIGATEUR, timeout=15)
    r.raise_for_status()
    lecteur = _ChercheurLogo()
    lecteur.feed(r.text)
    for src in lecteur.logos[:5] + lecteur.icones[:2]:
        try:
            img = requests.get(urljoin(r.url, src), headers=NAVIGATEUR, timeout=15)
            if img.ok and img.headers.get('Content-Type', '').startswith('image'):
                chemin = enregistrer_image(img.content, img.headers['Content-Type'], dest_sans_ext)
                if chemin:
                    return chemin
        except Exception:
            continue
    return None


def logos_page_wikipedia(titre):
    """Fichiers « logo » utilisés dans l'article Wikipédia (souvent dans l'infobox)."""
    d = get_json('https://fr.wikipedia.org/w/api.php', {
        'action': 'query', 'prop': 'images', 'titles': titre, 'imlimit': 50, 'format': 'json'}, essais=2)
    fichiers = []
    for page in d.get('query', {}).get('pages', {}).values():
        for im in page.get('images', []):
            nom = im['title'].split(':', 1)[-1]
            if 'logo' in normaliser(nom):
                fichiers.append(nom)
    return fichiers


def chercher_logo(feat, resume):
    """Logo du festival, dans cet ordre :
      1) un fichier déposé à la main dans repLogos (ex. « hellfest.png ») ;
      2) Wikidata (propriété « logo ») ;
      3) un fichier « logo » de l'article Wikipédia ;
      4) le site officiel du festival.
    Renvoie (chemin du logo, source) ou (None, '')."""
    id_fest, nom = val(feat, 'id'), val(feat, 'nom')
    dest = repTravail / f'logo_{id_fest}'
    noms_possibles = {slug(nom), slug(indice_wiki.get(id_fest, ''))} - {''}
    for dossier in (repLogos, repExport / 'logo_festival', repExport / 'logos_festivals'):
        if not dossier.is_dir():
            continue
        for fichier in dossier.iterdir():
            if fichier.stem.lower().strip() in noms_possibles \
                    and fichier.suffix.lower() in ('.png', '.jpg', '.jpeg', '.svg'):
                return str(fichier), f'dossier {dossier.name}'
    qid = resume.get('wikibase_item') if resume else None
    site = val(feat, 'site')
    if qid:
        try:
            fichiers = wikidata_fichiers(qid)
            if fichiers.get('logo'):
                return telecharger_commons(fichiers['logo'], dest), 'Wikidata'
            site_wd = declarations(entite_wd(qid), 'P856')
            if site_wd:
                site = site_wd[0][0]
        except Exception as ex:
            print('    logo Wikidata indisponible :', ex)
    if resume:
        try:
            for fichier in logos_page_wikipedia(resume.get('title', '')):
                try:
                    return telecharger_commons(fichier, dest), 'Wikipédia'
                except Exception:
                    continue
        except Exception as ex:
            print('    logos Wikipédia indisponibles :', ex)
    if site:
        try:
            chemin = logo_depuis_site(site, dest)
            if chemin:
                return chemin, f'site officiel ({site})'
        except Exception as ex:
            print(f'    site {site} inaccessible :', ex.__class__.__name__)
    return None, ''


def photo_et_logo(feat, resume, commune=''):
    """Télécharge la photo et le logo du festival.
    Photo : 1) image en tête de la page Wikipédia (sauf si c'est le logo), 2) photo Wikidata,
            3) photo de la commune si PHOTO_COMMUNE_SI_RIEN.
    Renvoie (chemin_photo, credit_photo, chemin_logo)."""
    id_fest, insee = val(feat, 'id'), insee_fiable(feat)
    chemin_photo, credit_photo, chemin_logo = None, '', None
    # Photo déposée à la main dans repPhotos (ex. « printemps-de-bourges.jpg ») : elle passe en premier
    noms_possibles = {slug(val(feat, 'nom')), slug(indice_wiki.get(id_fest, ''))} - {''}
    if repPhotos.is_dir():
        for fichier in repPhotos.iterdir():
            if fichier.stem.lower() in noms_possibles and fichier.suffix.lower() in ('.jpg', '.jpeg', '.png'):
                chemin_photo, credit_photo = str(fichier), PHOTOS_CREDITS.get(fichier.stem.lower(), 'Photo : festival')
                print('  photo : dossier', repPhotos.name, '(' + fichier.name + ')')
    if LOGO_FESTIVAL:
        chemin_logo, source_logo = chercher_logo(feat, resume)
        print(f'  logo : {source_logo}' if chemin_logo else
              f"  logo : aucun (tu peux en déposer un : {repLogos / (slug(val(feat, 'nom')) + '.png')})")
    try:
        if resume and not chemin_photo:
            qid = resume.get('wikibase_item')
            fichiers = wikidata_fichiers(qid) if qid else {}
            url_img = (resume.get('originalimage') or resume.get('thumbnail') or {}).get('source')
            fichier_page = fichier_depuis_url(url_img) if url_img else ''
            if fichier_page and fichier_page != fichiers.get('logo') and 'logo' not in fichier_page.lower():
                try:
                    chemin_photo = telecharger_commons(fichier_page, repTravail / f'photo_{id_fest}')
                except Exception:          # image hébergée sur fr.wikipedia et pas sur Commons
                    r = get_reponse((resume.get('thumbnail') or {}).get('source', url_img), timeout=30)
                    chemin_photo = str(repTravail / f'photo_{id_fest}.jpg')
                    Path(chemin_photo).write_bytes(r.content)
                print(f'  photo : image de la page Wikipédia ({fichier_page})')
            elif fichiers.get('photo'):
                chemin_photo = telecharger_commons(fichiers['photo'], repTravail / f'photo_{id_fest}')
                print(f"  photo : Wikidata ({fichiers['photo']})")
            if chemin_photo:
                credit_photo = 'Photo : Wikimedia Commons'
        if not chemin_photo and PHOTO_COMMUNE_SI_RIEN and insee:
            fichier = image_commune(insee)
            if fichier:
                chemin_photo = telecharger_commons(fichier, repTravail / f'photo_{id_fest}')
                credit_photo = f'{commune or val(feat, "commune")} – Wikimedia Commons'
    except Exception as ex:
        print('  Problème photo / logo :', ex)
    return chemin_photo, credit_photo, chemin_logo


# La fiche complète de chaque festival (sans coupure ni limite de lignes), pour la synthèse.
# On ne la vide pas si 00_outils.py est relu par l'étape suivante.
if 'FICHES_COMPLETES' not in globals():
    FICHES_COMPLETES = {}


def fiche_festival(feat, resume, commune, population, lieu=''):
    """Les lignes de la fiche (intitulé, valeur) : ministère de la Culture + Wikidata."""
    wd = {}
    qid = resume.get('wikibase_item') if resume else None
    if qid:
        try:
            wd = infos_wikidata(qid)
        except Exception as ex:
            print('  infos Wikidata indisponibles :', ex)
    fiche = []
    if commune:
        hab = f' ({int(population):,} hab.)'.replace(',', ' ') if population else ''
        fiche.append(('Commune', commune + hab))
    if lieu:
        fiche.append(('Lieu', lieu))
    # Dates : la dernière édition (Wikidata) si on l'a, sinon la saison du ministère
    if wd.get('edition'):
        fiche.append(('Dernière éd.', wd['edition']))
    else:
        fiche.append(('Saison', saison_lisible(val(feat, 'periode'))))
    fiche += [('Genre', wd.get('genre') or val(feat, 'genre_min')),
              ('Public', wd.get('public', '')),
              ('Création', wd.get('creation') or val(feat, 'creation')),
              ('Envergure', val(feat, 'envergure')),
              ('Organisateur', wd.get('organisateur', '')),
              ('Site', wd.get('site') or val(feat, 'site'))]
    FICHES_COMPLETES[val(feat, 'id')] = [(k, v) for k, v in fiche if v]   # copie complète pour la synthèse
    fiche = [(k, raccourcir(v, 46)) for k, v in fiche if v]      # 1 ligne par info
    for facultatif in ('Organisateur', 'Envergure'):              # 9 lignes max
        if len(fiche) > 9:
            fiche = [(k, v) for k, v in fiche if k != facultatif]
    return fiche


# =============================================================================
# MISE EN PAGE (une page A4 paysage par festival)
# =============================================================================
X_COL, L_COL = 200, 92        # colonne de droite : position et largeur (mm)
H_LOGO = 24                   # hauteur du logo du festival, sous le texte Wikipédia (mm)


def image(layout, chemin, x, y, larg, haut):
    """Une image posée dans un cadre, sans la déformer."""
    pic = QgsLayoutItemPicture(layout)
    pic.setPicturePath(str(chemin))
    pic.setResizeMode(QgsLayoutItemPicture.Zoom)
    pic.setPictureAnchor(QgsLayoutItem.Middle)
    layout.addLayoutItem(pic)
    pic.attemptMove(QgsLayoutPoint(x, y, MM))
    pic.attemptResize(QgsLayoutSize(larg, haut, MM))
    return pic


def nouvelle_page(nom_page):
    """Une page A4 paysage vide dans le gestionnaire de mises en page (remplace l'ancienne)."""
    manager = QgsProject.instance().layoutManager()
    for l in manager.printLayouts():
        if l.name() == nom_page:
            manager.removeLayout(l)
    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName(nom_page)
    manager.addLayout(layout)
    return layout


def figer(carte):
    """La carte garde les couches ET les styles du moment : les étapes suivantes
    peuvent changer les couleurs sans abîmer cette page."""
    carte.setKeepLayerSet(True)
    carte.storeCurrentLayerStyles()
    carte.setKeepLayerStyles(True)


# Texte des sources, en bas de chaque page
SOURCES = ('Sources : Ministère de la Culture - Liste des festivals en France (2022), '
           'IGN ADMIN EXPRESS, BD TOPO, geo.api.gouv.fr, Wikipédia, Wikidata')


def construire_page(feat, d, niveau=8, nom_page=None, couches=None):
    """Construit la page A4 d'un festival.
    niveau = jusqu'où on va (pour montrer la page qui se construit étape par étape) :
      2 carte + légende · 3 en-tête, logos, nord, échelle, pied de page
      4 bloc Wikipédia · 5 photo + logo du festival · 6 et plus : situation + fiche (page complète)
    couches = couches propres à la page (étapes de démo, figées) ; sinon les couches
    partagées festival_unique / festivals / etoile_apercu / dep_select, filtrées ici."""
    id_fest, nom = val(feat, 'id'), val(feat, 'nom')
    code_dep = val(feat, CHAMP_DEP)
    dept_nom = noms_depts.get(code_dep, '')
    region_nom = noms_regions.get(region_du_dept.get(code_dep, ''), '')
    couche_commune, habillage = d.get('couche_commune'), d.get('habillage', [])
    commune = d.get('commune') or val(feat, 'commune')

    if couches:
        etoile, autres, etoile_sit, dep_sit = (couches['etoile'], couches['autres'],
                                               couches['etoile_apercu'], couches['dep_select'])
    else:   # ce festival en étoile, les autres en petits points
        etoile, autres, etoile_sit, dep_sit = festival_unique, festivals, etoile_apercu, dep_select
        filtre = QgsExpression.createFieldEqualityExpression('id', id_fest)
        etoile.setSubsetString(filtre)
        etoile_sit.setSubsetString(filtre)
        autres.setSubsetString(f'{filtre_selection} AND "id" <> {QgsExpression.quotedValue(id_fest)}')
        dep_sit.setSubsetString(QgsExpression.createFieldEqualityExpression(CHAMP_CODE_DEP, code_dep))

    layout = nouvelle_page(nom_page or nom)

    # --- Carte principale -------------------------------------------------------
    carte = QgsLayoutItemMap(layout)
    carte.setRect(20, 20, 20, 20)
    layout.addLayoutItem(carte)
    carte.attemptMove(QgsLayoutPoint(5, 27, MM))
    carte.attemptResize(QgsLayoutSize(190, 163, MM))
    carte.setCrs(crs_l93)
    raster_carte = fond if FOND != 'aucun' else None
    if FOND == 'aucun' and not habillage:
        raster_carte = fond
        print('  habillage indisponible : fond image de secours')
    couches_carte = [etoile] + ([couche_commune] if couche_commune else []) + [departements] \
        + ([etiquettes_fond] if etiquettes_fond else []) + habillage
    if raster_carte:
        couches_carte.append(raster_carte)
    else:
        carte.setBackgroundColor(COULEUR_PAPIER)
    carte.setLayers(couches_carte)
    pt = point_l93(feat)
    carte.zoomToExtent(QgsRectangle(pt.x() - 500, pt.y() - 500, pt.x() + 500, pt.y() + 500))
    carte.setScale(ECHELLE)
    carte.setFrameEnabled(True)
    carte.setFrameStrokeColor(QColor(190, 195, 202))
    carte.setFrameStrokeWidth(QgsLayoutMeasurement(0.3, MM))
    if couches:
        figer(carte)
    else:
        carte.setKeepLayerSet(True)

    # --- Légende en rubriques (bas droit de la carte) -----------------------------
    legende = QgsLayoutItemLegend(layout)
    legende.setTitle('')
    legende.setLinkedMap(carte)
    layout.addLayoutItem(legende)
    legende.setAutoUpdateModel(False)
    racine = legende.model().rootGroup()
    racine.removeAllChildren()
    par_nom = {c.name(): c for c in habillage}
    rubriques = [
        ('FESTIVAL', [etoile, couche_commune]),
        ('TRANSPORTS', [par_nom.get('Gare'), par_nom.get('Voie ferrée'), par_nom.get('Routes principales')]),
        ('EAU ET VÉGÉTATION', [par_nom.get('Eau') or par_nom.get('Mer'), par_nom.get('Végétation')]),
        ('LIMITES', [departements]),
    ]
    # symboles propres à la légende : étoile sans halo, routes plus lisibles
    symboles_legende = {etoile.name(): symbole_etoile(4.2, halo=False),
                        'Routes principales': symbole_legende_route()}
    for titre, liste_couches in rubriques:
        liste_couches = [c for c in liste_couches if c]
        if not liste_couches:
            continue
        rubrique = racine.addGroup(titre)
        for couche in liste_couches:
            noeud = rubrique.addLayer(couche)
            sym_leg = symboles_legende.get(couche.name())
            if sym_leg:
                try:
                    QgsMapLayerLegendUtils.setLegendNodeCustomSymbol(noeud, 0, sym_leg)
                    legende.model().refreshLayerLegend(noeud)
                except Exception:
                    pass
    styler_legende(legende)
    legende.setBackgroundColor(QColor(255, 255, 255, 240))
    legende.setFrameEnabled(True)
    legende.setFrameStrokeColor(QColor(225, 228, 232))
    legende.setFrameStrokeWidth(QgsLayoutMeasurement(0.2, MM))
    legende.setReferencePoint(QgsLayoutItem.LowerRight)
    legende.attemptMove(QgsLayoutPoint(192, 187, MM))
    legende.adjustBoxSize()
    if niveau < 3:
        return layout

    # --- En-tête : titre, sous-titre, logos du master et de CY ------------------
    taille_titre = 20 if len(nom) <= 40 else 16 if len(nom) <= 52 else 13   # titre sur 1 ligne
    ajouter_texte(layout, raccourcir(nom, 66), 5, 3.5, 200, 12, taille=taille_titre, gras=True,
                  couleur=BLEU_NUIT)
    ajouter_texte(layout, f"{commune}, {dept_nom} ({code_dep}), {region_nom}",
                  5, 15.5, 200, 7, taille=11, couleur=QColor(69, 123, 157))
    rectangle(layout, 5, 24.5, 287, 0.25, '#c8cdd3')               # filet sous l'en-tête
    if logo2:
        image(layout, logo2, 235, 6, 40, 13)
    if logo1:
        image(layout, logo1, 278, 4.5, 15, 16)

    # --- Flèche du nord et échelle : une ligne simple, texte en gras, sans fond --
    nord = image(layout, chemin_nord, 181, 29, 11, 14.3)            # proportions du SVG (100 x 130)
    nord.setLinkedMap(carte)

    echelle = QgsLayoutItemScaleBar(layout)
    echelle.setStyle('Line Ticks Up')
    echelle.setLinkedMap(carte)
    echelle.setNumberOfSegments(2)
    echelle.setNumberOfSegmentsLeft(0)
    segment_m = max(100, round(ECHELLE / 50, -2))          # 2 cm sur la page : 1 km au 1/50 000
    if segment_m >= 1000:
        echelle.setUnits(QgsUnitTypes.DistanceKilometers)
        echelle.setUnitsPerSegment(segment_m / 1000)
        echelle.setUnitLabel('km')
    else:
        echelle.setUnits(QgsUnitTypes.DistanceMeters)
        echelle.setUnitsPerSegment(segment_m)
        echelle.setUnitLabel('m')
    echelle.setHeight(1.5)
    echelle.setLabelBarSpace(1)
    try:                                                   # QGIS 3.14+
        echelle.setLineSymbol(QgsLineSymbol.createSimple(
            {'line_color': '#1d3557', 'line_width': '0.4', 'capstyle': 'square'}))
    except AttributeError:
        echelle.setLineColor(BLEU_NUIT)
        echelle.setLineWidth(0.4)
    try:
        echelle.setTextFormat(format_texte(7, gras=True, couleur=BLEU_NUIT)[0])
    except AttributeError:
        pass
    echelle.setBackgroundEnabled(False)
    echelle.setFrameEnabled(False)
    layout.addLayoutItem(echelle)
    echelle.attemptMove(QgsLayoutPoint(8, 179, MM))
    echelle.update()

    # --- Pied de page --------------------------------------------------------------
    rectangle(layout, 5, 193, 287, 0.25, '#c8cdd3')
    ajouter_texte(layout, SOURCES, 5, 195, 200, 4, taille=6, couleur=QColor(110, 110, 110))
    ajouter_texte(layout, '© DOSSET François - M2 GAEUR 2026',
                  205, 195, 87, 4, taille=6, align=Qt.AlignRight, couleur=QColor(110, 110, 110))
    if niveau < 4:
        return layout

    # --- Bloc Wikipédia (et logo du festival dessous, à partir du niveau 5) --------
    logo = d.get('logo') if niveau >= 5 else None
    resume = d.get('resume')
    if resume:
        titre_section(layout, 'Wikipédia', X_COL, 133, L_COL)
        ajouter_texte(layout, f"Article « {raccourcir(d.get('titre_wiki') or resume.get('title', ''), 55)} »",
                      X_COL, 139, L_COL, 4, taille=6.5, italique=True, couleur=QColor(110, 110, 110))
        texte = couper(resume['extract'], 300) if logo else (d.get('texte_wiki') or couper(resume['extract']))
        ajouter_texte(layout, texte, X_COL, 144, L_COL, 46 - (H_LOGO + 3 if logo else 0), taille=7.5)
    else:
        ajouter_texte(layout, "Pas d'article Wikipédia trouvé pour ce festival.",
                      X_COL, 133, L_COL, 6, taille=7.5, italique=True, couleur=QColor(110, 110, 110))
    if niveau < 5:
        return layout

    # --- Photo du festival et logo -------------------------------------------------
    if d.get('photo'):
        # Le cadre prend les proportions de la photo : plus de bande vide sous l'image
        img = QImage(d['photo'])
        larg, haut = 58, 40                                   # cadre maximum (mm)
        if not img.isNull() and img.width() > 0:
            ratio = img.height() / img.width()
            if larg * ratio <= haut:
                haut = larg * ratio                           # photo en largeur
            else:
                larg = haut / ratio                           # photo en hauteur
        photo = QgsLayoutItemPicture(layout)
        photo.setPicturePath(d['photo'])
        photo.setResizeMode(QgsLayoutItemPicture.Zoom)
        layout.addLayoutItem(photo)
        photo.attemptMove(QgsLayoutPoint(8, 30, MM))
        photo.attemptResize(QgsLayoutSize(larg, haut, MM))
        photo.setFrameEnabled(True)
        photo.setFrameStrokeColor(QColor('white'))
        ajouter_texte(layout, d.get('credit_photo', ''), 8, 30 + haut, larg, 3.5,
                      taille=5.5, italique=True, fond=True)
    if logo:
        image(layout, logo, X_COL, 190 - H_LOGO, L_COL, H_LOGO)     # centré, sans fond
    if niveau < 6:
        return layout

    # --- Situation en France et fiche festival -------------------------------------
    titre_section(layout, 'Situation', X_COL, 28, L_COL)
    apercu = QgsLayoutItemMap(layout)
    apercu.setRect(20, 20, 20, 20)
    layout.addLayoutItem(apercu)
    apercu.attemptMove(QgsLayoutPoint(X_COL, 32, MM))
    apercu.attemptResize(QgsLayoutSize(L_COL, 52, MM))
    apercu.setCrs(crs_l93)
    apercu.setLayers([etoile_sit, autres, dep_sit, dep_fond])
    apercu.zoomToExtent(EMPRISE_FRANCE)
    apercu.setFrameEnabled(False)
    apercu.setBackgroundEnabled(False)
    if couches:
        figer(apercu)
    else:
        apercu.setKeepLayerSet(True)
    nb_autres = len(liste) - 1
    autres_txt = f'   ●  les {nb_autres} autres festivals de la sélection' if nb_autres > 0 else ''
    ajouter_texte(layout, f'★ ce festival{autres_txt}', X_COL, 84.5, L_COL, 4, taille=6,
                  couleur=QColor(110, 110, 110))

    fiche = d.get('fiche', [])
    titre_section(layout, 'Fiche festival', X_COL, 91, L_COL)
    ajouter_texte(layout, '\n'.join(k for k, _ in fiche), X_COL, 97, 23, 34,
                  taille=7.5, gras=True, couleur=QColor(90, 90, 90))
    ajouter_texte(layout, '\n'.join(v for _, v in fiche), X_COL + 23, 97, L_COL - 23, 34, taille=7.5)
    return layout


def exporter_pdf(layout, chemin_pdf):
    res = QgsLayoutExporter(layout).exportToPdf(str(chemin_pdf), QgsLayoutExporter.PdfExportSettings())
    return res == QgsLayoutExporter.Success

def exporter_synthese(liste, donnees, pdfs):
    """Export de synthèse : une ligne par festival, en GeoPackage et en CSV,
    avec toutes les informations de la page PDF (fiche complète, Wikipédia, photo, logo)."""
    synthese = QgsVectorLayer("Point?crs=EPSG:4326"
                              "&field=nom:string&field=commune:string&field=insee:string"
                              "&field=population:integer&field=code_dep:string"
                              "&field=departement:string&field=region:string"
                              "&field=lieu:string&field=derniere_edition:string&field=saison:string"
                              "&field=genre:string&field=public:string&field=creation:string"
                              "&field=envergure:string&field=organisateur:string&field=site:string"
                              "&field=wikipedia_titre:string&field=wikipedia_url:string"
                              "&field=wikipedia_resume:string&field=wikidata:string"
                              "&field=photo:string&field=credit_photo:string&field=logo:string"
                              "&field=pdf:string&field=lon:double&field=lat:double",
                              "Synthèse des festivals", "memory")
    liste_lignes = []
    for feat in liste:
        feat = festivals.getFeature(feat.id())          # relu : position corrigée
        id_fest = val(feat, 'id')
        d = donnees.get(id_fest, {})
        resume = d.get('resume') or {}
        # la fiche complète (sans coupure), sinon celle de la page
        fiche = dict(FICHES_COMPLETES.get(id_fest) or d.get('fiche', []))
        page_wiki = resume.get('content_urls', {}).get('desktop', {}).get('page', '')
        population = int(d['population']) if d.get('population') else None
        pt = feat.geometry().asPoint()
        ligne = QgsFeature(synthese.fields())
        ligne.setGeometry(QgsGeometry.fromPointXY(pt))
        ligne.setAttributes([
            val(feat, 'nom'), d.get('commune') or val(feat, 'commune'), d.get('insee') or '',
            population, val(feat, CHAMP_DEP), val(feat, 'nom_dep'), val(feat, 'nom_region'),
            d.get('lieu', ''), fiche.get('Dernière éd.', ''), saison_lisible(val(feat, 'periode')),
            fiche.get('Genre', ''), fiche.get('Public', ''), fiche.get('Création', ''),
            fiche.get('Envergure', ''), fiche.get('Organisateur', ''), fiche.get('Site', ''),
            resume.get('title', ''), page_wiki, resume.get('extract', ''), resume.get('wikibase_item', ''),
            d.get('photo') or '', d.get('credit_photo', ''), d.get('logo') or '',
            str(pdfs.get(id_fest, '')), round(pt.x(), 5), round(pt.y(), 5)])
        liste_lignes.append(ligne)
    synthese.dataProvider().addFeatures(liste_lignes)

    # Écriture des deux fichiers dans le dossier d'export
    gpkg_path = str(repExport) + '/festivals_synthese.gpkg'
    csv_path = str(repExport) + '/festivals_synthese.csv'
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    QgsVectorFileWriter.writeAsVectorFormatV3(synthese, gpkg_path,
                                              QgsProject.instance().transformContext(), options)
    options.driverName = "CSV"
    options.layerOptions = ["SEPARATOR=SEMICOLON"]       # point-virgule : s'ouvre bien dans Excel
    QgsVectorFileWriter.writeAsVectorFormatV3(synthese, csv_path,
                                              QgsProject.instance().transformContext(), options)
    print("Synthèse :", synthese.featureCount(), "festivals ->", gpkg_path, "et", csv_path)
    return synthese



# =============================================================================
# AIDES POUR LA VERSION EN ÉTAPES
# (chaque étape laisse une page « Étape N - … » dans Projet > Mises en page,
#  et une image PNG dans le dossier _etapes : la page se construit petit à petit)
# =============================================================================
def besoin(*noms, etape):
    """Arrête l'étape avec un message clair si une étape précédente n'a pas été lancée."""
    manquants = [n for n in noms if n not in globals()]
    if manquants:
        raise Exception(f"Lance d'abord {etape} (il manque : {', '.join(manquants)}).")


def festival_demo():
    """Le festival FESTIVAL_DEMO dans la sélection (sinon le premier de la liste)."""
    besoin('liste', 'indice_wiki', etape="l'étape 01")
    for f in liste:
        if normaliser(indice_wiki.get(val(f, 'id'), '')) == normaliser(FESTIVAL_DEMO):
            return festivals.getFeature(f.id())          # relu : position à jour
    for f in liste:
        if mots(FESTIVAL_DEMO) <= mots(val(f, 'nom')):
            return festivals.getFeature(f.id())
    print(f"« {FESTIVAL_DEMO} » n'est pas dans la sélection : démo sur {val(liste[0], 'nom')}")
    return festivals.getFeature(liste[0].id())


def afficher_fiche(fiche):
    for k, v in fiche:
        print(f'  {k:<13} {v}')


def copie_figee(couche, nom=None, filtre=None):
    """Copie d'une couche pour une page d'étape : son filtre ne bougera plus,
    même quand les étapes suivantes filtrent la couche d'origine."""
    copie = couche.clone()
    if nom:
        copie.setName(nom)
    if filtre is not None:
        copie.setSubsetString(filtre)
    QgsProject.instance().addMapLayer(copie, False)          # hors du panneau des couches
    copies_etapes.append(copie)
    return copie


def couches_de_demo(feat):
    """Les couches « festival » des pages d'étape, figées sur le festival de démo."""
    id_f = QgsExpression.quotedValue(val(feat, 'id'))
    return {'etoile': copie_figee(festival_unique, filtre=f'"id" = {id_f}'),
            'etoile_apercu': copie_figee(etoile_apercu, filtre=f'"id" = {id_f}'),
            'autres': copie_figee(festivals, filtre=f'{filtre_selection} AND "id" <> {id_f}'),
            'dep_select': copie_figee(dep_select, filtre=QgsExpression.createFieldEqualityExpression(
                CHAMP_CODE_DEP, val(feat, CHAMP_DEP)))}


def page_france(nom_page, couches, titre, sous_titre, legende=()):
    """Une page « vue d'ensemble » : la France entière avec les couches données (figées)."""
    layout = nouvelle_page(nom_page)
    carte = QgsLayoutItemMap(layout)
    carte.setRect(20, 20, 20, 20)
    layout.addLayoutItem(carte)
    carte.attemptMove(QgsLayoutPoint(5, 27, MM))
    carte.attemptResize(QgsLayoutSize(287, 162, MM))
    carte.setCrs(crs_l93)
    carte.setLayers(couches)
    carte.zoomToExtent(EMPRISE_FRANCE)
    carte.setFrameEnabled(True)
    carte.setFrameStrokeColor(QColor(190, 195, 202))
    figer(carte)
    ajouter_texte(layout, titre, 5, 3.5, 287, 12, taille=20, gras=True, couleur=BLEU_NUIT)
    ajouter_texte(layout, sous_titre, 5, 15.5, 287, 7, taille=11, couleur=QColor(69, 123, 157))
    rectangle(layout, 5, 24.5, 287, 0.25, '#c8cdd3')
    # pied de page : légende à gauche, sources en dessous
    # legende = liste de (couleur du point, texte)
    x = 5
    for couleur, texte in legende:
        ajouter_texte(layout, '●', x, 191, 5, 5, taille=11, couleur=QColor(couleur))
        ajouter_texte(layout, texte, x + 5, 191.8, 90, 4, taille=7.5, couleur=BLEU_NUIT)
        x = x + 95
    rectangle(layout, 5, 196.5, 287, 0.25, '#c8cdd3')
    ajouter_texte(layout, SOURCES, 5, 198, 200, 4, taille=6, couleur=QColor(110, 110, 110))
    ajouter_texte(layout, '© DOSSET François - M2 GAEUR 2026',
                  205, 198, 87, 4, taille=6, align=Qt.AlignRight, couleur=QColor(110, 110, 110))
    return layout


def exporter_etape(layout, numero):
    """Enregistre la page d'étape en image PNG dans repEtapes."""
    repEtapes.mkdir(parents=True, exist_ok=True)
    chemin = repEtapes / f'etape_{numero}_{slug(layout.name().split(" - ", 1)[-1])}.png'
    reglages = QgsLayoutExporter.ImageExportSettings()
    reglages.dpi = 150
    res = QgsLayoutExporter(layout).exportToImage(str(chemin), reglages)
    print(f'Page « {layout.name()} » : Projet > Mises en page'
          + (f'\n  image : {chemin}' if res == QgsLayoutExporter.Success else f'  (export PNG en erreur : {res})'))
    return chemin


copies_etapes = globals().get('copies_etapes', [])    # copies figées créées par les pages d'étape
repEtapes = repExport / '_etapes'                      # images PNG des pages d'étape
