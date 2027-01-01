# Audit complet AllReserving

1er janvier 2027 · Dimitri MEKONTSO TEDJEUGUIM

> La PR 2 a été fusionnée le 1er janvier 2027, après cet audit. Le rapport décrit l’état du projet avant cette fusion. Le volet confidentialité de l’audit n’est pas repris dans cette version.

## Verdict

**Les calculs sont justes, mais les réserves publiées ne doivent pas être utilisées seules.** Les formules sont bien programmées et chaque chiffre contrôlé se retrouve. En revanche, appliquée aux arrêtés passés de cette base, la méthode Chain Ladder a presque toujours donné une réserve trop basse.

| Volet | Verdict | Raison principale |
| --- | --- | --- |
| Calculs | Fiables | Réserves, erreur de Mack et valeurs publiées retrouvées par un calcul séparé |
| Méthodes | À ne pas utiliser seules | De 2011 à 2016, les paiements constatés ont dépassé la réserve à chaque arrêté, dans les deux branches |
| Code | Prêt sous réserves | Certains filtres donnent un résultat absurde sans alerte |
| Données | Utilisables par branche, pas par produit | Les libellés de produit changent en 2017 et 2018 |

À faire d’abord : présenter la réserve avec son rétrotest et une fourchette, bloquer les résultats absurdes, puis fusionner la PR 2 et mettre le Mac à jour.

