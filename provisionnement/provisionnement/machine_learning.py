"""Méthodes de provisionnement par apprentissage automatique (scikit-learn).

Deux familles :

1. Sur triangle agrégé (`ml_triangle` et ses raccourcis `gradient_boosting`,
   `foret_aleatoire`, `reseau_neurones`) : un modèle apprend le facteur de
   développement C_ij / C_i,j-1 à partir de l'ancienneté, de l'origine et du
   montant cumulé, puis complète le triangle de proche en proche. Avec la seule
   variable « ancienneté » et des poids égaux à C_i,j-1, on retrouve le Chain Ladder.

2. Sur données individuelles (`ml_individuel`) : un modèle apprend, sinistre par
   sinistre, le paiement de l'année suivante à partir de ses caractéristiques
   (produit, garantie, délai de déclaration...) et de son historique de paiements
   (Wüthrich, 2018, « Machine learning in individual claims reserving »).
"""
from __future__ import annotations

from typing import Optional, Sequence

import numpy as np
import pandas as pd

from .base import Resultat, cumuler, derniere_diagonale, dernier_indice, verifier_triangle
from .donnees import _numero, filtrer_reglements, verifier_date_arrete


# ======================================================================
# Modèles disponibles
# ======================================================================
def _modele(nom, graine: Optional[int] = 42, **params):
    """Crée un estimateur scikit-learn à partir d'un nom, ou renvoie l'estimateur fourni."""
    if not isinstance(nom, str):
        return nom
    from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
    from sklearn.neural_network import MLPRegressor

    if nom in ("gbm", "gradient_boosting"):
        defaut = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=5,
                      l2_regularization=1.0, random_state=graine)
        return HistGradientBoostingRegressor(**{**defaut, **params})
    if nom in ("foret", "foret_aleatoire", "rf"):
        defaut = dict(n_estimators=500, min_samples_leaf=3, random_state=graine, n_jobs=-1)
        return RandomForestRegressor(**{**defaut, **params})
    if nom in ("mlp", "reseau_neurones"):
        defaut = dict(hidden_layer_sizes=(32, 16), alpha=1e-3, max_iter=5000, early_stopping=False,
                      random_state=graine)
        return MLPRegressor(**{**defaut, **params})
    raise ValueError("modele : 'gbm', 'foret', 'mlp' ou un estimateur scikit-learn.")


class _AvecNormalisation:
    """Centre-réduit les variables avant un réseau de neurones (et accepte les poids si possible)."""

    def __init__(self, estimateur):
        from sklearn.preprocessing import StandardScaler
        self.est, self.sc = estimateur, StandardScaler()

    def fit(self, X, y, sample_weight=None):
        Xs = self.sc.fit_transform(X)
        try:
            self.est.fit(Xs, y, sample_weight=sample_weight)
        except TypeError:  # anciennes versions de scikit-learn sans poids pour le MLP
            self.est.fit(Xs, y)
        return self

    def predict(self, X):
        return self.est.predict(self.sc.transform(X))


def _ajuster(est, X, y, w):
    try:
        est.fit(X, y, sample_weight=w)
    except TypeError:
        est.fit(X, y)
    return est


# ======================================================================
# 1. Triangle agrégé
# ======================================================================
_VARIABLES = ("dev", "dev_cat", "origine", "log_cumul", "calendaire")


def _variables(i, j, cumul_prec, choix, m=None):
    cols = []
    for v in choix:
        if v == "dev":
            cols.append(np.asarray(j, float))
        elif v == "dev_cat":  # ancienneté en indicatrices (utile pour le réseau de neurones)
            for k in range(1, m):
                cols.append((np.asarray(j) == k).astype(float))
        elif v == "origine":
            cols.append(np.asarray(i, float))
        elif v == "calendaire":
            cols.append(np.asarray(i, float) + np.asarray(j, float))
        elif v == "log_cumul":
            cols.append(np.log1p(np.maximum(np.asarray(cumul_prec, float), 0)))
        else:
            raise ValueError(f"variable inconnue {v!r} ; choix possibles : {_VARIABLES}")
    return np.column_stack(cols)


