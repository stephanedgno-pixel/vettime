# Jalon 3 — Plan et preuves

Checklist des livrables du Jalon 3 (Développement, 15 %), confrontée à l'état réel du dépôt, des gists publics et de GitHub. Dernière vérification : 28 décembre 2026.
Sources : [guide du cours](https://cjauvin.github.io/inf1410-teluq/), `.github/workflows/ci.yml`, API et page HTML GitHub, branche `audit-post-issues` (fusionnée).

## Exigences vérifiées

- [x] **Application transactionnelle** — auth + création d'utilisateurs + BD SQL : `/login`, `/gestion/utilisateurs/creer`, `app/models.py`, `docs/schema-v1.sql`. Tests : `cd ~/vettime && .venv/bin/pytest -q -p no:cacheprovider` → **60 réussis, 0 échec, 0 ignoré, 2 avertissements** (28 déc. 2026) ; `.venv/bin/ruff check --no-cache .` → `All checks passed`. En CI (sans base de données) : 59 réussis, 1 ignoré (`tests/test_adr404.py`).
- [x] **CI réelle** — `.github/workflows/ci.yml` lance bien `test`, `lint` et `docker` ; les 3 check-runs des PR #39, #40 et #41 sont `success`.
- [x] **Historique Git non trivial** — 22 PR fusionnées depuis la remise J2 du 23 novembre 2026 ; commits répartis du 2026-10-29 au 2026-12-28 ; branches de fonctionnalités conservées.
- [x] **Tableau GitHub Projects** — [VetTime](https://github.com/users/stephanedgno-pixel/projects/4) : colonnes `Backlog / Ready / In progress / In review / Done`, 17 issues en `Done`, #12 en `Backlog` (page HTML vérifiée).
- [x] **Milestones J1–J4** — présentes sur la [page publique](https://github.com/stephanedgno-pixel/vettime/milestones). API vérifiée le 21 déc. 2026 : J1 = 3 fermées, J2 = 6 fermées, J3 = 8 fermées, J4 = 1 ouverte.
- [x] **Template de PR** — `.github/PULL_REQUEST_TEMPLATE.md` contient Périmètre / Règles validées / Vérifications / Limites / Branche.
- [x] **Badges README** — CI, Python 3.11 et PostgreSQL 15 en tête du `README.md`.
- [x] **Labels `jalon1` à `jalon4`** — présents via l'API GitHub.
- [x] **ADR** — sept ADR dans `docs/adr/` : [ADR-006 révisée](adr/adr-006.md) (statut `Proposé`, ledger des banques non implémenté) et [ADR-007 acceptée](adr/adr-007.md) (colonnes J3 et concurrence).
- [x] **Entrée de blogue J3** — [blogue-j3.md](blogue-j3.md) : réussites, bug du backfill, conflit de rebase, incident PR #31 / PR #32, interface avant/après, si je recommençais, preuves, revue critique M2 (section 6).
- [x] **Transcriptions publiées** — 5 gists publics anonymisés dans [transcriptions-ia.md](transcriptions-ia.html) : [T1 CI](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b), [T4 encodage](https://gist.github.com/stephanedgno-pixel/7c369a767bdc54d3a8c094855a050756), [T5 cookie](https://gist.github.com/stephanedgno-pixel/79db5ec028ddba6a9794173b444d613c), [T6 backfill vacances](https://gist.github.com/stephanedgno-pixel/be9a3da3981e195c04c58cc28a582276), [T7 désactivation employés](https://gist.github.com/stephanedgno-pixel/b20e9cb694ea69ccfc5d03bb1afb4880) ; T1, T6 et T7 sont mis en avant dans le blogue.
- [x] **Captures de preuve** — 8 fichiers dans `docs/captures/` : interface avant/après, correction du backfill et CI. Liés depuis les sections 1, 2 et 6 du blogue.
- [x] **Vidéos non répertoriées** — 3 URLs dans [videos-jalon3.md](videos-jalon3.md).
- [x] **Journal des problèmes** — [problemes.md](problemes.md) avec symptôme / cause / solution / leçon.
- [ ] **Remise J3** — PDF court préparé hors dépôt, avec un lien et une ligne de description par ressource ; dépôt dans l’ENA à faire par l’étudiant.
- [x] **Hébergement du blogue** — GitHub Pages est actif et sert `main/docs` ; le blogue J3, l'ADR-006 et le plan J3 sont accessibles. La fusion de `audit-post-issues` dans `main` est terminée.

## Audit DeepSeek — état des corrections

- [x] C2/C3 : 11 → 13 tables dans le README et l'en-tête de `models.py` (PR #37).
- [x] C4/C5 : Prometheus/Grafana marqués « prévu J4, non implémenté » ; sections congés/rapports/RBAC mises à jour.
- [x] C6 : infirmé — tests automatisés dans `tests/test_conges.py` (SQLite/TestClient) et validation manuelle PostgreSQL à deux sessions pendant le développement (aucun incrément de `version` perdu). Le script de validation PostgreSQL n'est pas commité et ne fait pas partie de la CI.
- [x] M3 : double `</p>` dans `templates/home.html` — vérifié absent.
- [ ] C1 : double déclaration de `pytest` dans `pyproject.toml` (ligne 20 et ligne 27 ; gravité faible, `uv.lock` fige 9.1.1).
- [ ] E3 : aucune contrainte `UNIQUE` sur `poincons` (code + migration nécessaires).
- [ ] E5 : modèles `JourFerie`, `PeriodeVerrouillage` et `Pointage` non référencés dans `app/main.py` (décision à prendre : retrait ou documentation comme dette).

## Éléments encore ouverts avant remise

1. Le PDF de remise J3 et son dépôt dans l'ENA.
2. ~~Corriger la section 5 du blogue.~~ Fait : 5 transcriptions indexées, 3 mises en avant dans le blogue.
3. ~~Corriger `docs/index.md`.~~ Fait : ADR-007, T6/T7 et remises J1/J2 ajoutées.
4. ~~Vérifier l'hébergement du blogue.~~ Fait : GitHub Pages fonctionne ; pages J3 accessibles depuis `main/docs`.
5. Ajouter le label `dette-technique` et confirmer les compteurs de milestones sur la page HTML.
6. C1, E3, E5 : soit corriger, soit consigner explicitement comme limites connues.
7. Confirmer l'environnement de démonstration à données fictives et le compte de démo pour les correcteurs.
8. Planifier les entretiens oraux (mi-parcours / final), conditionnels à la réussite du cours.
9. ~~Fusionner `audit-post-issues` dans `main` après CI verte, sans squash.~~ Fait : PR #40 fusionnée.

## Priorité

1. ~~Écrire le blogue J3 et publier les transcriptions.~~ Fait : section 6, 5 gists indexés et 3 mis en avant dans le blogue.
2. ~~Ajouter ADR-006.~~ Fait : ADR-006 révisée, intégrée dans `main` via la PR #40 ; ADR-007 ajoutée ensuite.
3. ~~Lier le tableau Projects.~~ Fait dans le README, `docs/index.md` et ce plan.
4. Corriger les écarts restants (labels/milestones, C1/E3/E5, compte démo).
5. Déposer la remise PDF dans l'ENA, puis présenter le tout pour validation.
