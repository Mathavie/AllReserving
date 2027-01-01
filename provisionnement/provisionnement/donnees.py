"""Chargement de la base de règlements et construction des triangles."""
from __future__ import annotations

import re
import unicodedata
import warnings
from typing import Iterable, Mapping, Optional, Union

import numpy as np
import pandas as pd

from .base import cumuler

Filtre = Optional[Union[str, Iterable[str]]]

COLONNES = ("survenance", "declaration", "date_ordonnancement", "annee de survenance",
            "branche", "produit", "garantie", "nature", "sinistre", "montant")

# Correspondance libellé de branche -> code. Les motifs sont cherchés dans le libellé en
# minuscules et sans accents ; tout libellé non reconnu reçoit le code INCONNU.
MOTIFS_BRANCHES = {
    "AUTO": r"hicule|^auto(mobile)?s?$",
    "DAB": r"dommages? aux biens|^dab$",
}


# ----------------------------------------------------------------------
# Lecture des colonnes
# ----------------------------------------------------------------------
def _dates(col: pd.Series) -> pd.Series:
    """Convertit une colonne en dates, valeur par valeur : JJ/MM/AAAA ou AAAA-MM-JJ.

    Les deux formats peuvent être mélangés. Une valeur illisible devient NaT (y compris un
    nombre, qui serait sinon lu comme une date de 1970).
    """
    if pd.api.types.is_datetime64_any_dtype(col):
        return col.dt.normalize()

    def lire(v):
        if isinstance(v, str):
            v = v.strip()
            m = re.match(r"^(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)", v)
            if m:
                j, mois, a = (int(x) for x in m.groups())
                a += 0 if a > 99 else (2000 if a < 69 else 1900)
                return pd.to_datetime(f"{a:04d}-{mois:02d}-{j:02d}", format="%Y-%m-%d", errors="coerce")
            if re.match(r"^\d{4}-\d{1,2}-\d{1,2}", v):
                return pd.to_datetime(v, errors="coerce")
            return pd.NaT
        if v is None or pd.isna(v) or isinstance(v, (int, float, np.number)):
            return pd.NaT
        return pd.to_datetime(v, errors="coerce")

    uniques = {v: lire(v) for v in col.dropna().unique()}
    return pd.to_datetime(col.map(uniques)).dt.normalize()


def _montants(col: pd.Series) -> pd.Series:
    """Convertit une colonne en nombres, y compris « 1 234,56 », « 1.234,56 » et « 1,234.56 ».

    Le séparateur décimal est déduit de toute la colonne. S'il est ambigu (« 1,234 » partout)
    ou contradictoire, une ValueError est levée. Une valeur illisible devient NaN.
    """
    if pd.api.types.is_numeric_dtype(col):
        return col.astype(float)
    est_texte = col.map(lambda v: isinstance(v, str)).astype(bool)
    res = pd.Series(np.nan, index=col.index, dtype=float)
    res[~est_texte] = pd.to_numeric(col[~est_texte], errors="coerce").astype(float)
    texte = col[est_texte].astype(str).str.replace(r"\s", "", regex=True)
    nombres = texte[texte.str.match(r"^[+-]?\d[\d.,]*$")]

    decimales, ambigu = set(), False
    for v in nombres[nombres.str.contains(r"[.,]", regex=True)].unique():
        virgules, points = v.count(","), v.count(".")
        if virgules and points:
            decimales.add("," if v.rfind(",") > v.rfind(".") else ".")
        elif virgules > 1:
            decimales.add(".")
        elif points > 1:
            decimales.add(",")
        elif len(v) - 1 - max(v.rfind(","), v.rfind(".")) != 3:
            decimales.add("," if virgules else ".")
        elif virgules:
            ambigu = True
    if len(decimales) > 1:
        raise ValueError("Montants : la virgule et le point servent tous deux de séparateur décimal. "
                         "Uniformise la colonne « montant ».")
    if ambigu and not decimales:
        raise ValueError("Montants : « 1,234 » peut valoir 1,234 ou 1 234. "
                         "Convertis la colonne « montant » en nombres avant de charger le fichier.")
    if decimales == {","}:
        nombres = nombres.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    else:
        nombres = nombres.str.replace(",", "", regex=False)
    res[nombres.index] = pd.to_numeric(nombres, errors="coerce").astype(float)
    return res


def _normaliser(libelle: str) -> str:
    sans_accent = unicodedata.normalize("NFKD", str(libelle)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sans_accent).strip().lower()


