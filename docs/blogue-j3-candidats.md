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
