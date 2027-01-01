"""Méthodes stochastiques de provisionnement.

Chaque fonction prend un triangle cumulé et renvoie un `Resultat` contenant, en plus
des réserves, l'erreur standard de prédiction (et des simulations pour les méthodes
par simulation).
"""
from __future__ import annotations

import warnings
from typing import Optional

import numpy as np
import pandas as pd

from .base import (
    Resultat,
    _serie,
    cumuler,
    decumuler,
    derniere_diagonale,
    dernier_indice,
    verifier_triangle,
)
from .deterministes import chain_ladder, facteurs_developpement


def _paires(tri: pd.DataFrame):
    """Masque (n, m-1) des couples (C_ij, C_i,j+1) observés."""
    c = tri.to_numpy()
    return ~np.isnan(c[:, :-1]) & ~np.isnan(c[:, 1:])


def _sigma2_mack(tri: pd.DataFrame, f: np.ndarray) -> np.ndarray:
    """Paramètres de variance sigma_j^2 de Mack, avec l'extrapolation de Mack (1993)
    pour les colonnes ayant moins de deux observations.

    Les cellules de cumul nul sont écartées : leur facteur individuel est infini et rendait
    toute la colonne incalculable. S'il ne reste pas assez de données en première colonne,
    sigma^2 vaut NaN plutôt que 0, pour ne pas afficher une erreur sous-estimée."""
    c = tri.to_numpy()
    ok = _paires(tri)
    nulles = ok & (c[:, :-1] == 0)
    if nulles.any():
        warnings.warn(f"Mack : {int(nulles.sum())} cellule(s) de cumul nul écartée(s) du calcul de la variance "
                      f"(origines {[tri.index[i] for i in np.where(nulles.any(axis=1))[0]]}).", stacklevel=3)
        ok = ok & ~nulles
    m = c.shape[1] - 1
    s2 = np.full(m, np.nan)
    for j in range(m):
        n_j = ok[:, j].sum()
        if n_j >= 2:
            x, y = c[ok[:, j], j], c[ok[:, j], j + 1]
            s2[j] = np.sum(x * (y / x - f[j]) ** 2) / (n_j - 1)
    for j in range(m):
        if np.isnan(s2[j]):
            if j >= 2 and s2[j - 2] > 0:
                s2[j] = min(s2[j - 1] ** 2 / s2[j - 2], s2[j - 2], s2[j - 1])
            elif j >= 1:
                s2[j] = s2[j - 1]
    return s2


# ======================================================================
# Mack
# ======================================================================
def mack(tri: pd.DataFrame) -> Resultat:
    """Modèle de Mack (1993), sans hypothèse de loi.

    Donne les réserves Chain Ladder et l'erreur quadratique moyenne de prédiction (MSEP)
    par origine et au total, décomposée en risque de processus et risque d'estimation.
    """
    tri = verifier_triangle(tri)
    cl = chain_ladder(tri)
    f = cl.details["facteurs"].to_numpy()
    s2 = _sigma2_mack(tri, f)
    c = tri.to_numpy()
    ok = _paires(tri)
    S = np.array([c[ok[:, j], j].sum() for j in range(len(f))])  # dénominateurs des f_j
    comp = cl.triangle_complete.to_numpy()
    a = dernier_indice(tri)
    n, m = comp.shape
    ult = comp[:, -1]
    proc = np.zeros(n)
    param = np.zeros(n)
    for i in range(n):
        for j in range(a[i], m - 1):
            k = s2[j] / f[j] ** 2
            proc[i] += k / comp[i, j]
            param[i] += k / S[j] if S[j] > 0 else 0.0
    proc *= ult ** 2
    param *= ult ** 2
    msep = proc + param
    # covariance entre origines (risque d'estimation commun)
    cov = 0.0
    for i in range(n):
        for k in range(i + 1, n):
            j0 = max(a[i], a[k])
            t = sum(2 * s2[j] / f[j] ** 2 / S[j] for j in range(j0, m - 1) if S[j] > 0)
            cov += ult[i] * ult[k] * t
    msep_tot = msep.sum() + cov
    idx = list(tri.index) + ["Total"]
    es = pd.Series(np.sqrt(np.append(msep, msep_tot)), index=idx, name="Erreur std")
    res = cl
    res.methode = "Mack"
    res.erreur_std = es
    res.details.update(
        sigma2=pd.Series(s2, index=cl.details["facteurs"].index, name="sigma2"),
        erreur_processus=pd.Series(np.sqrt(np.append(proc, proc.sum())), index=idx),
        erreur_estimation=pd.Series(np.sqrt(np.append(param, param.sum() + cov)), index=idx),
    )
    return res


