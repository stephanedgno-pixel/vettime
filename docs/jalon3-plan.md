# Jalon 3 — Plan et preuves

Checklist des livrables du Jalon 3, confrontee a l'etat reel du depot.
Ce fichier sert de carte de reprise et de preuve de planification.

## Livrables

- [x] **Historique git non trivial** — 41 branches, 17 PR fusionnees (16 avec description), commits repartis du 2026-10-29 au 2026-12-14.
- [x] **Tableau GitHub Projects** — [VetTime — Jalon 3](https://github.com/users/stephanedgno-pixel/projects/4) : 17 issues en `Done`, #12 en `Backlog`, colonnes `Backlog / Ready / In progress / In review / Done`.
- [x] **Nouveaux ADR depuis le Jalon 2** — ADR-004 (2026-11-17), ADR-005 (2026-11-03), ADR-003 revisee (2026-12-11). ADR-006 reste a ajouter sur `main`.
- [ ] **Deux transcriptions publiees** — T1 a T4 dans `docs/transcriptions-ia.md` ; a publier en gist anonymise et a lier depuis l'entree de blogue.
- [ ] **Entree de blogue J3** — `docs/blogue-j3-candidats.md` est un brouillon factuel ; la version finale doit repondre aux trois questions du cours.
- [ ] **Bug raconte en detail** — candidat retenu : solde historique de -22,50 jours et backfill negatif (voir `blogue-j3-candidats.md`, candidat 3). Ajouter captures / pile d'appels.
- [ ] **Probleme git raconte** — `docs/problemes.md` #5 (conflit de rebase) et #1 (mot de passe dans l'historique), `docs/problemes-horaire.md` #3 (`git pull` sur branche neuve). A integrer au blogue avec avant/apres.
- [ ] **Remise J3** — PDF court avec un lien par ressource.

## Audit DeepSeek — etat des corrections

- [x] C2/C3 : 11 -> 13 tables dans le README et l'en-tete de `models.py` (PR #37).
- [x] C4/C5 : Prometheus/Grafana marques « prevu J4, non implemente » ; sections congés/rapports/RBAC mises a jour.
- [ ] C1 : double declaration de pytest dans `pyproject.toml` (gravite faible ; `uv.lock` fige 9.1.1).
- [x] C6 : infirme — SQL relationnel et test PostgreSQL a deux sessions (aucun increment perdu).
- [ ] E3 : pas de `UNIQUE` sur `poincons` (code + migration necessaires).
- [ ] E5 : modeles `JourFerie`, `PeriodeVerrouillage`, `Pointage` inutilises dans `main.py`.
- [ ] M3 : double `</p>` dans `templates/home.html`.

## Priorite avant toute nouvelle fonctionnalite

1. Ecrire l'entree de blogue J3 et publier deux transcriptions.
2. Ajouter ADR-006 sur `main`.
3. Lier le tableau Projects.
4. Corriger les ecarts documentaires restants.
