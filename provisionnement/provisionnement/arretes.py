"""Provisions à une date d'arrêté quelconque (toute fin de mois).

Pour un arrêté au 30/06/N, on compare des survenances observées au même âge : 6, 18, 30... mois.
Reste une difficulté : le facteur de 6 à 18 mois des années passées contient les sinistres
survenus de juillet à décembre. Appliqué à l'année N, il provisionnerait des sinistres qui
n'ont pas encore eu lieu. Le calcul est donc fait en deux volets :

1. les années complètes (jusqu'à N-1), avec tous leurs sinistres, à partir de 18 mois ;
2. l'année en cours N, avec un triangle limité aux sinistres survenus de janvier à juin de
   chaque année.

La réserve totale couvre ainsi tous les sinistres survenus à la date d'arrêté, et eux seuls.
"""
from __future__ import annotations

import inspect
import warnings
from typing import Callable, Optional, Union

import numpy as np
import pandas as pd

from .base import Resultat, _serie
from .deterministes import chain_ladder
from .donnees import Filtre, _mois_par_periode, _triangle, verifier_date_arrete


def assembler(anciennes: Resultat, en_cours: Resultat, triangle: pd.DataFrame) -> Resultat:
    """Réunit le volet des périodes complètes et la dernière ligne du volet de la période en cours.

    L'erreur standard totale suppose les deux volets indépendants. Elle est un peu sous-estimée,
    car ils partagent une partie des données. Les simulations sont réunies de la même façon.
    """
    derniere = triangle.index[-1]
    passees = list(triangle.index[:-1])

    def joindre(a, b, total=None):
        s = pd.concat([a.loc[passees], b.loc[[derniere]]])
        if total is not None:
            s.loc["Total"] = total
        return s.rename(a.name)

    def joindre_erreurs(a, b):
        # le total des périodes complètes ne doit pas contenir la période en cours
        tot = a["Total"] if derniere not in a.index else np.nan
        return joindre(a, b, float(np.hypot(tot, b.loc[derniere])))

    complet = None
    if anciennes.triangle_complete is not None and en_cours.triangle_complete is not None:
        complet = triangle.copy()
        haut = anciennes.triangle_complete.loc[passees]
        complet.loc[passees, haut.columns] = haut
        complet.loc[derniere] = en_cours.triangle_complete.loc[derniere].to_numpy()
    erreur = None
    if anciennes.erreur_std is not None and en_cours.erreur_std is not None:
        erreur = joindre_erreurs(anciennes.erreur_std, en_cours.erreur_std)
    sims = None
    if anciennes.simulations is not None and en_cours.simulations is not None:
        sims = np.column_stack([anciennes.simulations, en_cours.simulations[:, -1]])
        if erreur is not None:
            erreur["Total"] = sims.sum(axis=1).std(ddof=1)

    details = dict(anciennes.details)
    for cle, v in anciennes.details.items():
        w = en_cours.details.get(cle)
        if isinstance(v, pd.Series) and isinstance(w, pd.Series) and derniere in w.index and set(passees) <= set(v.index):
            details[cle] = joindre_erreurs(v, w) if "Total" in v.index else joindre(v, w)
    details["periodes_completes"], details["periode_en_cours"] = anciennes, en_cours
    return Resultat(
        methode=anciennes.methode,
        triangle=triangle,
        payes=joindre(anciennes.payes, en_cours.payes),
        ultimes=joindre(anciennes.ultimes, en_cours.ultimes),
        reserves=joindre(anciennes.reserves, en_cours.reserves),
        triangle_complete=complet,
        erreur_std=erreur,
        simulations=sims,
        details=details,
    )