def _projeter_ml(c, a, est, variables, bornes=None):
    n, m = c.shape
    comp = c.copy()
    for j in range(1, m):
        lignes = np.where(a < j)[0]
        if len(lignes) == 0:
            continue
        Xp = _variables(lignes, np.full(len(lignes), j), comp[lignes, j - 1], variables, m)
        taux = est.predict(Xp)
        if bornes is not None:
            taux = np.clip(taux, bornes[0][j], bornes[1][j])
        comp[lignes, j] = comp[lignes, j - 1] * (1 + taux)
    return comp


def ml_triangle(
    tri: pd.DataFrame,
    modele="gbm",
    variables: Optional[Sequence[str]] = None,
    ponderer: bool = True,
    borner: bool = True,
    n_boot: int = 0,
    graine: Optional[int] = 42,
    nom: Optional[str] = None,
    **params,
) -> Resultat:
    """Complète un triangle cumulé avec un modèle d'apprentissage automatique.

    Cible : taux de développement C_ij / C_i,j-1 - 1 ; complétion de proche en proche.

    modele : 'gbm' (gradient boosting), 'foret' (forêt aléatoire), 'mlp' (réseau de neurones)
        ou n'importe quel estimateur scikit-learn.
    variables : parmi 'dev', 'dev_cat' (indicatrices d'ancienneté), 'origine', 'log_cumul',
        'calendaire'. Par défaut ('dev', 'log_cumul'), et ('dev_cat', 'log_cumul') pour le
        réseau de neurones. Attention : 'origine' et 'calendaire' font extrapoler les
        tendances récentes par les arbres, ce qui peut gonfler fortement les réserves.
    ponderer : pondère chaque observation par C_i,j-1 (comme le Chain Ladder).
    borner : limite chaque taux prédit à l'intervalle des taux observés pour la même
        ancienneté (garde-fou contre les extrapolations, surtout pour le réseau de neurones).
    n_boot : si > 0, ré-estime le modèle sur n_boot rééchantillons des observations pour
        mesurer l'incertitude d'estimation (`erreur_std` et `simulations`).
    params : hyperparamètres transmis à l'estimateur.
    """
    tri = verifier_triangle(tri)
    if variables is None:
        mlp = isinstance(modele, str) and modele in ("mlp", "reseau_neurones")
        variables = ("dev_cat", "log_cumul") if mlp else ("dev", "log_cumul")
    c = tri.to_numpy()
    n, m = c.shape
    a = dernier_indice(tri)
    ii, jj = np.where(~np.isnan(c[:, 1:]) & ~np.isnan(c[:, :-1]))
    jj = jj + 1
    prec = c[ii, jj - 1]
    garder = prec > 0
    ii, jj, prec = ii[garder], jj[garder], prec[garder]
    y = c[ii, jj] / prec - 1
    X = _variables(ii, jj, prec, variables, m)
    w = prec / prec.mean() if ponderer else None
    bornes = None
    if borner:
        bas, haut = np.full(m, -np.inf), np.full(m, np.inf)
        for k in range(1, m):
            if (jj == k).any():
                bas[k], haut[k] = y[jj == k].min(), y[jj == k].max()
        bornes = (bas, haut)

    def nouvel_estimateur(g):
        est = _modele(modele, graine=g, **params)
        if isinstance(modele, str) and modele in ("mlp", "reseau_neurones"):
            est = _AvecNormalisation(est)
        return est

    est = _ajuster(nouvel_estimateur(graine), X, y, w)
    comp = _projeter_ml(c, a, est, variables, bornes)
    payes = derniere_diagonale(tri)
    ult = comp[:, -1]
    noms = {"gbm": "Gradient Boosting", "gradient_boosting": "Gradient Boosting", "foret": "Forêt aléatoire",
            "foret_aleatoire": "Forêt aléatoire", "rf": "Forêt aléatoire", "mlp": "Réseau de neurones",
            "reseau_neurones": "Réseau de neurones"}
    titre = nom or (f"ML {noms.get(modele, modele)}" if isinstance(modele, str) else f"ML {type(modele).__name__}")
    res = Resultat(
        methode=titre,
        triangle=tri,
        payes=payes,
        ultimes=pd.Series(ult, index=tri.index, name="Ultime"),
        reserves=pd.Series(ult - payes.to_numpy(), index=tri.index, name="Réserve"),
        triangle_complete=pd.DataFrame(comp, index=tri.index, columns=tri.columns),
        details=dict(modeles_par_horizon=est, variables=list(variables), n_observations=len(y)),
    )
    if n_boot > 0:
        rng = np.random.default_rng(graine)
        sims = np.zeros((n_boot, n))
        for b in range(n_boot):
            k = rng.integers(0, len(y), len(y))
            e = _ajuster(nouvel_estimateur(None if graine is None else graine + b + 1), X[k], y[k],
                         None if w is None else w[k])
            sims[b] = _projeter_ml(c, a, e, variables, bornes)[:, -1] - payes.to_numpy()
        res.simulations = sims
        res.erreur_std = pd.Series(np.append(sims.std(axis=0, ddof=1), sims.sum(axis=1).std(ddof=1)),
                                   index=list(tri.index) + ["Total"], name="Erreur std (estimation)")
    return res


