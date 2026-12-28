# Blogue J3 — Évolution et rigueur depuis le Jalon 2

*Révisé le 28 décembre 2026.*

Comme je viens du domaine électrique et que la programmation est nouvelle pour moi,
j'ai parfois eu de la difficulté à suivre le rythme de l'IA. Depuis le Jalon 2,
j'ai appris à reprendre le contrôle du développement en exigeant de comprendre et
de valider les décisions avant de laisser l'IA modifier le projet.

Dans ce billet, « Hermes » désigne l'environnement d'agent IA utilisé pendant le
projet. « Hy3 » et « Hy4 » sont les noms des modèles utilisés dans cet environnement,
pas des outils indépendants.

## 1. Ce qui a bien fonctionné depuis le Jalon 2

Depuis le Jalon 2, je trouve que ma façon de travailler s'est beaucoup améliorée.
J'ai piloté le développement de VetTime par petites étapes, avec une branche et une PR par fonctionnalité. Hermes écrivait le code et créait les branches et les commits sur le serveur. Mon rôle était de définir le périmètre dans un contrat, d'autoriser chaque étape, d'examiner les résultats des tests, le diff et l'état Git qu'il me présentait, puis de pousser et d'ouvrir les PR. Cette méthode m'a permis de mieux suivre les modifications et de comprendre ce qui était réellement terminé.
Les validations ont aussi été très utiles. Par exemple, les tests E2E ont permis de
découvrir des problèmes que les vérifications habituelles n'avaient pas détectés.
J'ai également appris l'importance de sauvegarder la base PostgreSQL et de tester
une restauration avant d'appliquer une migration. Ce sont des précautions que je
ne pensais pas nécessairement à prendre au début du projet.

Preuves concrètes :

