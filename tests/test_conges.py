import os
import tempfile
from datetime import date, timedelta

os.environ.setdefault("SECRET_KEY", "vettime-test-secret")
os.environ["VETTIME_HTTPS_ONLY"] = "false"
os.environ["DATABASE_URL"] = ""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

from app.database import get_db
from app.main import app
from app.models import (
    BanqueVacances,
    Base,
    DemandeConge,
    Employe,
    Role,
    Utilisateur,
)

GERANT_ID = 1
EMPLOYE_ROLE_ID = 2
EMPLOYE_USER_ID = 2
EMPLOYE_ID = 1
CSRF = "test-token"


def _session_gerant(request: Request):
    request.session["user_id"] = GERANT_ID
    request.session["csrf_token"] = CSRF
    return {"ok": True}


def _session_employe(request: Request):
    request.session["user_id"] = EMPLOYE_USER_ID
    request.session["csrf_token"] = CSRF
    return {"ok": True}


app.add_api_route("/__test_session_gerant", _session_gerant, methods=["GET"])
app.add_api_route("/__test_session_employe", _session_employe, methods=["GET"])


class Fixture:
    def __init__(self, solde=5):
        fd, path = tempfile.mkstemp(prefix="vettime_conge_", suffix=".db")
        os.close(fd)
        self.path = path
        self.engine = create_engine("sqlite:///" + path)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        self.sessions = []
        with self.Session() as db:
            db.add(Role(id_role=1, nom="gerant"))
            db.add(Role(id_role=EMPLOYE_ROLE_ID, nom="employe"))
            db.add(
                Utilisateur(
                    id_utilisateur=GERANT_ID,
                    email="g@test.local",
                    mot_de_passe_hash="x",
                    id_role=1,
                )
            )
            db.add(
                Utilisateur(
                    id_utilisateur=EMPLOYE_USER_ID,
                    email="e@test.local",
                    mot_de_passe_hash="x",
                    id_role=EMPLOYE_ROLE_ID,
                )
            )
            db.add(Employe(id_employe=EMPLOYE_ID, nom="Doe", prenom="Jane"))
            db.add(
                BanqueVacances(
                    id_employe=EMPLOYE_ID, solde_actuel=solde, annee=2026
                )
            )
            db.commit()

    def demande(self, id_demande, nb_jours=4):
        debut = date(2026, 12, 1)
        with self.Session() as db:
            db.add(
                DemandeConge(
                    id_demande=id_demande,
                    id_employe=EMPLOYE_ID,
                    type_conge="vacances",
                    date_debut=debut,
                    date_fin=debut + timedelta(days=nb_jours - 1),
                    statut="en_attente",
                )
            )
            db.commit()

    def session(self, demande=None, banque=False):
        db = self.Session()
        if demande is not None:
            db.get(DemandeConge, demande)
        if banque:
            db.get(BanqueVacances, 1)
        self.sessions.append(db)
        return db

    def client(self, *sessions, employe=False):
        seq = iter(sessions)

        def override():
            db = next(seq)
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override
        client = TestClient(app)
        route = "/__test_session_employe" if employe else "/__test_session_gerant"
        client.get(route)
        return client

    def etat(self):
        with self.Session() as db:
            demandes = [
                (d.id_demande, d.statut, d.approuve_par, d.approuve_le)
                for d in db.query(DemandeConge).order_by(DemandeConge.id_demande)
            ]
            solde = float(db.get(BanqueVacances, 1).solde_actuel)
        return demandes, solde

    def close(self):
        app.dependency_overrides.clear()
        for db in self.sessions:
            db.close()
        self.engine.dispose()
        os.unlink(self.path)


def approuver(client, demande_id, csrf=CSRF):
    return client.post(
        f"/gestion/conges/{demande_id}/approuver",
        data={"csrf_token": csrf},
        follow_redirects=False,
    )


def refuser(client, demande_id, csrf=CSRF):
    return client.post(
        f"/gestion/conges/{demande_id}/refuser",
        data={"csrf_token": csrf},
        follow_redirects=False,
    )