# ======================================================================
# Merz-Wüthrich (risque à un an)
# ======================================================================
def merz_wuthrich(tri: pd.DataFrame) -> Resultat:
    """Incertitude à un an du boni/mali (Claims Development Result) selon Merz & Wüthrich (2008).

    Utile pour Solvabilité II (risque de réserve à horizon un an). Les réserves sont
    celles de Chain Ladder ; `erreur_std` est la racine du MSEP du CDR. Le triangle doit être carré.
    """
    tri = verifier_triangle(tri)
    n, m = tri.shape
    if n != m:
        raise ValueError("Merz-Wüthrich suppose un triangle carré (autant d'origines que d'anciennetés).")
    cl = chain_ladder(tri)
    f = cl.details["facteurs"].to_numpy()
    s2 = _sigma2_mack(tri, f)
    c = tri.to_numpy()
    I = J = n - 1
    comp = cl.triangle_complete.to_numpy()
    ult = comp[:, -1]
    q = s2 / f ** 2
    S_I = np.array([np.nansum(c[: I - j, j]) for j in range(J)])        # lignes 0..I-j-1
    S_I1 = np.array([np.nansum(c[: I - j + 1, j]) for j in range(J)])   # lignes 0..I-j
    diag = np.array([c[I - j, j] for j in range(J + 1)])                # C_{I-j, j}

    def gamma_(i):
        j0 = I - i
        prod = np.prod([1 + q[j] * diag[j] / S_I1[j] ** 2 for j in range(j0 + 1, J)])
        return (1 + q[j0] / c[i, j0]) * prod - 1

    def delta_(i):
        j0 = I - i
        return q[j0] / S_I[j0] + sum((diag[j] / S_I1[j]) ** 2 * q[j] / S_I[j] for j in range(j0 + 1, J))

    def upsilon_(i):
        j0 = I - i
        prod = np.prod([1 + q[j] * diag[j] / S_I1[j] ** 2 for j in range(j0 + 1, J)])
        return (1 + q[j0] / S_I1[j0]) * prod - 1

    def lambda_(i):
        j0 = I - i
        return (c[i, j0] / S_I1[j0]) * q[j0] / S_I[j0] + \
            sum((diag[j] / S_I1[j]) ** 2 * q[j] / S_I[j] for j in range(j0 + 1, J))

    msep = np.zeros(n)
    for i in range(1, n):
        msep[i] = ult[i] ** 2 * (gamma_(i) + delta_(i))
    cov = 0.0
    for i in range(1, n):
        for k in range(i + 1, n):
            cov += 2 * ult[i] * ult[k] * (upsilon_(i) + lambda_(i))
    tot = msep.sum() + cov
    idx = list(tri.index) + ["Total"]
    res = cl
    res.methode = "Merz-Wüthrich (1 an)"
    res.erreur_std = pd.Series(np.sqrt(np.append(msep, tot)), index=idx, name="Erreur std CDR")
    res.details["sigma2"] = pd.Series(s2, index=cl.details["facteurs"].index)
    return res


# ======================================================================
# Bootstrap ODP (England & Verrall)
# ======================================================================
def _ajuste_cl_retro(tri: pd.DataFrame, f: np.ndarray) -> np.ndarray:
    """Incréments ajustés du Chain Ladder obtenus en remontant depuis la dernière diagonale."""
    c = tri.to_numpy()
    a = dernier_indice(tri)
    n, m = c.shape
    fit = np.full((n, m), np.nan)
    for i in range(n):
        fit[i, a[i]] = c[i, a[i]]
        for j in range(a[i], 0, -1):
            fit[i, j - 1] = fit[i, j] / f[j - 1]
    return decumuler(pd.DataFrame(fit)).to_numpy()


