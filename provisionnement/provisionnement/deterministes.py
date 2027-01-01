"""Méthodes déterministes de provisionnement.

Chaque méthode est une fonction qui prend un triangle cumulé (DataFrame : lignes =
origines, colonnes = anciennetés, NaN dans la partie future) et renvoie un `Resultat`.
"""
from __future__ import annotations

import warnings
from typing import Optional, Union

import numpy as np
import pandas as pd

from .base import (
    Resultat,
    _serie,
    completer_par_facteurs,
    cumuler,
    decumuler,
    derniere_diagonale,
    dernier_indice,
    verifier_triangle,
)

Queue = Optional[Union[float, str]]


# ======================================================================
# Facteurs de développement et queue
# ======================================================================
def facteurs_developpement(
    tri: pd.DataFrame,
    methode: str = "ponderee",
    n_periodes: Optional[int] = None,
    exclure_extremes: bool = False,
) -> pd.Series:
    """Facteurs de développement f_j = C_{j+1} / C_j.

    methode :
        'ponderee'    : moyenne pondérée par les volumes (Chain Ladder classique), sum C_{j+1} / sum C_j
        'simple'      : moyenne arithmétique des facteurs individuels
        'geometrique' : moyenne géométrique des facteurs individuels
        'regression'  : régression sans constante C_{j+1} = f C_j (moindres carrés ordinaires)
    n_periodes : ne garder que les n dernières origines disponibles pour chaque colonne.
    exclure_extremes : retire le plus grand et le plus petit facteur individuel.
    """
    tri = verifier_triangle(tri)
    c = tri.to_numpy()
    n_col = c.shape[1]
    f = np.ones(n_col - 1)
    for j in range(n_col - 1):
        ok = ~np.isnan(c[:, j]) & ~np.isnan(c[:, j + 1])
        x, y = c[ok, j], c[ok, j + 1]
        if n_periodes is not None:
            x, y = x[-n_periodes:], y[-n_periodes:]
        if exclure_extremes and len(x) > 3:
            with np.errstate(divide="ignore", invalid="ignore"):
                r = y / x
            ordre = np.argsort(r)[1:-1]
            x, y = x[ordre], y[ordre]
        if len(x) == 0 or np.sum(x) == 0:
            continue
        with np.errstate(divide="ignore", invalid="ignore"):
            if methode == "ponderee":
                f[j] = y.sum() / x.sum()
            elif methode == "simple":
                r = y[x != 0] / x[x != 0]
                f[j] = r.mean() if len(r) else 1.0
            elif methode == "geometrique":
                r = y[(x > 0) & (y > 0)] / x[(x > 0) & (y > 0)]
                f[j] = np.exp(np.log(r).mean()) if len(r) else 1.0
            elif methode == "regression":
                f[j] = (x * y).sum() / (x * x).sum()
            else:
                raise ValueError("methode inconnue : 'ponderee', 'simple', 'geometrique' ou 'regression'.")
    return pd.Series(f, index=[f"{tri.columns[j]}-{tri.columns[j + 1]}" for j in range(n_col - 1)],
                     name="facteur")


