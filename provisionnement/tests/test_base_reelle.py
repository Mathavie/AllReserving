"""Non-régression sur BD Reglements.xlsx (ignoré si le fichier est absent)."""
import os

import pandas as pd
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


def test_reserve_a_mi_annee(df):
    t = pv.construire_triangle(df, "AUTO", date_arrete="2018-06-30")
    r = pv.chain_ladder(t)
    paye = pv.filtrer_reglements(df, "AUTO", date_arrete="2018-06-30")["montant"].sum()
    assert r.payes.sum() == pytest.approx(paye)
    assert r.total / 1e6 == pytest.approx(5330, abs=1)
    ind = pv.ml_individuel(df, branche="AUTO", date_arrete="2018-06-30")
    pd.testing.assert_frame_equal(ind.triangle, t, check_names=False, check_index_type=False, check_column_type=False)


@pytest.mark.parametrize("arrete, taux, bf", [("2018-06-30", 4022, 1823), ("2018-12-31", 3751, 2326)])
def test_ultime_2018_par_taux_ecoulement(df, arrete, taux, bf):
    t = pv.construire_triangle(df, "AUTO", date_arrete=arrete)
    assert pv.taux_ecoulement(t).ultimes[2018] / 1e6 == pytest.approx(taux, abs=1)
    assert pv.taux_ecoulement(t, bf=True).ultimes[2018] / 1e6 == pytest.approx(bf, abs=1)
