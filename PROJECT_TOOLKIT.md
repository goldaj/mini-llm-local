# Vérifier la syntaxe du JavaScript intégré à la PWA

Base de comparaison sur `main` au commit `c413697e95ffb0f8c19b328c7cbc48b7feb1d958`. Le 26 décembre 2026, capacité `mobile-pwa-embedded-js-qa` vérifiée sur Agent Toolkit 0.11.3 au commit `e5041c177f31f4f46d03eabd664e2c9ba9bf826f`. Contrôle local facultatif avec Git et un clone privé autorisé. Aucun accès privé requis dans la CI publique.

## Reproduire depuis la racine

```powershell
$env:AGENT_TOOLKIT_DIR = 'D:\chemin\agent-toolkit'
python -B tests/check_mobile_js_syntax.py
python -B -m unittest discover -s tests -p test_mobile_frontend.py -q
node --check mobile/conversation_backup.js
node tests/test_mobile_backup.cjs
python -B tools/check_toolkit.py
```

Python 3.11.1 et Node 24.22.3. La version centrale 0.11.2 comptait la fermeture du script de sauvegarde externe. La révision retenue distingue correctement les deux scripts. Les deux vérificateurs acceptent la page actuelle et une page neutre. Ils rejettent quatre défauts de syntaxe ou de structure. Le profil refuse aussi une fermeture absente, que le témoin accepte sur cet exemple. Conserver les tests séparés de conversation_backup.js. Aucun accès aux conversations ou au serveur. Pas de recette mobile ou du client Windows.

## Maintenance

Le profil reste dans ce dépôt. Aucun changement de l’outil générique. Conserver les deux commandes, vérifier le catalogue, les tests et les écarts avant un changement de SHA. Aucune synchronisation automatique. La réversion de la PR retire uniquement le contrôle optionnel et sa documentation.