def _moyenne_graines(calcul, graine: Optional[int], n_graines: int) -> Resultat:
    """Moyenne des réserves de plusieurs graines aléatoires (graine, graine + 1, ...).

    La plus petite et la plus grande réserve totale sont dans details["etendue_graines"].
    """
    if n_graines < 1:
        raise ValueError("n_graines doit valoir au moins 1.")
    res = calcul(graine)
    if n_graines == 1:
        return res
    tous = [res] + [calcul(None if graine is None else graine + k) for k in range(1, n_graines)]
    totaux = [float(r.reserves.sum()) for r in tous]
    res.ultimes = (sum(r.ultimes for r in tous) / n_graines).rename("Ultime")
    res.reserves = (sum(r.reserves for r in tous) / n_graines).rename("Réserve")
    res.triangle_complete = sum(r.triangle_complete for r in tous) / n_graines
    res.methode += f" (moyenne de {n_graines} tirages)"
    res.details["etendue_graines"] = (min(totaux), max(totaux))
    return res


def gradient_boosting(tri: pd.DataFrame, n_boot: int = 0, **params) -> Resultat:
    """Gradient boosting (HistGradientBoostingRegressor) sur les taux de développement."""
    return ml_triangle(tri, "gbm", n_boot=n_boot, **params)


def foret_aleatoire(tri: pd.DataFrame, n_boot: int = 0, **params) -> Resultat:
    """Forêt aléatoire (RandomForestRegressor) sur les taux de développement."""
    return ml_triangle(tri, "foret", n_boot=n_boot, **params)


def reseau_neurones(tri: pd.DataFrame, n_boot: int = 0, n_graines: int = 10, graine: Optional[int] = 42,
                    **params) -> Resultat:
    """Réseau de neurones (MLPRegressor, variables centrées-réduites) sur les taux de développement.

    Le résultat dépend fortement du tirage des poids initiaux : on donne la moyenne de
    `n_graines` tirages, et l'étendue des réserves dans les alertes du résultat.
    """
    res = _moyenne_graines(lambda g: ml_triangle(tri, "mlp", graine=g, **params), graine, n_graines)
    if n_boot > 0:
        b = ml_triangle(tri, "mlp", graine=graine, n_boot=n_boot, **params)
        res.simulations, res.erreur_std = b.simulations, b.erreur_std
    return res


# ======================================================================
# 2. Données individuelles
# ======================================================================
def _panel_individuel(d: pd.DataFrame, derniere_annee: int, n_dev: int):
    """Construit le tableau sinistre x ancienneté des paiements (NaN si non encore observé)."""
    d = d.copy()
    d["dev"] = (d["annee_paiement"] - d["annee_survenance"]).clip(lower=0)
    pay = d.pivot_table(index="sinistre", columns="dev", values="montant", aggfunc="sum")
    pay = pay.reindex(columns=range(n_dev)).fillna(0.0)

    def mode(s):
        v = s.mode()
        return v.iloc[0] if len(v) else "inconnu"

    attr = d.groupby("sinistre").agg(
        annee_survenance=("annee_survenance", "first"),
        mois_survenance=("date_survenance", lambda s: s.iloc[0].month),
        delai_declaration=("delai_declaration", "first"),
        produit=("produit", mode),
        garantie=("garantie", mode),
    ).reindex(pay.index)
    age_max = (derniere_annee - attr["annee_survenance"]).to_numpy()
    p = pay.to_numpy(dtype=float, copy=True)
    p[np.arange(n_dev)[None, :] > age_max[:, None]] = np.nan
    # première ancienneté avec un paiement (le sinistre devient « connu » à cette date)
    non_nul = (np.nan_to_num(p) != 0)
    premier = np.where(non_nul.any(axis=1), non_nul.argmax(axis=1), age_max)
    return attr, p, age_max, premier


