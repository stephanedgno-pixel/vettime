from dotenv import load_dotenv

from app.database import SessionLocal
from app.models import Horaire, Utilisateur, StatutJournee


def main():
    load_dotenv()
    db = SessionLocal()
    TEST_DATE = "2026-12-15"

    # Preuve que la modification a persiste (avant cleanup)
    h = db.query(Horaire).filter(Horaire.date_jour == TEST_DATE).first()
    if h:
        print(
            f"[preuve] horaire test -> id={h.id_horaire} emp={h.id_employe} "
            f"debut={h.heure_debut} fin={h.heure_fin} statut={h.id_statut}"
        )
    else:
        print("[preuve] aucun horaire test trouve")

    # 1. Supprimer les horaires de test (commit avant de toucher users/employes
    #    pour respecter la cascade FK employes -> utilisateurs -> horaires)
    n = db.query(Horaire).filter(Horaire.date_jour == TEST_DATE).delete()
    print(f"[cleanup] horaires de test supprimes: {n}")
    db.commit()

    # 2. Supprimer les comptes de test (cascade DB vers employes, sans horaire restant)
    nu = db.query(Utilisateur).filter(Utilisateur.email.like("verify-horaire-%")).delete()
    print(f"[cleanup] utilisateurs de test supprimes: {nu}")
    db.commit()

    reste_h = db.query(Horaire).filter(Horaire.date_jour == TEST_DATE).count()
    reste_u = db.query(Utilisateur).filter(Utilisateur.email.like("verify-horaire-%")).count()
    statuts = db.query(StatutJournee).count()
    print(
        f"[verif] horaires_test_restants={reste_h} users_test_restants={reste_u} "
        f"statuts_journee={statuts}"
    )
    db.close()


if __name__ == "__main__":
    main()
