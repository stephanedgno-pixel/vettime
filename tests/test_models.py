from app.models import Base


def test_treize_tables():
    # Le modele doit refleter exactement les 13 tables :
    # 11 du schema v1.1 + poincons (issue #2) + approbations_discordance (issue #9 M1).
    assert len(Base.metadata.tables) == 13
