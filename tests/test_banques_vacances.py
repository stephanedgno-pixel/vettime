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
    BanqueVacances,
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


def _session_admin(request: Request):
    request.session["user_id"] = ADMIN_ID
    request.session["role"] = "admin"
    request.session["csrf_token"] = CSRF
    return {"ok": True}


def _session_gerant(request: Request):
    request.session["user_id"] = GERANT_ID
    request.session["role"] = "gerant"
    request.session["csrf_token"] = CSRF
    return {"ok": True}


app.add_api_route("/__test_session_admin_banque", _session_admin, methods=["GET"])
app.add_api_route("/__test_session_gerant_banque", _session_gerant, methods=["GET"])


class Fixture:
    def __init__(self, solde=0):
        fd, path = tempfile.mkstemp(prefix="vettime_banque_", suffix=".db")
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
                db.add(BanqueVacances(id_employe=EMPLOYE_ID, solde_actuel=solde))
            db.commit()

    def demande(self, nb_jours=4):
        with self.Session() as db:
            db.add(
                DemandeConge(
                    id_demande=1,
                    id_employe=EMPLOYE_ID,
                    type_conge="vacances",
                    date_debut=date(2026, 12, 1),
                    date_fin=date(2026, 12, 1 + nb_jours - 1),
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
        route = (
            "/__test_session_gerant_banque"
            if gerant
            else "/__test_session_admin_banque"
        )
        client.get(route)
        return client

    def banque(self):
        with self.Session() as db:
            b = db.get(BanqueVacances, 1)
            if b is None:
                return None
            return (
                float(b.solde_actuel),
                float(b.jours_alloues),
                float(b.jours_reportes),
                b.motif_report,
                b.annee,
                b.version,
                b.renouvellement,
            )

    def close(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        os.unlink(self.path)


def attribuer(client, annee, alloues=14, reportes=0, motif="", version=0, csrf=CSRF):
    return client.post(
        "/gestion/conges/banques/attribuer",
        data={
            "csrf_token": csrf,
            "id_employe": EMPLOYE_ID,
            "annee": annee,
            "jours_alloues": str(alloues),
            "jours_reportes": str(reportes),
            "motif_report": motif,
            "version": version,
        },
        follow_redirects=False,
    )


def test_attribution_initiale():
    f = Fixture()
    try:
        c = f.client()
        assert c.get("/gestion/conges/banques").status_code == 200
        assert attribuer(c, 2026).status_code == 303
        assert f.banque() == (14.0, 14.0, 0.0, None, 2026, 0, date(2026, 5, 1))
    finally:
        f.close()


def test_report_exceptionnel_conserve_la_distinction():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2026, reportes=2, motif="report exceptionnel").status_code == 303
        assert f.banque()[:5] == (16.0, 14.0, 2.0, "report exceptionnel", 2026)
    finally:
        f.close()


def test_report_sans_motif_refuse():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2026, reportes=2).status_code == 400
        assert f.banque() is None
    finally:
        f.close()


def test_deuxieme_attribution_meme_annee_refusee():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2026).status_code == 303
        assert attribuer(c, 2026, version=0).status_code == 409
        assert f.banque()[0] == 14.0
    finally:
        f.close()


def test_annee_anterieure_refusee():
    f = Fixture(solde=10)
    try:
        with f.Session() as db:
            b = db.get(BanqueVacances, 1)
            b.annee = 2027
            b.jours_alloues = 10
            db.commit()
        c = f.client()
        assert attribuer(c, 2026, version=0).status_code == 409
        assert f.banque()[0] == 10.0
    finally:
        f.close()


def test_version_obsolete_refusee():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2026).status_code == 303
        assert attribuer(c, 2027, version=99).status_code == 409
        assert f.banque()[4] == 2026
    finally:
        f.close()


def test_progression_annee_avec_version_a_jour():
    f = Fixture()
    try:
        c = f.client()
        assert attribuer(c, 2026, reportes=2, motif="report").status_code == 303
        assert attribuer(c, 2027, version=0).status_code == 303
        assert f.banque()[:6] == (14.0, 14.0, 0.0, None, 2027, 1)
    finally:
        f.close()


def test_gardes_role_et_csrf():
    f = Fixture()
    try:
        assert f.client(gerant=True).get("/gestion/conges/banques").status_code == 403
        c = f.client()
        assert attribuer(c, 2026, csrf="mauvais").status_code == 403
        assert f.banque() is None
    finally:
        f.close()


def test_deduction_incremente_version_et_attribution_perimee():
    f = Fixture()
    try:
        f.demande(4)
        c = f.client()
        assert attribuer(c, 2026).status_code == 303
        class ReqSession:
            session = {"csrf_token": CSRF}

        from app.main import approuver_conge

        with f.Session() as db:
            approuver_conge(ReqSession(), 1, CSRF, ADMIN_ID, db)
        banque = f.banque()
        assert banque[0] == 10.0
        assert banque[5] == 1
        assert attribuer(c, 2027, version=0).status_code == 409
    finally:
        f.close()
