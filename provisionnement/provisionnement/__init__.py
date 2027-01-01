"""Bibliothèque de provisionnement (IARD) : chaque méthode est une fonction."""
from .base import Resultat, cumuler, decumuler, comparer_methodes
from .donnees import charger_reglements, construire_triangle, filtrer_reglements, triangle_taylor_ashe
from .deterministes import (facteurs_developpement, facteur_queue, chain_ladder, loss_ratio,
                            bornhuetter_ferguson, benktander, cape_cod, taux_ecoulement, london_chain,
                            moindres_carres_de_vylder, methode_separation, cout_moyen)
from .stochastiques import (mack, merz_wuthrich, bootstrap_odp, glm, glm_poisson_surdisperse,
                            glm_gamma, modele_lognormal, clark)
from .machine_learning import ml_triangle, gradient_boosting, foret_aleatoire, reseau_neurones, ml_individuel
from .controle import retrotest
