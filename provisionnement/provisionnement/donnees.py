"""Chargement de la base de règlements et construction des triangles."""
from __future__ import annotations

from typing import Iterable, Optional, Union

import numpy as np
import pandas as pd

from .base import cumuler

Filtre = Optional[Union[str, Iterable[str]]]


def charger_reglements(chemin: str = "BD Reglements.xlsx") -> pd.DataFrame:
    """Lit la base de règlements et prépare les colonnes utiles.

    Colonnes ajoutées :
        date_survenance, date_declaration, date_paiement (datetime),
        annee_survenance, annee_paiement, branche_code ('AUTO' ou 'DAB'),
        delai_declaration (jours).
    """
    if str(chemin).lower().endswith((".csv", ".txt")):
        df = pd.read_csv(chemin)
    else:
        df = pd.read_excel(chemin)
    df = df.copy()
    df["date_survenance"] = pd.to_datetime(df["survenance"], dayfirst=True, errors="coerce")
    df["date_declaration"] = pd.to_datetime(df["declaration"], dayfirst=True, errors="coerce")
    df["date_paiement"] = pd.to_datetime(df["date_ordonnancement"], dayfirst=True, errors="coerce")
    df["annee_survenance"] = df["date_survenance"].dt.year.fillna(df["annee de survenance"]).astype(int)
    df["annee_paiement"] = df["date_paiement"].dt.year
    df["branche"] = df["branche"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    df["branche_code"] = np.where(df["branche"].str.contains("hicule", case=False), "AUTO", "DAB")
    df["delai_declaration"] = (df["date_declaration"] - df["date_survenance"]).dt.days
    df["montant"] = pd.to_numeric(df["montant"], errors="coerce").fillna(0.0)
    return df


def _filtrer(df: pd.DataFrame, colonne: str, valeur: Filtre) -> pd.DataFrame:
    """Filtre par égalité ou par sous-chaîne (insensible à la casse)."""
    if valeur is None:
        return df
    valeurs = [valeur] if isinstance(valeur, str) else list(valeur)
    col = df[colonne].astype(str)
    masque = np.zeros(len(df), dtype=bool)
    for v in valeurs:
        masque |= (col == v).to_numpy() | col.str.contains(v, case=False, regex=False).to_numpy()
    return df[masque]


def _periode(dates: pd.Series, periode: str) -> pd.Series:
    if periode == "annee":
        return dates.dt.year
    if periode == "trimestre":
        return dates.dt.year * 4 + (dates.dt.quarter - 1)
    if periode == "semestre":
        return dates.dt.year * 2 + (dates.dt.month > 6).astype(int)
    raise ValueError("periode doit valoir 'annee', 'semestre' ou 'trimestre'.")


def _libelle(p: int, periode: str) -> str | int:
    if periode == "annee":
        return int(p)
    if periode == "trimestre":
        return f"{p // 4}T{p % 4 + 1}"
    return f"{p // 2}S{p % 2 + 1}"


def filtrer_reglements(
    df: pd.DataFrame,
    branche: Filtre = None,
    produit: Filtre = None,
    garantie: Filtre = None,
    nature: Filtre = None,
    debut: Optional[int] = 2005,
    date_arrete: Optional[str] = "2018-12-31",
) -> pd.DataFrame:
    """Applique les filtres de périmètre et la date d'arrêté."""
    d = df
    if isinstance(branche, str) and branche.upper() in ("AUTO", "DAB"):
        d = d[d["branche_code"] == branche.upper()]
    else:
        d = _filtrer(d, "branche", branche)
    d = _filtrer(d, "produit", produit)
    d = _filtrer(d, "garantie", garantie)
    d = _filtrer(d, "nature", nature)
    if date_arrete is not None:
        d = d[d["date_paiement"] <= pd.Timestamp(date_arrete)]
    if debut is not None:
        d = d[d["annee_survenance"] >= debut]
    return d


def construire_triangle(
    df: pd.DataFrame,
    branche: Filtre = None,
    produit: Filtre = None,
    garantie: Filtre = None,
    nature: Filtre = None,
    debut: Optional[int] = 2005,
    date_arrete: Optional[str] = "2018-12-31",
    periode: str = "annee",
    valeur: str = "montant",
    cumule: bool = True,
) -> pd.DataFrame:
    """Construit un triangle de développement à partir de la base de règlements.

    Paramètres
    ----------
    df : DataFrame issu de `charger_reglements`.
    branche : 'AUTO', 'DAB', un libellé (ou morceau de libellé) de branche, ou None (toutes).
    produit, garantie, nature : filtres optionnels (libellé exact ou sous-chaîne, ou liste).
    debut : première année de survenance retenue (2005 par défaut car les paiements
        ne sont observés qu'à partir de 2005).
    date_arrete : date d'inventaire ; les paiements postérieurs sont ignorés.
    periode : 'annee', 'semestre' ou 'trimestre' (origine et développement).
    valeur : 'montant' (règlements), 'nombre_sinistres' (sinistres ayant reçu un
        premier paiement) ou 'nombre_reglements' (lignes de paiement).
    cumule : True pour un triangle cumulé, False pour un triangle incrémental.

    Retour
    ------
    DataFrame : lignes = périodes d'origine, colonnes = ancienneté 0, 1, 2, ...
    La partie non encore observée vaut NaN.
    """
    d = filtrer_reglements(df, branche, produit, garantie, nature, debut, date_arrete).copy()
    if d.empty:
        raise ValueError("Aucune ligne ne correspond aux filtres choisis.")
    d["p_orig"] = _periode(d["date_survenance"], periode)
    d["p_paie"] = _periode(d["date_paiement"], periode)
    d["dev"] = (d["p_paie"] - d["p_orig"]).clip(lower=0)

    if valeur == "montant":
        cellule = d.groupby(["p_orig", "dev"])["montant"].sum()
    elif valeur == "nombre_reglements":
        cellule = d.groupby(["p_orig", "dev"]).size().astype(float)
    elif valeur == "nombre_sinistres":
        premiers = d.sort_values("date_paiement").groupby("sinistre").first()
        cellule = premiers.groupby(["p_orig", "dev"]).size().astype(float)
    else:
        raise ValueError("valeur doit valoir 'montant', 'nombre_sinistres' ou 'nombre_reglements'.")

    p_fin = int(_periode(pd.Series([pd.Timestamp(date_arrete)]), periode)[0]) if date_arrete \
        else int(d["p_paie"].max())
    p_deb = int(_periode(pd.Series([pd.Timestamp(f"{debut}-01-01")]), periode)[0]) if debut \
        else int(d["p_orig"].min())
    origines = np.arange(p_deb, p_fin + 1)
    n = len(origines)
    tri = cellule.unstack("dev").reindex(index=origines, columns=range(n)).fillna(0.0)
    # partie future -> NaN
    age_max = p_fin - origines
    masque = np.arange(n)[None, :] > age_max[:, None]
    tri = tri.mask(masque)
    tri.index = [_libelle(p, periode) for p in origines]
    tri.index.name = "origine"
    tri.columns.name = "developpement"
    return cumuler(tri) if cumule else tri


def triangle_taylor_ashe() -> pd.DataFrame:
    """Triangle cumulé de référence de Taylor & Ashe (1983), utilisé par Mack (1993).

    Résultats connus : réserve Chain Ladder = 18 680 856 ; erreur std de Mack = 2 447 095 ;
    erreur de prédiction ODP analytique ≈ 2 946 000.
    """
    inc = [
        [357848, 352118, 290507, 310608, 443160, 396132, 440832, 359480, 376686, 344014],
        [766940, 884021, 1001799, 1108250, 693190, 937085, 847631, 1061648, 986608, None],
        [610542, 933894, 926219, 776189, 991983, 847498, 1131398, 1443370, None, None],
        [482940, 1183289, 1016654, 1562400, 769488, 805037, 1063269, None, None, None],
        [527326, 445745, 750816, 272482, 504851, 705960, None, None, None, None],
        [574398, 320996, 146923, 352053, 470639, None, None, None, None, None],
        [146342, 527804, 495992, 206286, None, None, None, None, None, None],
        [139950, 266172, 280405, None, None, None, None, None, None, None],
        [227229, 425046, None, None, None, None, None, None, None, None],
        [67948, None, None, None, None, None, None, None, None, None],
    ]
    # Chaque liste ci-dessus est une ancienneté (colonne) ; on transpose puis on cumule.
    tri = pd.DataFrame(inc, dtype=float).T
    tri.index = range(1, 11)
    tri.columns = range(10)
    return cumuler(tri)
