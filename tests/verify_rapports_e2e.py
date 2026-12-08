import re
from datetime import date
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from app.database import SessionLocal
from app.models import Employe, Utilisateur
from app.rapports import generer_rapport

BASE = "http://192.168.10.131:8000"
GE = ("verify-rapport-adm@vettime.local", "Test1234!")
EM = ("verify-rapport-emp@vettime.local", "Test1234!")
DEBUT = "2026-12-07"
FIN = "2026-12-13"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_session(source):
    hdrs = source.getheaders() if hasattr(source, "getheaders") else source.headers.items()
    for k, v in hdrs:
        if k.lower() == "set-cookie":
            m = re.search(r"session=([^;]+)", v)
            if m:
                return m.group(1)
    return None


def get_token(html, name="csrf_token"):
    m = re.search(r'name=["\']%s["\'][^>]*value=["\']([^"\']+)["\']' % name, html)
    return m.group(1) if m else None


def login(op, creds):
    r0 = op.open(Request(BASE + "/login"))
    html = r0.read().decode()
    tok = get_token(html)
    sess0 = get_session(r0)
    data = urlencode(
        {"email": creds[0], "password": creds[1], "csrf_token": tok}
    ).encode()
    req = Request(BASE + "/login", data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    if sess0:
        req.add_header("Cookie", "session=" + sess0)
    try:
        resp = op.open(req)
        return resp.getcode(), get_session(resp)
    except HTTPError as e:
        return e.code, get_session(e)


def call(op, url, session=None):
    req = Request(BASE + url)
    if session:
        req.add_header("Cookie", "session=" + session)
    try:
        resp = op.open(req)
        return resp.getcode(), resp.read().decode(errors="ignore")
    except HTTPError as e:
        return e.code, e.read().decode(errors="ignore")


def h(td):
    return round(td.total_seconds() / 3600, 2)


def main():
    # --- verification directe du calcul ---
    db = SessionLocal()
    emp = (
        db.query(Employe)
        .join(Utilisateur)
        .filter(Utilisateur.email == EM[0])
        .first()
    )
    assert emp, "employe test introuvable"
    rap = generer_rapport(db, date(2026, 12, 7), date(2026, 12, 13), [emp.id_employe])
    assert rap, "rapport vide"
    r = rap[0]
    print("travaillees=%.2f h (attendu 40.75)" % h(r["total_travaillees"]))
    print("prevues=%.2f h (attendu 40.0)" % h(r["total_prevues"]))
    print("retard=%.2f h (attendu 0.25)" % h(r["total_retard"]))
    print("ecart=%.2f h (attendu 0.75)" % h(r["total_ecart"]))
    print("heures_sup=%.2f h (attendu 0.75)" % h(r["total_sup"]))
    assert h(r["total_travaillees"]) == 40.75
    assert h(r["total_prevues"]) == 40.0
    assert h(r["total_retard"]) == 0.25
    assert h(r["total_ecart"]) == 0.75
    assert h(r["total_sup"]) == 0.75
    db.close()
    print("[CALC] OK")

    # --- E2E HTTP (route + gardes) ---
    op = build_opener(NoRedirect, HTTPCookieProcessor(CookieJar()))
    code, sess = login(op, GE)
    print("login gerant:", code, "session?", bool(sess))
    emp_id = emp.id_employe
    code, html = call(
        op, f"/gestion/rapports?debut={DEBUT}&fin={FIN}&employe_id={emp_id}", session=sess
    )
    print("GET rapport gerant:", code, "(attendu 200) nom present:", "Verify" in html)
    assert code == 200

    code_e, sess_e = login(op, EM)
    code, _ = call(op, f"/gestion/rapports?debut={DEBUT}&fin={FIN}", session=sess_e)
    print("GET rapport employe:", code, "(attendu 403)")
    assert code == 403

    code, _ = call(op, f"/gestion/rapports?debut=2026-99-99&fin={FIN}", session=sess)
    print("GET rapport date invalide:", code, "(attendu 400)")
    assert code == 400

    code, _ = call(
        op, f"/gestion/rapports?debut={DEBUT}&fin={FIN}&employe_id=99999", session=sess
    )
    print("GET rapport employe 99999:", code, "(attendu 404)")
    assert code == 404
    print("[HTTP] OK")


if __name__ == "__main__":
    main()