def facteur_queue(
    facteurs: Union[pd.Series, np.ndarray],
    methode: str = "exponentielle",
    n_derniers: Optional[int] = None,
    horizon: int = 100,
) -> float:
    """Estime un facteur de queue en extrapolant les facteurs au-delà du triangle.

    methode :
        'exponentielle'     : log(f_j - 1) = a + b j      (Sherman / décroissance exponentielle)
        'puissance_inverse' : log(f_j - 1) = a + b log(j+1)  (Sherman, inverse power)
    n_derniers : n'utiliser que les n derniers facteurs > 1 pour l'ajustement.
    horizon : nombre de périodes extrapolées au-delà du triangle. En puissance inverse, les
        facteurs décroissent lentement et la queue dépend de ce choix : sur le triangle de
        Taylor-Ashe, 1,157 pour 10 périodes, 1,292 pour 100 et 1,318 pour 1 000. Sherman (1984)
        arrête la projection à 80 ans. En exponentielle, l'effet est négligeable.
    """
    f = np.asarray(facteurs, dtype=float)
    j = np.arange(len(f))
    ok = f > 1.0 + 1e-12
    if n_derniers is not None:
        idx = np.where(ok)[0][-n_derniers:]
        ok = np.zeros_like(ok)
        ok[idx] = True
    if ok.sum() < 2:
        return 1.0
    y = np.log(f[ok] - 1)
    if methode == "exponentielle":
        x = j[ok]
        xf = np.arange(len(f), len(f) + horizon)
    elif methode == "puissance_inverse":
        x = np.log(j[ok] + 1)
        xf = np.log(np.arange(len(f), len(f) + horizon) + 1)
    else:
        raise ValueError("methode de queue : 'exponentielle' ou 'puissance_inverse'.")
    b, a = np.polyfit(x, y, 1)
    if b >= 0:  # pas de décroissance : pas de queue raisonnable
        return 1.0
    return float(np.prod(1 + np.exp(a + b * xf)))


def _queue(facteurs: pd.Series, queue: Queue, horizon: int = 100) -> float:
    if queue is None:
        return 1.0
    if isinstance(queue, str):
        return facteur_queue(facteurs, methode=queue, horizon=horizon)
    if not queue > 0:
        raise ValueError("Le facteur de queue doit être strictement positif.")
    return float(queue)


def _cdf(facteurs: np.ndarray, queue: float) -> np.ndarray:
    """Facteurs cumulés vers l'ultime pour chaque colonne (dernier = queue)."""
    f = np.append(np.asarray(facteurs, dtype=float), queue)
    return np.cumprod(f[::-1])[::-1]


def _cdf_par_origine(tri: pd.DataFrame, facteurs, queue: float) -> pd.Series:
    cdf = _cdf(facteurs, queue)
    return pd.Series(cdf[dernier_indice(tri)], index=tri.index, name="CDF")


def _resultat(methode, tri, ultimes, triangle_complete=None, **details) -> Resultat:
    payes = derniere_diagonale(tri)
    ultimes = pd.Series(np.asarray(ultimes, dtype=float), index=tri.index, name="Ultime")
    return Resultat(
        methode=methode,
        triangle=tri,
        payes=payes,
        ultimes=ultimes,
        reserves=(ultimes - payes).rename("Réserve"),
        triangle_complete=triangle_complete,
        details=details,
    )


# ======================================================================
# Chain Ladder
# ======================================================================
_NOMS_FACTEURS = {"simple": "moyenne arithmétique", "geometrique": "moyenne géométrique", "regression": "régression"}


def chain_ladder(
    tri: pd.DataFrame,
    methode_facteurs: str = "ponderee",
    n_periodes: Optional[int] = None,
    exclure_extremes: bool = False,
    queue: Queue = None,
    facteurs: Optional[Union[pd.Series, np.ndarray]] = None,
    horizon_queue: int = 100,
) -> Resultat:
    """Méthode Chain Ladder.

    methode_facteurs : 'ponderee' (classique), 'simple', 'geometrique' ou 'regression'.
    n_periodes : nombre de dernières origines utilisées pour les facteurs (None : toutes).
        Friedland (2010), chapitre 7, compare ce type de moyennes sur les dernières origines.
    queue : None (pas de queue), un nombre (facteur de queue imposé),
        'exponentielle' ou 'puissance_inverse' (queue estimée).
    facteurs : facteurs imposés (court-circuite l'estimation).
    horizon_queue : périodes extrapolées par la queue estimée, voir `facteur_queue`.
    """
    tri = verifier_triangle(tri)
    variante = ""
    if facteurs is None:
        facteurs = facteurs_developpement(tri, methode_facteurs, n_periodes, exclure_extremes)
        choix = ([] if methode_facteurs == "ponderee" else [_NOMS_FACTEURS[methode_facteurs]])
        choix += [] if n_periodes is None else [f"{n_periodes} dernières origines"]
        choix += ["sans extrêmes"] if exclure_extremes else []
        variante = ", ".join(choix)
    facteurs = pd.Series(np.asarray(facteurs, dtype=float),
                         index=[f"{tri.columns[j]}-{tri.columns[j + 1]}" for j in range(tri.shape[1] - 1)],
                         name="facteur")
    q = _queue(facteurs, queue, horizon_queue)
    complet = completer_par_facteurs(tri, facteurs.to_numpy())
    ultimes = complet.iloc[:, -1] * q
    cdf = _cdf(facteurs.to_numpy(), q)
    return _resultat(
        "Chain Ladder" + (f" ({variante})" if variante else "") + ("" if q == 1.0 else f" (queue {q:.4f})"),
        tri, ultimes, complet,
        facteurs=facteurs,
        facteur_queue=q,
        facteurs_cumules=pd.Series(cdf, index=tri.columns, name="CDF"),
        cadence=pd.Series(1 / cdf, index=tri.columns, name="% développé"),
    )


