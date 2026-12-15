import os
import re
import secrets
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware
from starlette.status import HTTP_303_SEE_OTHER

from app.database import get_db
from app.heures import (
    calculer_total_heures,
    regrouper_par_jour,
)
from app.models import (
    ApprobationDiscordance,
    BanqueMaladie,
    BanqueVacances,
    DemandeConge,
    Employe,
    Horaire,
    Poincon,
    Role,
    StatutJournee,
    Utilisateur,
)
from app.rapports import (
    calculer_heures_prevues,
    empreinte_horaire,
    generer_rapport,
)
from app.security import hash_password, verify_password

load_dotenv()

app = FastAPI(title="VetTime")


def get_current_user(
    request: Request, db: Session = Depends(get_db)
):
    user_id = request.session.get("user_id")
    if user_id is None:
        raise HTTPException(
            status_code=HTTP_303_SEE_OTHER, headers={"Location": "/login"}
        )
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or not user.actif:
        request.session.clear()
        raise HTTPException(status_code=403, detail="Compte inactif")
    return user_id


templates = Jinja2Templates(directory="templates")

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY"),
    https_only=os.getenv("VETTIME_HTTPS_ONLY", "true").lower() != "false",
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/health/db")
def health_db(db: Session = Depends(get_db)):
    # Vérifie que la base répond (requête minimale).
    # Si la DB est injoignable, get_db lève déjà 503 ; on ajoute un garde explicite.
    try:
        db.execute(text("SELECT 1")).scalar()
    except SQLAlchemyError as e:
        raise HTTPException(status_code=503, detail=f"database unreachable: {e}")
    return {"status": "ok", "database": "connected"}


@app.get("/login")
def login_page(request: Request):
    if "csrf_token" not in request.session:
        request.session["csrf_token"] = secrets.token_hex(32)
    return templates.TemplateResponse(request, "login.html")


@app.post("/login")
def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    csrf_token: str = Form(...),
    db: Session = Depends(get_db),
):
    if not request.session.get("csrf_token") or csrf_token != request.session.get(
        "csrf_token"
    ):
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.email == email).first()
    if user and user.actif and verify_password(password, user.mot_de_passe_hash):
        request.session["user_id"] = user.id_utilisateur
        request.session["role"] = user.role.nom
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request, "login.html", {"error": "Identifiants invalides"}
    )