def bootstrap_odp(
    tri: pd.DataFrame,
    n_sim: int = 10000,
    processus: str = "gamma",
    graine: Optional[int] = 42,
) -> Resultat:
    """Bootstrap du modèle Poisson sur-dispersé (England & Verrall, 1999/2002).

    Rééchantillonne les résidus de Pearson ajustés, réestime le Chain Ladder sur chaque
    pseudo-triangle, puis ajoute le risque de processus.

    processus : 'gamma' (par défaut), 'odp' (Poisson sur-dispersé) ou None (risque
        d'estimation seul).
    Les réserves renvoyées sont la moyenne des simulations ; la distribution complète est
    dans `simulations` (utiliser `.quantiles()` pour les VaR).
    """
    tri = verifier_triangle(tri)
    rng = np.random.default_rng(graine)
    cl = chain_ladder(tri)
    f = cl.details["facteurs"].to_numpy()
    c = tri.to_numpy()
    x = decumuler(tri).to_numpy()
    obs = ~np.isnan(x)
    n, m = x.shape
    mu = _ajuste_cl_retro(tri, f)
    sq = np.sqrt(np.abs(mu))
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(obs & (sq > 0), (x - mu) / sq, np.nan)
    n_obs = obs.sum()
    p = n + m - 1
    if n_obs <= p:
        raise ValueError("Pas assez d'observations pour le bootstrap.")
    phi = np.nansum(r ** 2) / (n_obs - p)
    r_adj = r * np.sqrt(n_obs / (n_obs - p))
    # cellules dont le résidu est nul par construction (coins)
    a = dernier_indice(tri)
    exclus = np.zeros_like(obs)
    for i in range(n):
        if a[i] == m - 1 and (obs[:, m - 1].sum() == 1):
            exclus[i, m - 1] = True
    exclus[n - 1, 0] = obs[n - 1, :].sum() == 1
    pool = r_adj[obs & ~exclus & ~np.isnan(r_adj)]

    # pseudo-triangles (n_sim, n, m)
    tirage = rng.choice(pool, size=(n_sim, n, m), replace=True)
    x_star = np.where(obs[None], mu[None] + tirage * sq[None], np.nan)
    c_star = np.where(obs[None], np.nancumsum(np.nan_to_num(x_star), axis=2), np.nan)
    ok = _paires(tri)
    f_star = np.ones((n_sim, m - 1))
    for j in range(m - 1):
        num = np.where(ok[None, :, j], c_star[:, :, j + 1], 0).sum(axis=1)
        den = np.where(ok[None, :, j], c_star[:, :, j], 0).sum(axis=1)
        f_star[:, j] = np.where(den != 0, num / np.where(den == 0, 1, den), 1.0)
    # projection depuis la dernière diagonale du pseudo-triangle
    futur = np.zeros((n_sim, n, m))
    for i in range(n):
        cum = c_star[:, i, a[i]]
        for j in range(a[i] + 1, m):
            nouv = cum * f_star[:, j - 1]
            futur[:, i, j] = nouv - cum
            cum = nouv
    # risque de processus
    if processus == "gamma":
        signe = np.sign(futur)
        moy = np.abs(futur)
        tir = np.zeros_like(moy)
        pos = moy > 0
        tir[pos] = rng.gamma(shape=moy[pos] / phi, scale=phi)
        futur = signe * tir
    elif processus == "odp":
        signe = np.sign(futur)
        futur = signe * phi * rng.poisson(np.abs(futur) / phi)
    elif processus is not None:
        raise ValueError("processus : 'gamma', 'odp' ou None.")
    sims = futur.sum(axis=2)  # (n_sim, n)
    reserves = sims.mean(axis=0)
    payes = derniere_diagonale(tri)
    idx = list(tri.index) + ["Total"]
    es = pd.Series(np.append(sims.std(axis=0, ddof=1), sims.sum(axis=1).std(ddof=1)), index=idx,
                   name="Erreur std")
    return Resultat(
        methode="Bootstrap ODP",
        triangle=tri,
        payes=payes,
        ultimes=(payes + reserves).rename("Ultime"),
        reserves=pd.Series(reserves, index=tri.index, name="Réserve"),
        triangle_complete=cl.triangle_complete,
        erreur_std=es,
        simulations=sims,
        details=dict(phi=phi, residus=pd.DataFrame(r_adj, index=tri.index, columns=tri.columns),
                     reserve_chain_ladder=cl.reserves, n_sim=n_sim, processus=processus),
    )


