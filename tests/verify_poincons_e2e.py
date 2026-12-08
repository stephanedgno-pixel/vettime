import re
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)

BASE = "http://192.168.10.131:8000"
GE = ("verify-poincon-adm@vettime.local", "Test1234!")
EM = ("verify-poincon-emp@vettime.local", "Test1234!")
TEST_EMP_NAME = "Verify Poincon"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def opener():
    return build_opener(NoRedirect, HTTPCookieProcessor(CookieJar()))


def get_session(source):
    # source: HTTPResponse (getheaders) ou HTTPError (headers)
    if hasattr(source, "getheaders"):
        headers = source.getheaders()
    else:
        headers = source.headers.items()
    for k, v in headers:
        if k.lower() == "set-cookie":
            m = re.search(r"session=([^;]+)", v)
            if m:
                return m.group(1)
    return None


def get_token(html, name="csrf_token"):
    m = re.search(r'name=["\']%s["\'][^>]*value=["\']([^"\']+)["\']' % name, html)
    if not m:
        m = re.search(
            r'value=["\']([^"\']+)["\'][^>]*name=["\']%s["\']' % name, html
        )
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


def call(op, url, method="GET", fields=None, session=None):
    if fields is not None:
        data = urlencode(fields).encode()
        req = Request(BASE + url, data=data, method=method)
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    else:
        req = Request(BASE + url, method=method)
    if session:
        req.add_header("Cookie", "session=" + session)
    try:
        resp = op.open(req)
        return resp.getcode(), resp.read().decode(errors="ignore")
    except HTTPError as e:
        return e.code, e.read().decode(errors="ignore")


def find_emp_id(html):
    m = re.search(
        r"Verify</td>.*?Poincon</td>.*?href=\"/gestion/poincons/(\d+)\"", html, re.S
    )
    return m.group(1) if m else None


def find_poincon_id(html):
    m = re.search(r'href="/gestion/poincons/(\d+)/corriger"', html)
    return m.group(1) if m else None


def main():
    print("=== LOGIN gerant ===")
    op = opener()
    code, sess = login(op, GE)
    print("login code:", code, "(attendu 303)")
    print("session:", (sess[:12] + "...") if sess else None)

    print("=== GET /gestion/poincons ===")
    code, html = call(op, "/gestion/poincons", session=sess)
    print("GET liste:", code, "(attendu 200)")
    emp_id = find_emp_id(html)
    print("emp_id (test):", emp_id)

    print("=== GET /gestion/poincons/{emp_id} ===")
    code, html = call(op, f"/gestion/poincons/{emp_id}", session=sess)
    print("GET poincons emp:", code, "(attendu 200)")
    pc_id = find_poincon_id(html)
    print("poincon_id (test):", pc_id)

    print("=== GET corriger form ===")
    code, html = call(op, f"/gestion/poincons/{pc_id}/corriger", session=sess)
    print("GET form:", code, "(attendu 200)")
    tok = get_token(html)

    print("=== POST correction (type=sortie, horodatage=17:00) ===")
    fields = {
        "csrf_token": tok,
        "type_poincon": "sortie",
        "horodatage": "2026-12-10T17:00",
    }
    code, _ = call(
        op,
        f"/gestion/poincons/{pc_id}/corriger",
        method="POST",
        fields=fields,
        session=sess,
    )
    print("POST correction:", code, "(attendu 303)")

    print("=== GUARDS ===")
    code, sess_emp = login(op, EM)
    print("login employe:", code, "session?", bool(sess_emp))
    code, _ = call(op, "/gestion/poincons", session=sess_emp)
    print("GET /gestion/poincons (employe):", code, "(attendu 403)")
    code, _ = call(op, "/gestion/poincons/99999", session=sess)
    print("GET employe 99999:", code, "(attendu 404)")
    code, _ = call(op, "/gestion/poincons/99999/corriger", session=sess)
    print("GET poincon 99999/corriger:", code, "(attendu 404)")
    tok2 = get_token(
        call(op, f"/gestion/poincons/{pc_id}/corriger", session=sess)[1]
    )
    fields_nocsrf = {"type_poincon": "sortie", "horodatage": "2026-12-10T17:00"}
    code, _ = call(
        op,
        f"/gestion/poincons/{pc_id}/corriger",
        method="POST",
        fields=fields_nocsrf,
        session=sess,
    )
    print("POST sans CSRF:", code, "(attendu 422)")
    fields_badtype = {
        "csrf_token": tok2,
        "type_poincon": "x",
        "horodatage": "2026-12-10T17:00",
    }
    code, _ = call(
        op,
        f"/gestion/poincons/{pc_id}/corriger",
        method="POST",
        fields=fields_badtype,
        session=sess,
    )
    print("POST type invalide:", code, "(attendu 400)")
    fields_baddate = {
        "csrf_token": tok2,
        "type_poincon": "sortie",
        "horodatage": "pasune date",
    }
    code, _ = call(
        op,
        f"/gestion/poincons/{pc_id}/corriger",
        method="POST",
        fields=fields_baddate,
        session=sess,
    )
    print("POST horodatage invalide:", code, "(attendu 400)")


if __name__ == "__main__":
    main()