# ======================================================================
# Méthodes avec information a priori (primes, S/P)
# ======================================================================
def loss_ratio(tri: pd.DataFrame, primes, sp_a_priori) -> Resultat:
    """Méthode du S/P a priori (Expected Loss Ratio) : Ultime = Primes x S/P."""
    tri = verifier_triangle(tri)
    p = _serie(primes, tri.index, "Primes")
    sp = _serie(sp_a_priori, tri.index, "S/P")
    return _resultat("Loss Ratio", tri, p * sp, primes=p, sp_a_priori=sp)


def bornhuetter_ferguson(
    tri: pd.DataFrame,
    primes,
    sp_a_priori,
    methode_facteurs: str = "ponderee",
    n_periodes: Optional[int] = None,
    queue: Queue = None,
    facteurs=None,
) -> Resultat:
    """Bornhuetter-Ferguson : Ultime = Payé + Primes x S/P x (1 - 1/CDF)."""
    tri = verifier_triangle(tri)
    cl = chain_ladder(tri, methode_facteurs, n_periodes, queue=queue, facteurs=facteurs)
    cdf = _cdf_par_origine(tri, cl.details["facteurs"], cl.details["facteur_queue"])
    p = _serie(primes, tri.index, "Primes")
    sp = _serie(sp_a_priori, tri.index, "S/P")
    a_priori = p * sp
    ult = cl.payes + a_priori * (1 - 1 / cdf)
    return _resultat("Bornhuetter-Ferguson", tri, ult, primes=p, sp_a_priori=sp,
                     ultime_a_priori=a_priori, cdf=cdf, facteurs=cl.details["facteurs"])


def benktander(
    tri: pd.DataFrame,
    primes,
    sp_a_priori,
    iterations: int = 2,
    methode_facteurs: str = "ponderee",
    queue: Queue = None,
    facteurs=None,
) -> Resultat:
    """Benktander-Hovinen (BF itéré). iterations=1 donne BF, iterations=2 Benktander,
    et quand iterations tend vers l'infini on retrouve Chain Ladder."""
    tri = verifier_triangle(tri)
    cl = chain_ladder(tri, methode_facteurs, queue=queue, facteurs=facteurs)
    cdf = _cdf_par_origine(tri, cl.details["facteurs"], cl.details["facteur_queue"])
    u = _serie(primes, tri.index, "Primes") * _serie(sp_a_priori, tri.index, "S/P")
    for _ in range(iterations):
        u = cl.payes + (1 - 1 / cdf) * u
    return _resultat(f"Benktander (k={iterations})", tri, u, cdf=cdf, iterations=iterations)