- Passage de **11 à 13 tables** sans rupture du schéma : [schéma](schema-v1.sql) et [modèles](https://github.com/stephanedgno-pixel/vettime/blob/33aa2f246156ef7cb2b2ace61fd93d3319926c3d/app/models.py#L209-L219).
- **17 issues fermées** dans le tableau GitHub Projects, dont **11 depuis la remise du Jalon 2** (les issues #13 à #18 ont été fermées le jour de cette remise), et **22 PR fusionnées** depuis le 23 novembre 2026 ; ces deux nombres mesurent des objets différents.
- Board [VetTime](https://github.com/users/stephanedgno-pixel/projects/4) et milestones `J1` à `J4`.
- Migrations `001` et `002` précédées d'un `pg_dump` et d'un test de restauration isolé.
- Correction de la concurrence des congés : tests automatisés dans `tests/test_conges.py` (SQLite/TestClient) et validation manuelle PostgreSQL à deux sessions pendant le développement (aucun incrément de `version` perdu). Le script PostgreSQL n'est pas commité et ne fait pas partie de la CI.
- [Plan Jalon 3](jalon3-plan.md) et [vidéos J3](videos-jalon3.md).

### Évolution visible de l'interface

Les captures T5 ont été prises le 12 décembre 2026, en cours de Jalon 3 : le menu admin affichait déjà les vues de gestion des congés, des horaires, des poinçons, des rapports et des banques de vacances.

![Menu employé au 12 décembre (en cours de J3)](captures/T5_menu_employe.png)

![Menu admin au 12 décembre (en cours de J3)](captures/T5_menu_admin.png)

L'interface de fin de J3 montre la page d'accueil avec les actions de pointage, de congés et de gestion, dont la gestion des utilisateurs, le formulaire de nouvelle demande et la gestion des poinçons.

![Accueil VetTime après les ajouts J3](captures/Main_Vet_Nouveau.jpg)

![Nouvelle demande de congé après les ajouts J3](captures/Main_Vet_Conge.jpg)

![Gestion des poinçons après les ajouts J3](captures/Main_Vet_Gestion.jpg)

Une limite de cet historique doit aussi être nommée : plusieurs PR ont été ouvertes et fusionnées rapidement, et les commits ont parfois été regroupés juste avant l'intégration. Pour le J4, je veux ouvrir les PR plus tôt, attendre la CI verte avant de fusionner et faire des commits plus réguliers au fil du travail. Les corrections apportées entre le 17 et le 28 décembre (récit Git, transcriptions, ADR-007, captures) ont en partie été poussées directement sur `main`, sans PR. C'est la même limite. La finalisation de ce billet est passée par une PR, avec une CI verte avant la fusion.

### Revue de la gestion des employés

Après la création des comptes employés, j'ai relu la fonctionnalité avec Hermes. Les tests étaient verts, mais Hermes a fait une observation que je n'avais pas prévue : rien ne permettait de désactiver un employé qui quittait la clinique. Ce n'était pas un bogue dans ce qui avait été livré ; c'était un besoin que le premier périmètre ne couvrait pas.

J'ai décidé de conserver l'historique de présence et de congés plutôt que de supprimer la fiche. Nous avons préparé un contrat M2 avant de toucher au code : désactivation avec `actif=False`, confirmation, CSRF et interdiction de désactiver son propre compte.

J'ai aussi soulevé une question pendant cette revue : une session déjà ouverte resterait-elle valable après la désactivation ? J'ai demandé une vérification du contrôle de `actif` à chaque requête protégée, puis retenu la correction minimale. Cela m'a rappelé qu'une fonctionnalité peut réussir ses tests sans couvrir tous les scénarios réels.

## 2. Un moment difficile : le backfill d'une banque de vacances

### Symptôme

Lors du développement de la banque de vacances, nous devions ajouter de nouvelles
colonnes à la base de données pour distinguer les journées accordées des journées
reportées. Pendant les vérifications, Hy4 a découvert qu'un employé avait un solde
négatif de **-22,50 jours**. La somme des soldes était de **5,50 jours** sur 10 banques.

### Localisation

La première version de la migration copiait directement le solde actuel dans la
nouvelle colonne `jours_alloues`. Le problème, c'est que cette opération aurait
donné une allocation annuelle négative à cet employé, ce qui n'avait pas de sens.
Nous avons donc testé la migration sur une copie temporaire des données avant de
toucher à la vraie base. Le test a confirmé le problème : la copie temporaire produisait
`min(jours_alloues) = -22,50`.

### Preuves de la découverte

La découverte a été faite par une vérification SQL en lecture seule, pas avec un
débogueur graphique. La requête suivante a révélé le solde négatif :

```sql
SELECT min(solde_actuel), max(solde_actuel) FROM banques_vacances;
```

Elle a retourné **-22,50 / 12,00**. La table contenait **10 lignes**, dont 4 avec
un solde non nul. Les trois commits de migration ont des rôles distincts :

- `c22f4a8` : ajout des colonnes et première version du backfill avec
  `jours_alloues = solde_actuel` ;
- `8ce1d87` : correction de la migration pour la base `SQL_ASCII` ;
- `d343950` : backfill technique avec `CASE WHEN solde_actuel > 0 ... ELSE 0`,
  sans modification de `solde_actuel`.

La migration a été validée sur deux schémas temporaires contenant une copie des
10 lignes : avec l'ancien backfill, `min(jours_alloues)` restait `-22,50` ; avec
la correction, il passe à `0,00`, tandis que la somme des soldes reste `5,50`.
Les schémas temporaires ont ensuite été supprimés. Le solde historique négatif
a été conservé. La transcription T6 garde les messages et les résultats de cette
vérification.

### Correction

```sql
UPDATE banques_vacances
SET jours_alloues = CASE WHEN solde_actuel > 0 THEN solde_actuel ELSE 0 END,
    jours_reportes = 0
WHERE jours_alloues = 0
  AND solde_actuel <> 0;
```

![Correction du backfill dans la migration SQL](captures/Capture_Fix_J3.jpg)

*Capture du fichier `migrations/001_banques_vacances_attribution.sql` corrigé dans l'éditeur : la ligne `CASE WHEN solde_actuel > 0 ... ELSE 0` remplace l'ancien `jours_alloues = solde_actuel`. Le symptôme, la localisation par SQL et ce que j'ai compris sont détaillés ci-dessus.*

Après correction, les 10 banques étaient toujours présentes et la somme des soldes
était demeurée à **5,50 jours**. Aucun solde n'a été modifié.

### Ce que j'ai compris

Une migration peut sembler simple sur papier, mais il faut tenir compte des données
déjà enregistrées. J'ai aussi appris qu'il est important de faire une sauvegarde et
de vérifier les résultats sur une copie avant de modifier une base de données existante.

Au Jalon 2, le professeur avait signalé que les banques de congés ne gardaient ni
historique ni mouvements. Nous avons étudié le modèle ledger décrit dans l'ADR-006,
mais nous avons limité le Jalon 3 à l'attribution annuelle manuelle et à la protection
contre les modifications concurrentes, afin de sécuriser d'abord la règle métier
validée avec la cliente. L'historique complet des mouvements reste à développer. Le
ledger demeure une solution documentée pour la suite, pas une approche définitivement
écartée.

Brouillon factuel complet : [blogue-j3-candidats.md](blogue-j3-candidats.md).

## 3. Un problème de gestion du code source : conflit lors d'un rebase

### État avant

Pendant le développement de VetTime, j'ai rencontré un problème avec Git après avoir
modifié le fichier `docs/ia-interactions.md` directement sur GitHub, alors qu'une autre
version existait sur mon ordinateur. Quand j'ai voulu synchroniser mon travail, Git a
rejoué mon commit local `856b109` sur le commit GitHub `46f921f`. Les deux versions
avaient changé le même fichier : `46f921f` remplaçait l'exemple du mot de passe par
des astérisques et retirait une ligne de transcription dupliquée, tandis que `856b109`
remplaçait le même exemple par `MonMotDePasse` sans retirer cette ligne dupliquée.
Git ne pouvait pas décider automatiquement laquelle conserver.

Cet incident est survenu le 17 novembre 2026, pendant la préparation du Jalon 2. Je l'analyse ici parce que mon premier récit était inexact. L'incident de la PR #31, plus bas, est survenu pendant le Jalon 3.

### Commandes utilisées

Ces commandes m'ont été proposées par Hermes ; je les ai exécutées moi-même dans le terminal du serveur.

```
git checkout --theirs docs/ia-interactions.md
```
/
```
git add docs/ia-interactions.md
```
/
```
GIT_EDITOR=true git rebase --continue
```
/
```
git push
```

### Ce que fait réellement `--theirs`

Pendant un rebase, `--ours` désigne la branche sur laquelle on rebase, donc ici le
commit GitHub `46f921f`. `--theirs` désigne le commit local que Git rejoue, donc ici
`856b109`. C'est l'inverse du raisonnement qu'on applique pendant un merge.

En utilisant `--theirs`, j'ai donc conservé ma version locale, et non la version
provenant de GitHub. Hermes l'avait pourtant précisé au moment du conflit. Je l'ai
mal retenu, et dans mon premier brouillon du blogue, j'ai écrit que j'avais gardé
la version GitHub. C'est en relisant l'historique pendant l'audit du Jalon 3 que
j'ai compris mon erreur et corrigé ce récit.

### État après et leçon

Le commit rebasé `dcdc986` a été créé sur `46f921f`, puis poussé sur `main`. Son
contenu correspond à `856b109` : `MonMotDePasse` et la ligne dupliquée ont été
conservés, tandis que les deux corrections de `46f921f` ont été écrasées. Le vrai
secret n'était plus présent dans aucune des deux versions ; mon erreur était donc
dans l'explication du conflit, pas dans la protection du document.

Depuis cet épisode, je vérifie le diff après chaque résolution de conflit au lieu de
me fier seulement au nom de l'option utilisée. J'évite aussi de modifier le même
fichier à deux endroits sans synchroniser le dépôt entre les modifications.

Journal pertinent : [problemes.md](problemes.md), entrée #5.

### Un incident J3 : la PR #31 fusionnée avec la CI rouge

Le J3 a aussi connu un incident Git plus récent que le rebase. La PR #31 a été ouverte le 11 décembre 2026 à 00:15:13 UTC et fusionnée à 00:15:27 UTC. Les checks `lint` et `test` de son commit `af170ed9cfe7e6d5fcb234383077522ac99148c1` étaient en échec ; le merge `72b11f0052d670346c65d86f9c332f7fdb80e370` a donc laissé `main` avec `lint` et `test` en échec.

La PR #32 a été ouverte à 00:30:34 UTC et fusionnée à 00:30:47 UTC. Ses checks `test`, `lint` et `docker` étaient verts, et tous les check-runs de son merge `a7523ebd2c0f43bfe3b5734a3aa8fa435929af8e` l'étaient aussi. Les commandes de vérification utilisées pendant l'audit étaient :

```
git show --stat 72b11f0
```

/

```
git show --stat a7523eb
```

Ce que j'en retiens : une PR doit attendre la CI verte avant d'être fusionnée, et le statut de `main` doit être revérifié après le merge. C'est une pratique que je veux appliquer dès le J4.

## 4. Si je recommençais depuis le début

Avec ce que j'ai appris depuis le début du projet, je ferais certains choix différemment.

Premièrement, j'intégrerais **Alembic** dès le début pour mieux gérer les migrations
PostgreSQL. Les modifications apportées à la base m'ont fait comprendre l'importance
d'un suivi versionné des changements de schéma. Les scripts SQL ont fonctionné, mais
Alembic aurait rendu le suivi plus clair.

Deuxièmement, j'exploiterais davantage l'intégration de **Pydantic** avec FastAPI pour
centraliser la validation des données. Plusieurs validations ont été ajoutées
directement dans les routes au fil du développement ; une séparation plus rigoureuse
dès le départ aurait rendu le code plus facile à maintenir et à tester.

Troisièmement, une réflexion sur le choix de l'interface.

Au départ, j'avais retenu HTMX avec Jinja2 pour développer l'interface de VetTime.
Cependant, en examinant le code réellement produit, j'ai constaté que nous utilisions
uniquement Jinja2, des formulaires HTML classiques et du CSS local.

Cette découverte m'a fait réaliser qu'il existe une différence entre une technologie
prévue dans l'architecture et une technologie réellement utilisée dans l'application.
Si je recommençais, je documenterais plus clairement cette distinction et je n'ajouterais
une technologie comme HTMX que lorsqu'un besoin concret le justifie.

## 5. Preuves et transcriptions

- [Index des cinq transcriptions publiées](transcriptions-ia.md) (T1, T4, T5, T6, T7) ; trois sont mises en avant ci-dessous.
- [T1 — Débogage de la CI test / lint / Docker](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b)
- [T6 — Backfill des banques de vacances](https://gist.github.com/stephanedgno-pixel/be9a3da3981e195c04c58cc28a582276)
- [T7 — Désactivation des employés et sessions ouvertes](https://gist.github.com/stephanedgno-pixel/b20e9cb694ea69ccfc5d03bb1afb4880)
- [Vidéos J3](videos-jalon3.md)
- [Historique des problèmes](problemes.md), [authentification](problemes-auth.md), [horaires](problemes-horaire.md), [pointage](problemes-pointage.md)
- [Journal des décisions](jalon3-plan.md)

## 6. Preuves de session — transcriptions et captures

Pour montrer que j'ai vérifié le travail de l'IA au lieu de l'accepter aveuglément, je publie trois extraits de session anonymisés. Les mots de passe, courriels de test, adresses IP et chemins locaux ont été retirés ; le `#` et le `%23` sont conservés comme placeholders parce qu'ils sont l'objet de la leçon.

- **[T1 — Débogage de la CI](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b)** : le commit disait « lint+docker », mais GitHub n'affichait qu'un job `test`. J'ai signalé que seul le job `test` apparaissait. Hermes a lu le fichier `ci.yml` sur le serveur et posé le diagnostic : le heredoc n'avait pas écrit le fichier. J'ai exécuté la correction `printf` qu'il proposait, poussé le commit, puis vérifié dans GitHub Actions que les trois jobs étaient verts. Captures : [avant correction](captures/T1_avant_1_job_test.png) · [après correction](captures/T1_apres_3_jobs_verts.png).
- **[T6 — Backfill des banques de vacances](https://gist.github.com/stephanedgno-pixel/be9a3da3981e195c04c58cc28a582276)** : j'ai exigé une validation complète avant toute modification de la base (compatibilité, sauvegarde, conservation des données, smoke test). Hermes a testé la migration sur une copie réelle de la table et découvert qu'un solde de -22,50 jours deviendrait une allocation négative. J'ai autorisé uniquement la correction de la ligne du backfill. Hermes l'a appliquée, puis a refait la vérification sur une copie : 10 lignes, somme de 5,50 inchangée, solde négatif conservé. J'ai examiné ces résultats avant d'autoriser la migration sur la base de développement.
- **[T7 — Désactivation des employés et sessions ouvertes](https://gist.github.com/stephanedgno-pixel/b20e9cb694ea69ccfc5d03bb1afb4880)** : en révisant la gestion des employés, j'ai soulevé le problème des sessions déjà ouvertes après désactivation. Hermes a vérifié que `get_current_user` ne contrôlait pas `actif` et la correction minimale a été ajoutée au contrat M2 avant implémentation.

Ces expériences m'ont appris à demander des preuves concrètes dans le dépôt et à vérifier le comportement réel de l'application avant de considérer une correction comme terminée.

> Note : les captures réelles ne contiennent aucun secret. Le nom d'utilisateur GitHub visible dans la première capture est public sur le dépôt.
