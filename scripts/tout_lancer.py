"""
TOUT LANCER - enchaîne les étapes 01 à 08 d'un coup
====================================================
Lance les 8 étapes à la suite, dans le même ordre que si on les lançait une par une.
"""
from pathlib import Path
if 'DOSSIER_SCRIPTS' not in globals():
    DOSSIER_SCRIPTS = Path.home() / 'Documents' / 'scripts_festivals'   # dossier des fichiers 00 à 08

ETAPES = ['01_api.py', '02_couleurs.py', '03_logos.py', '04_wikipedia.py',
          '05_photo.py', '06_infos.py', '07_automatisation.py', '08_mise_en_page.py']

OUVRIR_PENDANT = False      # pas d'explorateur qui s'ouvre à chaque étape
for etape in ETAPES:
    print(f'\n{"=" * 70}\n{etape}\n{"=" * 70}')
    code = (DOSSIER_SCRIPTS / etape).read_text(encoding='utf-8')
    if etape != '08_mise_en_page.py':
        code = code.replace("exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))",
                            "exec((DOSSIER_SCRIPTS / '00_outils.py').read_text(encoding='utf-8'))\n"
                            "OUVRIR_DOSSIERS = OUVRIR_PENDANT")
    exec(code)