def cape_cod(
    tri: pd.DataFrame,
    primes,
    decroissance: float = 1.0,
    methode_facteurs: str = "ponderee",
    queue: Queue = None,
    facteurs=None,
) -> Resultat:
    """Cape Cod (Stanard-Bühlmann). Le S/P est estimé à partir des données :
    S/P = sum(Payé) / sum(Primes / CDF).

    decroissance : < 1 donne le Cape Cod généralisé (poids decroissance^|i-k| entre origines).
    """
    tri = verifier_triangle(tri)
    cl = chain_ladder(tri, methode_facteurs, queue=queue, facteurs=facteurs)
    cdf = _cdf_par_origine(tri, cl.details["facteurs"], cl.details["facteur_queue"]).to_numpy()
    p = _serie(primes, tri.index, "Primes").to_numpy()
    paye = cl.payes.to_numpy()
    n = len(p)
    i = np.arange(n)
    w = decroissance ** np.abs(i[:, None] - i[None, :])
    sp = (w @ paye) / (w @ (p / cdf))
    ult = paye + p * sp * (1 - 1 / cdf)
    return _resultat("Cape Cod", tri, ult, sp_estime=pd.Series(sp, index=tri.index, name="S/P"),
                     cdf=pd.Series(cdf, index=tri.index), decroissance=decroissance)


def taux_ecoulement(
    tri: pd.DataFrame,
    n_origines: int = 5,
    bf: bool = False,
    ultime_a_priori: Optional[float] = None,
) -> Resultat:
    """Dernière origine (année en cours) estimée par le taux d'écoulement moyen des origines précédentes.

    Taux d'écoulement d'une origine = cumul payé à l'ancienneté de l'année en cours / ultime
    de cette origine. On retient la moyenne simple des `n_origines` origines qui précèdent
    l'année en cours. Leurs ultimes, et toutes leurs réserves, sont ceux de Chain Ladder.

    bf=False : Ultime = Payé / taux moyen. Réagit à l'année en cours, mais amplifie le hasard
        des premiers paiements quand le taux est faible (début d'année).
    bf=True : Bornhuetter-Ferguson, Ultime = Payé + a priori x (1 - taux moyen). Stable en début
        d'année, mais suppose que l'année ressemble aux précédentes.
    ultime_a_priori : ultime attendu de l'année en cours entière (bf=True). Par défaut, moyenne
        des ultimes des mêmes origines précédentes, sans tendance.

    Si le taux moyen est nul, Payé / taux n'est pas calculable : la réserve vaut NaN, avec un
    avertissement.
    """
    tri = verifier_triangle(tri)
    if n_origines < 1:
        raise ValueError("n_origines doit valoir au moins 1.")
    if ultime_a_priori is not None and not bf:
        raise ValueError("ultime_a_priori ne sert qu'avec bf=True.")
    if len(tri) < 2:
        raise ValueError("Il faut au moins une origine avant l'année en cours.")
    ultimes = chain_ladder(tri).ultimes.copy()
    age = dernier_indice(tri)[-1]
    precedents = ultimes.iloc[:-1].iloc[-n_origines:]
    nuls = precedents <= 0
    if nuls.any():
        warnings.warn(f"Origine(s) {list(precedents.index[nuls])} écartée(s) du taux d'écoulement moyen : "
                      "ultime nul ou négatif.", stacklevel=2)
        precedents = precedents[~nuls]
        if precedents.empty:
            raise ValueError("Aucune origine précédente n'a un ultime positif : taux d'écoulement incalculable.")
    taux = (tri.loc[precedents.index, tri.columns[age]] / precedents).rename("taux d'écoulement")
    moyen = float(taux.mean())
    paye = float(tri.iloc[-1, age])
    a_priori = None
    if bf:
        a_priori = float(precedents.mean() if ultime_a_priori is None else ultime_a_priori)
        ultimes.iloc[-1] = paye + a_priori * (1 - moyen)
    elif moyen > 0:
        ultimes.iloc[-1] = paye / moyen
    else:
        warnings.warn(f"Taux d'écoulement moyen nul à l'ancienneté de l'origine {tri.index[-1]} : réserve "
                      "non calculable (NaN). Utilise bf=True.", stacklevel=2)
        ultimes.iloc[-1] = np.nan
    nom = f"Taux d'écoulement ({len(taux)} ans)" if tri.index.dtype.kind == "i" else f"Taux d'écoulement ({len(taux)} périodes)"
    return _resultat(nom + (" + BF" if bf else ""), tri, ultimes,
                     taux=taux, taux_moyen=moyen, ultime_a_priori=a_priori)


