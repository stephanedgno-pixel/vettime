"""Generation du rapport de presence (Issue #8 / M1).

Rapport de presence (lecture seule) : pour une periode et un ou tous les
employes, calcule par semaine :
  - heures travaillees (depuis les poincons)
  - heures prevues (depuis les horaires planifies)
  - retards (1ere entree vs heure_debut)
  - ecart prevu vs reel
  - heures supplementaires (> 40 h/sem, spec #8)

La remuneration / facteur 1.5x n'est PAS calculee ici (ajout possible
ulterieurement, cf. docs/questions-blanche.md #8).
"""

from datetime import date, datetime, timedelta

from app.heures import calculer_total_heures
from app.models import Employe, Horaire, Poincon

SEUIL_HEURES_SUP_HEBDO = 40  # h ; spec #8 : H.S. = 1.5x au-dela de 40 h/sem


def _semaine(jour):
    annee, semaine, _ = jour.isocalendar()
    return (annee, semaine)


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
    """Retourne la structure de rapport pour la periode [debut, fin]."""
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
            lignes.append(
                {
                    "semaine": key,
                    "heures_travaillees": ht,
                    "heures_prevues": hp,
                    "retard": retard,
                    "ecart": ht - hp,
                    "heures_sup": sup,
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
