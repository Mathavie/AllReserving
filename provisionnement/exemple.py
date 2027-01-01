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
    # Triangle des nombres de sinistres (premier paiement), utile comme mesure d'exposition
    nb = pv.construire_triangle(df, branche=branche, date_arrete=DATE_ARRETE, valeur="nombre_sinistres")
    print((tri / 1e6).round(0))

    # Sans primes : on prend le nombre ultime de sinistres comme exposition.
    # Le « S/P » devient alors un coût moyen par sinistre. Coût moyen a priori : celui des
    # survenances mûres (toutes sauf les 3 dernières). Remplace-le par ton propre a priori.
    exposition = pv.chain_ladder(nb).ultimes
    ultimes_cl = pv.chain_ladder(tri).ultimes
    cout_moyen_a_priori = ultimes_cl.iloc[:-3].sum() / exposition.iloc[:-3].sum()

    resultats = [
        # --- Déterministes
        pv.chain_ladder(tri),
        pv.chain_ladder(tri, queue="exponentielle"),
        pv.loss_ratio(tri, primes=exposition, sp_a_priori=cout_moyen_a_priori),
        pv.bornhuetter_ferguson(tri, primes=exposition, sp_a_priori=cout_moyen_a_priori),
        pv.benktander(tri, primes=exposition, sp_a_priori=cout_moyen_a_priori),
        pv.cape_cod(tri, primes=exposition),
        pv.london_chain(tri),
        pv.moindres_carres_de_vylder(tri),
        pv.methode_separation(tri, nombres=nb),
        pv.cout_moyen(tri, nb),
        # --- Stochastiques
        pv.mack(tri),
        pv.merz_wuthrich(tri),
        pv.glm_poisson_surdisperse(tri),
        pv.glm_gamma(tri),
        pv.bootstrap_odp(tri, n_sim=10000),
        pv.modele_lognormal(tri),
        pv.clark(tri, forme="weibull"),
        pv.clark(tri, primes=exposition, forme="weibull"),
        # --- Machine learning
        pv.gradient_boosting(tri),
        pv.foret_aleatoire(tri),
        pv.reseau_neurones(tri),
        pv.ml_individuel(df, branche=branche, date_arrete=DATE_ARRETE, modele="gbm"),
        # --- Année en cours : taux d'écoulement moyen des 5 années précédentes
        pv.taux_ecoulement(tri),
        pv.taux_ecoulement(tri, bf=True),
        # --- Chain Ladder sur les 5 dernières années, en moyenne géométrique
        pv.chain_ladder(tri, "geometrique", n_periodes=5),
    ]
    comparaison = pv.comparer_methodes(*resultats)
    affichage = comparaison[["Réserve", "Erreur std"]] / 1e6
    affichage["CV"] = (comparaison["CV"] * 100).map(lambda v: "" if pd.isna(v) else f"{v:.0f} %")
    print("\nRéserves en millions :")
    print(affichage.round(0).to_string())

    alertes = comparaison.loc[comparaison["Alerte"] != "", "Alerte"]
    if len(alertes):
        print("\nAlertes :")
        print("\n".join(f"  {nom} : {texte}" for nom, texte in alertes.items()))

    # Ce que ces méthodes auraient donné aux arrêtés précédents, comparé aux paiements constatés depuis
    retrotest = pd.concat({
        "Chain Ladder": pv.retrotest(df, pv.chain_ladder, DATE_ARRETE, branche=branche),
        "Chain Ladder 5 ans géométrique": pv.retrotest(df, lambda t: pv.chain_ladder(t, "geometrique", n_periodes=5),
                                                       DATE_ARRETE, branche=branche),
        "Taux d'écoulement": pv.retrotest(df, pv.taux_ecoulement, DATE_ARRETE, branche=branche),
    })
    print("\nRétrotest (millions) :")
    print((retrotest[["Réserve", "Payé depuis", "Réserve réestimée", "Écart"]] / 1e6).to_string())

    boot = resultats[14]
    print("\nQuantiles de la réserve totale (bootstrap ODP) :")
    print(boot.quantiles())

    feuilles[f"{branche}_triangle"] = tri
    feuilles[f"{branche}_comparaison"] = comparaison
    feuilles[f"{branche}_par_origine"] = pv.comparer_methodes(*resultats, par_origine=True)
    feuilles[f"{branche}_mack"] = resultats[10].resume()
    feuilles[f"{branche}_retrotest"] = retrotest

with pd.ExcelWriter(SORTIE) as xl:
    for nom, t in feuilles.items():
        t.to_excel(xl, sheet_name=nom[:31])
print(f"\nRésultats enregistrés dans {os.path.abspath(SORTIE)}")
