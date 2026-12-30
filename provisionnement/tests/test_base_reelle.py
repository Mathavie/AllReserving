"""Non-régression sur BD Reglements.xlsx (ignoré si le fichier est absent)."""
import os

import pytest

import provisionnement as pv

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "BD Reglements.xlsx")
pytestmark = pytest.mark.skipif(not os.path.exists(FICHIER), reason="BD Reglements.xlsx absent")


@pytest.fixture(scope="module")
def df():
    return pv.charger_reglements(FICHIER)


def test_aucune_ligne_ecartee(df):
    assert len(df) == 39_958 and df.attrs["rejets"] == {}
    assert set(df["branche_code"]) == {"AUTO", "DAB"}


@pytest.mark.parametrize("branche, reserve, erreur", [("AUTO", 3_501_786_704, 608_423_271),
                                                      ("DAB", 643_032_379, None)])
def test_reserves_publiees(df, branche, reserve, erreur):
    m = pv.mack(pv.construire_triangle(df, branche))
    assert m.total == pytest.approx(reserve, abs=1)
    if erreur:
        assert m.erreur_std["Total"] == pytest.approx(erreur, abs=1)


def test_produit_automobile_seul(df):
    assert pv.chain_ladder(pv.construire_triangle(df, produit="Automobile")).total / 1e6 == pytest.approx(83.87, abs=0.01)


def test_erreur_de_mack_avec_une_annee_sans_paiement(df):
    t = pv.construire_triangle(df, garantie="Responsabilité civile")
    with pytest.warns(UserWarning, match="cellule"):
        assert pv.mack(t).erreur_std["Total"] / 1e6 == pytest.approx(229.9, abs=0.1)
