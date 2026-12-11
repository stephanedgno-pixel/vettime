# ruff: noqa: E402
# cleanup_approbations_test.py — Issue #9 / M1 (E2E)
# Supprime les donnees de test creees par setup_approbations_test.py.
import os  # noqa: E402
import sys  # noqa: E402
from datetime import date, datetime  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from app.database import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    ApprobationDiscordance,
    Employe,
    Horaire,
    Poincon,
    Utilisateur,
)

TEST_ADMIN = "qa-admin@vettime.local"
TEST_EMP = "qa-emp@vettime.local"
TEST_DATE = date(2026, 11, 10)


def main():
    db = SessionLocal()
    try:
        admin = db.query(Utilisateur).filter(Utilisateur.email == TEST_ADMIN).first()
        emp_user = db.query(Utilisateur).filter(Utilisateur.email == TEST_EMP).first()
        n_approb = 0
        n_poin = 0
        n_hor = 0
        if emp_user:
            emp = (
                db.query(Employe)
                .filter(Employe.utilisateur_id == emp_user.id_utilisateur)
                .first()
            )
            if emp:
                n_approb = (
                    db.query(ApprobationDiscordance)
                    .filter(ApprobationDiscordance.id_employe == emp.id_employe)
                    .delete()
                )
                n_hor = (
                    db.query(Horaire)
                    .filter(Horaire.id_employe == emp.id_employe, Horaire.date_jour == TEST_DATE)
                    .delete()
                )
                n_poin = (
                    db.query(Poincon)
                    .filter(
                        Poincon.id_utilisateur == emp_user.id_utilisateur,
                        Poincon.horodatage
                        >= datetime.combine(TEST_DATE, datetime.min.time()),
                        Poincon.horodatage
                        <= datetime.combine(TEST_DATE, datetime.max.time()),
                    )
                    .delete()
                )
                db.query(Employe).filter(Employe.id_employe == emp.id_employe).delete()
        if emp_user:
            db.query(Utilisateur).filter(
                Utilisateur.id_utilisateur == emp_user.id_utilisateur
            ).delete()
        if admin:
            db.query(Utilisateur).filter(
                Utilisateur.id_utilisateur == admin.id_utilisateur
            ).delete()
        db.commit()
        print(
            f"Cleanup OK | approbations={n_approb} poincons={n_poin} "
            f"horaires={n_hor} | comptes retires"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
