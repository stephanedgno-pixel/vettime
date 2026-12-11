"""Generation du rapport de presence (Issue #8 / M1) + discordances (Issue #9 / M1).

Rapport de presence (lecture seule) : pour une periode et un ou tous les
employes, calcule par semaine :
  - heures travaillees (depuis les poincons)
  - heures prevues (depuis les horaires planifies)
  - retards (1ere entree vs heure_debut)
  - ecart prevu vs reel
  - heures supplementaires (> 40 h/sem, spec #8)

Issue #9 (M1) : chaque ligne de semaine expose ses jours discordants
(horaire planifie vs heures reellement travaillees, ecart != 0). Chaque jour
discordant porte une empreinte SHA-256 des donnees ayant servi au calcul et
l'etat d'approbation (a_approuver / approuve / perime). L'approbation est
enregistree cote serveur (route /gestion/rapports/approbations) ; si les
donnees changent, l'empreinte stockee ne correspond plus -> statut perime.

La remuneration / facteur 1.5x n'est PAS calculee ici (ajout possible
ulterieurement, cf. docs/questions-blanche.md #8).
"""

import hashlib
import json
from datetime import date, datetime, timedelta

from sqlalchemy.orm import joinedload

from app.heures import calculer_total_heures
from app.models import ApprobationDiscordance, Employe, Horaire, Poincon

SEUIL_HEURES_SUP_HEBDO = 40  # h ; spec #8 : H.S. = 1.5x au-dela de 40 h/sem


def _semaine(jour):
    annee, semaine, _ = jour.isocalendar()
    return (annee, semaine)


