"""Exemple d'utilisation de la bibliothèque `provisionnement` sur BD Reglements.xlsx.

Lancer depuis le dossier AllReserving :
    python provisionnement/exemple.py
Les résultats sont affichés et enregistrés dans resultats_provisionnement.xlsx.
"""
import os
import sys

import pandas as pd

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import provisionnement as pv  # noqa: E402

pd.set_option("display.width", 200)
pd.set_option("display.float_format", "{:,.0f}".format)

FICHIER = os.path.join(ICI, "..", "BD Reglements.xlsx")
DATE_ARRETE = "2018-12-31"   # n'importe quelle fin de mois
SORTIE = os.path.join(ICI, "..", "resultats_provisionnement.xlsx")

# 1. Données
df = pv.charger_reglements(FICHIER)

feuilles = {}
for branche in ["AUTO", "DAB"]:
    print(f"\n==================== Branche {branche} ====================")
    # Triangle des règlements cumulés : survenances à partir de 2005
    tri = pv.construire_triangle(df, branche=branche, debut=2005, date_arrete=DATE_ARRETE)
    print((tri / 1e6).round(0))

    def calculer(methode, **options):
        """Provisions à la date d'arrêté, sur les seuls sinistres déjà survenus."""
        return pv.provisionner(df, methode, branche=branche, debut=2005, date_arrete=DATE_ARRETE, **options)

    # Sans primes : on prend le nombre ultime de sinistres comme exposition.
    # Le « S/P » devient alors un coût moyen par sinistre. Coût moyen a priori : celui des
    # survenances mûres (toutes sauf les 3 dernières). Remplace-le par ton propre a priori.
    exposition = calculer(pv.chain_ladder, valeur="nombre_sinistres").ultimes
    ultimes_cl = calculer(pv.chain_ladder).ultimes
    cout_moyen_a_priori = ultimes_cl.iloc[:-3].sum() / exposition.iloc[:-3].sum()

    resultats = [
        # --- Déterministes
        calculer(pv.chain_ladder),
        calculer(pv.chain_ladder, queue="exponentielle"),
        calculer(pv.loss_ratio, exposition="nombre", sp_a_priori=cout_moyen_a_priori),
        calculer(pv.bornhuetter_ferguson, exposition="nombre", sp_a_priori=cout_moyen_a_priori),
        calculer(pv.benktander, exposition="nombre", sp_a_priori=cout_moyen_a_priori),
        calculer(pv.cape_cod, exposition="nombre"),
        calculer(pv.london_chain),
        calculer(pv.moindres_carres_de_vylder),
        calculer(pv.methode_separation, exposition="triangle_nombres"),
        calculer(pv.cout_moyen, exposition="triangle_nombres"),
        # --- Stochastiques
        calculer(pv.mack),
        calculer(pv.merz_wuthrich),
        calculer(pv.glm_poisson_surdisperse),
        calculer(pv.glm_gamma),
        calculer(pv.bootstrap_odp, n_sim=10000),
        calculer(pv.modele_lognormal),
        calculer(pv.clark, forme="weibull"),
        calculer(pv.clark, exposition="nombre", forme="weibull"),
        # --- Machine learning
        calculer(pv.gradient_boosting),
        calculer(pv.foret_aleatoire),
        calculer(pv.reseau_neurones),
        pv.ml_individuel(df, branche=branche, date_arrete=DATE_ARRETE, modele="gbm"),
    ]
    comparaison = pv.comparer_methodes(*resultats)
    affichage = comparaison[["Réserve", "Erreur std"]] / 1e6
    affichage["CV"] = (comparaison["CV"] * 100).map(lambda v: "" if pd.isna(v) else f"{v:.0f} %")
    print("\nRéserves en millions :")
    print(affichage.round(0).to_string())

    boot = resultats[14]
    print("\nQuantiles de la réserve totale (bootstrap ODP) :")
    print(boot.quantiles())

    feuilles[f"{branche}_triangle"] = tri
    feuilles[f"{branche}_comparaison"] = comparaison
    feuilles[f"{branche}_par_origine"] = pv.comparer_methodes(*resultats, par_origine=True)
    feuilles[f"{branche}_mack"] = resultats[10].resume()

with pd.ExcelWriter(SORTIE) as xl:
    for nom, t in feuilles.items():
        t.to_excel(xl, sheet_name=nom[:31])
print(f"\nRésultats enregistrés dans {os.path.abspath(SORTIE)}")
