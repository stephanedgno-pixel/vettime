import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://192.168.10.131:8000"
ADM = ("verify-horaire-adm@vettime.local", "Test1234!")
EMP = ("verify-horaire-emp@vettime.local", "Test1234!")
TEST_DATE = "2026-12-15"


def opener():
    cj = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))


def get_token(html, name="csrf_token"):
    m = re.search(r'name=["\']%s["\'][^>]*value=["\']([^"\']+)["\']' % name, html)
    if not m:
        m = re.search(r'value=["\']([^"\']+)["\'][^>]*name=["\']%s["\']' % name, html)
    return m.group(1) if m else None


def first_option(html, select_name):
    m = re.search(r'name=["\']%s["\'][^>]*>(.*?)</select>' % select_name, html, re.S)
    if not m:
        return None
    opt = re.search(r'<option value=["\']([^"\']+)["\']', m.group(1))
    return opt.group(1) if opt else None


def login(op, creds):
    r = urllib.request.Request(BASE + "/login")
    html = op.open(r).read().decode()
    tok = get_token(html)
    data = urllib.parse.urlencode({"email": creds[0], "password": creds[1], "csrf_token": tok}).encode()
    req = urllib.request.Request(BASE + "/login", data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        op.open(req)
    except urllib.error.HTTPError:
        pass


def call(op, url, method="GET", fields=None):
    if fields is not None:
        data = urllib.parse.urlencode(fields).encode()
        req = urllib.request.Request(BASE + url, data=data, method=method)
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    else:
        req = urllib.request.Request(BASE + url, method=method)
    try:
        resp = op.open(req)
        return resp.getcode(), resp.read().decode(errors="ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="ignore")


def id_from_date(html, date):
    m = re.search(r"<tr[^>]*>.*?%s.*?</tr>" % re.escape(date), html, re.S)
    if not m:
        return None
    mid = re.search(r"/gestion/horaires/(\d+)/modifier", m.group(0))
    return mid.group(1) if mid else None


print("=== LOGIN admin ===")
op = opener()
login(op, ADM)

print("=== GET /gestion/horaires/creer ===")
code, html = call(op, "/gestion/horaires/creer")
print("GET creer:", code, "(attendu 200)")
tok = get_token(html)
emp_id = first_option(html, "id_employe")
statut_id = first_option(html, "id_statut")
print("emp_id:", emp_id, "| statut_id:", statut_id)

print("=== POST create horaire ===")
fields = {"csrf_token": tok, "id_employe": emp_id, "date_jour": TEST_DATE,
          "heure_debut": "08:00", "heure_fin": "16:00", "id_statut": statut_id}
code, _ = call(op, "/gestion/horaires/creer", method="POST", fields=fields)
print("POST create:", code, "(attendu 303)")

print("=== GET /gestion/horaires (consultation) ===")
code, html = call(op, "/gestion/horaires")
print("GET liste:", code, "(attendu 200)")
print("contient date test:", TEST_DATE in html)
hid = id_from_date(html, TEST_DATE)
print("horaire id (ligne test):", hid)

print("=== GET modifier ===")
code, html = call(op, f"/gestion/horaires/{hid}/modifier")
print("GET modifier:", code, "(attendu 200)")
tok2 = get_token(html)
statut2 = first_option(html, "id_statut")

print("=== POST modify (heure_fin 17:00) ===")
fields2 = {"csrf_token": tok2, "id_employe": emp_id, "date_jour": TEST_DATE,
           "heure_debut": "08:00", "heure_fin": "17:00", "id_statut": statut2}
code, _ = call(op, f"/gestion/horaires/{hid}/modifier", method="POST", fields=fields2)
print("POST modify:", code, "(attendu 303)")

print("=== GUARDS ===")
ope = opener()
login(ope, EMP)
code, _ = call(ope, "/gestion/horaires")
print("GET /gestion/horaires (employe) :", code, "(attendu 403)")

code, _ = call(op, "/gestion/horaires/99999/modifier")
print("GET modifier id=99999 :", code, "(attendu 404)")

code, _ = call(op, "/gestion/horaires/creer", method="POST",
               fields={"id_employe": emp_id, "date_jour": TEST_DATE, "heure_debut": "08:00",
                        "heure_fin": "16:00", "id_statut": statut_id})
print("POST create sans CSRF :", code, "(attendu 422)")

tok3 = get_token(call(op, "/gestion/horaires/creer")[1])
code, _ = call(op, "/gestion/horaires/creer", method="POST",
               fields={"csrf_token": tok3, "id_employe": emp_id, "date_jour": TEST_DATE,
                        "heure_debut": "08:00", "heure_fin": "16:00", "id_statut": statut_id})
print("POST create doublon :", code, "(attendu 409)")

tok4 = get_token(call(op, "/gestion/horaires/creer")[1])
code, _ = call(op, "/gestion/horaires/creer", method="POST",
               fields={"csrf_token": tok4, "id_employe": emp_id, "date_jour": TEST_DATE,
                        "heure_debut": "16:00", "heure_fin": "08:00", "id_statut": statut_id})
print("POST create heure_debut>=heure_fin :", code, "(attendu 400)")

print("=== FIN ===")