# ======================================================================
# GLM (Poisson sur-dispersé, Gamma)
# ======================================================================
def _design(n: int, m: int, cellules: np.ndarray, colonnes: Optional[np.ndarray] = None) -> np.ndarray:
    """Matrice de régression : constante + effets origine + effets développement (1ère modalité en référence).
    colonnes : masque booléen des paramètres conservés (ceux qui ont des données)."""
    i, j = cellules[:, 0], cellules[:, 1]
    X = np.zeros((len(cellules), n + m - 1))
    X[:, 0] = 1
    for k in range(1, n):
        X[:, k] = i == k
    for k in range(1, m):
        X[:, n - 1 + k] = j == k
    return X if colonnes is None else X[:, colonnes]


def _parametres_identifiables(n: int, m: int, cellules: np.ndarray):
    """Garde les effets origine/développement qui ont au moins une cellule d'ajustement.
    Renvoie (masque des paramètres, masque des cellules futures prévisibles)."""
    lignes = np.isin(np.arange(n), cellules[:, 0])
    cols = np.isin(np.arange(m), cellules[:, 1])
    garde = np.r_[True, lignes[1:], cols[1:]]
    return garde, lignes, cols


def glm(
    tri: pd.DataFrame,
    famille: str = "poisson",
    max_iter: int = 100,
    tol: float = 1e-10,
) -> Resultat:
    """GLM à lien log sur les incréments : log E[X_ij] = c + a_i + b_j.

    famille :
        'poisson' : Poisson sur-dispersé (quasi-Poisson). Les réserves sont exactement
                    celles du Chain Ladder (Renshaw & Verrall, 1998), sauf si une ligne ou une colonne
                    a une somme négative ou nulle : elle est alors écartée du modèle.
        'gamma'   : loi Gamma (les incréments négatifs ou nuls sont exclus de l'ajustement).
    Erreur de prédiction analytique = risque de processus + risque d'estimation (méthode delta).
    """
    tri = verifier_triangle(tri)
    x = decumuler(tri).to_numpy()
    n, m = x.shape
    obs = ~np.isnan(x)
    exclus = 0
    if famille == "gamma":
        exclus = int((obs & (x <= 0)).sum())
        if exclus:
            warnings.warn(f"GLM Gamma : {exclus} incrément(s) négatif(s) ou nul(s) exclu(s).")
        fit_mask = obs & (x > 0)
    elif famille == "poisson":
        # une colonne (ou ligne) de somme nulle ou négative a une moyenne nulle : on l'écarte
        col_ok = np.nansum(x, axis=0) > 0
        lig_ok = np.nansum(x, axis=1) > 0
        fit_mask = obs & col_ok[None, :] & lig_ok[:, None]
    else:
        raise ValueError("famille : 'poisson' ou 'gamma'.")
    cells = np.argwhere(fit_mask)
    y = x[fit_mask]
    garde, lignes_ok, cols_ok = _parametres_identifiables(n, m, cells)
    X = _design(n, m, cells, garde)
    p = X.shape[1]
    # initialisation
    mu = np.full_like(y, max(np.mean(y), 1.0))
    eta = np.log(mu)
    beta = np.linalg.lstsq(X, eta, rcond=None)[0]
    for _ in range(max_iter):
        eta = X @ beta
        mu = np.exp(eta)
        z = eta + (y - mu) / mu
        w = mu if famille == "poisson" else np.ones_like(mu)
        XtW = X.T * w
        beta_new = np.linalg.lstsq(XtW @ X, XtW @ z, rcond=None)[0]
        if np.max(np.abs(beta_new - beta)) < tol:
            beta = beta_new
            break
        beta = beta_new
    mu = np.exp(X @ beta)
    V = mu if famille == "poisson" else mu ** 2
    phi = np.sum((y - mu) ** 2 / V) / (len(y) - p)
    w = mu if famille == "poisson" else np.ones_like(mu)
    cov = phi * np.linalg.pinv((X.T * w) @ X)

    fut_cells = np.argwhere(~obs)
    Xf = _design(n, m, fut_cells, garde)
    # cellules dont la colonne (ou la ligne) n'a aucune donnée d'ajustement : prévision nulle
    prevu = lignes_ok[fut_cells[:, 0]] & cols_ok[fut_cells[:, 1]]
    muf = np.where(prevu, np.exp(Xf @ beta), 0.0)
    Xf = Xf * prevu[:, None]
    Vf = muf if famille == "poisson" else muf ** 2
    G = np.zeros((n, len(fut_cells)))
    G[fut_cells[:, 0], np.arange(len(fut_cells))] = 1
    reserves = G @ muf
    D = Xf * muf[:, None]
    cov_res = G @ D @ cov @ D.T @ G.T
    proc = G @ (phi * Vf)
    msep = proc + np.diag(cov_res)
    msep_tot = proc.sum() + cov_res.sum()
    comp = x.copy()
    comp[fut_cells[:, 0], fut_cells[:, 1]] = muf
    comp_cum = cumuler(pd.DataFrame(comp, index=tri.index, columns=tri.columns))
    payes = derniere_diagonale(tri)
    idx = list(tri.index) + ["Total"]
    nom = "GLM Poisson sur-dispersé" if famille == "poisson" else "GLM Gamma"
    return Resultat(
        methode=nom,
        triangle=tri,
        payes=payes,
        ultimes=(payes + reserves).rename("Ultime"),
        reserves=pd.Series(reserves, index=tri.index, name="Réserve"),
        triangle_complete=comp_cum,
        erreur_std=pd.Series(np.sqrt(np.append(msep, msep_tot)), index=idx, name="Erreur std"),
        details=dict(
            phi=phi,
            coefficients=pd.Series(beta, index=np.array(["constante"] + [f"origine_{k}" for k in tri.index[1:]]
                                   + [f"dev_{k}" for k in tri.columns[1:]])[garde]),
            erreur_processus=pd.Series(np.sqrt(np.append(proc, proc.sum())), index=idx),
            erreur_estimation=pd.Series(np.sqrt(np.append(np.diag(cov_res), cov_res.sum())), index=idx),
            cellules_exclues=exclus,
        ),
    )


