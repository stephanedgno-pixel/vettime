# ruff: noqa: E402
# verify_approbations_e2e.py — Issue #9 / M1 (E2E via TestClient, code neuf)
# Scenarios :
#  A. Admin approuve (empreinte correcte) -> 303, puis rapport affiche "Approuve".
#  B. Approbation avec empreinte FRODEE -> 409.
#  C. Employe (non admin/gerant) -> 403 sur le rapport.
#  D. Modification d'un poincon -> re-GET affiche "Perime".
#  E. Upsert : re-approuver -> 303, exactement 1 enregistrement.
import os  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
from datetime import date, datetime, time  # noqa: E402

# Forcer https_only=False AVANT d'importer l'app (sinon cookie Secure ->
# CSRF casse en test car le client ne renvoie pas le cookie sur HTTP).
os.environ["VETTIME_HTTPS_ONLY"] = "false"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import ApprobationDiscordance, Poincon, Utilisateur  # noqa: E402

TEST_ADMIN = "qa-admin@vettime.local"
TEST_ADMIN_PW = "Qa!Approb2026"
TEST_EMP = "qa-emp@vettime.local"
TEST_EMP_PW = "Qa!Emp2026"
TEST_DATE = date(2026, 11, 10)
DEBUT = "2026-11-09"
FIN = "2026-11-15"


def login_get_csrf(client):
    r = client.get("/login")
    return re.search(r'name="csrf_token" value="([^"]+)"', r.text).group(1)


def login(client, email, pw):
    csrf = login_get_csrf(client)
    r = client.post(
        "/login", data={"email": email, "password": pw, "csrf_token": csrf}
    )
    assert r.status_code in (200, 303), f"login {email} -> {r.status_code}"


def extract_form(body):
    m = re.search(
        r'<form method="post" action="/gestion/rapports/approbations">(.*?)</form>',
        body,
        re.S,
    )
    if not m:
        return None
    frag = m.group(1)
    out = {}
    for name in ("csrf_token", "id_employe", "date_jour", "empreinte"):
        mm = re.search(r'name="%s" value="([^"]*)"' % name, frag)
        if mm:
            out[name] = mm.group(1)
    return out


def main():
    results = []
    client = TestClient(app)

    # A. Login admin + recuperer le formulaire
    login(client, TEST_ADMIN, TEST_ADMIN_PW)
    r = client.get(f"/gestion/rapports?debut={DEBUT}&fin={FIN}")
    assert r.status_code == 200, f"rapport {r.status_code}"
    form = extract_form(r.text)
    assert form and form.get("empreinte"), "A: aucun formulaire d'approbation"
    r = client.post(
        "/gestion/rapports/approbations", data=form, follow_redirects=False
    )
    ok = r.status_code == 303
    results.append(("A", "PASS" if ok else "FAIL", f"statut {r.status_code} (attendu 303)"))

    r = client.get(f"/gestion/rapports?debut={DEBUT}&fin={FIN}")
    ok = "Approuv" in r.text
    results.append(
        ("A2", "PASS" if ok else "FAIL", "rapport affiche Approuve" if ok else "pas de trace")
    )

    # B. Empreinte frodee -> 409
    bad = dict(form)
    bad["empreinte"] = "0" * 64
    r = client.post(
        "/gestion/rapports/approbations", data=bad, follow_redirects=False
    )
    ok = r.status_code == 409
    results.append(("B", "PASS" if ok else "FAIL", f"statut {r.status_code} (attendu 409)"))

    # C. Employe -> 403
    login(client, TEST_EMP, TEST_EMP_PW)
    r = client.get(f"/gestion/rapports?debut={DEBUT}&fin={FIN}")
    ok = r.status_code == 403
    results.append(("C", "PASS" if ok else "FAIL", f"statut {r.status_code} (attendu 403)"))

    # D. Re-login admin, modifier un poincon -> Perime
    login(client, TEST_ADMIN, TEST_ADMIN_PW)
    db = SessionLocal()
    try:
        emp_user = db.query(Utilisateur).filter_by(email=TEST_EMP).first()
        p = (
            db.query(Poincon)
            .filter(
                Poincon.id_utilisateur == emp_user.id_utilisateur,
                Poincon.horodatage
                >= datetime.combine(TEST_DATE, datetime.min.time()),
                Poincon.horodatage
                <= datetime.combine(TEST_DATE, datetime.max.time()),
                Poincon.type_poincon == "entree",
            )
            .first()
        )
        p.horodatage = datetime.combine(TEST_DATE, time(7, 30))
        db.commit()
    finally:
        db.close()
    r = client.get(f"/gestion/rapports?debut={DEBUT}&fin={FIN}")
    ok = ("P&eacute;rim" in r.text) or ("Perime" in r.text) or ("p&eacute;rim" in r.text)
    results.append(
        ("D", "PASS" if ok else "FAIL", "rapport affiche Perime" if ok else "pas de trace perimee")
    )

    # E. Upsert : re-approuver -> 303, 1 enregistrement
    r = client.get(f"/gestion/rapports?debut={DEBUT}&fin={FIN}")
    form2 = extract_form(r.text)
    assert form2 and form2.get("empreinte"), "E: formulaire non trouve apres modif"
    r = client.post(
        "/gestion/rapports/approbations", data=form2, follow_redirects=False
    )
    ok = r.status_code == 303
    results.append(("E", "PASS" if ok else "FAIL", f"statut {r.status_code} (attendu 303)"))

    db = SessionLocal()
    try:
        n = db.query(ApprobationDiscordance).count()
        ok = n == 1
        results.append(("E2", "PASS" if ok else "FAIL", f"{n} enregistrement(s) (attendu 1)"))
    finally:
        db.close()

    print("=== RESULTATS E2E #9 ===")
    all_ok = True
    for code, statut, detail in results:
        print(f"  [{statut}] {code}: {detail}")
        if statut == "FAIL":
            all_ok = False
    print("=== GLOBAL:", "PASS" if all_ok else "FAIL", "===")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