def _caract_individuelles(attr_codes, cum, paye_j, nb, ecart, j):
    return np.column_stack([attr_codes, np.full(len(cum), j), cum, paye_j, nb, ecart])


def ml_individuel(
    df: pd.DataFrame,
    branche=None,
    produit=None,
    garantie=None,
    debut: Optional[int] = 2005,
    date_arrete: Optional[str] = "2018-12-31",
    modele="gbm",
    graine: Optional[int] = 42,
    **params,
) -> Resultat:
    """Provisionnement ligne à ligne (sinistre par sinistre) par apprentissage automatique.

    Pour chaque sinistre déjà payé au moins une fois, le modèle prédit le paiement de
    l'année suivante à partir de : produit, garantie, mois de survenance,
    délai de déclaration, ancienneté, cumul payé, dernier paiement, nombre d'années avec
    paiement et années depuis le dernier paiement. La projection se fait année par année.

    Les sinistres qui n'ont encore reçu aucun paiement à la date d'arrêté ne sont pas dans
    la base : leur part (« tardifs ») est estimée de façon agrégée, par le ratio historique
    (premiers paiements de l'année j+1) / (cumul payé en j), puis développée comme les
    sinistres connus.

    Le résultat est agrégé par année de survenance (annuel uniquement). Pour un arrêté en cours
    d'année, l'année en cours est projetée entière, comme avec `construire_triangle`.
    """
    arrete, ecoules = verifier_date_arrete(df, date_arrete, "annee")
    d = filtrer_reglements(df, branche, produit, garantie, None, debut, arrete).copy()
    d["annee_paiement"] = _numero(d["date_paiement"], 12, 12 - ecoules)   # années finissant à l'arrêté
    derniere = arrete.year
    debut = debut or int(d["annee_survenance"].min())
    origines = np.arange(debut, derniere + 1)
    n = len(origines)
    attr, p, age_max, premier = _panel_individuel(d, derniere, n)

    cats = ["produit", "garantie"]
    codes = np.column_stack([attr[c].astype("category").cat.codes.to_numpy() for c in cats]
                            + [attr["mois_survenance"].to_numpy(),
                               attr["delai_declaration"].fillna(attr["delai_declaration"].median()).to_numpy()])
    origine_idx = (attr["annee_survenance"].to_numpy() - debut).astype(int)
    pz = np.nan_to_num(p)
    cum = np.cumsum(pz, axis=1)
    nb = np.cumsum(pz != 0, axis=1)
    # années depuis le dernier paiement
    ecart = np.zeros_like(pz)
    for j in range(n):
        ecart[:, j] = np.where(pz[:, j] != 0, 0, (ecart[:, j - 1] + 1) if j > 0 else 0)

    # --- un modèle par horizon h : paiement en j+h prédit à partir de l'état du sinistre en j
    #     (prévision directe, sans réinjecter des prédictions dans les variables)
    def creer():
        extra = dict(early_stopping=True, max_iter=300) if modele in ("mlp", "reseau_neurones") else {}
        e = _modele(modele, graine=graine, **{**extra, **params})
        if isinstance(modele, str) and modele in ("gbm", "gradient_boosting"):
            e.set_params(categorical_features=[0, 1])
        if isinstance(modele, str) and modele in ("mlp", "reseau_neurones"):
            e = _AvecNormalisation(e)
        return e

    modeles = {}
    n_obs = 0
    for h in range(1, n):
        X_l, y_l = [], []
        for j in range(n - h):
            ok = (premier <= j) & (age_max >= j + h)
            if ok.any():
                X_l.append(_caract_individuelles(codes[ok], cum[ok, j], pz[ok, j], nb[ok, j], ecart[ok, j], j))
                y_l.append(pz[ok, j + h])
        if not X_l:
            continue
        X, y = np.vstack(X_l), np.concatenate(y_l)
        n_obs += len(y)
        if len(y) < 20 or np.allclose(y, 0):
            modeles[h] = float(y.mean())   # trop peu de données : moyenne simple
        else:
            modeles[h] = creer().fit(X, y)

    # --- projection des sinistres connus
    connus = premier <= age_max
    K = np.zeros((n, n))      # cumul des sinistres connus, par origine
    for i in range(n):
        sel = connus & (origine_idx == i)
        if sel.any():
            K[i, : n - i] = cum[sel, : n - i].sum(axis=0)
    for i in range(1, n):
        a_i = n - 1 - i
        sel = np.where(connus & (origine_idx == i))[0]
        if len(sel) == 0:
            continue
        Xp = _caract_individuelles(codes[sel], cum[sel, a_i], pz[sel, a_i], nb[sel, a_i], ecart[sel, a_i], a_i)
        cumul = K[i, a_i]
        for h in range(1, n - a_i):
            m_h = modeles.get(h, 0.0)
            pred = np.full(len(sel), m_h) if isinstance(m_h, float) else m_h.predict(Xp)
            cumul += pred.sum()
            K[i, a_i + h] = cumul
    est = modeles

    # --- sinistres tardifs (premier paiement après la date d'arrêté)
    nouveaux = np.zeros((n, n))
    tri_cum = np.zeros((n, n))
    for i in range(n):
        sel = origine_idx == i
        for j in range(n):
            if j <= n - 1 - i:
                nouveaux[i, j] = pz[sel & (premier == j), j].sum()
                tri_cum[i, j] = cum[sel, j].sum()
    nu = np.zeros(n - 1)
    for j in range(n - 1):
        lignes = np.arange(n) <= n - 2 - j
        den = tri_cum[lignes, j].sum()
        nu[j] = nouveaux[lignes, j + 1].sum() / den if den > 0 else 0.0
    comp = np.full((n, n), np.nan)
    S = np.zeros(n)
    for i in range(n):
        a_i = n - 1 - i
        comp[i, : a_i + 1] = tri_cum[i, : a_i + 1]
        tot = tri_cum[i, a_i]
        k_prec = K[i, a_i]
        s_prec = 0.0
        for j in range(a_i + 1, n):
            g = (K[i, j] - k_prec) / k_prec if k_prec > 0 else 0.0
            s_new = s_prec * (1 + g) + nu[j - 1] * (k_prec + s_prec)
            comp[i, j] = K[i, j] + s_new
            k_prec, s_prec = K[i, j], s_new
        S[i] = s_prec
    tri = pd.DataFrame(tri_cum, index=origines, columns=range(n))
    tri = tri.where(np.arange(n)[None, :] <= (n - 1 - np.arange(n))[:, None])
    comp_df = pd.DataFrame(comp, index=origines, columns=range(n))
    payes = derniere_diagonale(tri)
    ult = comp_df.iloc[:, -1]
    reserve_connus = pd.Series(K[:, -1], index=origines) - payes
    noms = {"gbm": "Gradient Boosting", "foret": "Forêt aléatoire", "mlp": "Réseau de neurones"}
    return Resultat(
        methode=f"ML individuel ({noms.get(modele, modele) if isinstance(modele, str) else type(modele).__name__})",
        triangle=tri,
        payes=payes,
        ultimes=ult.rename("Ultime"),
        reserves=(ult - payes).rename("Réserve"),
        triangle_complete=comp_df,
        details=dict(modeles_par_horizon=est, reserve_sinistres_connus=reserve_connus,
                     reserve_tardifs=pd.Series(S, index=origines),
                     taux_tardifs=pd.Series(nu, name="nu_j"), n_observations=n_obs,
                     variables=cats + ["mois_survenance", "delai_declaration", "dev", "cumul",
                                       "dernier_paiement", "nb_annees_payees", "annees_depuis_dernier"]),
    )

