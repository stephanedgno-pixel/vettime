import re
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = "http://192.168.10.131:8000"
ADM = ("verify-horaire-adm@vettime.local", "Test1234!")
EMP = ("verify-horaire-emp@vettime.local", "Test1234!")
TEST_DATE = "2026-12-15"


def opener():
    cj = CookieJar()
    return build_opener(HTTPCookieProcessor(cj))


def get_token(html, name="csrf_token"):
    m = re.search(r'name=["\']%s["\'][^>]*value=["\']([^"\']+)["\']' % name, html)
    if not m:
        m = re.search(
            r'value=["\']([^"\']+)["\'][^>]*name=["\']%s["\']' % name, html
        )
    return m.group(1) if m else None


def login(op, creds):
    r = Request(BASE + "/login")
    html = op.open(r).read().decode()
    tok = get_token(html)
    data = urlencode(
        {"email": creds[0], "password": creds[1], "csrf_token": tok}
    ).encode()
    req = Request(BASE + "/login", data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        return op.open(req).getcode()
    except HTTPError as e:
        return e.code


def call(op, url, method="GET", fields=None):
    if fields is not None:
        data = urlencode(fields).encode()
        req = Request(BASE + url, data=data, method=method)
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    else:
        req = Request(BASE + url, method=method)
    try:
        resp = op.open(req)
        return resp.getcode(), resp.read().decode(errors="ignore")
    except HTTPError as e:
        return e.code, e.read().decode(errors="ignore")


def first_option(html, select_name):
    m = re.search(
        r'name=["\']%s["\'][^>]*>(.*?)</select>' % select_name, html, re.S
    )
    if not m:
        return None
    opt = re.search(r'<option value=["\']([^"\']+)["\']', m.group(1))
    return opt.group(1) if opt else None


def main():
    print("=== LOGIN admin ===")
    op = opener()
    print("login code:", login(op, ADM))

    print("=== GET /gestion/horaires/creer ===")
    code, html = call(op, "/gestion/horaires/creer")
    print("GET creer:", code)
    tok = get_token(html)
    emp_id = first_option(html, "id_employe")
    statut_id = first_option(html, "id_statut")
    print("emp_id:", emp_id, "statut_id:", statut_id)

    print("=== POST create horaire ===")
    fields = {
        "csrf_token": tok,
        "id_employe": emp_id,
        "date_jour": TEST_DATE,
        "heure_debut": "08:00",
        "heure_fin": "16:00",
        "id_statut": statut_id,
    }
    code, _ = call(op, "/gestion/horaires/creer", method="POST", fields=fields)
    print("POST create:", code, "(attendu 303)")

    print("=== GET /gestion/horaires (consult) ===")
    code, html = call(op, "/gestion/horaires")
    print("GET liste:", code, "(attendu 200)")
    print("contient date test:", TEST_DATE in html)
    m = re.search(r"/gestion/horaires/(\d+)/modifier", html)
    hid = m.group(1) if m else None
    print("horaire id (lien Modifier):", hid)

    print("=== GET modifier ===")
    code, html = call(op, f"/gestion/horaires/{hid}/modifier")
    print("GET modifier:", code)
    tok2 = get_token(html)
    statut2 = first_option(html, "id_statut")

    print("=== POST modify (heure_fin 17:00) ===")
    fields2 = {
        "csrf_token": tok2,
        "id_employe": emp_id,
        "date_jour": TEST_DATE,
        "heure_debut": "08:00",
        "heure_fin": "17:00",
        "id_statut": statut2,
    }
    code, _ = call(
        op, f"/gestion/horaires/{hid}/modifier", method="POST", fields=fields2
    )
    print("POST modify:", code, "(attendu 303)")

    print("=== GUARDS ===")
    ope = opener()
    login(ope, EMP)
    code, _ = call(ope, "/gestion/horaires")
    print("GET /gestion/horaires (employe):", code, "(attendu 403)")
    code, _ = call(op, "/gestion/horaires/99999/modifier")
    print("GET modifier id=99999:", code, "(attendu 404)")
    tok3 = get_token(call(op, "/gestion/horaires/creer")[1])
    fields_nocsrf = {
        "id_employe": emp_id,
        "date_jour": TEST_DATE,
        "heure_debut": "08:00",
        "heure_fin": "16:00",
        "id_statut": statut_id,
    }
    code, _ = call(
        op, "/gestion/horaires/creer", method="POST", fields=fields_nocsrf
    )
    print("POST create sans CSRF:", code, "(attendu 422)")
    tok_dup = get_token(call(op, "/gestion/horaires/creer")[1])
    fields_dup = {
        "csrf_token": tok_dup,
        "id_employe": emp_id,
        "date_jour": TEST_DATE,
        "heure_debut": "08:00",
        "heure_fin": "16:00",
        "id_statut": statut_id,
    }
    code, _ = call(
        op, "/gestion/horaires/creer", method="POST", fields=fields_dup
    )
    print("POST create doublon:", code, "(attendu 409)")
    tok_bad = get_token(call(op, "/gestion/horaires/creer")[1])
    fields_bad = {
        "csrf_token": tok_bad,
        "id_employe": emp_id,
        "date_jour": TEST_DATE,
        "heure_debut": "16:00",
        "heure_fin": "08:00",
        "id_statut": statut_id,
    }
    code, _ = call(
        op, "/gestion/horaires/creer", method="POST", fields=fields_bad
    )
    print("POST create heure_debut>=heure_fin:", code, "(attendu 400)")


if __name__ == "__main__":
    main()
