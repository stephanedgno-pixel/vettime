import os
import tempfile

os.environ.setdefault("SECRET_KEY", "vettime-admin-test-secret")
os.environ["VETTIME_HTTPS_ONLY"] = "false"
os.environ["DATABASE_URL"] = ""

from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models import BanqueMaladie, BanqueVacances, Base, Employe, Role, Utilisateur
from app.security import verify_password

CSRF = "tok"
MOT_DE_PASSE = "MotDePasse123!"


@app.get("/__test_admin_uid")
def session_admin(request: Request, uid: int, role: str):
    request.session["user_id"] = uid
    request.session["role"] = role
    request.session["csrf_token"] = CSRF
    return {"ok": True}


class Fixture:
    def __init__(self):
        fd, path = tempfile.mkstemp(prefix="vettime_admin_", suffix=".db")
        os.close(fd)
        self.path = path
        self.engine = create_engine("sqlite:///" + path)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        with self.Session() as db:
            for i, nom in enumerate(("employe", "gerant", "admin"), start=1):
                db.add(Role(id_role=i, nom=nom))
            for uid, role in ((1, 1), (2, 2), (3, 3)):
                db.add(
                    Utilisateur(
                        id_utilisateur=uid,
                        email=f"u{uid}@test.local",
                        mot_de_passe_hash="x",
                        id_role=role,
                        nom_complet=f"User {uid}",
                        actif=True,
                    )
                )
            db.commit()

    def client(self, uid=3, role="admin"):
        def override():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override
        client = TestClient(app)
        client.get(f"/__test_admin_uid?uid={uid}&role={role}")
        return client

    def close(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        os.unlink(self.path)


def donnees(**surcharges):
    data = {
        "csrf_token": CSRF,
        "email": "nouveau@test.local",
        "mot_de_passe": MOT_DE_PASSE,
        "role": "employe",
        "nom": "Tremblay",
        "prenom": "Marie",
        "poste": "Infirmiere",
        "heures_contrat_semaine": "35",
        "actif": "on",
    }
    data.update(surcharges)
    return data


def test_page_admin_liste_et_formulaire():
    f = Fixture()
    try:
        r = f.client().get("/gestion/utilisateurs")
        assert r.status_code == 200
        assert "Gestion des utilisateurs" in r.text
        assert "Creer le compte" not in r.text  # accent absent du template
        assert "Créer le compte" in r.text
        assert 'value="admin"' not in r.text
        assert 'value="employe"' in r.text
        assert 'value="gerant"' in r.text
    finally:
        f.close()


def test_acces_refuse_aux_non_admins():
    f = Fixture()
    try:
        for uid, role in ((1, "employe"), (2, "gerant")):
            c = f.client(uid, role)
            assert c.get("/gestion/utilisateurs").status_code == 403
            assert c.post("/gestion/utilisateurs/creer", data=donnees(), follow_redirects=False).status_code == 403
    finally:
        f.close()


def test_csrf_obligatoire():
    f = Fixture()
    try:
        r = f.client().post(
            "/gestion/utilisateurs/creer", data=donnees(csrf_token="faux"), follow_redirects=False
        )
        assert r.status_code == 403
    finally:
        f.close()


def test_creation_dans_une_seule_transaction():
    f = Fixture()
    try:
        r = f.client().post("/gestion/utilisateurs/creer", data=donnees(), follow_redirects=False)
        assert r.status_code == 303
        with f.Session() as db:
            u = db.query(Utilisateur).filter_by(email="nouveau@test.local").one()
            assert u.nom_complet == "Marie Tremblay"
            assert u.role.nom == "employe"
            assert u.actif is True
            assert u.mot_de_passe_hash != MOT_DE_PASSE
            assert verify_password(MOT_DE_PASSE, u.mot_de_passe_hash)
            e = db.query(Employe).filter_by(utilisateur_id=u.id_utilisateur).one()
            assert e.nom == "Tremblay"
            assert e.prenom == "Marie"
            assert float(e.heures_contrat_semaine) == 35
            assert (
                db.query(BanqueVacances).filter_by(id_employe=e.id_employe).count() == 0
            )
            assert (
                db.query(BanqueMaladie).filter_by(id_employe=e.id_employe).count() == 0
            )
    finally:
        f.close()


def test_creation_gerant_avec_fiche_employe():
    f = Fixture()
    try:
        r = f.client().post(
            "/gestion/utilisateurs/creer", data=donnees(role="gerant"),
            follow_redirects=False,
        )
        assert r.status_code == 303
        with f.Session() as db:
            u = db.query(Utilisateur).filter_by(email="nouveau@test.local").one()
            assert u.role.nom == "gerant"
            assert db.query(Employe).filter_by(utilisateur_id=u.id_utilisateur).count() == 1
            assert (
                db.query(BanqueVacances).filter_by(id_employe=u.employe.id_employe).count() == 0
            )
    finally:
        f.close()


def test_impossible_de_creer_un_administrateur():
    f = Fixture()
    try:
        r = f.client().post(
            "/gestion/utilisateurs/creer",
            data=donnees(email="admin@test.local", role="admin"),
        )
        assert r.status_code == 400
        with f.Session() as db:
            assert db.query(Utilisateur).filter_by(email="admin@test.local").count() == 0
    finally:
        f.close()


def test_validations():
    f = Fixture()
    try:
        cas = [
            donnees(email="pas-un-courriel"),
            donnees(mot_de_passe="court"),
            donnees(nom="   "),
            donnees(prenom=""),
            donnees(heures_contrat_semaine="0"),
            donnees(heures_contrat_semaine="81"),
            donnees(role="inconnu"),
        ]
        for data in cas:
            r = f.client().post(
                "/gestion/utilisateurs/creer", data=data, follow_redirects=False
            )
            assert r.status_code == 400, (data, r.text[:300])
    finally:
        f.close()


def test_courriel_duplique_sans_orphelin():
    f = Fixture()
    try:
        r = f.client().post(
            "/gestion/utilisateurs/creer",
            data=donnees(email="U1@TEST.LOCAL", nom="Doublon", prenom="Jean"),
            follow_redirects=False,
        )
        assert r.status_code == 409
        with f.Session() as db:
            assert db.query(Utilisateur).filter_by(email="u1@test.local").count() == 1
            assert db.query(Employe).filter_by(nom="Doublon").count() == 0
    finally:
        f.close()


def test_rollback_sans_compte_orphelin():
    def echouer_employe(mapper, connection, target):
        raise IntegrityError("INSERT INTO employes", {}, Exception("echec volontaire"))

    event.listen(Employe, "before_insert", echouer_employe)
    f = Fixture()
    try:
        r = f.client().post(
            "/gestion/utilisateurs/creer",
            data=donnees(email="rollback@test.local"),
            follow_redirects=False,
        )
        assert r.status_code == 409
        with f.Session() as db:
            assert db.query(Utilisateur).filter_by(email="rollback@test.local").count() == 0
            assert db.query(Employe).filter_by(prenom="Marie").count() == 0
    finally:
        event.remove(Employe, "before_insert", echouer_employe)
        f.close()