def glm_poisson_surdisperse(tri: pd.DataFrame) -> Resultat:
    """Raccourci : GLM Poisson sur-dispersé (réserves = Chain Ladder si toutes les sommes de lignes et de colonnes sont
    positives, erreur analytique)."""
    return glm(tri, famille="poisson")


def glm_gamma(tri: pd.DataFrame) -> Resultat:
    """Raccourci : GLM Gamma à lien log."""
    return glm(tri, famille="gamma")


# ======================================================================
# Modèle log-normal (Kremer)
# ======================================================================
def modele_lognormal(tri: pd.DataFrame, n_sim: int = 10000, graine: Optional[int] = 42) -> Resultat:
    """Modèle log-normal de Kremer (1982) : log X_ij = c + a_i + b_j + erreur normale.

    Ajusté par moindres carrés sur les incréments strictement positifs. Réserves et erreur
    de prédiction obtenues par simulation paramétrique (incertitude sur les paramètres + aléa).
    """
    tri = verifier_triangle(tri)
    rng = np.random.default_rng(graine)
    x = decumuler(tri).to_numpy()
    n, m = x.shape
    obs = ~np.isnan(x)
    fit = obs & (x > 0)
    exclus = int((obs & ~fit).sum())
    cells = np.argwhere(fit)
    garde, lignes_ok, cols_ok = _parametres_identifiables(n, m, cells)
    X = _design(n, m, cells, garde)
    y = np.log(x[fit])
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    resid = y - X @ beta
    dl = len(y) - X.shape[1]
    s2 = resid @ resid / dl
    fut = np.argwhere(~obs)
    Xf = _design(n, m, fut, garde)
    prevu = (lignes_ok[fut[:, 0]] & cols_ok[fut[:, 1]]).astype(float)
    betas = rng.multivariate_normal(beta, s2 * XtX_inv, size=n_sim, method="eigh")
    eta = betas @ Xf.T
    tirage = np.exp(eta + rng.normal(0, np.sqrt(s2), size=eta.shape)) * prevu
    G = np.zeros((len(fut), n))
    G[np.arange(len(fut)), fut[:, 0]] = 1
    sims = tirage @ G
    moy_cell = np.exp(Xf @ beta + 0.5 * (s2 + np.einsum("ij,jk,ik->i", Xf, s2 * XtX_inv, Xf))) * prevu
    comp = x.copy()
    comp[fut[:, 0], fut[:, 1]] = moy_cell
    payes = derniere_diagonale(tri)
    reserves = sims.mean(axis=0)
    idx = list(tri.index) + ["Total"]
    return Resultat(
        methode="Log-normal (Kremer)",
        triangle=tri,
        payes=payes,
        ultimes=(payes + reserves).rename("Ultime"),
        reserves=pd.Series(reserves, index=tri.index, name="Réserve"),
        triangle_complete=cumuler(pd.DataFrame(comp, index=tri.index, columns=tri.columns)),
        erreur_std=pd.Series(np.append(sims.std(axis=0, ddof=1), sims.sum(axis=1).std(ddof=1)),
                             index=idx, name="Erreur std"),
        simulations=sims,
        details=dict(sigma2=s2, coefficients=beta, cellules_exclues=exclus),
    )


