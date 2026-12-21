# Jalon 3 — Plan et preuves

Checklist des livrables du Jalon 3 (Développement, 15 %), confrontée à l'état réel du dépôt, des gists publics et de GitHub le 2026-12-16.
Sources : [guide du cours](https://cjauvin.github.io/inf1410-teluq/), `.github/workflows/ci.yml`, dépôt `audit-post-issues`, API et page HTML GitHub.

## Exigences vérifiées

- [x] **Application transactionnelle** — auth + création d'utilisateurs + BD SQL : `/login`, `/gestion/utilisateurs/creer`, `app/models.py`, `docs/schema-v1.sql`, 60 tests verts.
- [x] **CI réelle** — `.github/workflows/ci.yml` lance bien `test`, `lint` et `docker` ; les 3 check-runs de la PR #39 sont `success`.
- [x] **Historique Git non trivial** — 19 PR fusionnées, 17 avec description ; commits répartis du 2026-10-29 au 2026-12-16 ; branches de fonctionnalités conservées.
- [x] **Tableau GitHub Projects** — [VetTime — Jalon 3](https://github.com/users/stephanedgno-pixel/projects/4) : colonnes `Backlog / Ready / In progress / In review / Done`, 17 issues en `Done`, #12 en `Backlog` (page HTML vérifiée).
- [x] **Milestones J1–J4** — présentes sur la [page publique](https://github.com/stephanedgno-pixel/vettime/milestones). Attention : l'API indique 3/6/8 issues fermées pour J1/J2/J3, la page HTML affiche `0 closed` — compteurs à confirmer visuellement avant remise.
- [x] **Template de PR** — `.github/PULL_REQUEST_TEMPLATE.md` contient Périmètre / Règles validées / Vérifications / Limites / Branche.
- [x] **Badges README** — CI, Python 3.11 et PostgreSQL 15 en tête du `README.md`.
- [x] **Labels `jalon1` à `jalon4`** — présents via l'API GitHub.
- [x] **ADR** — six ADR dans `docs/adr/`, dont [ADR-006 révisée](adr/adr-006.md) (statut `Proposé`, ledger des banques non implémenté).
- [x] **Entrée de blogue J3** — [blogue-j3.md](blogue-j3.md) : réussites, bug du backfill, conflit de rebase, si je recommençais, preuves, revue critique M2 (section 6).
- [x] **Transcriptions publiées** — 3 gists publics anonymisés : [T1 CI](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b), [T6 backfill vacances](https://gist.github.com/stephanedgno-pixel/be9a3da3981e195c04c58cc28a582276), [T7 désactivation employés](https://gist.github.com/stephanedgno-pixel/b20e9cb694ea69ccfc5d03bb1afb4880) ; récapitulatif dans [transcriptions-ia.md](transcriptions-ia.md).
- [x] **Captures de preuve** — 4 fichiers dans `docs/captures/`, liés depuis la section 6 du blogue.
- [x] **Vidéos non répertoriées** — 3 URLs dans [videos-jalon3.md](videos-jalon3.md).
- [x] **Journal des problèmes** — [problemes.md](problemes.md) avec symptôme / cause / solution / leçon.
- [ ] **Remise J3** — PDF court à déposer dans l'ENA, avec un lien et une ligne de description par ressource.
- [x] **Hébergement du blogue** — GitHub Pages est actif et sert `main/docs` ; l'accès public fonctionne. Les pages J3 sont en attente de la fusion de `audit-post-issues` dans `main`.

## Audit DeepSeek — état des corrections

- [x] C2/C3 : 11 → 13 tables dans le README et l'en-tête de `models.py` (PR #37).
- [x] C4/C5 : Prometheus/Grafana marqués « prévu J4, non implémenté » ; sections congés/rapports/RBAC mises à jour.
- [x] C6 : infirmé — SQL relationnel et test PostgreSQL à deux sessions (aucun incrément de `version` perdu).
- [x] M3 : double `</p>` dans `templates/home.html` — vérifié absent.
- [ ] C1 : double déclaration de `pytest` dans `pyproject.toml` (ligne 20 et ligne 27 ; gravité faible, `uv.lock` fige 9.1.1).
- [ ] E3 : aucune contrainte `UNIQUE` sur `poincons` (code + migration nécessaires).
- [ ] E5 : modèles `JourFerie`, `PeriodeVerrouillage` et `Pointage` non référencés dans `app/main.py` (décision à prendre : retrait ou documentation comme dette).

## Éléments encore ouverts avant remise

1. Le PDF de remise J3 et son dépôt dans l'ENA.
2. ~~Corriger la section 5 du blogue.~~ Fait : 3 liens Gists publics, placeholders retirés.
3. ~~Corriger `docs/index.md`.~~ Fait : lien ADR-006 et lien vers les Gists publiés.
4. ~~Vérifier l'hébergement du blogue.~~ Fait : GitHub Pages fonctionne ; les pages J3 attendent la fusion dans `main`.
5. Ajouter le label `dette-technique` et confirmer les compteurs de milestones sur la page HTML.
6. C1, E3, E5 : soit corriger, soit consigner explicitement comme limites connues.
7. Confirmer l'environnement de démonstration à données fictives et le compte de démo pour les correcteurs.
8. Planifier les entretiens oraux (mi-parcours / final), conditionnels à la réussite du cours.
9. Fusionner cette branche `audit-post-issues` dans `main` après CI verte, sans squash.

## Priorité

1. ~~Écrire le blogue J3 et publier les transcriptions.~~ Fait : section 6 + 3 gists.
2. ~~Ajouter ADR-006.~~ Fait sur `audit-post-issues` ; à intégrer dans `main` via la PR J3.
3. ~~Lier le tableau Projects.~~ Fait dans le README, `docs/index.md` et ce plan.
4. Corriger les écarts restants (labels/milestones, C1/E3/E5, compte démo).
5. Produire la remise PDF, puis présenter le tout pour validation.
