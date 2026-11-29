# Mon IA — Mobile/PWA v1

Nouveautés :
- PWA installable sur Android ;
- historique multi-conversations ;
- renommage / suppression ;
- bouton Arrêter ;
- état serveur (IA, OpenClaw, RAM, swap, CPU, uptime) ;
- Markdown léger ;
- migration de l'historique v0.x ;
- accès toujours privé via Tailscale Serve.

## Installation / mise à jour

Depuis le dépôt cloné ou le dossier mobile extrait sur le serveur, avec le compte non root qui doit exécuter le service :

```bash
cd mobile  # si tu es à la racine du dépôt
bash install.sh
curl http://127.0.0.1:8090/api/status
```

Le script installe depuis son propre dossier, génère l'unité systemd à partir de
`mobile-ai.service` avec le compte courant et le chemin réel, et conserve les
drop-ins existants dans `/etc/systemd/system/mobile-ai.service.d/`. Les chemins
doivent être absolus et ne contenir que lettres ASCII, chiffres, points,
tirets, soulignés et barres obliques. Le service reste sur loopback, port 8090.

### Configuration du moteur et de l'agent

Variables d'environnement lues au démarrage (valeurs compatibles avec le
déploiement historique) :

| Variable | Défaut |
|---|---|
| `MINI_LLM_BASE_URL` | `http://127.0.0.1:8080` (sans suffixe /v1) |
| `MINI_LLM_MODEL` | `lfm-thinking` (identifiant renvoyé par /v1/models) |
| `MINI_LLM_OPENCLAW_BIN` | `openclaw` dans PATH, sinon ~/.npm-global/bin/openclaw |
| `MINI_LLM_OPENCLAW_AGENT` | `main` |

Sous systemd, définir ces variables dans le fichier local
`/etc/default/mobile-ai` (facultatif, non versionné), puis redémarrer
`sudo systemctl restart mobile-ai.service`. Le modèle doit correspondre à
l'identifiant annoncé par llama.cpp (utiliser son option d'alias si nécessaire).
Aucune adresse privée, clé ou donnée personnelle ne doit être committée.

`/api/status` vérifie maintenant le JSON de `GET /health`, le modèle déclaré par
`GET /v1/models` et la réponse RPC de `openclaw health --json` avec délais et
sorties bornés. Un port ouvert, une page HTML ou une réponse de démarrage ne
suffisent pas. Ce sont des contrôles de disponibilité sans génération :
ils ne prouvent pas qu'une requête d'inférence complète réussira. Le test
de génération et le contrôle du service réel restent à faire après installation.

Le flux du mode Rapide filtre les blocs de réflexion de façon incrémentale,
même si leurs balises traversent plusieurs fragments. Le navigateur conserve
le texte visible et finalise son décodeur UTF-8.

Android : avec Tailscale actif, ouvre :

`https://YOUR-TAILSCALE-HOST.ts.net/`

Puis Chrome → menu ⋮ → Installer l'application / Ajouter à l'écran d'accueil.

Ne pas ouvrir le port 8090 dans UFW.

## Résilience du mode Agent (branche de revue)

Les deux flux de sortie OpenClaw sont désormais drainés simultanément,
sans attendre sa fin : cela évite un blocage du processus lorsque ses logs
dépassent le tampon système. La taille totale de chaque flux est bornée à
2 Mio, avec arrêt du groupe de processus Linux en cas de déconnexion,
annulation, dépassement du délai ou du quota. Au plus 2 processus Agent
peuvent tourner en même temps.

Les entrées de conversation sont bornées ; les messages d'erreur HTTP
n'exposent plus stderr/stdout OpenClaw ni les détails du backend de chat.
Le déploiement nécessite une validation des permissions de l'utilisateur
`ubuntu`, du service systemd et de l'accès privé Tailscale.

## Export / Import hors ligne (branche du 29 octobre 2026)

Le tiroir de conversations contient deux nouveaux boutons : **Exporter JSON** enregistre un fichier local, **Importer JSON** ajoute les conversations validées sans effacer les autres. Limite de 5 Mo par fichier, 200 conversations au total. Les messages en clair peuvent être personnels : conserver le fichier dans un endroit sûr. Aucun upload au service ni synchronisation réseau. Les identifiants d'Agent/OpenClaw ne sont pas réutilisés à la restauration : l'historique reste visible, la mémoire côté serveur n'est pas transférée.

Modules : `conversation_backup.js` et `app.py` ; tests hors ligne `node tests/test_mobile_backup.cjs`, `python -m unittest discover -s tests -v`. Guide de reprise : [docs/MOBILE_HISTORY_BACKUP.md](../docs/MOBILE_HISTORY_BACKUP.md). Pour une vraie PWA, vérifier le téléchargement et l'import avec des données factices dans un environnement Tailscale protégé.