def _codes_branches(branches: pd.Series, correspondance: Optional[Mapping[str, str]]) -> pd.Series:
    perso = {_normaliser(k): v.upper() for k, v in (correspondance or {}).items()}

    def code(libelle):
        cle = _normaliser(libelle)
        if cle in perso:
            return perso[cle]
        return next((c for c, motif in MOTIFS_BRANCHES.items() if re.search(motif, cle)), "INCONNU")

    codes = branches.map({b: code(b) for b in branches.unique()})
    inconnues = branches[codes == "INCONNU"]
    if len(inconnues):
        warnings.warn(f"{len(inconnues)} ligne(s) de branche non reconnue, code INCONNU : "
                      f"{sorted(repr(b) for b in inconnues.unique())}. Utilise le paramètre "
                      "correspondance_branches pour leur donner un code.", stacklevel=3)
    return codes


def charger_reglements(
    chemin: str = "BD Reglements.xlsx",
    seuil_rejet: float = 0.01,
    correspondance_branches: Optional[Mapping[str, str]] = None,
) -> pd.DataFrame:
    """Lit la base de règlements et prépare les colonnes utiles.

    Colonnes ajoutées :
        date_survenance, date_declaration, date_paiement (datetime),
        annee_survenance, annee_paiement, branche_code ('AUTO', 'DAB' ou 'INCONNU'),
        delai_declaration (jours).

    Les lignes dont le montant, la date de paiement ou l'année de survenance est illisible
    sont écartées avec un avertissement ; leur nombre par motif est dans `df.attrs["rejets"]`.

    seuil_rejet : part maximale de lignes écartées ; au-delà, une ValueError est levée.
    correspondance_branches : codes supplémentaires, par exemple {"Transport": "TRANSPORT"}.
    """
    if str(chemin).lower().endswith((".csv", ".txt")):
        with open(chemin, encoding="utf-8-sig") as f:
            entete = f.readline()
        df = pd.read_csv(chemin, sep=max(",;\t", key=entete.count), encoding="utf-8-sig")
    else:
        df = pd.read_excel(chemin)
    absentes = [c for c in COLONNES if c not in df.columns]
    if absentes:
        raise ValueError(f"Colonnes absentes du fichier : {absentes}.")
    df = df.copy()
    df["date_survenance"] = _dates(df["survenance"])
    df["date_declaration"] = _dates(df["declaration"])
    df["date_paiement"] = _dates(df["date_ordonnancement"])
    df["montant"] = _montants(df["montant"])
    annee = df["date_survenance"].dt.year.fillna(pd.to_numeric(df["annee de survenance"], errors="coerce"))

    motifs = {
        "montant illisible": df["montant"].isna(),
        "date de paiement illisible": df["date_paiement"].isna(),
        "année de survenance illisible": annee.isna(),
    }
    rejets = {nom: int(m.sum()) for nom, m in motifs.items() if m.any()}
    rejet = np.logical_or.reduce([m.to_numpy() for m in motifs.values()])
    if rejet.any():
        message = (f"{int(rejet.sum())} ligne(s) sur {len(df)} illisible(s) : "
                   + ", ".join(f"{nom} ({k})" for nom, k in rejets.items()) + ".")
        if rejet.mean() > seuil_rejet:
            raise ValueError(message + f" C'est plus que le seuil de {seuil_rejet:.1%} : corrige le fichier "
                                       "ou augmente seuil_rejet.")
        warnings.warn(message + " Elles sont écartées.", stacklevel=2)
        df, annee = df[~rejet].copy(), annee[~rejet]

    df["annee_survenance"] = annee.astype(int)
    df["annee_paiement"] = df["date_paiement"].dt.year
    df["branche"] = df["branche"].fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    df["branche_code"] = _codes_branches(df["branche"], correspondance_branches)
    df["delai_declaration"] = (df["date_declaration"] - df["date_survenance"]).dt.days
    df.attrs["rejets"] = rejets
    return df


# ----------------------------------------------------------------------
# Filtres et date d'arrêté
# ----------------------------------------------------------------------
def _filtrer(df: pd.DataFrame, colonne: str, valeur: Filtre) -> pd.DataFrame:
    """Filtre par libellé (insensible à la casse).

    Un libellé qui existe tel quel ne sélectionne que lui. Sinon, la valeur est cherchée comme
    morceau de libellé, avec un avertissement si plusieurs libellés sont retenus.
    « *Automobile* » force la recherche par morceau, sans avertissement.
    """
    if valeur is None:
        return df
    valeurs = [valeur] if isinstance(valeur, str) else list(valeur)
    col = df[colonne].astype(str)
    libelles = list(col.unique())
    retenus = set()
    for v in valeurs:
        force = len(v) > 2 and v.startswith("*") and v.endswith("*")
        cle = (v[1:-1] if force else v).strip().casefold()
        exacts = [] if force else [x for x in libelles if x.strip().casefold() == cle]
        trouves = exacts or [x for x in libelles if cle in x.casefold()]
        if len(trouves) > 1 and not exacts and not force:
            warnings.warn(f"{colonne} = {v!r} n'est pas un libellé exact ; {len(trouves)} libellés retenus : "
                          f"{sorted(trouves)}.", stacklevel=2)
        retenus.update(trouves)
    return df[col.isin(retenus)]


