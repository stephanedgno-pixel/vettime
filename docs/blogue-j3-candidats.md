# Blogue J3 — Candidats d'histoires (« bug raconte »)

Liste des bugs / decisions interessants a documenter dans le blogue technique du Jalon 3.
Chaque entree pointe vers son document detaille dans `docs/`.

## Candidat 1 — Horaires : statuts_journee vide (Issue #6)
- **Type** : bug de donnees de reference, masque par un encodage SQL_ASCII
- **Symptome** : tous les POST horaires retournaient 422 (au lieu de 303)
- **Cause** : table `statuts_journee` vide + DB en encodage SQL_ASCII (impossible de seed les accents)
- **Correction** : seed officiel `seed_statuts.py` + `client_encoding="utf8"` dans `app/database.py`
- **Lien detail** : `docs/bug-horaires-statuts-journee.md`
- **Pourquoi c'est un bon « bug raconte »** : illustre l'importance de la validation E2E de bout en bout, et comment un gap de donnees de reference se cache derriere une erreur 422 apparemment anodine (la vraie cause etait l'encodage de la base).

## Candidat 2 — Validation E2E poincons : faux positifs du harnais (Issue #7 / M1)
- **Type** : artifact de harnais de test (urllib en HTTP), NON un bug applicatif
- **Symptome** : tous les codes HTTP revenaient 200 ; impossible de distinguer succes / redirection / erreur
- **Fausse hypothese** : la fonctionnalite semble fonctionner (vert = bon)
- **Cause 1** : `urllib` suit automatiquement les redirections → 303 vers `/login` se resout en 200 final → masque tous les 3xx/4xx
- **Correction 1** : handler `NoRedirect` pour capturer les vrais codes HTTP
- **Nouveau symptome** : 403 « Jeton CSRF invalide » alors que le formulaire etait correct
- **Cause 2** : cookie de session pose avec le flag `Secure` (Starlette SessionMiddleware) ; en `http://` local, `http.cookiejar` refuse de le renvoyer → le POST perd la session → nouvelle session sans `csrf_token` → 403. (Acces reel en HTTPS, donc artifact de harnais uniquement.)
- **Correction 2** : injection manuelle du cookie `session` via l'en-tete `Cookie` du harnais
- **Cause 3 (nuance)** : avec `NoRedirect`, le 303 devient `HTTPError(303)` ; `login()` le capturait dans le `except` et jetait le cookie (`return e.code, None`) → `get_session` devait lire `e.headers`
- **Correction 3** : `get_session` refactorise pour lire les en-tetes de `HTTPResponse` ET `HTTPError`
- **Resultat** : flux complet teste — login 303 → consultation 200 → correction 303 ; persistance BD verifiee (poincon 29 : entree/08:00 -> sortie/17:00) ; gardes 403/404/404/422/400/400 validees ; nettoyage des donnees de test (0 restant)
- **Preuve** : `tests/verify_poincons_e2e.py` + `tests/cleanup_poincons_test.py`
- **Pourquoi c'est un bon « bug raconte »** : montre qu'un 200 n'est pas une preuve, que tester en HTTP simple une app configuree pour HTTPS revele des artifacts de harnais (et non des bugs applicatifs), et que corriger une cause en expose une autre (redirections -> cookie Secure -> 303 mangeant le cookie).
