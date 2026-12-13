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
from app.models import BanqueVacances, Base, Employe, Role, Utilisateur

CSRF = "tok"


def _session(request: Request, user_id: int):
    request.session["user_id"] = user_id
    request.session["role"] = "employe"
    request.session["csrf_token"] = CSRF
    return {"ok": True}


def _session_route(request: Request, uid: int = 1):
    return _session(request, uid)


app.add_api_route("/__test_solde", _session_route, methods=["GET"])


class Fixture:
    def __init__(self):
        fd, path = tempfile.mkstemp(prefix="vettime_solde_", suffix=".db")
        os.close(fd)
        self.path = path
        self.engine = create_engine("sqlite:///" + path)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(
            bind=self.engine, autocommit=False, autoflush=False
        )
        with self.Session() as db:
            db.add(Role(id_role=1, nom="employe"))
            for uid in (1, 2, 3, 4):
                db.add(
                    Utilisateur(
                        id_utilisateur=uid,
                        email=f"u{uid}@test.local",
                        mot_de_passe_hash="x",
                        id_role=1,
                    )
                )
            db.add(Employe(id_employe=1, utilisateur_id=1, nom="Doe", prenom="Jane"))
            db.add(Employe(id_employe=3, utilisateur_id=3, nom="NoBank", prenom="N"))
            db.add(Employe(id_employe=4, utilisateur_id=4, nom="Autre", prenom="A"))
            db.add(
                BanqueVacances(
                    id_employe=1,
                    solde_actuel=16,
                    jours_alloues=14,
                    jours_reportes=2,
                    motif_report="report exceptionnel",
                    annee=2026,
                    renouvellement=date(2026, 5, 1),
                )
            )
            db.add(
                BanqueVacances(
                    id_employe=4, solde_actuel=5, jours_alloues=5, annee=2026
                )
            )
            db.commit()

    def client(self, user_id=None):
        def override():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override
        client = TestClient(app)
        if user_id is not None:
            client.get(f"/__test_solde?uid={user_id}")
        return client

    def close(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        os.unlink(self.path)


def test_solde_personnel_avec_report():
    f = Fixture()
    try:
        c = f.client(1)
        r = c.get("/conges/solde")
        assert r.status_code == 200
        assert "16.00" in r.text
        assert "14.00" in r.text
        assert "2.00" in r.text
        assert "Motif du report" in r.text
        assert "report exceptionnel" in r.text
    finally:
        f.close()


def test_employe_sans_banque():
    f = Fixture()
    try:
        r = f.client(3).get("/conges/solde")
        assert r.status_code == 200
        assert "Aucune attribution enregistrée" in r.text
    finally:
        f.close()


def test_compte_sans_dossier_employe():
    f = Fixture()
    try:
        r = f.client(2).get("/conges/solde")
        assert r.status_code == 200
        assert "Aucun dossier employé associé à votre compte" in r.text
    finally:
        f.close()


def test_parametre_autre_employe_ignore():
    f = Fixture()
    try:
        r = f.client(1).get("/conges/solde?id_employe=4")
        assert r.status_code == 200
        assert "16.00" in r.text
        assert "5.00" not in r.text
    finally:
        f.close()


def test_non_connecte_est_redirige():
    f = Fixture()
    try:
        r = f.client().get("/conges/solde", follow_redirects=False)
        assert r.status_code == 303
        assert r.headers["location"] == "/login"
    finally:
        f.close()


def test_post_non_autorise():
    f = Fixture()
    try:
        r = f.client(1).post("/conges/solde", data={})
        assert r.status_code == 405
    finally:
        f.close()


def test_page_sans_formulaire_dattribution():
    f = Fixture()
    try:
        r = f.client(1).get("/conges/solde")
        assert "/gestion/conges/banques/attribuer" not in r.text
        assert "<form" not in r.text
    finally:
        f.close()
