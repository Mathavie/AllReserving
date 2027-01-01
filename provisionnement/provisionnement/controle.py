"""Contrôle des méthodes sur les arrêtés passés (rétrotest)."""
from __future__ import annotations

import warnings
from typing import Callable, Iterable, Optional

import pandas as pd

from .base import Resultat
from .deterministes import chain_ladder
from .donnees import construire_triangle


def retrotest(
    df: pd.DataFrame,
    methode: Callable[[pd.DataFrame], Resultat] = chain_ladder,
    date_arrete: str = "2018-12-31",
    n_arretes: int = 7,
    arretes: Optional[Iterable[str]] = None,
    date_observation: Optional[str] = None,
    **perimetre,
) -> pd.DataFrame:
    """Compare les réserves qu'une méthode aurait données dans le passé à ce qui a été payé depuis.

    Chaque réserve n'utilise que les paiements connus à sa date d'arrêté.

    methode : fonction qui prend un triangle et renvoie un Resultat, par exemple
        `pv.chain_ladder` ou `lambda t: pv.taux_ecoulement(t, bf=True)`.
    date_arrete, n_arretes : par défaut, les n_arretes années qui précèdent date_arrete, à la même
        fin de mois.
    arretes : liste de fins de mois, qui remplace les deux paramètres précédents.
    date_observation : fin de mois jusqu'à laquelle on compte les paiements constatés. Par
        défaut, le dernier mois complet de la base.
    perimetre : branche, produit, garantie, nature, debut, periode (voir `construire_triangle`).

    Colonnes :
        Réserve : montant donné par la méthode à la date d'arrêté.
        Payé depuis : paiements constatés ensuite sur les mêmes survenances. C'est un minimum,
            car les dernières survenances ne sont pas finies de payer.
        Réserve réestimée : Payé depuis + réserve Chain Ladder restante à la date d'observation.
        Écart : Réserve - Réserve réestimée (négatif : la réserve était trop basse).
        Écart % : Écart / Réserve réestimée.
        Dépassée : True si les paiements constatés dépassent déjà la réserve.
    Les arrêtés se recoupent : ce ne sont pas des preuves indépendantes.
    """
    fin = pd.offsets.MonthEnd
    if arretes is None:
        ref = pd.Timestamp(date_arrete)
        arretes = [ref - pd.DateOffset(years=k) + fin(0) for k in range(n_arretes, 0, -1)]
    arretes = [pd.Timestamp(a) for a in arretes]
    dernier = df["date_paiement"].max()
    obs = pd.Timestamp(date_observation) if date_observation else (dernier if dernier.is_month_end else dernier - fin(1))
    if any(a >= obs for a in arretes):
        raise ValueError(f"Chaque arrêté doit précéder la date d'observation ({obs:%d/%m/%Y}).")
    lignes = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")   # les alertes des arrêtés passés n'apprennent rien ici
        final = chain_ladder(construire_triangle(df, date_arrete=obs, **perimetre))
        for a in arretes:
            r = methode(construire_triangle(df, date_arrete=a, **perimetre))
            reserve, paye = float(r.reserves.sum(skipna=False)), float(r.payes.sum())
            depuis = float(final.payes.reindex(r.payes.index).sum(skipna=False)) - paye
            reestimee = float(final.ultimes.reindex(r.payes.index).sum(skipna=False)) - paye
            lignes[f"{a:%Y-%m-%d}"] = {
                "Réserve": reserve, "Payé depuis": depuis, "Réserve réestimée": reestimee,
                "Écart": reserve - reestimee, "Écart %": (reserve - reestimee) / reestimee if reestimee else None,
                "Dépassée": depuis > reserve,
            }
    t = pd.DataFrame.from_dict(lignes, orient="index")
    t.index.name = f"arrêté (observé au {obs:%Y-%m-%d})"
    return t
