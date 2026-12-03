# Bug raconte — Horaires : statuts_journee vide (Issue #6)

*Contexte : developpement de la gestion des horaires (M1 creation, M2 modification, M3 consultation).*

## Symptome
Tous les `POST` de creation/modification d'horaire retournaient **422** (Unprocessable Entity) au lieu de la redirection **303** attendue. Aucun horaire ne pouvait etre enregistre via l'interface gerant.

## Cause
La table de reference `statuts_journee` etait **vide** (0 ligne). Le formulaire ne proposait aucune option « Statut », donc `id_statut` etait `None` ; le `POST` echouait sur le champ requis avant d'atteindre la logique metier (FastAPI rejette le `Form` manquant en 422).

**Cause profonde** : la base de donnees elle-meme est en encodage `SQL_ASCII` (`LANG=C` sur le serveur). Aucune chaine accentuee (ex. « Planifie ») ne pouvait etre stockee, ce qui a bloque le seed de reference et masquait le probleme sous l'erreur 422.

## Diagnostic
Validation E2E automatisee (script `tests/e2e_horaires.py`) :
login gerant -> GET formulaire -> `statut_id = None` -> `POST` -> 422.
Les gardes 403 (role) / 404 (id inexistant) / 422 (CSRF absent) / 409 (doublon) / 400 (heures invalides) etaient correctes ; seul le chemin nominal etait bloque par l'absence de donnees de reference.

## Correction
1. **Donnees de reference** : ajout d'un mecanisme de seed officiel (`seed_statuts.py`, idempotent, suivant la convention `seed_user.py`) qui insere Planifie, Conge, Maladie, Formation, Absence.
2. **Encodage a la source** : `app/database.py` definit `client_encoding="utf8"` sur le moteur SQLAlchemy, permettant le stockage des accents (correctif non destructif, valable pour tout le projet).

## Resultat
Creation, modification et consultation des horaires validees en E2E (redirection 303, persistance verifiee en base). `statuts_journee` = 5 lignes (donnees de reference conservees).
