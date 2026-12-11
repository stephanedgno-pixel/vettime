# ruff: noqa: E402
# setup_approbations_test.py — Issue #9 / M1 (E2E)
# Cree un admin de test, un employe de test, un horaire et des poincons
# produisant une discordance connue pour la date TEST_DATE.
import os  # noqa: E402
import sys  # noqa: E402
from datetime import date, datetime, time  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from app.database import SessionLocal  # noqa: E402
from app.models import Employe, Horaire, Poincon, Role, Utilisateur  # noqa: E402
from app.security import hash_password  # noqa: E402

TEST_ADMIN = "qa-admin@vettime.local"
TEST_ADMIN_PW = "Qa!Approb2026"
TEST_EMP = "qa-emp@vettime.local"
TEST_EMP_PW = "Qa!Emp2026"
TEST_DATE = date(2026, 11, 10)  # mardi


def main():
    db = SessionLocal()
    try:
        role_admin = db.query(Role).filter(Role.nom == "admin").first()
        role_emp = db.query(Role).filter(Role.nom == "employe").first()

        admin = db.query(Utilisateur).filter(Utilisateur.email == TEST_ADMIN).first()
        if admin is None:
            admin = Utilisateur(
                email=TEST_ADMIN,
                mot_de_passe_hash=hash_password(TEST_ADMIN_PW),
                id_role=role_admin.id_role,
                nom_complet="QA Admin",
                actif=True,
            )
            db.add(admin)
            db.flush()

        emp_user = (
            db.query(Utilisateur).filter(Utilisateur.email == TEST_EMP).first()
        )
        if emp_user is None:
            emp_user = Utilisateur(
                email=TEST_EMP,
                mot_de_passe_hash=hash_password(TEST_EMP_PW),
                id_role=role_emp.id_role,
                nom_complet="QA Employe",
                actif=True,
            )
            db.add(emp_user)
            db.flush()

        emp = (
            db.query(Employe).filter(Employe.utilisateur_id == emp_user.id_utilisateur).first()
        )
        if emp is None:
            emp = Employe(
                utilisateur_id=emp_user.id_utilisateur,
                nom="QA",
                prenom="Employe",
                poste="technicien",
            )
            db.add(emp)
            db.flush()

        horaire = (
            db.query(Horaire)
            .filter(Horaire.id_employe == emp.id_employe, Horaire.date_jour == TEST_DATE)
            .first()
        )
        if horaire is None:
            horaire = Horaire(
                id_employe=emp.id_employe,
                date_jour=TEST_DATE,
                heure_debut=time(9, 0),
                heure_fin=time(17, 0),
            )
            db.add(horaire)
            db.flush()

        # Poincons : entree 08:00 / sortie 17:00 -> 9h travaillees vs 8h planifiees
        # -> ecart +1h (discordance positive connue).
        existants = (
            db.query(Poincon)
            .filter(
                Poincon.id_utilisateur == emp_user.id_utilisateur,
                Poincon.horodatage
                >= datetime.combine(TEST_DATE, datetime.min.time()),
                Poincon.horodatage
                <= datetime.combine(TEST_DATE, datetime.max.time()),
            )
            .all()
        )
        if not existants:
            db.add(
                Poincon(
                    id_utilisateur=emp_user.id_utilisateur,
                    type_poincon="entree",
                    horodatage=datetime.combine(TEST_DATE, time(8, 0)),
                )
            )
            db.add(
                Poincon(
                    id_utilisateur=emp_user.id_utilisateur,
                    type_poincon="sortie",
                    horodatage=datetime.combine(TEST_DATE, time(17, 0)),
                )
            )
        db.commit()
        print(
            f"Setup OK | admin={TEST_ADMIN} emp_id={emp.id_employe} "
            f"date={TEST_DATE} -> ecart attendu +1.0 h"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