def provisionner(
    df: pd.DataFrame,
    methode: Callable[..., Resultat],
    branche: Filtre = None,
    produit: Filtre = None,
    garantie: Filtre = None,
    nature: Filtre = None,
    debut: Optional[int] = 2005,
    date_arrete: Optional[str] = "2018-12-31",
    periode: str = "annee",
    valeur: str = "montant",
    exposition: Union[None, str, pd.Series, dict] = None,
    **options,
) -> Resultat:
    """Applique une méthode sur triangle à une date d'arrêté égale à n'importe quelle fin de mois.

    La réserve couvre les sinistres survenus jusqu'à la date d'arrêté, année en cours comprise,
    et rien au-delà. En fin de période (31/12 pour un triangle annuel), le résultat est
    exactement celui de `methode(construire_triangle(...))`.

    methode : fonction de la bibliothèque, par exemple pv.mack ou pv.bornhuetter_ferguson.
        `ml_individuel` s'appelle directement, car il ne part pas d'un triangle.
    branche, produit, garantie, nature, debut, periode, valeur : voir `construire_triangle`.
    exposition : deuxième argument des méthodes qui en demandent un.
        "nombre"           : nombre ultime de sinistres survenus à date (Chain Ladder) ;
        "triangle_nombres" : triangle des nombres, pour cout_moyen et methode_separation ;
        Series ou dict     : primes (ou autre exposition) de chaque période d'origine ENTIÈRE. Pour
            la période en cours, donner la prime de la période entière : elle est prise au
            prorata des mois écoulés (6/12 au 30/06), ce qui suppose un risque régulier.
    options : autres arguments de la méthode (sp_a_priori=..., n_sim=..., queue=...).

    Pour un arrêté en cours de période, `details["periodes_completes"]` et
    `details["periode_en_cours"]` donnent le résultat des deux volets ; les autres détails
    (facteurs, cadence...) sont ceux des périodes complètes.
    """
    if getattr(methode, "__name__", "") == "ml_individuel":
        raise ValueError("Appelle directement ml_individuel(df, ..., date_arrete=...).")
    arrete, ecoules = verifier_date_arrete(df, date_arrete, periode)
    longueur = _mois_par_periode(periode)
    part = ecoules / longueur
    parametres = inspect.signature(methode).parameters

    def triangle(quoi, comparables):
        return _triangle(df, branche, produit, garantie, nature, debut, arrete, periode, quoi, True, ecoules, comparables)

    def calculer(comparables, prorata, reduire, **supplement):
        tri = triangle(valeur, comparables)
        arguments = [reduire(tri)]
        if isinstance(exposition, str):
            if exposition not in ("nombre", "triangle_nombres"):
                raise ValueError("exposition : 'nombre', 'triangle_nombres', ou une valeur par origine.")
            nombres = reduire(triangle("nombre_sinistres", comparables))
            arguments.append(chain_ladder(nombres).ultimes if exposition == "nombre" else nombres)
        elif exposition is not None:
            arguments.append(_serie(exposition, tri.index, "Exposition").loc[arguments[0].index] * prorata)
        return methode(*arguments, **{**options, **supplement})

    if ecoules == longueur:
        return calculer(False, 1.0, lambda t: t)

    entier = triangle(valeur, False)
    if len(entier) < 3:
        raise ValueError("Un arrêté en cours de période demande au moins deux périodes complètes avant elle.")
    if triangle(valeur, True).iloc[-1, 0] == 0:
        warnings.warn(f"Aucun paiement à date sur les sinistres de la période en cours ({entier.index[-1]}, {ecoules} "
                      "mois) : les méthodes multiplicatives (Chain Ladder, Mack...) lui donnent une réserve nulle. "
                      "Préfère bornhuetter_ferguson ou cape_cod.", stacklevel=2)
    # âge moyen des sinistres à la première ancienneté de chaque volet (méthode de Clark)
    ages = [{}, {}]
    if "age_moyen_initial" in parametres and "age_moyen_initial" not in options:
        ages = [{"age_moyen_initial": part + 0.5}, {"age_moyen_initial": part / 2}]
    # tirages différents d'un volet à l'autre
    graine = options.get("graine", getattr(parametres.get("graine"), "default", None))
    if "graine" in parametres and graine is not None:
        ages[1]["graine"] = graine + 1

    anciennes = calculer(False, 1.0, lambda t: t.iloc[:-1, 1:], **ages[0])
    en_cours = calculer(True, part, lambda t: t, **ages[1])
    return assembler(anciennes, en_cours, entier)
