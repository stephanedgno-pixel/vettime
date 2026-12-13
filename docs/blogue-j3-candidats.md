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


## Candidat 3 — « Migration des banques de vacances : sécuriser les données avant de modifier le schéma »

Brouillon factuel a relire et reformuler par l'etudiant. Ce n'est pas un temoignage personnel definitif.
Legende : [EXECUTE] = operation reellement lancee et verifiee ; [PROPOSE] = commande presentee, non lancee ici.

### Chronologie

1. [EXECUTE] Nouvelle regle metier validee avec la cliente le 2026-12-11 : attribution annuelle **manuelle** par l'administrateur (~1er mai), report uniquement exceptionnel et motive, aucun report automatique. Cette regle remplace le report automatique initialement ecrit dans ADR-003. `docs/adr/adr-003.md`, `docs/questions-blanche.md` (section 4), `docs/schema-v1.sql` et le corps de l'issue #10 ont ete alignes avant tout code.
2. [EXECUTE] Conception du schema et de la migration : ajout de quatre colonnes a `banques_vacances` — `jours_alloues`, `jours_reportes`, `motif_report`, `version` — pour conserver la distinction 14 jours alloues / 2 jours reportes / 16 jours disponibles et detecter une attribution concurrente. Migration `migrations/001_banques_vacances_attribution.sql` (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS` + backfill).
3. [EXECUTE] Decouverte sur la base de developpement : 10 lignes dans `banques_vacances`, somme des soldes 5,50, **un solde negatif de -22,50 jours**, solde maximal 12,00.
4. [EXECUTE] Probleme du backfill initial : `SET jours_alloues = solde_actuel` aurait cree une « allocation » de **-22,50 jours** pour cette ligne. Test sur clone temporaire de la table reelle : `min(jours_alloues) = -22,50`.
5. [EXECUTE] Correction du backfill, sans toucher a `solde_actuel` : `SET jours_alloues = CASE WHEN solde_actuel > 0 THEN solde_actuel ELSE 0 END, jours_reportes = 0`. Verification sur clone : `min(jours_alloues) = 0,00`, `sum(solde_actuel) = 5,50` inchangee, 0 solde negatif mal backfillle, 0 solde positif mal backfillle. Le commentaire SQL precise que cette initialisation est **technique** et ne represente pas necessairement l'allocation annuelle historique reelle (non tracée avant l'issue #10).
6. [EXECUTE] Sauvegarde PostgreSQL avant toute modification : dump au format custom avec `pg_dump` (arguments host/port/user/dbname passes separement, mot de passe via variable d'environnement, jamais affiche), enregistre **hors du depot Git** dans `~/vettime-db-backups/`. Fichier : `vettime_avant_migration_001_20261213_004459.dump`, 45 811 octets, SHA256 (16 premiers) `df0bfd08727c7d60`.
7. [EXECUTE] Verification du dump : `pg_restore -l <dump>` -> exit 0 ; 28 tables, 14 entrees `TABLE DATA` ; donnees présentes pour `banques_vacances`, `employes`, `utilisateurs`, `demandes_conge`, `pointages`, `horaires`.
8. [EXECUTE] Premier essai de restauration isolée : **echec** cause par une erreur dans le script de verification (remplacement de `public.` par le nom du schema **sans le point final**) — les tables ont ete creees avec des noms concatenes (ex. `restore_dbg_dd7964banques_vacances`) et les comptages ont leve `UndefinedTable`. Ce n'etait pas un defaut du dump : `psql` etait sorti avec exit 0.
9. [EXECUTE] Correction du script (`public.` -> `<schema>.`) et restauration reussie dans un schema temporaire, sans base Supplementaire (le role n'a pas `CREATEDB`) : `psql -v ON_ERROR_STOP=1` exit 0, stderr vide, **14 tables** restaurees, lignes identiques a l'original (10 / 10 / 12 / 1 / 0 / 0), donnees de `public` inchangees avant/apres, schema et fichier SQL temporaire supprimes.
10. [EXECUTE] Application de la migration reelle sur la base de developpement, uniquement apres autorisation : `psql -1 -v ON_ERROR_STOP=1 -f migrations/001_banques_vacances_attribution.sql` -> exit 0, stderr vide. Verifications : 9 colonnes (4 nouvelles presentes), 10 banques, somme des soldes **5,50** inchangee, solde negatif **-22,50** conserve, `min(jours_alloues) = 0,00`, `max(jours_reportes) = 0`, `max(version) = 0`, 0 allocation negative, 0 report non nul, 0 version non nulle. Smoke test applicatif : `GET /health/db` -> 200 `{"status": "ok", "database": "connected"}` ; `GET /gestion/conges/banques` en session admin -> 200, titre present, 11 lignes (en-tete + 10 employes). Aucune ecriture applicative hors migration.

### Symptome, cause, verifications, correction, comprehension

- **Symptome** : une donnee historique negative (-22,50) semblait anodine ; une migration additive pouvait pourtant transformer cette valeur en allocation negative, et la restaurer « a l'aveugle » risquait de masquer une erreur de harnais.
- **Cause** : le backfill copiait le solde sans distinguer allocation et deductions ; l'encodage SQL_ASCII de la base interdisait un tiret cadratin dans le fichier SQL (bug reelle corrige plus tot) ; le premier script de test de restauration omettait un point dans la réécriture du nom du schema.
- **Verifications effectuees** : comptage et somme des soldes sur clone avant/apres, verification des 14 tables restaurees, comparaison des donnees de `public` avant/apres, `pg_restore -l`, `psql -1 -v ON_ERROR_STOP=1`, puis requetes `information_schema` et aggregats sur la base reelle.
- **Correction** : backfill conditionne au solde positif, documentation du caracteren technique de l'initialisation, migration executee dans une seule transaction avec arret sur erreur, sauvegarde conservee hors depot.
- **A comprendre (a reformuler par l'etudiant)** : une migration additive n'est pas automatiquement sans risque ; verifier le contenu reel (valeurs negatives inclus) avant d'ecrire un backfill ; une sauvegarde n'est utile que si sa lisibilite et sa restaurabilite ont ete prouvees ; un echec de verification peut venir du harnais de test et non du systeme teste.