@app.post("/pointe")
def pointe(
    request: Request,
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not request.session.get("csrf_token") or csrf_token != request.session.get(
        "csrf_token"
    ):
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    dernier = (
        db.query(Poincon)
        .filter(Poincon.id_utilisateur == user_id)
        .order_by(Poincon.horodatage.desc())
        .first()
    )
    type_p = "sortie" if (dernier and dernier.type_poincon == "entree") else "entree"
    db.add(Poincon(id_utilisateur=user_id, type_poincon=type_p))
    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.get("/poincons")
def poincons(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    liste = (
        db.query(Poincon)
        .filter(Poincon.id_utilisateur == user_id)
        .order_by(Poincon.horodatage.desc())
        .all()
    )
    return templates.TemplateResponse(request, "poincons.html", {"poincons": liste})


@app.get("/horaire")
def horaire(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    poincons = (
        db.query(Poincon)
        .filter(Poincon.id_utilisateur == user_id)
        .order_by(Poincon.horodatage.asc())
        .all()
    )
    jours = regrouper_par_jour(poincons)
    total = calculer_total_heures(poincons)
    return templates.TemplateResponse(
        request, "horaire.html", {"jours": jours, "total": total}
    )


@app.get("/")
def home(request: Request, user_id: int = Depends(get_current_user)):
    return templates.TemplateResponse(request, "home.html")


@app.post("/logout")
def logout(request: Request, csrf_token: str = Form(...)):
    if not request.session.get("csrf_token") or csrf_token != request.session.get(
        "csrf_token"
    ):
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


@app.get("/conges/nouveau")
def conges_nouveau(request: Request, user_id: int = Depends(get_current_user)):
    if "csrf_token" not in request.session:
        request.session["csrf_token"] = secrets.token_hex(32)
    return templates.TemplateResponse(request, "conges_nouveau.html")


@app.get("/conges/solde")
def conges_solde(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    employe = db.query(Employe).filter(Employe.utilisateur_id == user_id).first()
    if employe is None:
        return templates.TemplateResponse(
            request,
            "conges_solde.html",
            {
                "employe": None,
                "banque": None,
                "message": "Aucun dossier employé associé à votre compte",
            },
        )
    banque = (
        db.query(BanqueVacances)
        .filter(BanqueVacances.id_employe == employe.id_employe)
        .first()
    )
    if banque is None:
        return templates.TemplateResponse(
            request,
            "conges_solde.html",
            {
                "employe": employe,
                "banque": None,
                "message": "Aucune attribution enregistrée",
            },
        )
    return templates.TemplateResponse(
        request,
        "conges_solde.html",
        {"employe": employe, "banque": banque, "message": None},
    )


@app.post("/conges")
def soumettre_conge(
    request: Request,
    type_conge: str = Form(...),
    date_debut: date = Form(...),
    date_fin: date = Form(...),
    motif: str = Form(""),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not request.session.get("csrf_token") or csrf_token != request.session.get(
        "csrf_token"
    ):
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    if type_conge not in ("vacances", "maladie"):
        raise HTTPException(status_code=400, detail="type_conge invalide")
    if date_fin < date_debut:
        raise HTTPException(status_code=400, detail="date_fin avant date_debut")
    employe = db.query(Employe).filter(Employe.utilisateur_id == user_id).first()
    if employe is None:
        raise HTTPException(status_code=400, detail="Aucun employe lie a ce compte")
    # statut force cote serveur, jamais provenant du formulaire
    db.add(
        DemandeConge(
            id_employe=employe.id_employe,
            type_conge=type_conge,
            date_debut=date_debut,
            date_fin=date_fin,
            motif=motif or None,
            statut="en_attente",
        )
    )
    db.commit()
    return RedirectResponse(url="/", status_code=303)


@app.get("/gestion/conges")
def gestion_conges(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    demandes = (
        db.query(DemandeConge)
        .filter(DemandeConge.statut == "en_attente")
        .order_by(DemandeConge.date_debut)
        .all()
    )
    return templates.TemplateResponse(
        request, "gestion_conges.html", {"demandes": demandes}
    )


@app.post("/gestion/conges/{id_demande}/approuver")
def approuver_conge(
    request: Request,
    id_demande: int,
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    demande = db.query(DemandeConge).filter(DemandeConge.id_demande == id_demande).first()
    if demande is None:
        raise HTTPException(status_code=404, detail="Demande introuvable")
    nb_jours = (demande.date_fin - demande.date_debut).days + 1
    if demande.type_conge == "vacances":
        banque_modele = BanqueVacances
    elif demande.type_conge == "maladie":
        banque_modele = BanqueMaladie
    else:
        raise HTTPException(status_code=400, detail="type_conge invalide")

    # Claim atomique : la condition est reevaluee par PostgreSQL a l ecriture.
    claim = (
        update(DemandeConge)
        .where(DemandeConge.id_demande == id_demande)
        .where(DemandeConge.statut == "en_attente")
        .values(statut="approuve", approuve_par=user_id, approuve_le=datetime.now())
    )
    if db.execute(claim).rowcount != 1:
        raise HTTPException(status_code=409, detail="Demande deja traitee")

    # Debit conditionnel : l invariant est verifie au moment de l ecriture.
    valeurs_debit = {"solde_actuel": banque_modele.solde_actuel - nb_jours}
    if banque_modele in (BanqueVacances, BanqueMaladie):
        valeurs_debit["version"] = banque_modele.version + 1
    debit = (
        update(banque_modele)
        .where(banque_modele.id_employe == demande.id_employe)
        .where(banque_modele.solde_actuel >= nb_jours)
        .values(**valeurs_debit)
    )
    if db.execute(debit).rowcount != 1:
        raise HTTPException(
            status_code=409, detail="Solde insuffisant pour approuver cette demande"
        )

    db.commit()
    return RedirectResponse(url="/gestion/conges", status_code=303)


@app.post("/gestion/conges/{id_demande}/refuser")
def refuser_conge(
    request: Request,
    id_demande: int,
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    demande = db.query(DemandeConge).filter(DemandeConge.id_demande == id_demande).first()
    if demande is None:
        raise HTTPException(status_code=404, detail="Demande introuvable")
    refus = (
        update(DemandeConge)
        .where(DemandeConge.id_demande == id_demande)
        .where(DemandeConge.statut == "en_attente")
        .values(statut="refuse", approuve_par=user_id, approuve_le=datetime.now())
    )
    if db.execute(refus).rowcount != 1:
        raise HTTPException(status_code=409, detail="Demande deja traitee")
    db.commit()
    return RedirectResponse(url="/gestion/conges", status_code=303)


@app.get("/gestion/conges/banques")
def gestion_banques(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom != "admin":
        raise HTTPException(status_code=403, detail="Acces refuse : admin requis")
    if "csrf_token" not in request.session:
        request.session["csrf_token"] = secrets.token_hex(32)
    employes = db.query(Employe).order_by(Employe.nom, Employe.prenom).all()
    banques = {b.id_employe: b for b in db.query(BanqueVacances).all()}
    banques_maladie = {b.id_employe: b for b in db.query(BanqueMaladie).all()}
    return templates.TemplateResponse(
        request,
        "gestion_banques.html",
        {
            "employes": employes,
            "banques": banques,
            "banques_maladie": banques_maladie,
            "annee": date.today().year,
        },
    )


@app.post("/gestion/conges/banques/attribuer")
def attribuer_banque(
    request: Request,
    id_employe: int = Form(...),
    annee: int = Form(...),
    jours_alloues: Decimal = Form(...),
    jours_reportes: Decimal = Form(...),
    motif_report: str = Form(""),
    version: int = Form(...),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom != "admin":
        raise HTTPException(status_code=403, detail="Acces refuse : admin requis")
    if jours_alloues <= 0 or jours_reportes < 0:
        raise HTTPException(status_code=400, detail="Jours invalides")
    motif = motif_report.strip() or None
    if jours_reportes > 0 and not motif:
        raise HTTPException(status_code=400, detail="Motif obligatoire pour un report")
    employe = db.get(Employe, id_employe)
    if employe is None:
        raise HTTPException(status_code=404, detail="Employe introuvable")
    try:
        renouvellement = date(annee, 5, 1)
    except ValueError:
        raise HTTPException(status_code=400, detail="annee invalide")

    solde = jours_alloues + jours_reportes
    banque = db.query(BanqueVacances).filter_by(id_employe=id_employe).first()
    if banque is None:
        try:
            db.add(
                BanqueVacances(
                    id_employe=id_employe,
                    solde_actuel=solde,
                    jours_alloues=jours_alloues,
                    jours_reportes=jours_reportes,
                    motif_report=motif,
                    version=0,
                    annee=annee,
                    renouvellement=renouvellement,
                )
            )
            db.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Attribution concurrente")
    else:
        attribution = (
            update(BanqueVacances)
            .where(BanqueVacances.id_employe == id_employe)
            .where(BanqueVacances.version == version)
            .where(
                BanqueVacances.annee.is_(None) | (BanqueVacances.annee < annee)
            )
            .values(
                solde_actuel=solde,
                jours_alloues=jours_alloues,
                jours_reportes=jours_reportes,
                motif_report=motif,
                annee=annee,
                renouvellement=renouvellement,
                version=BanqueVacances.version + 1,
            )
        )
        if db.execute(attribution).rowcount != 1:
            courante = db.execute(
                text(
                    "SELECT annee FROM banques_vacances WHERE id_employe = :employe"
                ),
                {"employe": id_employe},
            ).one_or_none()
            annee_ok = courante is not None and courante.annee is not None
            if annee_ok and courante.annee >= annee:
                raise HTTPException(
                    status_code=409, detail="Attribution deja faite ou annee anterieure"
                )
            raise HTTPException(
                status_code=409, detail="Attribution modifiee entre-temps"
            )
    db.commit()
    return RedirectResponse(url="/gestion/conges/banques", status_code=303)


@app.post("/gestion/conges/banques/maladie/attribuer")
def attribuer_banque_maladie(
    request: Request,
    id_employe: int = Form(...),
    annee: int = Form(...),
    jours_alloues: Decimal = Form(...),
    version: int = Form(...),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom != "admin":
        raise HTTPException(status_code=403, detail="Acces refuse : admin requis")
    if jours_alloues <= 0:
        raise HTTPException(status_code=400, detail="Jours invalides")
    if db.get(Employe, id_employe) is None:
        raise HTTPException(status_code=404, detail="Employe introuvable")
    try:
        renouvellement = date(annee, 1, 1)
    except ValueError:
        raise HTTPException(status_code=400, detail="annee invalide")

    banque = (
        db.query(BanqueMaladie).filter_by(id_employe=id_employe).first()
    )
    if banque is None:
        try:
            db.add(
                BanqueMaladie(
                    id_employe=id_employe,
                    solde_actuel=jours_alloues,
                    jours_alloues=jours_alloues,
                    cash_out_du=0,
                    version=0,
                    annee=annee,
                    renouvellement=renouvellement,
                )
            )
            db.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="Attribution concurrente")
    else:
        cash_out = banque.solde_actuel if banque.solde_actuel > 0 else 0
        attribution = (
            update(BanqueMaladie)
            .where(BanqueMaladie.id_employe == id_employe)
            .where(BanqueMaladie.version == version)
            .where(
                BanqueMaladie.annee.is_(None) | (BanqueMaladie.annee < annee)
            )
            .values(
                solde_actuel=jours_alloues,
                jours_alloues=jours_alloues,
                cash_out_du=cash_out,
                annee=annee,
                renouvellement=renouvellement,
                version=BanqueMaladie.version + 1,
            )
        )
        if db.execute(attribution).rowcount != 1:
            courante = db.execute(
                text("SELECT annee FROM banques_maladie WHERE id_employe = :employe"),
                {"employe": id_employe},
            ).one_or_none()
            annee_ok = courante is not None and courante.annee is not None
            if annee_ok and courante.annee >= annee:
                raise HTTPException(
                    status_code=409, detail="Attribution deja faite ou annee anterieure"
                )
            raise HTTPException(
                status_code=409, detail="Attribution modifiee entre-temps"
            )
    db.commit()
    return RedirectResponse(url="/gestion/conges/banques", status_code=303)


@app.get("/gestion/horaires/creer")
def horaires_creer_get(
    request: Request,
    succes: str | None = None,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    employes = db.query(Employe).join(Utilisateur).order_by(Employe.nom).all()
    statuts = db.query(StatutJournee).order_by(StatutJournee.id_statut).all()
    return templates.TemplateResponse(
        request,
        "gestion_horaires_creer.html",
        {"employes": employes, "statuts": statuts, "succes": succes},
    )


@app.post("/gestion/horaires/creer")
def horaires_creer_post(
    request: Request,
    id_employe: int = Form(...),
    date_jour: date = Form(...),
    heure_debut: time = Form(...),
    heure_fin: time = Form(...),
    id_statut: int = Form(...),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    employe = db.query(Employe).filter(Employe.id_employe == id_employe).first()
    if employe is None:
        raise HTTPException(status_code=404, detail="Employe introuvable")
    statut = db.query(StatutJournee).filter(StatutJournee.id_statut == id_statut).first()
    if statut is None:
        raise HTTPException(status_code=404, detail="Statut introuvable")
    if heure_debut >= heure_fin:
        raise HTTPException(
            status_code=400,
            detail="heure_debut doit etre avant heure_fin",
        )
    existe = (
        db.query(Horaire)
        .filter(Horaire.id_employe == id_employe, Horaire.date_jour == date_jour)
        .first()
    )
    if existe is not None:
        raise HTTPException(
            status_code=409,
            detail="Horaire deja present pour cet employe a cette date",
        )
    h = Horaire(
        id_employe=id_employe,
        date_jour=date_jour,
        heure_debut=heure_debut,
        heure_fin=heure_fin,
        id_statut=id_statut,
    )
    db.add(h)
    db.commit()
    return RedirectResponse(url="/gestion/horaires", status_code=303)


@app.get("/gestion/horaires/{id_horaire}/modifier")
def horaires_modifier_get(
    request: Request,
    id_horaire: int,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    horaire = db.query(Horaire).filter(Horaire.id_horaire == id_horaire).first()
    if horaire is None:
        raise HTTPException(status_code=404, detail="Horaire introuvable")
    employes = db.query(Employe).join(Utilisateur).order_by(Employe.nom).all()
    statuts = db.query(StatutJournee).order_by(StatutJournee.id_statut).all()
    return templates.TemplateResponse(
        request,
        "gestion_horaires_modifier.html",
        {"horaire": horaire, "employes": employes, "statuts": statuts},
    )


@app.post("/gestion/horaires/{id_horaire}/modifier")
def horaires_modifier_post(
    request: Request,
    id_horaire: int,
    id_employe: int = Form(...),
    date_jour: date = Form(...),
    heure_debut: time = Form(...),
    heure_fin: time = Form(...),
    id_statut: int = Form(...),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    horaire = db.query(Horaire).filter(Horaire.id_horaire == id_horaire).first()
    if horaire is None:
        raise HTTPException(status_code=404, detail="Horaire introuvable")
    employe = db.query(Employe).filter(Employe.id_employe == id_employe).first()
    if employe is None:
        raise HTTPException(status_code=404, detail="Employe introuvable")
    statut = db.query(StatutJournee).filter(StatutJournee.id_statut == id_statut).first()
    if statut is None:
        raise HTTPException(status_code=404, detail="Statut introuvable")
    if heure_debut >= heure_fin:
        raise HTTPException(
            status_code=400,
            detail="heure_debut doit etre avant heure_fin",
        )
    conflit = (
        db.query(Horaire)
        .filter(
            Horaire.id_employe == id_employe,
            Horaire.date_jour == date_jour,
            Horaire.id_horaire != id_horaire,
        )
        .first()
    )
    if conflit is not None:
        raise HTTPException(
            status_code=409,
            detail="Horaire deja present pour cet employe a cette date",
        )
    horaire.id_employe = id_employe
    horaire.date_jour = date_jour
    horaire.heure_debut = heure_debut
    horaire.heure_fin = heure_fin
    horaire.id_statut = id_statut
    db.commit()
    return RedirectResponse(url="/gestion/horaires", status_code=303)


@app.get("/gestion/horaires")
def horaires_liste(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    horaires = (
        db.query(Horaire)
        .join(Employe)
        .order_by(Horaire.date_jour, Employe.nom)
        .all()
    )
    return templates.TemplateResponse(
        request,
        "gestion_horaires.html",
        {"horaires": horaires},
    )

@app.get("/gestion/poincons")
def poincons_gestion(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    employes = db.query(Employe).order_by(Employe.nom, Employe.prenom).all()
    return templates.TemplateResponse(
        request, "gestion_poincons.html", {"employes": employes}
    )


@app.get("/gestion/poincons/{id_employe}")
def poincons_employe(
    request: Request,
    id_employe: int,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    employe = db.query(Employe).filter(Employe.id_employe == id_employe).first()
    if employe is None:
        raise HTTPException(status_code=404, detail="Employe introuvable")
    poincons = (
        db.query(Poincon)
        .filter(Poincon.id_utilisateur == employe.utilisateur_id)
        .order_by(Poincon.horodatage.desc())
        .all()
    )
    return templates.TemplateResponse(
        request, "poincons_employe.html", {"employe": employe, "poincons": poincons}
    )


@app.get("/gestion/poincons/{id_poincon}/corriger")
def poincon_corriger_get(
    request: Request,
    id_poincon: int,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    poincon = db.query(Poincon).filter(Poincon.id_poincon == id_poincon).first()
    if poincon is None:
        raise HTTPException(status_code=404, detail="Poincon introuvable")
    employe = (
        db.query(Employe).filter(Employe.utilisateur_id == poincon.id_utilisateur).first()
    )
    return templates.TemplateResponse(
        request, "poincon_corriger.html", {"poincon": poincon, "employe": employe}
    )


@app.post("/gestion/poincons/{id_poincon}/corriger")
def poincon_corriger_post(
    request: Request,
    id_poincon: int,
    type_poincon: str = Form(...),
    horodatage: str = Form(...),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    poincon = db.query(Poincon).filter(Poincon.id_poincon == id_poincon).first()
    if poincon is None:
        raise HTTPException(status_code=404, detail="Poincon introuvable")
    if type_poincon not in ("entree", "sortie"):
        raise HTTPException(status_code=400, detail="Type de poincon invalide")
    try:
        dt = datetime.fromisoformat(horodatage.replace(" ", "T"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Horodatage invalide")
    poincon.type_poincon = type_poincon
    poincon.horodatage = dt
    db.commit()
    employe = (
        db.query(Employe).filter(Employe.utilisateur_id == poincon.id_utilisateur).first()
    )
    return RedirectResponse(
        url=f"/gestion/poincons/{employe.id_employe}", status_code=303
    )

@app.get("/gestion/rapports")
def rapports(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
    debut: str = None,
    fin: str = None,
    employe_id: int = None,
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(status_code=403, detail="Acces refuse : gerant ou admin requis")
    rapport = None
    if debut and fin:
        try:
            d = datetime.strptime(debut, "%Y-%m-%d").date()
            f = datetime.strptime(fin, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (AAAA-MM-JJ)")
        if d > f:
            raise HTTPException(
                status_code=400, detail="Date de debut apres la date de fin"
            )
        ids = [employe_id] if employe_id else None
        if employe_id:
            emp = db.query(Employe).filter(Employe.id_employe == employe_id).first()
            if emp is None:
                raise HTTPException(status_code=404, detail="Employe introuvable")
        rapport = generer_rapport(db, d, f, ids)
    employes = db.query(Employe).order_by(Employe.nom, Employe.prenom).all()
    return templates.TemplateResponse(
        request,
        "gestion_rapports.html",
        {
            "rapport": rapport,
            "employes": employes,
            "debut": debut,
            "fin": fin,
            "employe_id": employe_id,
        },
    )


@app.post("/gestion/rapports/approbations")
def approuver_discordance(
    request: Request,
    id_employe: int = Form(...),
    date_jour: date = Form(...),
    empreinte: str = Form(...),
    csrf_token: str = Form(...),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # CSRF : meme garde que les autres routes.
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    # Role admin OU gerant (regle cliente #6 : pas seulement admin).
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    if user is None or user.role.nom not in ("gerant", "admin"):
        raise HTTPException(
            status_code=403, detail="Acces refuse : gerant ou admin requis"
        )
    # Rechargement des donnees VIVANTES (jamais fournies par le client).
    emp = db.query(Employe).filter(Employe.id_employe == id_employe).first()
    if emp is None:
        raise HTTPException(status_code=404, detail="Employe introuvable")
    horaire = (
        db.query(Horaire)
        .filter(Horaire.id_employe == id_employe, Horaire.date_jour == date_jour)
        .first()
    )
    if horaire is None:
        raise HTTPException(status_code=404, detail="Aucun horaire pour cette date")
    poincons_jour = (
        db.query(Poincon)
        .filter(Poincon.id_utilisateur == emp.utilisateur_id)
        .filter(Poincon.horodatage >= datetime.combine(date_jour, datetime.min.time()))
        .filter(Poincon.horodatage <= datetime.combine(date_jour, datetime.max.time()))
        .all()
    )
    # Recalcul cote serveur de l'empreinte.
    empreinte_calculee = empreinte_horaire(horaire, poincons_jour)
    if empreinte_calculee != empreinte:
        # Les donnees ont change depuis l'affichage du rapport -> 409.
        raise HTTPException(
            status_code=409,
            detail="Donnees perimees : actualisez le rapport avant d'approuver",
        )
    # Verification qu'il y a bien une discordance a approuver.
    ht = calculer_total_heures(poincons_jour)
    hp = calculer_heures_prevues([horaire])
    ecart = ht - hp
    if ecart == timedelta():
        raise HTTPException(
            status_code=409, detail="Aucune discordance a approuver pour cette date"
        )
    # Upsert : une seule approbation courante par (employe, jour).
    # Mise a jour en place si elle existe (evite la violation de UNIQUE
    # (id_employe, date_jour) lors du delete+insert).
    exist = (
        db.query(ApprobationDiscordance)
        .filter(
            ApprobationDiscordance.id_employe == id_employe,
            ApprobationDiscordance.date_jour == date_jour,
        )
        .first()
    )
    if exist is not None:
        exist.empreinte_entrees = empreinte_calculee
        exist.ecart_approuve = ecart
        exist.approuve_par_id = user_id
        exist.approuve_le = datetime.now()
        exist.statut = "approuve"
    else:
        db.add(
            ApprobationDiscordance(
                id_employe=id_employe,
                date_jour=date_jour,
                empreinte_entrees=empreinte_calculee,
                ecart_approuve=ecart,
                approuve_par_id=user_id,
                approuve_le=datetime.now(),
                statut="approuve",
            )
        )
    db.commit()
    return RedirectResponse(url="/gestion/rapports", status_code=303)


ROLES_CREABLES = ("employe", "gerant")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _exiger_admin(user: Utilisateur | None) -> None:
    if user is None or user.role.nom != "admin":
        raise HTTPException(status_code=403, detail="Acces refuse : admin requis")


@app.get("/gestion/utilisateurs")
def gestion_utilisateurs(
    request: Request,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    _exiger_admin(user)
    utilisateurs = db.query(Utilisateur).order_by(Utilisateur.email).all()
    return templates.TemplateResponse(
        request,
        "admin_utilisateurs.html",
        {"utilisateurs": utilisateurs, "roles": ROLES_CREABLES},
    )


@app.post("/gestion/utilisateurs/creer")
def creer_utilisateur(
    request: Request,
    csrf_token: str = Form(...),
    email: str | None = Form(None),
    mot_de_passe: str | None = Form(None),
    role: str | None = Form(None),
    nom: str | None = Form(None),
    prenom: str | None = Form(None),
    poste: str = Form(""),
    heures_contrat_semaine: str | None = Form(None),
    actif: str | None = Form(None),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    _exiger_admin(user)

    email = (email or "").strip().lower()
    nom = (nom or "").strip()
    prenom = (prenom or "").strip()
    poste = poste.strip() or None
    role = (role or "").strip()

    if not EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=400, detail="Courriel invalide")
    mot_de_passe = mot_de_passe or ""
    if len(mot_de_passe) < 12:
        raise HTTPException(status_code=400, detail="Mot de passe trop court (12 caracteres minimum)")
    if role not in ROLES_CREABLES:
        raise HTTPException(status_code=400, detail="Role non autorise")
    if not nom or not prenom or len(nom) > 50 or len(prenom) > 50:
        raise HTTPException(status_code=400, detail="Nom et prenom obligatoires (50 caracteres maximum)")
    if poste is not None and len(poste) > 50:
        raise HTTPException(status_code=400, detail="Poste trop long (50 caracteres maximum)")

    heures = None
    if heures_contrat_semaine and heures_contrat_semaine.strip():
        try:
            heures = Decimal(heures_contrat_semaine.strip())
        except InvalidOperation:
            raise HTTPException(status_code=400, detail="Heures contractuelles invalides")
        if heures <= 0 or heures > 80:
            raise HTTPException(status_code=400, detail="Heures contractuelles hors limites")

    if db.query(Utilisateur).filter(func.lower(Utilisateur.email) == email).first():
        raise HTTPException(status_code=409, detail="Courriel deja utilise")
    role_row = db.query(Role).filter(Role.nom == role).first()
    if role_row is None:
        raise HTTPException(status_code=400, detail="Role inconnu")

    nom_complet = f"{prenom} {nom}"
    try:
        compte = Utilisateur(
            email=email,
            mot_de_passe_hash=hash_password(mot_de_passe),
            id_role=role_row.id_role,
            nom_complet=nom_complet,
            actif=actif is not None,
        )
        db.add(compte)
        db.flush()
        db.add(
            Employe(
                utilisateur_id=compte.id_utilisateur,
                nom=nom,
                prenom=prenom,
                poste=poste,
                heures_contrat_semaine=heures,
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Courriel deja utilise")
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Creation impossible")

    return RedirectResponse(url="/gestion/utilisateurs", status_code=303)


def _confirmation_desactivation_valide(
    request: Request, id_utilisateur: int, jeton: str | None
) -> bool:
    return (
        request.session.get("desactivation_id") == id_utilisateur
        and request.session.get("desactivation_jeton") == jeton
        and jeton is not None
    )


@app.get("/gestion/utilisateurs/{id_utilisateur}/desactiver")
def page_desactiver(
    request: Request,
    id_utilisateur: int,
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    _exiger_admin(user)
    if id_utilisateur == user_id:
        raise HTTPException(
            status_code=400, detail="Impossible de desactiver son propre compte"
        )
    cible = db.get(Utilisateur, id_utilisateur)
    if cible is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    if not cible.actif:
        return RedirectResponse(url="/gestion/utilisateurs", status_code=303)
    jeton = secrets.token_hex(16)
    request.session["desactivation_id"] = id_utilisateur
    request.session["desactivation_jeton"] = jeton
    return templates.TemplateResponse(
        request,
        "admin_desactiver.html",
        {"cible": cible, "jeton": jeton},
    )


@app.post("/gestion/utilisateurs/{id_utilisateur}/desactiver/confirmer")
def desactiver_utilisateur(
    request: Request,
    id_utilisateur: int,
    csrf_token: str = Form(...),
    confirmation_token: str | None = Form(None),
    user_id: int = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    token = request.session.get("csrf_token")
    if not token or csrf_token != token:
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
    user = db.query(Utilisateur).filter(Utilisateur.id_utilisateur == user_id).first()
    _exiger_admin(user)
    if id_utilisateur == user_id:
        raise HTTPException(
            status_code=400, detail="Impossible de desactiver son propre compte"
        )
    cible = db.get(Utilisateur, id_utilisateur)
    if cible is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    if not cible.actif:
        request.session.pop("desactivation_id", None)
        request.session.pop("desactivation_jeton", None)
        return RedirectResponse(url="/gestion/utilisateurs", status_code=303)
    if not _confirmation_desactivation_valide(
        request, id_utilisateur, confirmation_token
    ):
        raise HTTPException(status_code=403, detail="Confirmation invalide")
    cible.actif = False
    db.commit()
    request.session.pop("desactivation_id", None)
    request.session.pop("desactivation_jeton", None)
    return RedirectResponse(url="/gestion/utilisateurs", status_code=303)