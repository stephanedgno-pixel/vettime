# VetTime — Site du projet (INF1410)

Bienvenue sur le site du projet **VetTime**, plateforme web de gestion des présences,
horaires et congés pour cliniques vétérinaires (projet fil rouge INF1410 — TÉLUQ).

> Dépot de code : [github.com/stephanedgno-pixel/vettime](https://github.com/stephanedgno-pixel/vettime)

## Blogue technique

- [Blogue technique 1 — genèse et pivot du projet](blogue-technique-1.html)
- [Blogue technique 2 — décision architecturale et obstacles résolus](blogue-technique-2.html)

## Jalon 3 — développement

- [Tableau Projects — Jalon 3](https://github.com/users/stephanedgno-pixel/projects/4)
- [Blogue J3 — évolution et rigueur](blogue-j3.html)
- [Plan Jalon 3 — checklist et preuves](jalon3-plan.html)
- [Candidats de blogue J3 — récits de bugs](blogue-j3-candidats.html)
- [Vidéos J3 — transcriptions filmées](videos-jalon3.html)
- [Journal des problèmes](problemes.html)
- [Problèmes d'authentification](problemes-auth.html)
- [Problèmes d'horaires](problemes-horaire.html)
- [Problèmes de pointage](problemes-pointage.html)

## Dossier IA et transparence

- [Transcriptions de sessions IA (T1–T4)](transcriptions-ia.html)
- [Transcriptions publiées (T1, T4 et T5) — section 5 du blogue J3](blogue-j3.html#5-preuves-et-transcriptions)
- [Interactions IA — synthèse et leçons](ia-interactions.html)

## Documentation

- [Schéma de données commenté (v1.1)](schema-v1.sql)
- [Plan Jalon 2](jalon2-plan.html)
- [Questions validées avec la cliente](questions-blanche.html)
- [Problématique](problematique.html)
- [ADR-001 — Framework web](adr/adr-001.html)
- [ADR-002 — Base de données](adr/adr-002.html)
- [ADR-003 — Banques de congés/maladie](adr/adr-003.html)
- [ADR-004 — Authentification (sessions httpOnly + bcrypt + CSRF)](adr/adr-004.html)
- [ADR-005 — Organisation du code](adr/adr-005.html)
- [ADR-006 — Banques de congés : modèle ledger (proposé)](adr/adr-006.html)

## Déploiement

Application développée sur un ThinkCentre dédié (Docker Compose). Une exposition
publique via Cloudflare Tunnel est **prévue au Jalon 4** — non installée pour l'instant.
