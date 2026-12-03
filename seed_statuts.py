from dotenv import load_dotenv

from app.database import SessionLocal
from app.models import StatutJournee

# Charge .env (DATABASE_URL + SECRET_KEY)
load_dotenv()

db = SessionLocal()

# Jeu de statuts de reference pour les horaires (quart planifie)
STATUTS = ["Planifié", "Congé", "Maladie", "Formation", "Absence"]

for libelle in STATUTS:
    existe = db.query(StatutJournee).filter(StatutJournee.libelle == libelle).first()
    if existe:
        print(f"[seed] statut deja present: {libelle} (id={existe.id_statut})")
    else:
        s = StatutJournee(libelle=libelle)
        db.add(s)
        db.commit()
        print(f"[seed] statut cree: {libelle}")

db.close()
