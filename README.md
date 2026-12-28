# VetTime

![CI](https://github.com/stephanedgno-pixel/vettime/actions/workflows/ci.yml/badge.svg)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![PostgreSQL 15](https://img.shields.io/badge/postgresql-15-336791)

Plateforme web de gestion des présences, des horaires et des congés pour cliniques vétérinaires.

## État du projet

| Jalon | Statut | Preuve |
|---|---|---|
| J1 — Fondations | ✅ | [Remise J1](docs/remise-jalon1.md) |
| J2 — Architecture et données | ✅ | [Remise J2](docs/remise-jalon2.md) |
| J3 — Développement | 🟡 | [Plan J3](docs/jalon3-plan.md) · [Board Projects](https://github.com/users/stephanedgno-pixel/projects/4) — 17 issues fermées, 21 PR fusionnées |
| J4 — Livraison | ⬜ | À venir |

## Vision client

*Rédigé du point de vue des utilisateurs réels de VetTime : les équipes des cliniques vétérinaires.*

### Qui sont nos utilisateurs ?

VetTime s'adresse aux petites et moyennes cliniques vétérinaires, et plus précisément :

- **Les employés** (vétérinaires, techniciens en santé animale, réceptionnistes) qui pointent leurs heures et consultent leur horaire.
- **Les gérants** qui planifient les quarts, corrigent les poinçons et approuvent les congés.
- **Les propriétaires de clinique** qui veulent une vue d'ensemble multi-établissement et des données fiables pour la paie.

### Quel problème VetTime résout

Deux situations réelles :

- Dans une clinique, le suivi des présences se fait **encore sur papier**. Les feuilles se perdent, les erreurs de saisie sont fréquentes et corriger un poinçon prend du temps.
- Dans une autre, on utilise **Agendrix**, un outil externe, mais il est trop cher à implanter pour une petite clinique de 10 employés et moins.

Dans les deux cas, les données sont **fragmentées, peu fiables et difficiles à consolider**. Calculer les heures travaillées, les retards ou les heures supplémentaires devient une tâche manuelle sujette aux erreurs.

### La solution envisagée

VetTime est une **application web transactionnelle** qui centralise la gestion des présences :

- L'employé **pointe son entrée et sa sortie** en quelques clics, depuis n'importe quel poste.
- Le gérant **gère les horaires, corrige les poinçons et approuve les congés** dans la même interface.
- La clinique obtient des **rapports d'heures, de présence, de retards et d'heures supplémentaires** calculés automatiquement (export prévu plus tard).
- Une extension **multi-clinique** est prévue hors MVP : plusieurs établissements dans un seul système.

L'application fonctionne en local via Docker Compose. Une exposition publique (Cloudflare Tunnel) est **prévue au Jalon 4** et n'est pas encore installée.

### Pourquoi maintenant

Le besoin est réel et observé sur le terrain. Une solution légère, adaptée aux petites cliniques et moins coûteuse qu'un abonnement générique, comble un vide concret — tout en servant de terrain d'apprentissage pour les notions de génie logiciel du cours (authentification, base de données, déploiement, observabilité).

Le concept a déjà été validé auprès des propriétaires vétérinaires des cliniques visées, qui appuient le projet et confirment le besoin sur le terrain.

## Contexte

Le projet initial consistait à développer une plateforme d'audit/scanner de sécurité. Après
discussion avec le professeur, plusieurs enjeux ont été soulevés concernant l'autorisation de
scanner des systèmes tiers, les aspects légaux et les contraintes d'hébergement. L'idée a donc été
abandonnée au profit d'un projet plus aligné avec les objectifs du cours (génie logiciel).

Le nouveau projet répond à un besoin réel observé dans deux cliniques vétérinaires : une utilise
Agendrix pour la gestion des heures, tandis qu'une seconde effectue encore le suivi des présences
sur papier.

## Objectif

Développer une application web transactionnelle permettant aux employés de pointer leurs heures de
travail et aux gestionnaires de suivre les présences, gérer les horaires et approuver les demandes
de congé.

## Fonctionnalités MVP

### Authentification
- Création de compte : écran admin `/gestion/utilisateurs` (création et désactivation douce, PR #39) ; pas d'auto-inscription
- Connexion / Déconnexion
- Gestion des rôles

### Employés
- Consultation de leur solde de vacances
- Consultation de leur horaire
- Consultation de leur historique d'heures

### Gestion des présences
- Punch In / Punch Out
- Historique des poinçons
- Calcul automatique des heures travaillées

### Gestion des congés _(routes et templates livrés : demande, solde, gestion/approbation)_
- Soumission d'une demande
- Approbation ou refus par un gestionnaire

### Gestion multi-clinique _(PROPOSÉ — hors périmètre MVP, absente du schéma v1)_
- Plusieurs cliniques
- Employés associés à une clinique

### Rapports _(rapport de présence et discordances livrés : /gestion/rapports)_
- Heures travaillées
- Présences
- Retards
- Heures supplémentaires

## Rôles

- **Employé** : pointer ses heures, voir son horaire, demander un congé
- **Gestionnaire** : gérer les horaires, corriger les poinçons, approuver les congés, consulter les rapports
- **Administrateur** : accéder à la gestion des banques de congés et aux outils du gérant

> _Rôles modélisés (table `roles`) et appliqués dans les routes : les pages /gestion/* vérifient `gerant` ou `admin`._

## Technologies retenues

| Couche | Technologie |
|--------|-------------|
| Frontend | Jinja2 + formulaires HTML + CSS local |
| Backend | FastAPI |
| Base de données | PostgreSQL |
| Authentification | Sessions sécurisées en cookie httpOnly + bcrypt + protection CSRF |
| Tests | pytest + ruff (lint) |
| Intégration continue | GitHub Actions (pytest + lint + build Docker) |
| Conteneurisation | Docker Compose |
| Observabilité | Prévu J4 : Prometheus + Grafana — non implémenté |

### Authentification (détail)
- Mots de passe hachés avec bcrypt (jamais en clair)
- Sessions en cookie `httpOnly` + `Secure` + `SameSite`
- Tokens CSRF sur tous les formulaires POST
- JWT Bearer rejeté (voir ADR-004) — les sessions httpOnly suffisent pour du server-rendered

## Assurance qualité

- **Tests automatisés pytest dès le MVP** : auth ✅, calcul d'heures ✅, permissions par rôle ✅
- **CI GitHub Actions** : pytest exécuté à chaque push — lint (ruff) + build Docker exécutés à chaque push
- **Pas de mot de passe en clair** : bcrypt obligatoire
- **Sessions httpOnly + CSRF** : protection contre le vol de session et le CSRF

## Déploiement

Infrastructure prévue (Jalon 4, module 5) :
- ThinkCentre dédié (Docker Compose)
- Cloudflare Tunnel _(à installer en J4 : URL publique à venir)_

L'application sera exposée publiquement aux correcteurs en Jalon 4.

## Architecture

```
Utilisateur (navigateur)
      │  HTTP (Jinja2 / formulaires HTML)
      ▼
FastAPI (app web + API)
      │  SQL (psycopg2)
      ▼
PostgreSQL (données transactionnelles)
      │  (J4) exposera /metrics
      ▼
Prometheus (à ajouter en J4)
      │  requêtes PromQL
      ▼
Grafana (à ajouter en J4)
```

Note (prévu J4, non implémenté) : Prometheus récupérera les métriques exposées par
FastAPI (pas directement PostgreSQL). Grafana lira dans Prometheus pour afficher
les tableaux de bord.

## Métriques d'observabilité (prévu J4 — non implémenté)

- Nombre de connexions
- Nombre de punchs
- Temps de réponse API (p95/p99)
- Taux d'erreurs
- Utilisateurs actifs

## Lien avec les objectifs du cours

Le projet couvre directement :
- Git et gestion de versions
- Architecture logicielle
- Développement API
- Base de données SQL
- Authentification et gestion des rôles
- Tests automatisés (pytest)
- Intégration continue (GitHub Actions)
- Déploiement web (Docker Compose ; Cloudflare Tunnel prévu J4)
- Observabilité (Grafana / Prometheus) — prévu J4, non implémenté
- Méthodologie Agile

## Pourquoi ce projet ?

- Répond à un besoin réel (2 cliniques)
- Véritables utilisateurs potentiels
- Testable en environnement professionnel
- Respecte toutes les exigences du cours
- Intègre plusieurs concepts de génie logiciel modernes sans complexité frontend inutile (pas de React SPA)

## Décision technique

**FastAPI + Jinja2 + PostgreSQL + Docker Compose**

Ce choix maximise le temps consacré à l'architecture, aux tests et au déploiement —
les objectifs principaux du cours — plutôt qu'à la complexité d'un SPA React.
L'observabilité Prometheus/Grafana est prévue au J4 ; elle n'est pas implémentée dans ce jalon.

## Fonctionnalités futures (hors MVP)

Ces fonctionnalités ne font pas partie du périmètre MVP et sont réservées à une
itération ultérieure si le temps le permet :

- **QR Code** pour punch rapide (bornes sur le plancher)
- **Notifications par courriel** (rappels de congé, approbations)
- **Export PDF** des feuilles de temps (pour l'employé)
- **Export Excel** pour la paie (pour le gestionnaire)
- **Géolocalisation optionnelle** lors du punch (horodatage de lieu)
- **Application mobile responsive** (PWA ou native)

## Etapes historiques du projet (M1-M6)

- **M1** : Git + structure de dépôt + CI GitHub Actions + documentation
- **M2** : Modèle SQL (PostgreSQL) + connexion DB
- **M3** : Authentification + gestion des rôles
- **M4** : CRUD présences / horaires / congés
- **M5** : Rapports avancés (la gestion multi-clinique reste hors MVP)
- **M6 / J4** : Déploiement public + observabilité Grafana (module 5) — prévu

---

## Documentation du projet

- `docs/blogue-technique-1.md` et `docs/blogue-technique-2.md` : blogues techniques (récit du projet, décisions, réconciliation de l'authentification).
- `docs/blogue-j3.md` : entrée Jalon 3 — évolution, bug raconté et problème Git, avec liens vers les preuves.
- `docs/transcriptions-ia.md` : transcriptions brutes des sessions de travail avec l'IA (setup PostgreSQL sur le ThinkCentre, affinement du schéma avec la cliente, débogage de la connexion FastAPI ↔ PostgreSQL).
- `docs/ia-interactions.md` : synthèse des interactions IA, décisions et leçons — notamment le **piège d'encodage `#`** : en clair côté SQL (`ALTER ROLE ... PASSWORD '...#...'`), encodé `%23` côté URL / `.env`.
- ADRs : décisions architecturales documentées (voir `docs/`).
- ADR-004 : authentification (sessions `httpOnly` + bcrypt + CSRF) — `docs/adr/adr-004.md`.
- ADR-005 : organisation du code (couches, modèles ORM, tests) — `docs/adr/adr-005.md`.

> Note de renommage : le dépôt et l'infrastructure portaient initialement le nom `audit` (héritage du projet de scanner de sécurité abandonné) ; ils ont été renommés `vettime` (pyproject, docker-compose, dossier, documentation).

## Modèle de données

- **13 tables** SQLAlchemy 2.0 (ORM) couvrant utilisateurs, rôles, présences, horaires, congés, etc.
- Schéma relationnel validé (clés étrangères, contraintes d'intégrité référentielle).
- Connexion DB gracieuse : `/health/db` renvoie `503` (au lieu de crasher) si PostgreSQL est injoignable.

## Confidentialité et Loi 25 (minimisation des données)

Conformément à la *Loi 25*, le modèle de données applique le principe de **minimisation** : seules les données strictement nécessaires au fonctionnement (présences, horaires, rôles, congés) sont collectées ; aucune donnée personnelle sensible superflue.

- Mots de passe hachés avec **bcrypt**, jamais en clair.
- Aucun mot de passe, clé ou secret n'est exposé dans la documentation ni le dépôt (`.env` gitignoré).

## Videos

- Enregistree le 2026-11-21 — Mettre en ligne des videos sur YouTube (acces correcteur) : https://youtu.be/lMnci8FpNdY

## Limites connues et travaux a venir

Ce projet est un livrable de cours (Jalon 3). Les points suivants ont ete identifies
lors de la revue mais ne sont pas encore implementes :

- **Historique et mouvements des banques de conges** : le modele actuel conserve
  uniquement un solde (`solde_actuel` dans `banques_vacances` / `banques_maladie`),
  sans journal des mouvements. Une conception type *ledger* est documentee dans
  l'ADR-006 (statut Propose) mais n est pas mise en oeuvre ; voir l'ADR-007. *A venir.*
- **Suivi des migrations SQL** : les fichiers `migrations/NNN_*.sql` sont appliques
  manuellement, sans journal (table `schema_migrations` / `alembic_version`) des
  versions deja appliquees. La presence d une migration est verifiee par le schema
  (colonnes presentes), pas par un ledger. Risque concret : une re-execution de la
  migration 002 pourrait reinitialiser `jours_alloues` pour une banque avec solde
  positif et `jours_alloues = 0`. Piste : Alembic ou un registre simple, hors
  issue #11. *A venir.*
- **Renouvellement des banques de vacances (issue #10, livree)** : attribution
  annuelle **manuelle** par l administrateur (~1er mai), report exceptionnel
  motive, protection par version et consultation du solde par l employe.
  Restent a faire : l historique des mouvements et le report automatise en paie.
- **Report des ecarts vers la paie** : les ecarts sont calcules et presentes dans
  le rapport, avec approbation admin (issue #9 M1). Le report automatise vers la
  paie reste a faire. *A venir.*

- **Tests automatises du flux de conges (Issue #5)** : couverts par `tests/test_conges.py`, `tests/test_conges_solde.py` et les tests de banques. *Fait.*
- **Tests automatises du flux d'horaires (Issue #6)** : creation -> modification -> consultation valide manuellement via E2E ; test automatise a ajouter. *A venir.*
- **Tests automatises du flux de correction de poincons (Issue #7)** : valide manuellement ; test automatise a ajouter. *A venir.*
- **Tests automatises du rapport de presence (Issue #8)** : calcul verifie directement et via E2E ; test unitaire a ajouter. *A venir.*