def empreinte_horaire(horaire, poincons_jour):
    """Empreinte SHA-256 des donnees ayant servi au calcul d'une discordance.

    Couvre l'horaire planifie ET les poincons du jour : toute modification
    (horaire ou poincon) change l'empreinte, meme si l'ecart final est
    identique. C'est le garde-fou d'integrite (cf. docs/issue9-...).
    """
    payload = {
        "id_employe": horaire.id_employe,
        "date_jour": str(horaire.date_jour),
        "heure_debut": str(horaire.heure_debut),
        "heure_fin": str(horaire.heure_fin),
        "id_statut": horaire.id_statut,
        "poincons": sorted(
            ({"h": str(p.horodatage), "t": p.type_poincon} for p in poincons_jour),
            key=lambda x: x["h"],
        ),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()


def calculer_retard(jour_poincons, heure_debut):
    """Retard = 1ere entree du jour - heure_debut planifiee (si positif)."""
    entrees = [p.horodatage for p in jour_poincons if p.type_poincon == "entree"]
    if not entrees or heure_debut is None:
        return timedelta()
    premiere = min(entrees)
    planifie = datetime.combine(premiere.date(), heure_debut)
    delta = premiere - planifie
    return delta if delta > timedelta() else timedelta()


def calculer_heures_prevues(horaires):
    """Somme des (heure_fin - heure_debut) des horaires planifies."""
    total = timedelta()
    for h in horaires:
        if h.heure_debut and h.heure_fin:
            total += datetime.combine(date.today(), h.heure_fin) - datetime.combine(
                date.today(), h.heure_debut
            )
    return total


def calculer_heures_sup(heures_hebdo):
    """Heures supp. = max(0, heures_hebdo - 40 h). Pas de remuneration ici."""
    if heures_hebdo > timedelta(hours=SEUIL_HEURES_SUP_HEBDO):
        return heures_hebdo - timedelta(hours=SEUIL_HEURES_SUP_HEBDO)
    return timedelta()


def generer_rapport(db, debut, fin, employe_ids=None):
    """Retourne la structure de rapport pour la periode [debut, fin].

    Chaque ligne de semaine porte 'jours' : la liste des jours discordants
    (horaire present + ecart journalier != 0) avec empreinte et statut
    d'approbation (Issue #9 / M1).
    """
    query = db.query(Employe)
    if employe_ids:
        query = query.filter(Employe.id_employe.in_(employe_ids))
    employes = query.order_by(Employe.nom, Employe.prenom).all()

    rapport = []
    for emp in employes:
        poincons = (
            db.query(Poincon)
            .filter(Poincon.id_utilisateur == emp.utilisateur_id)
            .filter(
                Poincon.horodatage >= datetime.combine(debut, datetime.min.time())
            )
            .filter(Poincon.horodatage <= datetime.combine(fin, datetime.max.time()))
            .all()
        )
        horaires = (
            db.query(Horaire)
            .filter(Horaire.id_employe == emp.id_employe)
            .filter(Horaire.date_jour >= debut)
            .filter(Horaire.date_jour <= fin)
            .all()
        )

        # Poincons indexes par jour (dans la periode).
        par_jour = {}
        for p in poincons:
            if debut <= p.horodatage.date() <= fin:
                par_jour.setdefault(p.horodatage.date(), []).append(p)

        # Approbations deja enregistrees pour cet employe (Issue #9).
        approvals = (
            db.query(ApprobationDiscordance)
            .options(joinedload(ApprobationDiscordance.approuve_par_user))
            .filter(ApprobationDiscordance.id_employe == emp.id_employe)
            .filter(ApprobationDiscordance.date_jour >= debut)
            .filter(ApprobationDiscordance.date_jour <= fin)
            .all()
        )
        appr_par_date = {a.date_jour: a for a in approvals}

        # Discordances par jour (horaire present + ecart != 0).
        disc_par_date = {}
        for h in horaires:
            jour_p = par_jour.get(h.date_jour, [])
            ht = calculer_total_heures(jour_p)
            hp = calculer_heures_prevues([h])
            ecart_j = ht - hp
            if ecart_j == timedelta():
                continue  # pas de discordance ce jour-la
            empreinte = empreinte_horaire(h, jour_p)
            exist = appr_par_date.get(h.date_jour)
            if exist is None:
                statut = "a_approuver"
                approuve_par = None
                approuve_le = None
            elif exist.empreinte_entrees == empreinte:
                statut = "approuve"
                if exist.approuve_par_user:
                    approuve_par = (
                        exist.approuve_par_user.nom_complet
                        or exist.approuve_par_user.email
                    )
                else:
                    approuve_par = f"#{exist.approuve_par_id}"
                approuve_le = exist.approuve_le
            else:
                statut = "perime"
                approuve_par = None
                approuve_le = None
            disc_par_date[h.date_jour] = {
                "date_jour": h.date_jour,
                "ecart": ecart_j,
                "empreinte": empreinte,
                "statut": statut,
                "approuve_par": approuve_par,
                "approuve_le": approuve_le,
            }

        par_sem = {}
        for p in poincons:
            if debut <= p.horodatage.date() <= fin:
                par_sem.setdefault(_semaine(p.horodatage.date()), []).append(p)

        lignes = []
        tot_trav = tot_prev = tot_retard = tot_sup = timedelta()
        for key in sorted(par_sem):
            ps = par_sem[key]
            ht = calculer_total_heures(ps)
            hs_sem = [h for h in horaires if _semaine(h.date_jour) == key]
            hp = calculer_heures_prevues(hs_sem)
            retard = timedelta()
            for h in hs_sem:
                jour_p = [p for p in ps if p.horodatage.date() == h.date_jour]
                retard += calculer_retard(jour_p, h.heure_debut)
            sup = calculer_heures_sup(ht)
            # Jours discordants de cette semaine (Issue #9).
            jours = [
                disc_par_date[d]
                for d in sorted(disc_par_date)
                if _semaine(d) == key
            ]
            lignes.append(
                {
                    "semaine": key,
                    "heures_travaillees": ht,
                    "heures_prevues": hp,
                    "retard": retard,
                    "ecart": ht - hp,
                    "heures_sup": sup,
                    "jours": jours,
                }
            )
            tot_trav += ht
            tot_prev += hp
            tot_retard += retard
            tot_sup += sup

        rapport.append(
            {
                "employe": emp,
                "lignes": lignes,
                "total_travaillees": tot_trav,
                "total_prevues": tot_prev,
                "total_retard": tot_retard,
                "total_ecart": tot_trav - tot_prev,
                "total_sup": tot_sup,
            }
        )
    return rapport
