from dotenv import load_dotenv

from app.database import SessionLocal
from app.models import Employe, Poincon, Utilisateur


def main():
    load_dotenv()
    db = SessionLocal()
    TEST_EMAILS = (
        "verify-poincon-adm@vettime.local",
        "verify-poincon-emp@vettime.local",
    )

    usr_ids = [
        u.id_utilisateur
        for u in db.query(Utilisateur)
        .filter(Utilisateur.email.in_(TEST_EMAILS))
        .all()
    ]

    # Preuve avant cleanup
    p = db.query(Poincon).filter(Poincon.id_utilisateur.in_(usr_ids)).first()
    if p:
        print(
            f"[preuve] poincon test -> id={p.id_poincon} "
            f"type={p.type_poincon} horodatage={p.horodatage}"
        )
    else:
        print("[preuve] aucun poincon test")

    # 1. Supprimer les poincons test (commit avant users/employes)
    n = db.query(Poincon).filter(Poincon.id_utilisateur.in_(usr_ids)).delete()
    print(f"[cleanup] poincons supprimes: {n}")
    db.commit()

    # 2. Supprimer employes + users test
    ne = db.query(Employe).filter(Employe.utilisateur_id.in_(usr_ids)).delete()
    print(f"[cleanup] employes supprimes: {ne}")
    nu = db.query(Utilisateur).filter(Utilisateur.email.in_(TEST_EMAILS)).delete()
    print(f"[cleanup] utilisateurs supprimes: {nu}")
    db.commit()

    reste_p = db.query(Poincon).filter(Poincon.id_utilisateur.in_(usr_ids)).count()
    reste_u = db.query(Utilisateur).filter(Utilisateur.email.in_(TEST_EMAILS)).count()
    print(f"[verif] poincons_test={reste_p} users_test={reste_u}")
    db.close()


if __name__ == "__main__":
    main()