# ======================================================================
# Autres méthodes déterministes
# ======================================================================
_PREMIERE_COLONNE_NULLE = ("{} : aucune origine n'a de paiement à la première ancienneté, la réserve "
                           "n'est pas calculable. Utilise taux_ecoulement(bf=True).")


def london_chain(tri: pd.DataFrame) -> Resultat:
    """London Chain (Benjamin & Eagles) : C_{j+1} = lambda_j C_j + alpha_j, par MCO colonne par colonne."""
    tri = verifier_triangle(tri)
    c = tri.to_numpy().copy()
    n_col = c.shape[1]
    lam, alp = np.ones(n_col - 1), np.zeros(n_col - 1)
    for j in range(n_col - 1):
        ok = ~np.isnan(c[:, j]) & ~np.isnan(c[:, j + 1])
        x, y = c[ok, j], c[ok, j + 1]
        if len(x) >= 3 and np.var(x) > 0:
            lam[j], alp[j] = np.polyfit(x, y, 1)
        elif len(x) > 0 and x.sum() != 0:
            lam[j] = y.sum() / x.sum()
    for j in range(1, n_col):
        m = np.isnan(c[:, j])
        c[m, j] = lam[j - 1] * c[m, j - 1] + alp[j - 1]
    comp = pd.DataFrame(c, index=tri.index, columns=tri.columns)
    return _resultat("London Chain", tri, comp.iloc[:, -1], comp,
                     pentes=pd.Series(lam, name="lambda"), constantes=pd.Series(alp, name="alpha"))


def moindres_carres_de_vylder(tri: pd.DataFrame, n_iter: int = 500, tol: float = 1e-10) -> Resultat:
    """Méthode des moindres carrés de De Vylder : X_ij = a_i * b_j (incréments),
    paramètres estimés par moindres carrés alternés sur les cellules observées."""
    tri = verifier_triangle(tri)
    x = decumuler(tri).to_numpy()
    obs = ~np.isnan(x)
    x0 = np.where(obs, x, 0.0)
    b = np.nansum(x, axis=0)
    b = np.where(b == 0, 1e-9, b) / np.nansum(x)
    a = np.ones(x.shape[0])
    if not np.nansum(np.abs(x[:, 0])):
        warnings.warn(_PREMIERE_COLONNE_NULLE.format("moindres_carres_de_vylder"), stacklevel=2)
        a[:] = np.nan
        n_iter = 0
    for _ in range(n_iter):
        a_new = (x0 * b).sum(axis=1) / (obs * b ** 2).sum(axis=1)
        b_new = (x0 * a_new[:, None]).sum(axis=0) / (obs * a_new[:, None] ** 2).sum(axis=0)
        s = b_new.sum()
        b_new, a_new = b_new / s, a_new * s
        if np.max(np.abs(a_new - a)) < tol * max(1, np.max(np.abs(a))):
            a, b = a_new, b_new
            break
        a, b = a_new, b_new
    fut = np.where(obs, x, a[:, None] * b[None, :])
    comp = cumuler(pd.DataFrame(fut, index=tri.index, columns=tri.columns))
    return _resultat("Moindres carrés (De Vylder)", tri, comp.iloc[:, -1], comp,
                     a=pd.Series(a, index=tri.index), b=pd.Series(b, index=tri.columns))


