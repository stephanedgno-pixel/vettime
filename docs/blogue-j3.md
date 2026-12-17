# Blogue J3 — Évolution et rigueur depuis le Jalon 2

Comme je viens du domaine électrique et que la programmation est nouvelle pour moi,
j'ai parfois eu de la difficulté à suivre le rythme de l'IA. Depuis le Jalon 2,
j'ai appris à reprendre le contrôle du développement en exigeant de comprendre et
de valider les décisions avant de laisser l'IA modifier le projet.

## 1. Ce qui a bien fonctionné depuis le Jalon 2

Depuis le Jalon 2, je trouve que ma façon de travailler s'est beaucoup améliorée.
J'ai commencé à développer VetTime par petites étapes, en utilisant des branches Git
et des commits distincts pour chaque fonctionnalité. Cette méthode m'a permis de
mieux suivre les modifications et de comprendre ce qui était réellement terminé.
Les validations ont aussi été très utiles. Par exemple, les tests E2E ont permis de
découvrir des problèmes que les vérifications habituelles n'avaient pas détectés.
J'ai également appris l'importance de sauvegarder la base PostgreSQL et de tester
une restauration avant d'appliquer une migration. Ce sont des précautions que je
ne pensais pas nécessairement à prendre au début du projet.

Preuves concrètes :

- Passage de **11 à 13 tables** sans rupture du schéma : [schéma](schema-v1.sql) et [modèles](../app/models.py).
- **17 issues fermées**, **17 PR fusionnées**, branches nommées et PR avec description.
- Board [VetTime — Jalon 3](https://github.com/users/stephanedgno-pixel/projects/4) et milestones `J1` à `J4`.
- Migrations `001` et `002` précédées d'un `pg_dump` et d'un test de restauration isolé.
- Correction de la concurrence des congés, vérifiée en PostgreSQL à deux sessions (aucun incrément de `version` perdu).
- [Plan Jalon 3](jalon3-plan.md) et [vidéos J3](videos-jalon3.md).

### Revue de la gestion des employés

Après la création des comptes employés, j'ai relu la fonctionnalité avec Hermes. Les tests étaient verts, mais Hermes a fait une observation que je n'avais pas prévue : rien ne permettait de désactiver un employé qui quittait la clinique. Ce n'était pas un bogue dans ce qui avait été livré ; c'était un besoin que le premier périmètre ne couvrait pas.

J'ai décidé de conserver l'historique de présence et de congés plutôt que de supprimer la fiche. Nous avons préparé un contrat M2 avant de toucher au code : désactivation avec `actif=False`, confirmation, CSRF et interdiction de désactiver son propre compte.

Hermes a aussi soulevé une question pendant cette revue : une session déjà ouverte resterait-elle valable après la désactivation ? J'ai demandé une vérification du contrôle de `actif` à chaque requête protégée, puis retenu la correction minimale. Cela m'a rappelé qu'une fonctionnalité peut réussir ses tests sans couvrir tous les scénarios réels.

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
toucher à la vraie base. Le test a confirmé le problème : la clone produisait
`min(jours_alloues) = -22,50`.

### Correction

```sql
UPDATE banques_vacances
SET jours_alloues = CASE WHEN solde_actuel > 0 THEN solde_actuel ELSE 0 END,
    jours_reportes = 0
WHERE jours_alloues = 0
  AND solde_actuel <> 0;
```

Après correction, les 10 banques étaient toujours présentes et la somme des soldes
était demeurée à **5,50 jours**. Aucun solde n'a été modifié.

### Ce que j'ai compris

Une migration peut sembler simple sur papier, mais il faut tenir compte des données
déjà enregistrées. J'ai aussi appris qu'il est important de faire une sauvegarde et
de vérifier les résultats sur une copie avant de modifier une base de données existante.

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

### Commandes utilisées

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
provenant de GitHub. Sur le moment, je pensais avoir gardé la version de GitHub.
C'est seulement en relisant l'historique lors de notre audit indépendant du Jalon 3
que j'ai compris cette subtilité et corrigé mon récit.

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

- [Transcriptions T1, T4 et T5](transcriptions-ia.md) — trois gists publics anonymisés.
- [T1 — Débogage de la CI test / lint / Docker](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b)
- [T4 — Encodage du mot de passe `#` vs `%23`](https://gist.github.com/stephanedgno-pixel/7c369a767bdc54d3a8c094855a050756)
- [T5 — Session admin et cookie périmé](https://gist.github.com/stephanedgno-pixel/79db5ec028ddba6a9794173b444d613c)
- [Vidéos J3](videos-jalon3.md)
- [Historique des problèmes](problemes.md), [authentification](problemes-auth.md), [horaires](problemes-horaire.md), [pointage](problemes-pointage.md)
- [Journal des décisions](jalon3-plan.md)

## 6. Preuves de session — transcriptions et captures

Pour montrer que j'ai vérifié le travail de l'IA au lieu de l'accepter aveuglément, je publie trois extraits de session anonymisés. Les mots de passe, courriels de test, adresses IP et chemins locaux ont été retirés ; le `#` et le `%23` sont conservés comme placeholders parce qu'ils sont l'objet de la leçon.

- **[T1 — Débogage de la CI](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b)** : le commit disait « lint+docker », mais GitHub n'affichait qu'un job `test`. Avec l'aide de Hermes, j'ai retracé le problème jusqu'au fichier `ci.yml`. Les vérifications ont montré que le heredoc avait échoué, puis une correction utilisant `printf` a permis de rétablir les trois jobs. Captures : [avant correction](captures/T1_avant_1_job_test.png) · [après correction](captures/T1_apres_3_jobs_verts.png).
- **[T4 — Encodage du mot de passe](https://gist.github.com/stephanedgno-pixel/7c369a767bdc54d3a8c094855a050756)** : avec l'aide de Hermes, j'ai compris que le test `SessionLocal()` donnait un faux positif — SQLAlchemy ouvrait la connexion paresseusement. Le vrai `/health/db` a révélé l'erreur, puis la vérification a identifié la clé `SQLALCHEMY_DATABASE_URL` et le piège `#` / `%23`.
- **[T5 — Session admin et cookie périmé](https://gist.github.com/stephanedgno-pixel/79db5ec028ddba6a9794173b444d613c)** : le rôle était passé à `admin` dans PostgreSQL, mais mon navigateur affichait encore le menu employé. Avec l'aide de Hermes, j'ai fait vérifier le rôle en base et tester le chemin de login sans réutiliser le mot de passe ; le code était correct, la session était périmée. Captures : [menu employé](captures/T5_menu_employe.png) · [menu admin](captures/T5_menu_admin.png).

Ces expériences m'ont appris à demander des preuves concrètes dans le dépôt et à vérifier le comportement réel de l'application avant de considérer une correction comme terminée.

> Note : les captures réelles ne contiennent aucun secret. Le nom d'utilisateur GitHub visible dans la première capture est public sur le dépôt.
