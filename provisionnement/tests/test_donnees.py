"""Chargement, filtres et construction des triangles, sur des données fabriquées."""
import warnings

import numpy as np
import pandas as pd
import pytest

import provisionnement as pv

VEHICULE, DOMMAGES = "Véhicule terrestre à  moteur", "Dommages aux biens"


def base(n=400):
    rng = np.random.default_rng(0)
    surv = pd.Timestamp("2010-01-01") + pd.to_timedelta(rng.integers(0, 365 * 5, n), "D")
    decl = surv + pd.to_timedelta(rng.integers(0, 60, n), "D")
    paie = decl + pd.to_timedelta(rng.integers(0, 700, n), "D")
    texte = "%d/%m/%Y"
    return pd.DataFrame({
        "sinistre": [f"S{i}" for i in range(n)],
        "survenance": surv.strftime(texte), "annee de survenance": surv.year,
        "declaration": decl.strftime(texte), "date_ordonnancement": paie.strftime(texte),
        "branche": np.where(np.arange(n) % 4 == 0, DOMMAGES, VEHICULE),
        "produit": np.array(["Automobile", "Automobile T.P.V.", "Multirisques"])[np.arange(n) % 3],
        "garantie": "Vol", "nature": "Principal", "montant": rng.integers(100, 9999, n) + 0.5,
    })


@pytest.fixture
def charger(tmp_path):
    def f(df, sep=",", **options):
        chemin = tmp_path / "base.csv"
        df.to_csv(chemin, index=False, sep=sep)
        return pv.charger_reglements(str(chemin), **options)
    return f


def test_fichier_propre_sans_avertissement(charger):
    b = base()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        d = charger(b)
    assert d["montant"].sum() == pytest.approx(b["montant"].sum())
    assert d.attrs["rejets"] == {}


# --- Montants
@pytest.mark.parametrize("ecrire", [
    lambda v: f"{v:.2f}".replace(".", ","),
    lambda v: f"{v:,.2f}".replace(",", " ").replace(".", ","),
    lambda v: f"{v:,.2f}".replace(",", "\u202f").replace(".", ","),
    lambda v: f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", "."),
    lambda v: f"{v:,.2f}",
], ids=["virgule", "espace", "espace fine", "point et virgule", "anglais"])
@pytest.mark.parametrize("sep", [",", ";"])
def test_formats_de_montants(charger, ecrire, sep):
    b = base()
    total = b["montant"].sum()
    b["montant"] = b["montant"].map(ecrire)
    assert charger(b, sep=sep)["montant"].sum() == pytest.approx(total)


@pytest.mark.parametrize("valeurs", [["1,234", "5,678"], ["12,50", "1200.50"]])
def test_separateur_decimal_douteux_refuse(charger, valeurs):
    b = base(2)
    b["montant"] = valeurs
    with pytest.raises(ValueError, match="Montants"):
        charger(b)


# --- Lignes illisibles
@pytest.mark.parametrize("colonne", ["montant", "date_ordonnancement"])
def test_lignes_illisibles_comptees(charger, colonne):
    b = base()
    b[colonne] = b[colonne].astype(object)
    b.loc[[3, 7], colonne] = "n/c"
    with pytest.warns(UserWarning, match="2 ligne"):
        d = charger(b)
    assert len(d) == len(b) - 2 and sum(d.attrs["rejets"].values()) == 2
    b.loc[:20, colonne] = "n/c"
    with pytest.raises(ValueError, match="seuil"):
        charger(b)


def test_formats_de_date_melanges(charger):
    b = base()
    attendu = charger(b)["date_paiement"]
    iso = pd.to_datetime(b["date_ordonnancement"], format="%d/%m/%Y").dt.strftime("%Y-%m-%d")
    b["date_ordonnancement"] = b["date_ordonnancement"].where(b.index % 2 == 1, iso)
    assert (charger(b)["date_paiement"] == attendu).all()


def test_dates_au_format_americain_refusees(charger):
    b = base()
    b["date_ordonnancement"] = pd.to_datetime(b["date_ordonnancement"], format="%d/%m/%Y").dt.strftime("%m/%d/%Y")
    with pytest.raises(ValueError, match="date de paiement illisible"):
        charger(b)


def test_colonne_absente(charger):
    with pytest.raises(ValueError, match="montant"):
        charger(base().drop(columns="montant"))


# --- Branches
def test_codes_de_branche(charger):
    b = base(6)
    b["branche"] = [VEHICULE, "AUTO", "Dommages aux biens", "dab", "Transport", None]
    with pytest.warns(UserWarning, match="2 ligne.*INCONNU"):
        d = charger(b)
    assert list(d["branche_code"]) == ["AUTO", "AUTO", "DAB", "DAB", "INCONNU", "INCONNU"]
    b["branche"] = b["branche"].fillna("Transport")
    d = charger(b, correspondance_branches={"Transport": "TRANSPORT"})
    assert len(pv.filtrer_reglements(d, branche="TRANSPORT", date_arrete=None)) == 2


# --- Filtres
def test_libelle_exact_prioritaire(charger):
    d = charger(base())

    def produits(v):
        return set(pv.filtrer_reglements(d, produit=v)["produit"])

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert produits("automobile") == {"Automobile"}
        assert produits("*Automobile*") == {"Automobile", "Automobile T.P.V."}
        assert produits("T.P.V") == {"Automobile T.P.V."}
    with pytest.warns(UserWarning, match="2 libellés"):
        assert produits("Auto") == {"Automobile", "Automobile T.P.V."}


def test_branche_en_liste(charger):
    d = charger(base())
    assert len(pv.filtrer_reglements(d, ["AUTO", "DAB"])) == len(pv.filtrer_reglements(d))


# --- Triangle et date d'arrêté
def test_total_du_triangle_egal_a_la_base(charger):
    d = charger(base())
    for branche in ("AUTO", "DAB"):
        attendu = pv.filtrer_reglements(d, branche, debut=2010, date_arrete="2014-12-31")["montant"].sum()
        for periode in ("annee", "semestre", "trimestre"):
            t = pv.construire_triangle(d, branche, debut=2010, date_arrete="2014-12-31", periode=periode)
            assert t.ffill(axis=1).iloc[:, -1].sum() == pytest.approx(attendu)


def test_date_arrete_en_cours_de_periode(charger):
    d = charger(base())
    options = dict(debut=2010, date_arrete="2014-06-30")
    with pytest.raises(ValueError, match="2013-12-31"):
        pv.construire_triangle(d, **options)
    with pytest.raises(ValueError, match="2013-12-31"):
        pv.ml_individuel(d, **options)
    with pytest.warns(UserWarning, match="milieu d'une période"):
        pv.construire_triangle(d, autoriser_periode_incomplete=True, **options)
    assert pv.construire_triangle(d, periode="semestre", **options).shape == (9, 9)
    assert pv.construire_triangle(d, periode="trimestre", **options).shape == (18, 18)
    with pytest.raises(ValueError, match="2014-06-30"):
        pv.construire_triangle(d, debut=2010, date_arrete="2014-08-28", periode="trimestre")


def test_sans_date_arrete_la_derniere_annee_doit_etre_complete(charger):
    d = charger(base())
    with pytest.raises(ValueError, match="milieu"):
        pv.construire_triangle(d[d["date_paiement"] <= "2014-08-28"], debut=2010, date_arrete=None)
    complet = d[d["date_paiement"] <= "2014-12-31"]
    assert pv.construire_triangle(complet, debut=2010, date_arrete=None).shape == (5, 5)
