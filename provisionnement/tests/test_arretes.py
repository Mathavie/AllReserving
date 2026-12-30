"""Provisions à une fin de mois quelconque."""
import numpy as np
import pandas as pd
import pytest

import provisionnement as pv

# le même sinistre se répète chaque mois : 100 payés le mois même, 60 un an après, 40 deux ans après
VERSEMENTS = {0: 100.0, 12: 60.0, 24: 40.0}


@pytest.fixture(scope="module")
def df():
    lignes = []
    for k, mois in enumerate(pd.date_range("2010-01-01", "2017-12-01", freq="MS")):
        for retard, montant in VERSEMENTS.items():
            survenance = mois + pd.Timedelta(days=9)
            lignes.append({"sinistre": f"S{k}", "date_survenance": survenance,
                           "date_paiement": survenance + pd.DateOffset(months=retard), "montant": montant,
                           "delai_declaration": 0, "branche": "Auto", "branche_code": "AUTO",
                           "produit": "P", "garantie": "G", "nature": "N"})
    d = pd.DataFrame(lignes)
    d["annee_survenance"], d["annee_paiement"] = d["date_survenance"].dt.year, d["date_paiement"].dt.year
    return d


FINS_DE_MOIS = [f"{d:%Y-%m-%d}" for d in pd.date_range("2016-01-01", "2016-12-31", freq="M" if pd.__version__ < "2.2" else "ME")]
EXPO = {"exposition": "nombre", "sp_a_priori": 200.0}
METHODES = {
    "chain_ladder": (pv.chain_ladder, {}),
    "mack": (pv.mack, {}),
    "bornhuetter_ferguson": (pv.bornhuetter_ferguson, EXPO),
    "benktander": (pv.benktander, EXPO),
    "loss_ratio": (pv.loss_ratio, EXPO),
    "cape_cod": (pv.cape_cod, {"exposition": "nombre"}),
    "cout_moyen": (pv.cout_moyen, {"exposition": "triangle_nombres"}),
    "separation": (pv.methode_separation, {"exposition": "triangle_nombres"}),
    "glm": (pv.glm_poisson_surdisperse, {}),
}


def reste_a_payer(df, arrete):
    """Vraie réserve : versements futurs des sinistres déjà survenus."""
    return df.loc[(df["date_survenance"] <= arrete) & (df["date_paiement"] > arrete), "montant"].sum()


@pytest.mark.parametrize("arrete", FINS_DE_MOIS)
@pytest.mark.parametrize("nom", METHODES)
def test_reserve_exacte_des_sinistres_survenus(df, nom, arrete):
    methode, options = METHODES[nom]
    r = pv.provisionner(df, methode, debut=2010, date_arrete=arrete, **options)
    assert r.total == pytest.approx(reste_a_payer(df, arrete), rel=1e-6)
    assert r.payes.sum() == pytest.approx(df.loc[df["date_paiement"] <= arrete, "montant"].sum())


def test_primes_annuelles_au_prorata(df):
    primes = pd.Series(12 * 250.0, index=range(2010, 2017))   # 250 de prime par mois, S/P de 80 %
    r = pv.provisionner(df, pv.bornhuetter_ferguson, debut=2010, date_arrete="2016-05-31",
                        exposition=primes, sp_a_priori=0.8)
    assert r.total == pytest.approx(reste_a_payer(df, "2016-05-31"))
    with pytest.raises(ValueError, match="2016"):
        pv.provisionner(df, pv.bornhuetter_ferguson, debut=2010, date_arrete="2016-05-31",
                        exposition=primes.iloc[:-1], sp_a_priori=0.8)


def test_fin_de_periode_identique_au_calcul_direct(df):
    direct = pv.mack(pv.construire_triangle(df, debut=2010, date_arrete="2016-12-31"))
    r = pv.provisionner(df, pv.mack, debut=2010, date_arrete="2016-12-31")
    pd.testing.assert_frame_equal(r.resume(), direct.resume())


def test_simulations_reunies(df):
    bruit = np.random.default_rng(0).uniform(0.7, 1.3, len(df))   # sans bruit, l'ajustement est parfait
    df = df.assign(montant=df["montant"] * bruit)
    r = pv.provisionner(df, pv.bootstrap_odp, debut=2010, date_arrete="2016-06-30", n_sim=300)
    assert r.simulations.shape == (300, 7) and np.isfinite(r.quantiles()).all()
    assert list(r.erreur_std.index) == list(range(2010, 2017)) + ["Total"]


def test_annee_en_cours_sans_paiement_signalee(df):
    d = df[~((df["annee_survenance"] == 2016) & (df["date_paiement"] <= "2016-02-29"))]
    with pytest.warns(UserWarning, match="Aucun paiement à date"):
        pv.provisionner(d, pv.chain_ladder, debut=2010, date_arrete="2016-02-29")