Version auditée : branche de la [PR 2](https://github.com/Mathavie/AllReserving/pull/2), commit ef0a336, non fusionnée au 1er janvier 2027. Aucun fichier du projet n’a été modifié. Les montants sont en millions (M), dans la monnaie de la base.

## Constats

Un constat bloquant, sept importants, neuf mineurs. Le constat 8, important, relève du volet confidentialité et n’est pas repris ici.

| N° | Gravité | Constat et preuve | Correction proposée |
| --- | --- | --- | --- |
| 1 | Bloquant | **Réserves trop basses dans le passé.** Auto fin 2014 : réserve de 508 M, déjà 1 451 M payés au 31/07/2019. Dommages aux biens (DAB) fin 2014 : 213 M contre 2 343 M | Ajouter une fonction de rétrotest, l’afficher à côté de la réserve, et donner une fourchette fondée sur les années récentes |
| 2 | Important | **Incertitude sous-estimée.** En Auto, les paiements ont dépassé le quantile 99,5 % du bootstrap pour 4 arrêtés sur 7. Les deux tests de Mack échouent dans les deux branches | Signaler l’échec des tests dans le résultat. Ne pas présenter le quantile 99,5 % comme prudent |
| 3 | Important | **Libellés de produit instables.** « Automobile » s’arrête en 2016, « Automobile T.P.C. » n’apparaît presque qu’à partir de 2018 | Établir une table de regroupement des produits avant tout calcul par produit |
| 4 | Important | **Résultats absurdes sans alerte.** Produit « Automobile T.P.C. » : réserve de 157 295 M pour 451 M payés. Garantie « Défense et recours » : -3 176 M. Loss Ratio DAB : -71 M, publié dans le classeur | Avertir si la réserve est négative, si elle dépasse plusieurs fois le payé, ou si un facteur repose sur trop peu de paiements |
| 5 | Important | **Triangle ou paramètre invalide accepté.** Sur Taylor-Ashe, triangle incrémental passé par erreur : -4,8 M au lieu de 18,7 M. Facteur de queue de -1 : -87 M. Triangle vide : 0 | Renforcer `verifier_triangle` et contrôler la queue (`base.py`, `deterministes.py`) |
| 6 | Important | **Modèles d’apprentissage dépendants du tirage.** Réseau de neurones Auto : de 2 762 à 6 032 M selon la graine. Modèle par sinistre : de 3 263 à 3 915 M | Publier la moyenne et l’étendue sur plusieurs graines, ou retirer ces lignes du comparatif |
| 7 | Important | **Versions dispersées.** La PR 2 n’est pas fusionnée. Le Mac a encore le code d’origine, avec les sept défauts déjà corrigés ailleurs | Fusionner la PR 2, puis mettre le Mac à jour |
| 9 | Mineur | README, Merz-Wüthrich : l’écart avec R ne vient pas du dernier sigma². Il vient de la forme produit ; la forme linéaire redonne 1 778 968 | Corriger la phrase |
| 10 | Mineur | README : gradient boosting avec la seule ancienneté = Chain Ladder. Faux par défaut (18,21 M contre 18,68 M), vrai sans régularisation et avec une feuille minimale de 1 | Préciser la condition |
| 11 | Mineur | `clark(age_troncature)` n’enlève pas la demi-période : 29,14 M au lieu de 28,93 M sur Taylor-Ashe, soit 0,7 % de trop | Lire la courbe à l’âge moyen |
| 12 | Mineur | Queue en puissance inverse : 1,157, 1,292 ou 1,318 selon un horizon de 10, 100 ou 1 000 périodes | Documenter l’horizon |
| 13 | Mineur | Clark LDF (Auto) n’a pas convergé, sans avertissement | Afficher l’état de convergence |
| 14 | Mineur | 993 lignes ont une garantie aux accents mal encodés. Le filtre exact les écarte sans message | Réparer l’encodage au chargement |
| 15 | Mineur | `debut` antérieur à 2005 accepté, alors que les paiements d’avant 2005 manquent | Avertir |
| 16 | Mineur | Sept méthodes n’ont aucun test, et rien ne lance les tests automatiquement | Voir la partie Code |
| 17 | Mineur | Jupyter et jinja2 absents de `requirements.txt`, versions non figées, pas de licence, monnaie non indiquée dans les résultats | Compléter |

## Calculs

Aucune erreur de calcul dans les résultats publiés au 31/12/2018. Les réserves ont été refaites depuis le fichier Excel, sans utiliser la bibliothèque.

| Contrôle | Attendu ou recalculé | Bibliothèque |
| --- | --- | --- |
| Chain Ladder Auto | 3 501,8 M | 3 501,8 M |
| Erreur de Mack Auto | 608,4 M | 608,4 M |
| Chain Ladder DAB | 643,0 M | 643,0 M |
| Bornhuetter-Ferguson Auto | 2 641,0 M | 2 641,0 M |
| Cape Cod Auto | 2 857,4 M | 2 857,4 M |
| GLM Gamma Auto (statsmodels) | 3 271,5 M | 3 271,5 M |
| De Vylder Auto (autre optimiseur) | 3 708,1 M | 3 708,1 M |
| Exemple publié de Mack (1994), réserve et erreur | 52 135 et 26 909 | 52 135 et 26 909 |
| Taylor-Ashe, réserve et erreur de Mack | 18 680 856 et 2 447 095 | identiques |

- Le classeur de résultats de la PR 2 est reproduit à l’identique par `exemple.py`.
- Le triangle Auto et le triangle DAB correspondent à la base, cellule par cellule.
- Le tableau du README sur les arrêtés mensuels de 2010 à 2018 est exact.
- Le bootstrap est stable : le quantile 99,5 % Auto varie de 5 346 à 5 395 M selon la graine.

## Méthodes

**Chain Ladder a sous-estimé les réserves de cette base, et presque toutes les autres méthodes aussi.** Le test reprend chaque arrêté passé avec les seules données connues à cette date, puis regarde ce qui a été payé ensuite.

**De 2011 à 2016, les paiements ont dépassé la réserve à chaque arrêté** (montants en M)

| Arrêté au 31/12 | Auto : réserve Chain Ladder | Auto : payé ensuite, jusqu’au 31/07/2019 | DAB : réserve Chain Ladder | DAB : payé ensuite, jusqu’au 31/07/2019 |
| --- | --- | --- | --- | --- |
| 2011 | 413 | 1 024 | 138 | 1 228 |
| 2012 | 538 | 1 099 | 131 | 1 583 |
| 2013 | 824 | 1 053 | 242 | 1 154 |
| 2014 | 508 | 1 451 | 213 | 2 343 |
| 2015 | 949 | 1 721 | 546 | 1 749 |
| 2016 | 1 188 | 2 259 | 1 384 | 1 609 |
| 2017 | 2 453 | 2 115 | 1 146 | 752 |

Pour 2017, 19 mois de paiements seulement sont connus : la comparaison n’est pas terminée. Source : BD Reglements.xlsx, survenances depuis 2005.

Les paiements constatés sont un minimum, car ils ne sont pas terminés. Les arrêtés se recoupent : ce ne sont pas sept preuves indépendantes. En DAB, un seul sinistre pèse 1 066 M après 2014, mais l’écart subsiste sans lui.

**Le signal continue en 2019.** En Auto, 1 796 M ont été payés de janvier à juillet sur les survenances 2005 à 2018. Chain Ladder en attendait 1 812 M sur l’année entière. Refait au 31/07/2019, le calcul porte la réserve Auto de fin 2018 de 3 502 à 4 147 M. En DAB, elle passe de 643 à 581 M.

### Hypothèses de Chain Ladder et de Mack

| Hypothèse | Test | Auto | DAB | Conclusion |
| --- | --- | --- | --- | --- |
| Facteurs successifs non corrélés | T entre -0,08 et 0,08 | 0,36 | 0,15 | Non respectée en Auto. Limite en DAB, car ce seuil de Mack est sévère (intervalle à 50 %) |
| Pas d’effet d’année calendaire | Z entre 23,8 et 34,8 en Auto, 22,2 et 33,0 en DAB | 21 | 20 | Non respectée |
| Même facteur pour toutes les survenances | Premier facteur, 2005 à 2007 puis 2014 à 2017 | 1,6 à 1,9, puis 2,2 à 3,0 | 1,1 à 9,1, puis 1,9 à 16,7 | Douteuse en Auto, non tenable en DAB |
| Pas de paiement au-delà de 13 ans | Survenances 2001 à 2004, ancienneté de 14 ans et plus | 4 M sur 702 M | 0 M | Acceptable |

En Auto, le premier facteur monte avec le temps. La moyenne sur toutes les années retarde donc sur la situation récente, ce qui va dans le sens d’une réserve trop basse.

### Quelle méthode s’est le moins trompée

L’écart est mesuré sur sept arrêtés, par rapport à l’ultime Chain Ladder de fin 2018. Un signe moins indique une sous-estimation.

| Méthode | Écart total Auto | Erreur moyenne Auto | Écart total DAB | Erreur moyenne DAB |
| --- | --- | --- | --- | --- |
| Taux d’écoulement sur 5 ans | -40 % | 731 M | -29 % | 1 400 M |
| Chain Ladder, 3 dernières années | -22 % | 818 M | +30 % | 2 069 M |
| Chain Ladder | -46 % | 837 M | -68 % | 1 141 M |
| Séparation de Taylor | -46 % | 844 M | -50 % | 843 M |
| Gradient boosting sur triangle | -50 % | 908 M | -42 % | 751 M |
| Taux d’écoulement avec BF | -51 % | 936 M | -43 % | 881 M |
| Bornhuetter-Ferguson | -55 % | 996 M | -58 % | 978 M |

Les 20 calculs ont été testés, et ce tableau garde les plus utiles. Le modèle log-normal a la plus petite erreur moyenne en Auto (554 M), mais il est inutilisable : erreur type de 134 %, et réserve près de dix fois trop élevée pour l’arrêté DAB de 2016.

**Repère pour l’Auto fin 2018 :** les variantes fondées sur les années récentes donnent 3 903 M (taux sur 5 ans), 4 579 M (facteurs sur 5 ans) et 5 303 M (facteurs sur 3 ans). Elles sont toutes au-dessus des 3 502 M publiés. Le choix final reste un jugement d’actuaire.

### Les choix de Dimitri

- **Taux d’écoulement sur 5 ans :** défendable au 31/12. C’est la plus petite erreur moyenne en Auto hors log-normal. En DAB, elle peut déraper : 4 729 M fin 2016 pour environ 2 063 M attendus.
- **Un seul montant, année en cours comprise :** bien appliqué et documenté. En cours d’année, ce montant n’est pas une provision pour sinistres à payer. Il est aussi instable : 8 743 M fin mars 2018, 5 330 M fin juin, 3 502 M fin décembre.
- **Fins de mois uniquement :** sans inconvénient repéré.
- **Pas de primes :** c’est la principale limite. L’exposition de Bornhuetter-Ferguson, Cape Cod et Loss Ratio vient du même triangle, donc ces méthodes n’apportent pas d’information indépendante. En DAB 2018, elle repose sur 10 sinistres.

## Code

Les trois défauts signalés le 30 décembre sont corrigés dans la branche principale et dans la PR 2, et les 199 tests de la PR 2 passent.

| Défaut signalé | État vérifié |
| --- | --- |
| Primes mal alignées donnant une réserve de 0 | Corrigé : une erreur nomme les années sans valeur |
| Montants ou dates illisibles perdus | Corrigé : lignes comptées, erreur au-delà de 1 % du fichier |
| Aucun test | Corrigé : 199 tests, réussis en 12 secondes |

`exemple.py` et le notebook s’exécutent entièrement. Dans un environnement neuf, le notebook demande d’installer Jupyter et jinja2 en plus.

Il manque des tests pour `london_chain`, `moindres_carres_de_vylder`, `glm_gamma`, `modele_lognormal`, `facteur_queue` et les trois modèles d’apprentissage sur triangle. Les plus utiles à ajouter :

1. Un triangle incrémental, vide ou troué est refusé.
2. Une réserve négative ou démesurée déclenche un avertissement.
3. Les valeurs recalculées ici pour GLM Gamma et De Vylder sont retrouvées.
4. La queue et la troncature de Clark redonnent un exemple publié.

## Données

**La base est propre au niveau des branches.** Elle compte 39 958 lignes et 23 602 sinistres, sans montant ni date illisible. Les copies du Mac et du dépôt contiennent les mêmes données.

| Point contrôlé | Résultat | Effet |
| --- | --- | --- |
| Lignes strictement identiques | 320 lignes, 541 M | Les retirer baisse la réserve de 19 M en Auto et de 4 M en DAB |
| Montants négatifs | 4 489 lignes, -6 844 M, dont 3 261 annulent exactement un paiement du même sinistre | Cohérent avec des annulations |
| Sinistres au total négatif | 533 sinistres, -285 M | À expliquer : recours ou erreurs de saisie |
| Déclaration avant survenance | 409 lignes | N’affecte que le modèle par sinistre |
| Poids des gros sinistres en DAB | 10 sinistres font 52 % du payé, un seul en fait 15 % | Les moyennes DAB sont peu fiables |
| Rythme des paiements Auto | 1 748 lignes en 2016, 3 384 en 2017, 4 129 en 2018 | Rupture à expliquer : croissance, rattrapage ou changement de système |

## Non vérifié

- Windows, macOS et les versions anciennes des bibliothèques : tout a tourné sous Linux avec des versions récentes.
- Le rapprochement de la base avec une comptabilité ou un état de l’assureur.
- La cause de la hausse des paiements depuis 2017, qui demande une connaissance du portefeuille.
- London Chain et la séparation de Taylor n’ont pas été recalculées séparément ici. La séparation a été comparée à sa source pour la note technique.
- L’effet de chaque correction proposée sur les réserves.

## Sources

- [Mack (1994)](https://www.mnb.hu/letoltes/szkonz031mack.pdf) : hypothèses, tests T et Z, exemple chiffré.
- [Directive Solvabilité II, article 83](https://www.legislation.gov.uk/eudr/2009/138/article/83/data.xht) : comparer régulièrement les estimations à l’expérience et ajuster la méthode si l’écart est systématique.
- Audit du code du 30 décembre (document non publié) : constats de départ.
- Les écarts 9, 11 et 12 ont été relevés en préparant la note technique, puis recalculés ici.
