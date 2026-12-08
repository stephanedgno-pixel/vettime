from dotenv import load_dotenv

from app.database import SessionLocal
from app.models import Employe, Horaire, Poincon, Utilisateur


def main():
    load_dotenv()
    db = SessionLocal()
    TEST = ("verify-rapport-adm@vettime.local", "verify-rapport-emp@vettime.local")
    uids = [
        u.id_utilisateur
        for u in db.query(Utilisateur).filter(Utilisateur.email.in_(TEST)).all()
    ]
    emp_ids = [
        e.id_employe
        for e in db.query(Employe).filter(Employe.utilisateur_id.in_(uids)).all()
    ]

    p = db.query(Poincon).filter(Poincon.id_utilisateur.in_(uids)).first()
    print("preuve poincon:", p.id_poincon if p else None)

    n = db.query(Poincon).filter(Poincon.id_utilisateur.in_(uids)).delete()
    print("poincons supprimes:", n)
    db.commit()

    nh = db.query(Horaire).filter(Horaire.id_employe.in_(emp_ids)).delete()
    print("horaires supprimes:", nh)
    db.commit()

    ne = db.query(Employe).filter(Employe.utilisateur_id.in_(uids)).delete()
    nu = db.query(Utilisateur).filter(Utilisateur.email.in_(TEST)).delete()
    print("employes supprimes:", ne, "users supprimes:", nu)
    db.commit()

    print(
        "verif poincons=",
        db.query(Poincon).filter(Poincon.id_utilisateur.in_(uids)).count(),
        "users=",
        db.query(Utilisateur).filter(Utilisateur.email.in_(TEST)).count(),
    )
    db.close()


if __name__ == "__main__":
    main()
