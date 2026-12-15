import os
import re
import tempfile
from datetime import date

os.environ.setdefault("SECRET_KEY", "vettime-desactivation-test-secret")
os.environ["VETTIME_HTTPS_ONLY"] = "false"
os.environ["DATABASE_URL"] = ""

from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models import (
    BanqueMaladie,
    BanqueVacances,
    Base,
    DemandeConge,
    Employe,
    Horaire,
    Poincon,
    Role,
    StatutJournee,
    Utilisateur,
)
from app.security import hash_password

CSRF = "tok"
MOT_DE_PASSE = "MotDePasseCible123!"
ADMIN_ID = 2
CIBLE_ID = 1
AUTRE_ID = 3


@app.get("/__test_desactivation_session")
def session_test(request: Request, uid: int, role: str):
    request.session["user_id"] = uid
    request.session["role"] = role
    request.session["csrf_token"] = CSRF
    return {"ok": True}


class Fixture:
    def __init__(self):
        fd, path = tempfile.mkstemp(prefix="vettime_desact_", suffix=".db")
        os.close(fd)
        self.path = path
        self.engine = create_engine("sqlite:///" + path)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        with self.Session() as db:
            for i, role in enumerate(("employe", "gerant", "admin"), start=1):
                db.add(Role(id_role=i, nom=role))
            for uid, role in ((CIBLE_ID, 1), (ADMIN_ID, 3), (AUTRE_ID, 1)):
                db.add(
                    Utilisateur(
                        id_utilisateur=uid,
                        email={CIBLE_ID: "cible@test.local", ADMIN_ID: "admin@test.local", AUTRE_ID: "autre@test.local"}[uid],
                        mot_de_passe_hash=hash_password(MOT_DE_PASSE),
                        id_role=role,
                        nom_complet="Compte " + str(uid),
                        actif=True,
                    )
                )
            db.add(Employe(id_employe=1, utilisateur_id=CIBLE_ID, nom="Doe", prenom="Jane"))
            db.add(Employe(id_employe=2, utilisateur_id=AUTRE_ID, nom="Roy", prenom="Anne"))
            db.add(StatutJournee(id_statut=1, libelle="Travail"))
            db.add(BanqueVacances(id_employe=1, solde_actuel=12, jours_alloues=14, annee=2026))
            db.add(BanqueMaladie(id_employe=1, solde_actuel=8, jours_alloues=10, annee=2027))
            db.add(
                DemandeConge(
                    id_demande=1, id_employe=1, type_conge="vacances",
                    date_debut=date(2026, 12, 20), date_fin=date(2026, 12, 21), statut="approuve",
                )
            )
            db.add(Horaire(id_horaire=1, id_employe=1, date_jour=date(2026, 12, 14), id_statut=1))
            db.add(Poincon(id_poincon=1, id_utilisateur=CIBLE_ID, type_poincon="entree"))
            db.commit()

    def client(self, uid=ADMIN_ID, role="admin"):
        def override():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override
        client = TestClient(app)
        client.get(f"/__test_desactivation_session?uid={uid}&role={role}")
        return client

    def client_sans_session(self):
        def override():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override
        return TestClient(app)

    def close(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        os.unlink(self.path)


def confirmer(client, cible=CIBLE_ID):
    page = client.get(f"/gestion/utilisateurs/{cible}/desactiver")
    assert page.status_code == 200
    jeton = re.search(r'name="confirmation_token" value="([^"]+)"', page.text).group(1)
    return client.post(
        f"/gestion/utilisateurs/{cible}/desactiver/confirmer",
        data={"csrf_token": CSRF, "confirmation_token": jeton},
        follow_redirects=False,
    )


def test_page_confirmation_admin():
    f = Fixture()
    try:
        r = f.client().get(f"/gestion/utilisateurs/{CIBLE_ID}/desactiver")
        assert r.status_code == 200
        assert "cible@test.local" in r.text
        assert "Confirmer la desactivation" in r.text or "Confirmer la désactivation" in r.text
        assert 'name="confirmation_token"' in r.text
        assert 'value="admin"' not in r.text
    finally:
        f.close()


def test_desactivation_douce_conservation_historique():
    f = Fixture()
    try:
        with f.Session() as db:
            avant = (
                db.query(Poincon).count(),
                db.query(DemandeConge).count(),
                db.query(Horaire).count(),
                db.query(BanqueVacances).count(),
                db.query(BanqueMaladie).count(),
            )
        r = confirmer(f.client())
        assert r.status_code == 303
        with f.Session() as db:
            u = db.get(Utilisateur, CIBLE_ID)
            assert u is not None
            assert u.actif is False
            assert db.get(Employe, 1) is not None
            apres = (
                db.query(Poincon).count(),
                db.query(DemandeConge).count(),
                db.query(Horaire).count(),
                db.query(BanqueVacances).count(),
                db.query(BanqueMaladie).count(),
            )
        assert apres == avant
    finally:
        f.close()


def test_nouvelle_connexion_refusee():
    f = Fixture()
    try:
        confirmer(f.client())
        c = f.client_sans_session()
        page = c.get("/login")
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
        r = c.post(
            "/login",
            data={"email": "cible@test.local", "password": MOT_DE_PASSE, "csrf_token": csrf},
            follow_redirects=False,
        )
        assert r.status_code == 200
        assert "Identifiants invalides" in r.text
        assert c.get("/", follow_redirects=False).status_code == 303
    finally:
        f.close()


def test_session_deja_ouverte_perd_acces_et_est_invalidee():
    f = Fixture()
    try:
        admin = f.client()
        cible = f.client(CIBLE_ID, "employe")
        assert cible.get("/", follow_redirects=False).status_code == 200
        confirmer(admin)
        r = cible.get("/", follow_redirects=False)
        assert r.status_code == 403
        assert cible.get("/", follow_redirects=False).status_code == 303
    finally:
        f.close()


def test_autres_comptes_continuent():
    f = Fixture()
    try:
        confirmer(f.client())
        assert f.client().get("/gestion/utilisateurs").status_code == 200
        assert f.client(AUTRE_ID, "employe").get("/", follow_redirects=False).status_code == 200
    finally:
        f.close()


def test_interdiction_de_desactiver_son_propre_compte():
    f = Fixture()
    try:
        c = f.client()
        assert c.get(f"/gestion/utilisateurs/{ADMIN_ID}/desactiver").status_code == 400
        assert c.post(
            f"/gestion/utilisateurs/{ADMIN_ID}/desactiver/confirmer",
            data={"csrf_token": CSRF, "confirmation_token": "x"},
            follow_redirects=False,
        ).status_code == 400
        with f.Session() as db:
            assert db.get(Utilisateur, ADMIN_ID).actif is True
    finally:
        f.close()


def test_refus_non_admin_et_csrf():
    f = Fixture()
    try:
        c = f.client(CIBLE_ID, "employe")
        assert c.get(f"/gestion/utilisateurs/{AUTRE_ID}/desactiver").status_code == 403
        assert c.post(
            f"/gestion/utilisateurs/{AUTRE_ID}/desactiver/confirmer",
            data={"csrf_token": CSRF, "confirmation_token": "x"},
            follow_redirects=False,
        ).status_code == 403

        admin = f.client()
        page = admin.get(f"/gestion/utilisateurs/{CIBLE_ID}/desactiver")
        jeton = re.search(r'name="confirmation_token" value="([^"]+)"', page.text).group(1)
        r = admin.post(
            f"/gestion/utilisateurs/{CIBLE_ID}/desactiver/confirmer",
            data={"csrf_token": "faux", "confirmation_token": jeton},
            follow_redirects=False,
        )
        assert r.status_code == 403
    finally:
        f.close()


def test_confirmation_obligatoire():
    f = Fixture()
    try:
        c = f.client()
        r = c.post(
            f"/gestion/utilisateurs/{CIBLE_ID}/desactiver/confirmer",
            data={"csrf_token": CSRF, "confirmation_token": "faux"},
            follow_redirects=False,
        )
        assert r.status_code == 403
        with f.Session() as db:
            assert db.get(Utilisateur, CIBLE_ID).actif is True
    finally:
        f.close()


def test_compte_deja_inactif_est_idempotent():
    f = Fixture()
    try:
        c = f.client()
        confirmer(c)
        assert c.get(
            f"/gestion/utilisateurs/{CIBLE_ID}/desactiver", follow_redirects=False
        ).status_code == 303
        r = c.post(
            f"/gestion/utilisateurs/{CIBLE_ID}/desactiver/confirmer",
            data={"csrf_token": CSRF, "confirmation_token": "ancien"},
            follow_redirects=False,
        )
        assert r.status_code == 303
        with f.Session() as db:
            assert db.get(Utilisateur, CIBLE_ID).actif is False
    finally:
        f.close()
