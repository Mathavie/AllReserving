"""Objets et utilitaires communs à toutes les méthodes de provisionnement."""
from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


# Seuils des alertes : conventions de prudence, sans valeur réglementaire. Ils ne changent aucun calcul.
RATIO_RESERVE_PAYE = 3.0     # réserve totale supérieure à 3 fois le total déjà payé
PART_PAYEE_MINIMALE = 0.05   # ultime d'une origine extrapolé à partir de moins de 5 % de paiements


@dataclass
class Resultat:
    """Résultat standard renvoyé par chaque méthode.

    Attributs
    ---------
    methode : nom de la méthode.
    triangle : triangle cumulé utilisé en entrée.
    payes : montant payé à date (dernière diagonale) par année d'origine.
    ultimes : charge ultime estimée par année d'origine.
    reserves : provision (ultime - payé) par année d'origine.
    triangle_complete : triangle cumulé complété (partie basse projetée), si disponible.
    erreur_std : erreur standard de prédiction (racine du MSEP) par origine,
        avec une ligne « Total », pour les méthodes stochastiques.
    simulations : tableau (n_sim, n_origines) des réserves simulées, si la méthode simule.
    details : paramètres et sorties intermédiaires (facteurs, coefficients, etc.).
    """

    methode: str
    triangle: pd.DataFrame
    payes: pd.Series
    ultimes: pd.Series
    reserves: pd.Series
    triangle_complete: Optional[pd.DataFrame] = None
    erreur_std: Optional[pd.Series] = None
    simulations: Optional[np.ndarray] = None
    details: dict = field(default_factory=dict)

    # ------------------------------------------------------------------
    @property
    def total(self) -> float:
        """Provision totale. Un résultat douteux (voir `alertes`) déclenche un avertissement."""
        self._avertir()
        return float(self.reserves.sum(skipna=False))

    @property
    def alertes(self) -> list:
        """Raisons de ne pas utiliser le résultat tel quel (liste vide si rien n'est détecté)."""
        reserve, paye = float(self.reserves.sum(skipna=False)), float(self.payes.sum())
        if np.isnan(reserve):
            return [f"réserve non calculable pour {', '.join(str(o) for o in self.reserves.index[self.reserves.isna()])}"]
        messages = []
        if reserve < 0:
            messages.append("réserve totale négative")
        elif paye > 0 and reserve > RATIO_RESERVE_PAYE * paye:
            messages.append(f"réserve égale à {reserve / paye:,.0f} fois le total payé")
        if self.payes.iloc[-1] == 0 and self.reserves.iloc[-1] == 0:
            messages.append(f"aucun paiement à date pour {self.payes.index[-1]}, dont la réserve vaut 0 : utilise "
                            "taux_ecoulement(bf=True)")
        # BF, Cape Cod et Loss Ratio s'appuient sur un ultime attendu : un faible payé n'y est pas amplifié
        attendu = any(self.details.get(k) is not None for k in ("ultime_a_priori", "sp_a_priori", "sp_estime", "sp"))
        if not attendu:
            part = self.payes / self.ultimes.where(self.ultimes > 0)
            faibles = part[(part > 0) & (part < PART_PAYEE_MINIMALE)]
            if len(faibles):
                messages.append("ultime extrapolé d'un payé très faible ("
                                + ", ".join(f"{o} : {v:.1%} payé" for o, v in faibles.items()) + ")")
        if self.erreur_std is not None and "Total" in self.erreur_std.index and np.isnan(self.erreur_std["Total"]):
            messages.append("erreur standard non calculable")
        if self.details.get("convergence") is False:
            messages.append("optimisation non convergée")
        if self.details.get("etendue_graines") is not None:
            bas, haut = self.details["etendue_graines"]
            messages.append(f"dépend du tirage aléatoire : de {bas:,.0f} à {haut:,.0f}")
        return messages

    def _avertir(self) -> None:
        """Affiche les alertes une seule fois par résultat."""
        if not getattr(self, "_averti", False):
            self._averti = True
            if self.alertes:
                warnings.warn(f"{self.methode} : {' ; '.join(self.alertes)}.", stacklevel=3)

    def resume(self) -> pd.DataFrame:
        """Tableau récapitulatif par année d'origine avec une ligne Total."""
        self._avertir()
        df = pd.DataFrame({
            "Payé": self.payes,
            "Ultime": self.ultimes,
            "Réserve": self.reserves,
        })
        tot = df.sum(skipna=False).to_frame("Total").T
        df = pd.concat([df, tot])
        if self.erreur_std is not None:
            es = self.erreur_std.reindex(df.index)
            df["Erreur std"] = es
            with np.errstate(divide="ignore", invalid="ignore"):
                df["CV"] = es / df["Réserve"].where(df["Réserve"] != 0)
        return df

    def quantiles(self, q=(0.5, 0.75, 0.9, 0.95, 0.995)) -> pd.Series:
        """Quantiles de la provision totale (méthodes par simulation uniquement)."""
        if self.simulations is None:
            raise ValueError(f"La méthode {self.methode} ne produit pas de simulations.")
        tot = self.simulations.sum(axis=1)
        return pd.Series(np.quantile(tot, q), index=[f"{x:.1%}" for x in q], name="Réserve totale")

    def __repr__(self) -> str:  # pragma: no cover - affichage
        txt = f"<Resultat {self.methode} | réserve totale = {self.total:,.0f}"
        if self.erreur_std is not None and "Total" in self.erreur_std.index:
            txt += f" | erreur std = {self.erreur_std['Total']:,.0f}"
        return txt + ">"


