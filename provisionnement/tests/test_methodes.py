"""Valeurs de référence et contrôles des entrées des méthodes."""
import numpy as np
import pandas as pd
import pytest

import provisionnement as pv


@pytest.fixture
def tri():
    return pv.triangle_taylor_ashe()


def test_valeurs_publiees_taylor_ashe(tri):
    m = pv.mack(tri)
    assert m.total == pytest.approx(18_680_856, abs=1)
    assert m.erreur_std["Total"] == pytest.approx(2_447_095, abs=1)
    odp = pv.glm_poisson_surdisperse(tri)
    assert odp.total == pytest.approx(m.total, rel=1e-8)
    assert odp.erreur_std["Total"] == pytest.approx(2_945_646, abs=1)
    assert pv.merz_wuthrich(tri).erreur_std["Total"] == pytest.approx(1_779_242, abs=1)


def test_resultat_proportionnel_aux_montants(tri):
    a, b = pv.mack(tri), pv.mack(tri * 1000)
    assert b.total == pytest.approx(1000 * a.total)
    assert b.erreur_std["Total"] == pytest.approx(1000 * a.erreur_std["Total"])


def test_meme_graine_meme_resultat(tri):
    assert pv.bootstrap_odp(tri, n_sim=500).total == pv.bootstrap_odp(tri, n_sim=500).total


# --- Exposition mal alignée
METHODES = {
    "loss_ratio": lambda t, p: pv.loss_ratio(t, p, 0.8),
    "bornhuetter_ferguson": lambda t, p: pv.bornhuetter_ferguson(t, p, 0.8),
    "benktander": lambda t, p: pv.benktander(t, p, 0.8),
    "cape_cod": pv.cape_cod,
    "clark": lambda t, p: pv.clark(t, primes=p),
    "methode_separation": lambda t, p: pv.methode_separation(t, nombres=p),
}


@pytest.mark.parametrize("methode", METHODES.values(), ids=METHODES.keys())
def test_exposition_mal_alignee_refusee(tri, methode):
    bonne = pd.Series(7e6, index=tri.index)
    assert np.isfinite(methode(tri, bonne).total)
    for mauvaise in (bonne.set_axis(bonne.index.astype(str)), bonne.iloc[:-1], bonne.set_axis(range(2001, 2011))):
        with pytest.raises(ValueError, match="aucune valeur pour les origines"):
            methode(tri, mauvaise)


def test_separation_refuse_un_triangle_de_nombres_mal_aligne(tri):
    with pytest.raises(ValueError, match="aucune valeur"):
        pv.methode_separation(tri, nombres=(tri / 1000).set_axis(range(2001, 2011)))


def test_total_ne_masque_pas_une_valeur_manquante(tri):
    r = pv.chain_ladder(tri)
    r.reserves.iloc[-1] = np.nan
    assert np.isnan(r.total)
    assert np.isnan(r.resume().loc["Total", "Réserve"])
    assert np.isnan(pv.comparer_methodes(r, par_origine=True).loc["Total"].iloc[0])


# --- Mack avec une cellule nulle
def test_mack_cellule_nulle_ne_met_pas_la_variance_a_zero(tri):
    tri.iloc[4, 0] = 0
    with pytest.warns(UserWarning, match="1 cellule"):
        m = pv.mack(tri)
    c, f = tri.to_numpy(), m.details["facteurs"].iloc[0]
    ok = [i for i in range(9) if i != 4]
    attendu = sum(c[i, 0] * (c[i, 1] / c[i, 0] - f) ** 2 for i in ok) / (len(ok) - 1)
    assert m.details["sigma2"].iloc[0] == pytest.approx(attendu)
    assert np.isfinite(m.erreur_std["Total"])
