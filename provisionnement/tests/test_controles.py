"""Alertes, rétrotest et conformité aux sources."""
import os
import warnings

import numpy as np
import pandas as pd
import pytest

import provisionnement as pv

TA = pv.triangle_taylor_ashe()
FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "BD Reglements.xlsx")
base_reelle = pytest.mark.skipif(not os.path.exists(FICHIER), reason="BD Reglements.xlsx absent")


@pytest.fixture(scope="module")
def df():
    return pv.charger_reglements(FICHIER)


# ------------------------------------------------------------------ conformité aux sources
def test_clark_tronque_proche_de_la_valeur_publiee():
    """Clark (2003) publie 28 987 633 pour une troncature à 240 mois."""
    r = pv.clark(TA, age_troncature=20).total
    assert r == pytest.approx(28_925_123, rel=1e-4) and r == pytest.approx(28_987_633, rel=0.003)


def test_clark_troncature_trop_courte_refusee():
    with pytest.raises(ValueError, match="age_troncature"):
        pv.clark(TA, age_troncature=5)


def test_gradient_boosting_sans_regularisation_egale_chain_ladder():
    r = pv.ml_triangle(TA, "gbm", variables=("dev",), l2_regularization=0, min_samples_leaf=1)
    assert r.total == pytest.approx(18_680_856, rel=1e-5)


def test_horizon_de_la_queue():
    q = [pv.chain_ladder(TA, queue="puissance_inverse", horizon_queue=h).details["facteur_queue"] for h in (10, 100, 1000)]
    assert q == pytest.approx([1.157, 1.292, 1.318], abs=5e-4)


def test_reseau_de_neurones_moyenne_et_etendue():
    r = pv.reseau_neurones(TA, n_graines=3)
    un = [pv.reseau_neurones(TA, n_graines=1, graine=g).reserves.sum() for g in (42, 43, 44)]
    assert r.reserves.sum() == pytest.approx(np.mean(un))
    assert r.details["etendue_graines"] == pytest.approx((min(un), max(un)))
    assert (r.ultimes - r.payes).to_numpy() == pytest.approx(r.reserves.to_numpy())
    assert "tirage" in r.alertes[0]


# ------------------------------------------------------------------ moyennes de Chain Ladder
def test_chain_ladder_moyennes_sur_les_dernieres_annees():
    t = pd.DataFrame([[10, 90], [10, 20], [10, 80], [10, np.nan]], dtype=float)   # facteurs 9, 2 et 8
    assert pv.chain_ladder(t, "geometrique", n_periodes=2).ultimes[3] == pytest.approx(40)   # racine de 2 x 8
    assert pv.chain_ladder(t, "simple", n_periodes=2).ultimes[3] == pytest.approx(50)
    assert pv.chain_ladder(t, "geometrique", n_periodes=2).methode == "Chain Ladder (moyenne géométrique, 2 dernières origines)"
    assert pv.chain_ladder(t).methode == "Chain Ladder"


@base_reelle
@pytest.mark.parametrize("branche, attendus", [("AUTO", [4608, 4453, 5399, 5320]), ("DAB", [1302, 1150, 1025, 947])])
def test_chain_ladder_moyennes_base_reelle(df, branche, attendus):
    """Valeurs retrouvées par un calcul séparé, sans la bibliothèque."""
    t = pv.construire_triangle(df, branche)
    r = [pv.chain_ladder(t, m, n).total / 1e6 for n in (5, 3) for m in ("simple", "geometrique")]
    assert r == pytest.approx(attendus, abs=0.6)


# ------------------------------------------------------------------ alertes
def test_pas_d_alerte_sur_un_cas_normal():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert pv.chain_ladder(TA).alertes == [] and pv.mack(TA).resume() is not None


def test_triangle_incremental_passe_par_erreur():
    r = pv.chain_ladder(pv.decumuler(TA))
    with pytest.warns(UserWarning, match="négative"):
        r.total
    assert "négative" in pv.comparer_methodes(r)["Alerte"].iloc[0]


def test_triangle_vide_et_queue_negative_refuses():
    with pytest.raises(ValueError, match="vide"):
        pv.chain_ladder(pd.DataFrame())
    with pytest.raises(ValueError, match="queue"):
        pv.chain_ladder(TA, queue=-1)


def test_paye_tres_faible_signale_sauf_avec_un_ultime_attendu():
    t = pd.DataFrame([[1, 100], [2, np.nan]], index=[2017, 2018], dtype=float)
    assert "très faible (2018 : 1.0% payé)" in " ".join(pv.chain_ladder(t).alertes)
    assert pv.bornhuetter_ferguson(t, 100, 1).alertes == []


# ------------------------------------------------------------------ rétrotest et libellés, base réelle
@base_reelle
def test_retrotest_valeurs_de_l_audit(df):
    r = pv.retrotest(df, pv.chain_ladder, "2018-12-31", branche="AUTO") / 1e6
    assert r["Réserve"].round().tolist() == [413, 538, 824, 508, 949, 1188, 2453]
    assert r["Payé depuis"].round().tolist() == [1024, 1099, 1053, 1451, 1721, 2259, 2115]


@base_reelle
def test_retrotest_n_utilise_pas_le_futur(df):
    complet = pv.retrotest(df, arretes=["2015-06-30"], branche="DAB")
    d = df[df["date_paiement"] <= "2015-06-30"]
    assert complet["Réserve"].iloc[0] == pytest.approx(pv.chain_ladder(
        pv.construire_triangle(d, branche="DAB", date_arrete="2015-06-30")).reserves.sum())
    with pytest.raises(ValueError, match="observation"):
        pv.retrotest(df, arretes=["2019-07-31"], branche="DAB")


@base_reelle
def test_libelles_qui_changent(df):
    with pytest.warns(UserWarning, match=r"\[2017, 2018\]"):
        pv.construire_triangle(df, produit="Automobile")
    with pytest.warns(UserWarning, match="Automobile TPC"):
        t = pv.construire_triangle(df, produit="Automobile T.P.C.")
    with pytest.warns(UserWarning, match="fois le total payé"):
        pv.chain_ladder(t).total
    with pytest.warns(UserWarning, match="DÃ©fense"):
        pv.construire_triangle(df, garantie="Défense et recours")


@base_reelle
def test_triangle_par_branche_sans_avertissement(df):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        pv.construire_triangle(df, branche="AUTO")


def test_annee_en_cours_sans_paiement_signalee_dans_le_resultat():
    t = pd.DataFrame([[10, 100, 110], [20, 100, np.nan], [0, np.nan, np.nan]], index=[2017, 2018, 2019], dtype=float)
    for r in (pv.chain_ladder(t), pv.taux_ecoulement(t)):
        assert "aucun paiement à date pour 2019" in r.alertes[0]
    assert pv.taux_ecoulement(t, bf=True).alertes == []


def test_premiere_colonne_nulle_message_clair():
    t = pd.DataFrame([[0, 100, 110], [0, 100, np.nan], [0, np.nan, np.nan]], dtype=float)
    for f in (pv.moindres_carres_de_vylder, pv.methode_separation):
        with pytest.warns(UserWarning, match="première ancienneté"):
            r = f(t)
        assert "non calculable" in r.alertes[0]


def test_erreur_standard_non_calculable_signalee():
    r = pv.mack(TA)
    r.erreur_std = r.erreur_std * np.nan
    assert r.alertes == ["erreur standard non calculable"]