def _filtrer_branche(df: pd.DataFrame, branche: Filtre) -> pd.DataFrame:
    """Filtre par code (AUTO, DAB...) ou, à défaut, par libellé de branche."""
    if branche is None:
        return df
    valeurs = [branche] if isinstance(branche, str) else list(branche)
    codes = {"AUTO", "DAB"} | set(df["branche_code"].unique())
    par_code = [v.upper() for v in valeurs if v.upper() in codes]
    par_libelle = [v for v in valeurs if v.upper() not in codes]
    masque = df["branche_code"].isin(par_code)
    if par_libelle:
        masque |= df["branche"].isin(_filtrer(df, "branche", par_libelle)["branche"].unique())
    return df[masque]


MOIS_PAR_PERIODE = {"annee": 12, "semestre": 6, "trimestre": 3}


def _mois_par_periode(periode: str) -> int:
    if periode not in MOIS_PAR_PERIODE:
        raise ValueError("periode doit valoir 'annee', 'semestre' ou 'trimestre'.")
    return MOIS_PAR_PERIODE[periode]


def verifier_date_arrete(df: pd.DataFrame, date_arrete: Optional[str], periode: str = "annee"):
    """Contrôle la date d'arrêté, qui doit être une fin de mois.

    Renvoie (date d'arrêté, nombre de mois écoulés de la période en cours). Ce nombre vaut la
    longueur de la période (12 pour une année) quand la période est complète. Sans date
    d'arrêté, on retient la fin du mois du dernier paiement de la base.
    """
    longueur = _mois_par_periode(periode)
    dernier = df["date_paiement"].max() + pd.offsets.MonthEnd(0)
    if date_arrete is None:
        arrete = dernier
    else:
        arrete = pd.Timestamp(date_arrete).normalize()
        if not arrete.is_month_end:
            avant, apres = arrete - pd.offsets.MonthEnd(1), arrete + pd.offsets.MonthEnd(0)
            raise ValueError(f"La date d'arrêté {arrete:%d/%m/%Y} n'est pas une fin de mois. "
                             f"Dates possibles les plus proches : {avant:%Y-%m-%d} ou {apres:%Y-%m-%d}.")
        if arrete > dernier:
            warnings.warn(f"La date d'arrêté {arrete:%d/%m/%Y} est postérieure au mois du dernier paiement de la "
                          f"base ({dernier:%m/%Y}) : s'il manque des paiements, la réserve sera fausse.", stacklevel=3)
    return arrete, (arrete.month - 1) % longueur + 1


def _numero(dates: pd.Series, longueur: int, decalage: int = 0) -> pd.Series:
    """Numéro de période de chaque date (année, année x 2 + semestre ou année x 4 + trimestre).

    decalage : nombre de mois ajoutés aux dates. Pour les paiements, il fait coïncider la fin
    des périodes avec la date d'arrêté.
    """
    return (dates.dt.year * 12 + dates.dt.month - 1 + decalage) // longueur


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
    d = _filtrer_branche(df, branche)
    d = _filtrer(d, "produit", produit)
    d = _filtrer(d, "garantie", garantie)
    d = _filtrer(d, "nature", nature)
    if date_arrete is not None:
        d = d[d["date_paiement"] <= pd.Timestamp(date_arrete)]
    if debut is not None:
        d = d[d["annee_survenance"] >= debut]
    return d


def _cle_libelle(libelle: str) -> str:
    """Libellé réduit à ses lettres et chiffres, accents mal encodés réparés (« DÃ©fense » = « Défense »)."""
    try:
        libelle = str(libelle).encode("cp1252").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    return re.sub(r"[^a-z0-9]", "", _normaliser(libelle))