# ----------------------------------------------------------------------
# Outils sur les triangles
# ----------------------------------------------------------------------
def cumuler(triangle_incremental: pd.DataFrame) -> pd.DataFrame:
    """Passe d'un triangle incrémental à un triangle cumulé (les NaN restent NaN)."""
    masque = triangle_incremental.isna()
    return triangle_incremental.fillna(0).cumsum(axis=1).mask(masque)


def decumuler(triangle_cumule: pd.DataFrame) -> pd.DataFrame:
    """Passe d'un triangle cumulé à un triangle incrémental."""
    inc = triangle_cumule.diff(axis=1)
    inc.iloc[:, 0] = triangle_cumule.iloc[:, 0]
    return inc


def derniere_diagonale(tri: pd.DataFrame) -> pd.Series:
    """Dernière valeur observée de chaque ligne (payé à date)."""
    return tri.ffill(axis=1).iloc[:, -1].rename("Payé")


def dernier_indice(tri: pd.DataFrame) -> np.ndarray:
    """Indice de colonne de la dernière valeur observée de chaque ligne."""
    obs = tri.notna().to_numpy()
    return obs.shape[1] - 1 - np.argmax(obs[:, ::-1], axis=1)


def masque_observe(tri: pd.DataFrame) -> np.ndarray:
    return tri.notna().to_numpy()


def verifier_triangle(tri: pd.DataFrame) -> pd.DataFrame:
    """Contrôles de base : DataFrame numérique, première colonne renseignée."""
    if not isinstance(tri, pd.DataFrame):
        tri = pd.DataFrame(tri)
    if tri.empty:
        raise ValueError("Le triangle est vide.")
    tri = tri.astype(float)
    if tri.iloc[:, 0].isna().any():
        raise ValueError("Chaque année d'origine doit avoir au moins la première colonne observée.")
    return tri


def completer_par_facteurs(tri: pd.DataFrame, facteurs: np.ndarray) -> pd.DataFrame:
    """Complète un triangle cumulé avec des facteurs de développement colonne à colonne."""
    c = tri.to_numpy(dtype=float).copy()
    n_col = c.shape[1]
    for j in range(1, n_col):
        manq = np.isnan(c[:, j])
        c[manq, j] = c[manq, j - 1] * facteurs[j - 1]
    return pd.DataFrame(c, index=tri.index, columns=tri.columns)


def _serie(valeurs, index, nom=None) -> pd.Series:
    """Convertit un scalaire, une liste, un dict ou une Series en Series indexée par origine.

    Lève une ValueError si une origine du triangle n'a pas de valeur : sinon elle serait
    ignorée dans les totaux et la réserve serait sous-estimée sans avertissement.
    """
    if isinstance(valeurs, dict):
        valeurs = pd.Series(valeurs)
    if isinstance(valeurs, pd.Series):
        s = valeurs.reindex(index).astype(float).rename(nom)
    elif np.isscalar(valeurs):
        s = pd.Series(float(valeurs), index=index, name=nom)
    else:
        s = pd.Series(np.asarray(valeurs, dtype=float), index=index, name=nom)
    if s.isna().any():
        manquantes = [repr(o) for o in s.index[s.isna()]]
        message = f"{nom or 'Valeurs'} : aucune valeur pour les origines {', '.join(manquantes)}."
        if isinstance(valeurs, pd.Series):
            message += (f" Index fourni : {[repr(o) for o in valeurs.index[:3]]}... ; il doit être"
                        " identique à celui du triangle (même type : 2018 et '2018' sont différents).")
        raise ValueError(message)
    return s


def comparer_methodes(*resultats: Resultat, par_origine: bool = False) -> pd.DataFrame:
    """Compare plusieurs résultats côte à côte.

    par_origine=False : une ligne par méthode (réserve totale, erreur std, CV, alerte).
    par_origine=True  : réserves par année d'origine, une colonne par méthode.
    """
    if par_origine:
        d = pd.DataFrame({r.methode: r.reserves for r in resultats})
        total = d.sum(skipna=False).to_frame("Total").T
        return pd.concat([d, total])
    lignes = []
    for r in resultats:
        es = None
        if r.erreur_std is not None and "Total" in r.erreur_std.index:
            es = float(r.erreur_std["Total"])
        reserve = float(r.reserves.sum(skipna=False))
        lignes.append({
            "Méthode": r.methode,
            "Payé": float(r.payes.sum()),
            "Ultime": float(r.ultimes.sum()),
            "Réserve": reserve,
            "Erreur std": es,
            "CV": (es / reserve) if (es is not None and reserve) else None,
            "Alerte": " ; ".join(r.alertes),
        })
    return pd.DataFrame(lignes).set_index("Méthode")
