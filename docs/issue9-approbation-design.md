# Issue #9 — Approbation des discordances (M1) : conception & discussion

**Projet** : VetTime (TÉLUQ INF1410 / INF2005) — rapport de présence.
**Auteur** : Stéphane Daigneault (avec accompagnement Hermes).
**Date** : 2026-12-10.

Ce document est la **preuve de concept et de discussion** ayant mené au
contrat M1 : il consigne les faits vérifiés, les options comparées, les
décisions et le contrat validé. Aucune fonctionnalité hors contrat n'est
décrite ici.

---

## 1. User story

> En tant qu'administrateur, je veux que le rapport de présence affiche en gras
> les discordances entre l'horaire planifié et les heures réellement
> travaillées, et que ces discordances soient approuvées par un admin.

L'Issue #8 couvre **déjà** le calcul et l'affichage des écarts (en gras).
L'ajout ici est **l'approbation administrative** et sa traçabilité.

## 2. Faits vérifiés dans `main` (avant tout code)

- `gestion_rapports.html` affiche l'écart en gras si ≠ 0 (`l.ecart`). ✅
- Aucun mécanisme d'approbation n'existe (ni route, ni statut).
- `Horaire` **n'a aucun** champ d'approbation. Les champs `approuve_par` /
  `approuve_le` existent sur `DemandeConge`, **pas** sur `Horaire`.
- Schéma : tables créées via `docs/schema-v1.sql` + ORM miroir (pas de
  `create_all` global). Une nouvelle table doit donc être créée explicitement.

## 3. Règle de la cliente (référence `docs/questions-blanche.md` #6)

> Discordances/modifications approuvées par **admin OU gérant** (jamais
> l'employé seul).

⚠️ **Contradiction signalée** : la user story ci-dessus dit « admin », la
réponse cliente dit « admin OU gérant ». **Décision** : suivre la cliente
(`admin OU gerant`). La contradiction est documentée ici et le sera dans la
description de l'issue/PR.

## 4. Options comparées pour l'approbation

### 4.1 Granularité
- Le rapport #8 présente des calculs **hebdomadaires**.
- L'approbation est posée **par employé/jour** (la discordance = un jour avec
  `Horaire` + écart journalier ≠ 0).
- **Intégration** : la ligne hebdo (réutilisée telle quelle) reste la synthèse ;
  sous chaque semaine, les jours discordants sont listés, chacun avec son
  contrôle « Approuver » et son statut. Le « approuvé » d'une semaine est
  dérivé (tous ses jours approuvés).

### 4.2 Où stocker l'approbation ?

| Option | Avantage | Inconvénient |
|---|---|---|
| (A) 2 colonnes sur `Horaire` | léger | l'approbation vit sur `Horaire`, mais la discordance dépend **aussi** des `Poincon` ; une modif de poinçon laisse l'approbation « approuvée » → **stale** ; il faudrait un hook inter-entités fragile |
| (B) Table `ApprobationDiscordance` | l'approbation est un **événement métier autonome et auto-décrivant** (porte son empreinte) ; invalidation uniforme horaire **ou** poinçon ; évolue proprement (rejet, commentaire, historique) | un peu plus de code |

**Choix validé** : option **(B)** — table `ApprobationDiscordance`.

### 4.3 Invalidation : comparer l'écart, c'est insuffisant

Comparer seulement l'écart recalculé à l'écart approuvé échoue sur ce cas :

> écart initial +45 min → approbation → correction d'un poinçon → nouvel
> écart **encore +45 min**. Les données ont changé, le résultat est identique.

**Solution minimale adoptée** : stocker une **empreinte SHA-256 des entrées**
(`Horaire` + `Poincon` du jour). Au moment de l'approbation, le serveur
recalcule l'empreinte à partir des données **vivantes** et la compare à
l'empreinte reçue du client :
- si différente → **409 Conflict**, aucune approbation, « actualisez le rapport » ;
- si égale → l'approbation est enregistrée.
En lecture, l'empreinte courante est recalculée et comparée à celle stockée :
toute différence → statut **périmé**. Aucune modification automatique des
poinçons.

## 5. Contrat M1 final (validé)

- **Approbation** par admin **OU gérant** (règle cliente), par employé/jour.
- Une **seule approbation courante** par (employé, jour) ; un nouveau remplace
  l'ancien (upsert).
- **Trace** conservée : écart approuvé, auteur, date, empreinte.
- **Invalidation logique** si les données ayant servi au calcul changent
  (empreinte mismatch en lecture → « périmé »).
- Route `POST /gestion/rapports/approbations` avec :
  - garde rôle `admin`/`gerant` (403 sinon) ;
  - CSRF (403 sinon) ;
  - empreinte **recalculee côté serveur** et comparée à celle du client (409 si
    mismatch) ;
  - aucune modification des poinçons.
- **Hors M1** (documenté comme limite connue) : rejet de discordance,
  commentaire, approbation par semaine, notifications, **historique des
  approbations successives**.

## 6. Implémentation (fichiers)

- `app/models.py` : classe `ApprobationDiscordance` (`approbations_discordance`).
- `app/rapports.py` : `empreinte_horaire()` (SHA-256) ; `generer_rapport()`
  attache `jours` (discordances) à chaque ligne de semaine.
- `app/main.py` : route `POST /gestion/rapports/approbations`.
- `templates/gestion_rapports.html` : jours discordants + formulaire.
- `docs/schema-v1.sql` : `CREATE TABLE approbations_discordance`.