def test_a_double_approbation_meme_demande():
    f = Fixture(solde=20)
    try:
        f.demande(1)
        perimee = f.session(demande=1)
        demande_perimee = perimee.get(DemandeConge, 1)
        fraiche = f.session()
        client = f.client(fraiche, perimee)
        assert approuver(client, 1).status_code == 303
        demande_perimee.statut = "en_attente"
        assert approuver(client, 1).status_code == 409
        demandes, solde = f.etat()
        assert demandes[0][1] == "approuve"
        assert demandes[0][2] == GERANT_ID
        assert solde == 16
    finally:
        f.close()


def test_b_deux_demandes_depassent_solde():
    f = Fixture()
    try:
        f.demande(1)
        f.demande(2)
        perimee = f.session(banque=True)
        banque_perimee = perimee.get(BanqueVacances, 1)
        fraiche = f.session()
        client = f.client(fraiche, perimee)
        assert approuver(client, 1).status_code == 303
        banque_perimee.solde_actuel = 5
        assert approuver(client, 2).status_code == 409
        demandes, solde = f.etat()
        assert demandes[0][1] == "approuve"
        assert demandes[1][1] == "en_attente"
        assert solde == 1
    finally:
        f.close()


def test_c_rollback_claim_quand_debit_echoue():
    f = Fixture(solde=2)
    try:
        f.demande(1, nb_jours=4)
        client = f.client(f.session())
        assert approuver(client, 1).status_code == 409
        demandes, solde = f.etat()
        assert demandes[0][1] == "en_attente"
        assert demandes[0][2] is None
        assert demandes[0][3] is None
        assert solde == 2
    finally:
        f.close()


def test_e1_approbation_puis_refus():
    f = Fixture()
    try:
        f.demande(1)
        perimee = f.session(demande=1)
        demande_perimee = perimee.get(DemandeConge, 1)
        fraiche = f.session()
        client = f.client(fraiche, perimee)
        assert approuver(client, 1).status_code == 303
        demande_perimee.statut = "en_attente"
        assert refuser(client, 1).status_code == 409
        demandes, solde = f.etat()
        assert demandes[0][1] == "approuve"
        assert solde == 1
    finally:
        f.close()


def test_e2_refus_puis_approbation_sans_debit():
    f = Fixture()
    try:
        f.demande(1)
        perimee = f.session(demande=1)
        demande_perimee = perimee.get(DemandeConge, 1)
        fraiche = f.session()
        client = f.client(fraiche, perimee)
        assert refuser(client, 1).status_code == 303
        demande_perimee.statut = "en_attente"
        assert approuver(client, 1).status_code == 409
        demandes, solde = f.etat()
        assert demandes[0][1] == "refuse"
        assert demandes[0][2] == GERANT_ID
        assert solde == 5
    finally:
        f.close()


def test_f_double_refus():
    f = Fixture()
    try:
        f.demande(1)
        perimee = f.session(demande=1)
        demande_perimee = perimee.get(DemandeConge, 1)
        fraiche = f.session()
        client = f.client(fraiche, perimee)
        assert refuser(client, 1).status_code == 303
        demande_perimee.statut = "en_attente"
        assert refuser(client, 1).status_code == 409
        demandes, _ = f.etat()
        assert demandes[0][1] == "refuse"
    finally:
        f.close()


def test_d_gardes_non_regression():
    f = Fixture()
    try:
        f.demande(1)
        client = f.client(f.session(), f.session())
        assert approuver(client, 1, csrf="mauvais").status_code == 403
        assert approuver(client, 99).status_code == 404
    finally:
        f.close()
    f = Fixture(solde=2)
    try:
        f.demande(1, nb_jours=4)
        client = f.client(f.session())
        assert approuver(client, 1).status_code == 409
    finally:
        f.close()
    f = Fixture()
    try:
        f.demande(1)
        client = f.client(f.session(), employe=True)
        assert approuver(client, 1).status_code == 403
    finally:
        f.close()