def methode_separation(
    tri: pd.DataFrame,
    nombres=None,
    inflation_future: Optional[float] = None,
) -> Resultat:
    """Méthode de séparation arithmétique de Taylor.

    X_ij / nu_i = r_j * lambda_{i+j}, avec r_j la cadence de règlement (somme = 1) et
    lambda_k l'effet de l'année calendaire (inflation).

    nombres : nombre (ultime) de sinistres par origine. Peut être une Series, ou un triangle
        cumulé de nombres (les nombres ultimes sont alors estimés par Chain Ladder).
        Par défaut, nu_i = 1.
    inflation_future : taux annuel imposé pour projeter lambda. Par défaut, tendance
        exponentielle ajustée sur les lambda estimés.
    """
    tri = verifier_triangle(tri)
    n = tri.shape[0]
    if nombres is None:
        nu = np.ones(n)
    elif isinstance(nombres, pd.DataFrame):
        nu = _serie(chain_ladder(nombres).ultimes, tri.index, "Nombres").to_numpy()
    else:
        nu = _serie(nombres, tri.index, "Nombres").to_numpy()
    x = decumuler(tri).to_numpy()[:, :n] / nu[:, None]
    m = tri.shape[1]
    if m != n:
        raise ValueError("La méthode de séparation suppose un triangle carré.")
    v = np.array([np.nansum(x[:, j]) for j in range(n)])                     # sommes de colonnes
    d = np.array([np.nansum([x[i, k - i] for i in range(k + 1)]) for k in range(n)])  # diagonales
    lam, r = np.zeros(n), np.zeros(n)
    if not v[0]:
        warnings.warn(_PREMIERE_COLONNE_NULLE.format("methode_separation"), stacklevel=2)
        return _resultat("Séparation de Taylor", tri, np.full(n, np.nan), nombres=nu)
    for k in range(n - 1, -1, -1):
        lam[k] = d[k] / (1 - r[k + 1:].sum())
        r[k] = v[k] / lam[k:].sum()
    k_fut = np.arange(n, 2 * n - 1)
    if inflation_future is not None:
        lam_fut = lam[-1] * (1 + inflation_future) ** (k_fut - (n - 1))
    elif np.all(lam > 0):
        b, a = np.polyfit(np.arange(n), np.log(lam), 1)
        lam_fut = np.exp(a + b * k_fut)
    else:
        b, a = np.polyfit(np.arange(n), lam, 1)
        lam_fut = a + b * k_fut
    lam_all = np.concatenate([lam, lam_fut])
    fut = x.copy()
    for i in range(n):
        for j in range(n):
            if np.isnan(fut[i, j]):
                fut[i, j] = r[j] * lam_all[i + j]
    comp = cumuler(pd.DataFrame(fut * nu[:, None], index=tri.index, columns=tri.columns))
    return _resultat("Séparation de Taylor", tri, comp.iloc[:, -1], comp,
                     cadence=pd.Series(r, index=tri.columns, name="r_j"),
                     lambdas=pd.Series(lam_all, name="lambda_k"), nombres=nu)


def cout_moyen(
    tri_montants: pd.DataFrame,
    tri_nombres: pd.DataFrame,
    methode_facteurs: str = "ponderee",
    queue_nombres: Queue = None,
    queue_couts: Queue = None,
) -> Resultat:
    """Méthode des coûts moyens (fréquence x coût) :
    Ultime = (nombre ultime de sinistres, par Chain Ladder sur les nombres)
           x (coût moyen ultime, par Chain Ladder sur les coûts moyens cumulés)."""
    tri_m = verifier_triangle(tri_montants)
    tri_n = verifier_triangle(tri_nombres).reindex_like(tri_m)
    cl_n = chain_ladder(tri_n, methode_facteurs, queue=queue_nombres)
    with np.errstate(divide="ignore", invalid="ignore"):
        moy = tri_m / tri_n.where(tri_n > 0)
    moy = moy.ffill(axis=1).where(tri_m.notna())
    depart = moy.iloc[:, 0].mean()   # NaN si aucune origine n'a de sinistre payé à la première ancienneté
    moy.iloc[:, 0] = moy.iloc[:, 0].fillna(0.0 if np.isnan(depart) else depart)
    cl_c = chain_ladder(moy, methode_facteurs, queue=queue_couts)
    ult = cl_n.ultimes * cl_c.ultimes
    return _resultat("Coût moyen", tri_m, ult,
                     nombres_ultimes=cl_n.ultimes.rename("Nombre ultime"),
                     couts_moyens_ultimes=cl_c.ultimes.rename("Coût moyen ultime"))