# ======================================================================
# Clark (courbes de croissance, LDF et Cape Cod)
# ======================================================================
def _courbe(x, omega, theta, forme):
    x = np.asarray(x, dtype=float)
    if forme == "loglogistique":
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(x > 0, x ** omega / (x ** omega + theta ** omega), 0.0)
    if forme == "weibull":
        return np.where(x > 0, 1 - np.exp(-(x / theta) ** omega), 0.0)
    raise ValueError("forme : 'loglogistique' ou 'weibull'.")


def clark(
    tri: pd.DataFrame,
    primes=None,
    forme: str = "loglogistique",
    age_troncature: Optional[float] = None,
    duree_periode: float = 1.0,
    part_initiale: Optional[float] = None,
) -> Resultat:
    """Méthode de Clark (2003) : courbe de croissance ajustée par maximum de vraisemblance
    (Poisson sur-dispersé) sur les incréments.

    primes=None : variante LDF (un ultime par origine).
    primes fournies : variante Cape Cod (un S/P commun x primes), plus parcimonieuse.
    forme : 'loglogistique' ou 'weibull'.
    age_troncature : âge maximal (en périodes, depuis le début de l'origine) au-delà duquel on
        ne projette plus. Comme Clark, on lit la courbe à l'âge moyen, une demi-période plus tôt.
    duree_periode : durée d'une période en années (1 pour annuel, 0.25 pour trimestriel) ;
        les âges moyens sont pris en milieu de période d'origine.
    part_initiale : part de la période d'origine écoulée à la première ancienneté (0.5 pour un
        triangle annuel arrêté au 30/06). Par défaut, celle notée par `construire_triangle`, ou 1.
    """
    from scipy.optimize import minimize

    part = tri.attrs.get("part_initiale", 1.0) if part_initiale is None else part_initiale

    def croissance(j, om, th):
        """Part de l'ultime payée à l'ancienneté j (numéro de colonne)."""
        ages = np.where(j == 0, part / 2, j + part - 0.5) * duree_periode
        return _courbe(ages, om, th, forme) * np.where(j == 0, part, 1.0)

    tri = verifier_triangle(tri)
    x = decumuler(tri).to_numpy()
    n, m = x.shape
    if age_troncature is not None and age_troncature < m - 1 + part:
        raise ValueError(f"age_troncature ({age_troncature}) est inférieur à l'âge de la plus ancienne origine ({m - 1 + part:g}).")
    obs = ~np.isnan(x)
    cells = np.argwhere(obs)
    y = x[obs]
    cape = primes is not None
    P = _serie(primes, tri.index, "Primes").to_numpy() if cape else None
    paye = derniere_diagonale(tri).to_numpy()

    def unpack(v):
        omega, theta = np.exp(v[0]), np.exp(v[1])
        if cape:
            ult = np.exp(v[2]) * P
        else:
            ult = np.exp(v[2:])
        return omega, theta, ult

    def mu_obs(v):
        om, th, ult = unpack(v)
        j = cells[:, 1]
        g = croissance(j, om, th) - np.where(j > 0, croissance(np.maximum(j - 1, 0), om, th), 0)
        return ult[cells[:, 0]] * g

    def nll(v):
        mu = np.maximum(mu_obs(v), 1e-12)
        return -(np.sum(y * np.log(mu) - mu)) / max(np.abs(y).mean(), 1.0)

    a = dernier_indice(tri)
    th0 = np.log(max(1.0, m / 4) * duree_periode)
    if cape:
        v0 = np.r_[0.0, th0, np.log(max(paye.sum() / P.sum(), 1e-6) * 1.2)]
    else:
        v0 = np.r_[0.0, th0, np.log(np.maximum(paye, 1.0) * 1.2)]
    opt = minimize(nll, v0, method="L-BFGS-B")
    opt = minimize(nll, opt.x, method="Nelder-Mead" if len(v0) <= 3 else "BFGS",
                   options=dict(maxiter=20000))
    v = opt.x
    om, th, ult = unpack(v)
    mu = mu_obs(v)
    k = len(v)
    phi = np.sum((y - mu) ** 2 / np.maximum(np.abs(mu), 1e-12)) / max(len(y) - k, 1)

    def reserves_de(vv):
        o, t, u = unpack(vv)
        gc = croissance(a, o, t)
        gf = np.ones(n) if age_troncature is None else _courbe(np.full(n, (age_troncature - 0.5) * duree_periode), o, t, forme)
        return u * (gf - gc)

    res = reserves_de(v)
    # risque d'estimation : méthode delta avec la matrice d'information (hessienne numérique)
    def nll_brut(vv):
        mu_ = np.maximum(mu_obs(vv), 1e-12)
        return -np.sum(y * np.log(mu_) - mu_)

    h = 1e-4
    H = np.zeros((k, k))
    for p_ in range(k):
        for q_ in range(p_, k):
            e_p, e_q = np.eye(k)[p_] * h, np.eye(k)[q_] * h
            H[p_, q_] = H[q_, p_] = (nll_brut(v + e_p + e_q) - nll_brut(v + e_p - e_q)
                                     - nll_brut(v - e_p + e_q) + nll_brut(v - e_p - e_q)) / (4 * h * h)
    cov = phi * np.linalg.pinv(H)
    Jm = np.zeros((n, k))
    for p_ in range(k):
        e = np.eye(k)[p_] * 1e-5
        Jm[:, p_] = (reserves_de(v + e) - reserves_de(v - e)) / 2e-5
    cov_res = Jm @ cov @ Jm.T
    proc = phi * np.abs(res)
    msep = proc + np.diag(cov_res)
    msep_tot = proc.sum() + cov_res.sum()
    payes = derniere_diagonale(tri)
    idx = list(tri.index) + ["Total"]
    return Resultat(
        methode=f"Clark {'Cape Cod' if cape else 'LDF'} ({forme})",
        triangle=tri,
        payes=payes,
        ultimes=(payes + res).rename("Ultime"),
        reserves=pd.Series(res, index=tri.index, name="Réserve"),
        erreur_std=pd.Series(np.sqrt(np.maximum(np.append(msep, msep_tot), 0)), index=idx, name="Erreur std"),
        details=dict(omega=om, theta=th, phi=phi, convergence=bool(opt.success),
                     ultimes_modele=pd.Series(ult, index=tri.index),
                     sp=float(np.exp(v[2])) if cape else None,
                     cadence=pd.Series(croissance(np.arange(m), om, th),
                                       index=tri.columns, name="% développé")),
    )
