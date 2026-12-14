import os
import tempfile
from datetime import date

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
    BanqueMaladie,
    Base,
    DemandeConge,
    Employe,
    Role,
    Utilisateur,
)

CSRF = "tok"
ADMIN_ID = 1
GERANT_ID = 2
EMPLOYE_ID = 1


def _session_admin(request: Request, role: str = "admin"):
    request.session["user_id"] = ADMIN_ID if role == "admin" else GERANT_ID
    request.session["role"] = role
    request.session["csrf_token"] = CSRF
    return {"ok": True}


app.add_api_route("/__test_session_maladie_admin", _session_admin, methods=["GET"])


class Fixture:
    def __init__(self, solde=0):
        fd, path = tempfile.mkstemp(prefix="vettime_maladie_", suffix=".db")
        os.close(fd)
        self.path = path
        self.engine = create_engine("sqlite:///" + path)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(
            bind=self.engine, autocommit=False, autoflush=False
        )
        with self.Session() as db:
            db.add(Role(id_role=1, nom="admin"))
            db.add(Role(id_role=2, nom="gerant"))
            db.add(
                Utilisateur(
                    id_utilisateur=ADMIN_ID,
                    email="a@test.local",
                    mot_de_passe_hash="x",
                    id_role=1,
                )
            )
            db.add(
                Utilisateur(
                    id_utilisateur=GERANT_ID,
                    email="g@test.local",
                    mot_de_passe_hash="x",
                    id_role=2,
                )
            )
            db.add(Employe(id_employe=EMPLOYE_ID, nom="Doe", prenom="Jane"))
            if solde:
                db.add(
                    BanqueMaladie(
                        id_employe=EMPLOYE_ID,
                        solde_actuel=solde,
                        annee=2026,
                        jours_alloues=solde,
                    )
                )
            db.commit()

    def demande(self, nb_jours=3):
        with self.Session() as db:
            db.add(
                DemandeConge(
                    id_demande=1,
                    id_employe=EMPLOYE_ID,
                    type_conge="maladie",
                    date_debut=date(2026, 3, 1),
                    date_fin=date(2026, 3, 1 + nb_jours - 1),
                    statut="en_attente",
                )
            )
            db.commit()

    def client(self, gerant=False):
        def override():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override
        client = TestClient(app)
        client.get("/__test_session_maladie_admin?role=" + ("gerant" if gerant else "admin"))
        return client

    def banque(self):
        with self.Session() as db:
            b = db.get(BanqueMaladie, 1)
            if b is None:
                return None
            return (
                float(b.solde_actuel),
                float(b.jours_alloues),
                float(b.cash_out_du),
                b.annee,
                b.version,
                b.renouvellement,
            )

    def close(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        os.unlink(self.path)


def attribuer(client, annee, alloues=10, version=0, csrf=CSRF):
    return client.post(
        "/gestion/conges/banques/maladie/attribuer",
        data={
            "csrf_token": csrf,
            "id_employe": EMPLOYE_ID,
            "annee": annee,
            "jours_alloues": str(alloues),
            "version": version,
        },
        follow_redirects=False,
    )


def test_attribution_initiale():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2027).status_code == 303
        assert f.banque() == (10.0, 10.0, 0.0, 2027, 0, date(2027, 1, 1))
    finally:
        f.close()


def test_cash_out_du_solde_inutilise():
    f = Fixture(solde=4)
    try:
        c = f.client()
        assert attribuer(c, 2027).status_code == 303
        assert f.banque()[:5] == (10.0, 10.0, 4.0, 2027, 1)
    finally:
        f.close()


def test_aucun_report_automatique():
    f = Fixture(solde=4)
    try:
        c = f.client()
        assert attribuer(c, 2027, alloues=6).status_code == 303
        assert f.banque()[0] == 6.0
        assert f.banque()[2] == 4.0
    finally:
        f.close()


def test_meme_annee_et_annee_anterieure_refusees():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2027).status_code == 303
        assert attribuer(c, 2027, version=0).status_code == 409
        assert attribuer(c, 2026, version=0).status_code == 409
        assert f.banque()[3] == 2027
    finally:
        f.close()


def test_version_obsolete_refusee():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2027).status_code == 303
        assert attribuer(c, 2028, version=99).status_code == 409
        assert f.banque()[3] == 2027
    finally:
        f.close()


def test_gardes_role_et_csrf():
    f = Fixture()
    try:
        assert f.client(gerant=True).get("/gestion/conges/banques").status_code == 403
        c = f.client()
        assert attribuer(c, 2027, csrf="mauvais").status_code == 403
        assert f.banque() is None
    finally:
        f.close()


def test_deduction_decremente_et_incremente_version():
    f = Fixture()
    try:
        f.demande(3)
        c = f.client()
        assert attribuer(c, 2027).status_code == 303

        class Req:
            session = {"csrf_token": CSRF}

        from app.main import approuver_conge

        with f.Session() as db:
            approuver_conge(Req(), 1, CSRF, ADMIN_ID, db)
        assert f.banque()[:5] == (7.0, 10.0, 0.0, 2027, 1)
        assert attribuer(c, 2028, version=0).status_code == 409
    finally:
        f.close()
