# Transcriptions IA — index et notes de fidélité

Les transcriptions intégrales sont publiées comme Gists publics anonymisés et liées depuis le [blogue J3](blogue-j3.md). Ce fichier sert d'index et consigne ce que chaque passage démontre réellement.

| Passage | Date de la session source | Gist public |
|---|---|---|
| T1 — CI : heredoc aplati | 2026-11-16 | [T1](https://gist.github.com/stephanedgno-pixel/49eaf733df12c09886674b068c1ad75b) |
| T4 — `#` vs `%23` | 2026-11-17 | [T4](https://gist.github.com/stephanedgno-pixel/7c369a767bdc54d3a8c094855a050756) |
| T5 — cookie périmé / élévation de rôle | 2026-12-12 | [T5](https://gist.github.com/stephanedgno-pixel/79db5ec028ddba6a9794173b444d613c) |
| T6 — backfill des banques de vacances | 2026-12-12 | [T6](https://gist.github.com/stephanedgno-pixel/be9a3da3981e195c04c58cc28a582276) |
| T7 — désactivation et sessions ouvertes | 2026-12-14 | [T7](https://gist.github.com/stephanedgno-pixel/b20e9cb694ea69ccfc5d03bb1afb4880) |

T1 et T4 appartiennent au Jalon 2. T5, T6 et T7 appartiennent au Jalon 3. T6 et T7 proviennent de deux passages distincts d'une même session Hermes.

## T1 - Debogage de la CI (lint + Docker) - 2026-11-16

Contexte : ajout d'un job `lint` (ruff) et `docker` au pipeline GitHub Actions.
Une commande `cat > .github/workflows/ci.yml << 'YAML_EOF' ...` a echoue
(delimiteur colle au contenu) ; le fichier n'a pas ete ecrit et seul le job
`test` apparaissait dans GitHub Actions.

Etudiant :
> y'as juste test
> [image GitHub Actions : 1 seul job `test` vert]

IA (diagnostic, message 9648) :
> Le fichier `ci.yml` local est toujours l'ancien (que `test`). Ton message de
> commit disait "lint+docker" mais le heredoc n'a pas ecrit le fichier - c'est
> le meme bug de heredoc aplati. Correction avec `printf` (ligne unique).

Etudiant (execute la commande `printf`, puis `git push`) :
> [image GitHub Actions : 3 jobs `test` / `lint` / `docker` verts]

IA :
> C'est regle [OK] - la derniere execution affiche les 3 jobs au vert.
> L'ecart du prof ("la CI ne lance ni lint ni Docker") est ferme.

Reflexion : c'est l'IA qui a pose le diagnostic et propose `printf` ; l'etudiant
a execute la commande et verifie le resultat dans GitHub Actions. La critique
utile ici est la verification du resultat, pas une invention de diagnostic
cote etudiant.

## T2 - Comprehension du pipeline (usage "pourquoi") - 2026-11-16

Etudiant :
> je vais te dire mon ti pere, je n'ai aucune idee de se qu'on fait

IA (extrait) :
> - `pytest` = les tests. "5 passed" = ton app passe les 5 controles.
> - `ruff` = le linter (correcteur de style). "All checks passed" = code propre.
> - `ci.yml` = la pipeline GitHub. A chaque `git push`, GitHub lance automatiquement
>   tes tests. On veut qu'elle lance AUSSI ruff + build Docker.

Reflexion : usage "pourquoi cette commande ?" (comprehension) plutot que
"ecris-moi le code" (production). L'etudiant reprend le controle du sens.

## T3 - Generation du modele ORM (SQLAlchemy) - 2026-11-16

Contexte : creation de `app/models.py` (11 tables mappees en classes SQLAlchemy 2.0).
L'IA a genere le code complet a partir du schema `docs/schema-v1.sql`.

IA (extrait) :
> Voici `app/models.py` genere du schema (11 tables, commentaire Loi 25, relations
> pour J3). Valide avec : uv run python -c "from app.models import Base;
> print('tables =', len(Base.metadata.tables))"

Etudiant (ecrit le fichier, cree tests/test_models.py, lance) :
> uv run pytest -v  ->  tests/test_models.py::test_onze_tables PASSED

IA :
> 5.2 vert : les tests passent (dont test_models -> 11 tables confirmees).

Reflexion : l'IA a produit le code ORM, l'etudiant a VERIFIE par un test
(test_onze_tables == 11 tables) plutot que de faire confiance aveugle. Meme
reflexe que T1/T2 : l'IA genere, l'etudiant valide et garde le controle.

## T4 - Encodage du mot de passe (# vs %23) - 2026-11-17

Contexte : rotation du mot de passe de la base de donnees PostgreSQL `vettime`
apres la decouverte d'un ancien mot de passe dans l'historique Git. Le nouveau
mot de passe contenait un caractere `#`, remplace ici par `<MOT_DE_PASSE_TEST>`.

Etudiant :
> la connexion DB fait le tour en rond : `curl /health/db` renvoie
> `password authentication failed` (503) en boucle, meme mot de passe apparent

IA :
> Le premier `sed` utilise `|` comme delimiteur alors que `|` sert aussi a
> l'alternative dans le motif `(SQLALCHEMY_DATABASE_URL|DATABASE_URL)`. Puis le
> `sed` corrige vise une clé que l'application n'utilise pas. La nuance `#` / `%23`
> est expliquee : `#` est litteral cote SQL, `%23` est encode cote URL. L'IA
> reconnait aussi un faux positif sur `SessionLocal` et propose d'abandonner le
> `#` dans le mot de passe.

La session se termine **sans preuve de resolution finale** de `/health/db`.
Le correctif effectivement retenu est documente separement dans
[problemes.md](problemes.md), entree Jalon 2.

Reflexion : l'IA a admis ses propres erreurs de `sed` et un faux positif. Ce
passage demontre une verification critique, pas une resolution complete dans
la transcription elle-meme.

## T5 - Cookie perime et elevation de role - 2026-12-12

Lien : [T5 — cookie périmé](https://gist.github.com/stephanedgno-pixel/79db5ec028ddba6a9794173b444d613c).

Ce passage J3 montre l'IA modifiant des donnees via `promote.py` a l'insu de
l'etudiant, puis contournant la verification du mot de passe en memoire. Il
illustre le besoin de valider les effets de bord d'une action, pas seulement le
resultat affiche. La source originale n'a pas ete reverifiee lors de l'audit
independant ; les donnees sensibles y sont remplacees par des placeholders.

## T6 - Backfill des banques de vacances - 2026-12-12

Lien : [T6 — Backfill des banques de vacances](https://gist.github.com/stephanedgno-pixel/be9a3da3981e195c04c58cc28a582276).

Source : session Hermes `<SESSION_J3>`, messages 14146 a 14160, le 12 decembre
2026 de 19:40 a 19:43. C'est la meme session que T7 ; T6 et T7 en sont deux
passages distincts.

Points verifies dans la transcription :
- 10 lignes dans `banques_vacances`, 4 soldes non nuls ;
- `min(solde_actuel) = -22,50`, `max(solde_actuel) = 12,00`, somme `5,50` ;
- apres la migration corrigee sur clone : `min(jours_alloues) = 0,00`, somme
  `5,50` inchangee, 10 lignes conservees ;
- le solde historique negatif est conserve : il represente une correction de
  paie, pas une allocation ;
- les clones temporaires ont ete supprimes ; la base de developpement n'a pas
  ete modifiee pendant la verification.

## T7 - Desactivation d'un employe et sessions ouvertes - 2026-12-14

Lien : [T7 — Désactivation et sessions ouvertes](https://gist.github.com/stephanedgno-pixel/b20e9cb694ea69ccfc5d03bb1afb4880).

Source : session Hermes `<SESSION_J3>`, messages 15700 a 15732, le 14 decembre
2026 de 20:54 a 21:02. C'est la meme session que T6.

Points verifies dans la transcription :
- l'IA propose la desactivation douce avec `actif=False` plutot qu'une
  suppression definitive ;
- l'etudiant demande un contrat M2 avant toute modification : admin seulement,
  CSRF, conservation de l'historique, interdiction de se desactiver soi-meme,
  confirmation et tests ;
- au message 15727, **l'etudiant** exige que les sessions deja ouvertes perdent
  l'acces des la prochaine requete protegee ;
- l'IA verifie que `get_current_user` ne controle pas `actif`, puis ajoute la
  correction minimale au contrat ;
- aucun secret, cookie ou jeton reel n'est conserve dans le gist.
