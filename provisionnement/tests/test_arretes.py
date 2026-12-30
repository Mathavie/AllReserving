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
PRIMES = pd.Series(3000.0, index=range(2010, 2017))   # prime de l'année entière, S/P de 80 %


def nombres(d, arrete):
    return pv.construire_triangle(d, debut=2010, date_arrete=arrete, valeur="nombre_sinistres")


METHODES = {
    "chain_ladder": lambda t, nb: pv.chain_ladder(t),
    "mack": lambda t, nb: pv.mack(t),
    "loss_ratio": lambda t, nb: pv.loss_ratio(t, PRIMES, 0.8),
    "bornhuetter_ferguson": lambda t, nb: pv.bornhuetter_ferguson(t, PRIMES, 0.8),
    "bf_nombres": lambda t, nb: pv.bornhuetter_ferguson(t, pv.chain_ladder(nb).ultimes, 200),
    "benktander": lambda t, nb: pv.benktander(t, PRIMES, 0.8),
    "cape_cod": lambda t, nb: pv.cape_cod(t, PRIMES),
    "cout_moyen": pv.cout_moyen,
    "separation": lambda t, nb: pv.methode_separation(t, nombres=nb),
    "glm": lambda t, nb: pv.glm_poisson_surdisperse(t),
}


@pytest.mark.parametrize("arrete", FINS_DE_MOIS)
@pytest.mark.parametrize("nom", METHODES)
def test_reserve_exacte_annee_en_cours_entiere(df, nom, arrete):
    """La réserve est tout ce qui reste à payer sur les survenances 2010 à 2016, décembre compris."""
    r = METHODES[nom](pv.construire_triangle(df, debut=2010, date_arrete=arrete), nombres(df, arrete))
    reste = df.loc[(df["annee_survenance"] <= 2016) & (df["date_paiement"] > arrete), "montant"].sum()
    assert r.total == pytest.approx(reste, rel=1e-6)
    assert r.ultimes.loc[2016] == pytest.approx(12 * 200, rel=1e-6)


def test_annee_en_cours_sans_paiement_signalee(df):
    d = df[~((df["annee_survenance"] == 2016) & (df["date_paiement"] <= "2016-02-29"))]
    with pytest.warns(UserWarning, match="Aucun paiement à date"):
        pv.construire_triangle(d, debut=2010, date_arrete="2016-02-29")


@pytest.mark.parametrize("part", [1 / 12, 0.5, 1.0])
def test_clark_retrouve_sa_propre_courbe(part):
    """Triangle construit avec une croissance exponentielle connue et une première année partielle."""
    n, theta, ultime = 8, 1.5, 1000.0
    j = np.arange(n)
    g = np.where(j == 0, part * (1 - np.exp(-part / 2 / theta)), 1 - np.exp(-(j + part - 0.5) / theta))
    t = pd.DataFrame([[ultime * g[k] if k < n - i else np.nan for k in j] for i in range(n)])
    t.attrs["part_initiale"] = part
    r = pv.clark(t, forme="weibull")
    assert r.ultimes.to_numpy() == pytest.approx(ultime, rel=1e-2)


def test_part_initiale_transmise_a_clark(df):
    assert pv.construire_triangle(df, debut=2010, date_arrete="2016-03-31").attrs["part_initiale"] == 0.25
    assert pv.construire_triangle(df, debut=2010, date_arrete="2016-12-31").attrs["part_initiale"] == 1
