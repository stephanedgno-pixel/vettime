# create_approbations_table.py — Issue #9 / M1
# Cree la table approbations_discordance dans la base (pas de create_all global
# dans VetTime : les tables sont creees au schema SQL, ici on cree celle-ci
# via le moteur de l'app pour eviter de manipuler le mot de passe DB).
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
load_dotenv = __import__("dotenv").load_dotenv
load_dotenv()

from app.database import engine  # noqa: E402
from app.models import ApprobationDiscordance  # noqa: E402

if __name__ == "__main__":
    ApprobationDiscordance.__table__.create(engine, checkfirst=True)
    print("Table approbations_discordance prete (ou deja presente).")