def _verifier_libelles(df: pd.DataFrame, d: pd.DataFrame, filtres: dict, arrete, origines) -> None:
    """Avertit si un filtre de libellé donne un périmètre qui change d'une survenance à l'autre."""
    ensemble = df[df["branche_code"].isin(d["branche_code"].unique()) & (df["date_paiement"] <= arrete)]
    for colonne, valeur in filtres.items():
        if valeur is None:
            continue
        retenus = set(d[colonne].astype(str).unique())
        cles = {_cle_libelle(x) for x in retenus}
        proches = sorted(x for x in ensemble[colonne].astype(str).unique() if x not in retenus and _cle_libelle(x) in cles)
        if proches:
            n = int(ensemble[colonne].astype(str).isin(proches).sum())
            warnings.warn(f"{colonne} : {n} règlement(s) sous un libellé presque identique ne sont pas retenus : {proches}. "
                          "Ajoute-les au filtre s'il s'agit de la même chose.", stacklevel=3)
    vides = sorted(set(origines) & set(ensemble["annee_survenance"]) - set(d["annee_survenance"]))
    if vides and any(v is not None for v in filtres.values()):
        warnings.warn(f"Aucun règlement pour les survenances {[int(a) for a in vides]} avec ces filtres, alors que la branche en a. "
                      "Vérifie si un libellé a changé : sinon les facteurs de développement ne sont pas fiables.", stacklevel=3)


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
    produit, garantie, nature : filtres optionnels, libellé ou liste. Un libellé exact ne
        sélectionne que lui ; à défaut, recherche par morceau de libellé. « *Automobile* »
        force la recherche par morceau.
    debut : première année de survenance retenue (2005 par défaut car les paiements
        ne sont observés qu'à partir de 2005).
    date_arrete : date d'inventaire ; les paiements postérieurs sont ignorés. Elle doit être
        une fin de mois. Les anciennetés sont calées sur elle : pour un triangle annuel arrêté
        au 30/06, elles valent 6, 18, 30... mois pour toutes les survenances.
    periode : 'annee', 'semestre' ou 'trimestre' (origine et développement).
    valeur : 'montant' (règlements), 'nombre_sinistres' (sinistres ayant reçu un
        premier paiement) ou 'nombre_reglements' (lignes de paiement).
    cumule : True pour un triangle cumulé, False pour un triangle incrémental.

    Arrêté en cours de période (30/06 pour un triangle annuel) : les méthodes projettent la
    dernière origine jusqu'à l'ultime de la période ENTIÈRE. Sa réserve réunit donc les sinistres
    survenus à la date d'arrêté et ceux attendus d'ici la fin de la période. Les primes ou
    expositions à fournir sont celles de la période entière.

    Retour
    ------
    DataFrame : lignes = périodes d'origine, colonnes = ancienneté 0, 1, 2, ...
    La partie non encore observée vaut NaN.
    """
    arrete, ecoules = verifier_date_arrete(df, date_arrete, periode)
    longueur = _mois_par_periode(periode)
    d = filtrer_reglements(df, branche, produit, garantie, nature, debut, arrete).copy()
    if d.empty:
        raise ValueError("Aucune ligne ne correspond aux filtres choisis.")
    if periode == "annee":
        d["p_orig"] = d["annee_survenance"]   # connue même si la date exacte est illisible
    else:
        d["p_orig"] = _numero(d["date_survenance"], longueur)
        sans_date = d["p_orig"].isna()
        if sans_date.any():
            warnings.warn(f"{int(sans_date.sum())} règlement(s) écarté(s) ({d.loc[sans_date, 'montant'].sum():,.0f}) : "
                          f"date de survenance illisible, {periode} inconnu.", stacklevel=2)
            d = d[~sans_date]
    # les périodes de paiement se terminent à la date d'arrêté (30/06 : juillet N-1 à juin N)
    d["p_paie"] = _numero(d["date_paiement"], longueur, longueur - ecoules)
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

    _verifier_libelles(df, d, {"produit": produit, "garantie": garantie, "nature": nature}, arrete,
                       range(debut or int(d["annee_survenance"].min()), arrete.year + (arrete.month == 12)))
    p_fin = (arrete.year * 12 + arrete.month - 1) // longueur
    p_deb = debut * 12 // longueur if debut else int(d["p_orig"].min())
    origines = np.arange(p_deb, p_fin + 1)
    n = len(origines)
    tri = cellule.unstack("dev").reindex(index=origines, columns=range(n)).fillna(0.0)
    # partie future -> NaN
    age_max = p_fin - origines
    masque = np.arange(n)[None, :] > age_max[:, None]
    tri = tri.mask(masque)
    if ecoules < longueur and not tri.iloc[-1, 0]:
        warnings.warn(f"Aucun paiement à date pour la période en cours ({_libelle(p_fin, periode)}, {ecoules} mois) : "
                      "les méthodes multiplicatives (Chain Ladder, Mack...) lui donnent une réserve nulle. "
                      "Préfère bornhuetter_ferguson avec des primes, ou une exposition qui ne vient pas de ce triangle.", stacklevel=2)
    tri.attrs["part_initiale"] = ecoules / longueur   # lue par clark()
    tri.index = [_libelle(p, periode) for p in origines]
    tri.index.name = "origine"
    tri.columns.name = "developpement"
    if cumule:
        part, tri = tri.attrs, cumuler(tri)
        tri.attrs.update(part)
    return tri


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
