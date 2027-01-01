# Bibliothèque `provisionnement`

Chaque méthode de provisionnement est **une fonction** : on lui passe un triangle et elle renvoie un objet `Resultat`.

## Installation

```bash
cd AllReserving
pip install -r provisionnement/requirements.txt
python provisionnement/exemple.py      # lance toutes les méthodes sur les 2 branches
```

## Utilisation en 5 lignes

```python
import sys; sys.path.insert(0, "provisionnement")
import provisionnement as pv

df  = pv.charger_reglements("BD Reglements.xlsx")
tri = pv.construire_triangle(df, branche="AUTO")      # ou "DAB"
res = pv.mack(tri)

res.resume()        # Payé, Ultime, Réserve, Erreur std, CV par année de survenance + Total
res.total           # réserve totale
res.details         # facteurs, sigma², etc.
```

## Données et triangles

| Fonction | Rôle |
|---|---|
| `charger_reglements(chemin)` | Lit l'Excel ou le CSV, convertit dates et montants, ajoute `branche_code` (AUTO / DAB / INCONNU) et `delai_declaration`. Les lignes illisibles sont comptées et écartées, avec une erreur au-delà de 1 % (`seuil_rejet`) |
| `construire_triangle(df, branche, produit, garantie, nature, debut=2005, date_arrete="2018-12-31", periode="annee", valeur="montant", cumule=True)` | Triangle de développement. `periode` = `annee`, `semestre` ou `trimestre`. `valeur` = `montant`, `nombre_sinistres` ou `nombre_reglements` |
| `cumuler(tri)` / `decumuler(tri)` | Passage incrémental et cumulé |
| `triangle_taylor_ashe()` | Triangle de référence (Mack 1993), utile pour vérifier |
| `comparer_methodes(*resultats, par_origine=False)` | Tableau comparatif des méthodes |

Par défaut, on prend les survenances de 2005 à 2018, arrêtées au 31/12/2018. Les paiements ne sont observés que depuis 2005, et 2019 n'est connu que jusqu'au 28 août.

**Filtres :** `produit="Automobile"` ne prend que ce libellé exact. Si le libellé n'existe pas tel quel, il est cherché comme morceau de libellé, avec un avertissement qui liste les libellés retenus. `"*Automobile*"` prend tous les libellés qui contiennent le mot.

**Date d'arrêté :** toute fin de mois est acceptée, les autres dates sont refusées. Pour chaque survenance, seuls les paiements versés jusqu'à cette date comptent, et les anciennetés sont calées sur elle : 6, 18, 30... mois pour un arrêté au 30/06.

**Ce que couvre la réserve en cours d'année :** l'année en cours est projetée jusqu'à son ultime sur douze mois. La réserve est donc un montant unique, qui réunit :

* le reste à payer des sinistres survenus à la date d'arrêté ;
* le coût des sinistres attendus d'ici le 31/12, pas encore survenus.

Elle est plus élevée qu'une provision pour sinistres à payer, qui ne porte que sur les sinistres survenus. Au 31/12, les deux coïncident. Les primes ou expositions à fournir sont celles de l'année entière. En début d'année, l'année en cours a peu de paiements : Chain Ladder y est très instable. Bornhuetter-Ferguson est préférable, à condition d'utiliser des primes ou une exposition fixée à l'avance : le nombre ultime de sinistres tiré du triangle est aussi instable que Chain Ladder.

**Année en cours par les taux d'écoulement :** le taux d'écoulement d'une année est son cumul payé à la même ancienneté, divisé par son ultime. `taux_ecoulement(tri)` divise le payé de l'année en cours par la moyenne des taux des 5 années précédentes. `taux_ecoulement(tri, bf=True)` calcule plutôt payé + ultime attendu × (1 - taux moyen), l'ultime attendu étant la moyenne des 5 ultimes précédents. Ces deux calculs n'ont pas besoin de primes.

Sur les arrêtés mensuels de 2010 à 2018 de la base Auto, l'erreur médiane sur l'ultime de l'année en cours est :

| Mois d'arrêté | Chain Ladder | Taux d'écoulement | Taux d'écoulement + BF |
|---|---|---|---|
| janvier à mars | 83 % | 90 % | 33 % |
| avril à juin | 59 % | 70 % | 33 % |
| juillet à septembre | 36 % | 36 % | 28 % |
| octobre à décembre | 27 % | 27 % | 27 % |

L'ultime de référence est celui de Chain Ladder au 31/07/2019, encore incertain pour les survenances récentes. Diviser par le taux ne stabilise donc pas le début d'année. La version BF le fait, mais elle suit mal une hausse : pour 2018, elle donne 1 823 M au 30/06 contre 3 839 M de référence. `ultime_a_priori` permet de fournir un meilleur ultime attendu. En DAB, les années sont trop irrégulières pour qu'une de ces méthodes soit fiable en cours d'année.

**Autres branches :** `charger_reglements(chemin, correspondance_branches={"Transport": "TRANSPORT"})` donne un code aux libellés non reconnus.

## Méthodes déterministes (`deterministes.py`)

| Fonction | Méthode |
|---|---|
| `chain_ladder(tri, methode_facteurs="ponderee", n_periodes=None, queue=None)` | Chain Ladder. Facteurs : `ponderee`, `simple`, `geometrique` ou `regression`. Queue : nombre, `exponentielle` ou `puissance_inverse` |
| `facteurs_developpement(tri, ...)`, `facteur_queue(facteurs, ...)` | Facteurs de développement et facteur de queue |
| `loss_ratio(tri, primes, sp_a_priori)` | S/P a priori |
| `bornhuetter_ferguson(tri, primes, sp_a_priori)` | Bornhuetter-Ferguson |
| `benktander(tri, primes, sp_a_priori, iterations=2)` | Benktander-Hovinen (BF itéré) |
| `cape_cod(tri, primes, decroissance=1.0)` | Cape Cod (Stanard-Bühlmann), avec une version généralisée si `decroissance` < 1 |
| `taux_ecoulement(tri, n_origines=5, bf=False, ultime_a_priori=None)` | Année en cours : payé / taux d'écoulement moyen des 5 années précédentes, ou Bornhuetter-Ferguson avec `bf=True`. Années précédentes : Chain Ladder |
| `london_chain(tri)` | London Chain (Benjamin-Eagles) |
| `moindres_carres_de_vylder(tri)` | Moindres carrés de De Vylder |
| `methode_separation(tri, nombres=None, inflation_future=None)` | Séparation arithmétique de Taylor (inflation calendaire) |
| `cout_moyen(tri_montants, tri_nombres)` | Fréquence × coût moyen |

**Sans primes :** il suffit de passer une exposition à la place, par exemple le nombre ultime de sinistres (`pv.chain_ladder(tri_nombres).ultimes`). Le « S/P » devient alors un coût moyen par sinistre. L'index doit être celui du triangle : une origine sans valeur provoque une erreur.

## Méthodes stochastiques (`stochastiques.py`)

| Fonction | Méthode |
|---|---|
| `mack(tri)` | Mack (1993) : MSEP par origine et totale, risque de processus et risque d'estimation |
| `merz_wuthrich(tri)` | Incertitude à un an du boni/mali (CDR), pour Solvabilité II |
| `glm(tri, famille="poisson" ou "gamma")` | GLM à lien log sur les incréments, avec erreur de prédiction analytique |
| `glm_poisson_surdisperse(tri)`, `glm_gamma(tri)` | Raccourcis |
| `bootstrap_odp(tri, n_sim=10000, processus="gamma")` | Bootstrap d'England & Verrall. `res.quantiles()` donne les VaR 75 %, 90 % et 99,5 % |
| `modele_lognormal(tri)` | Modèle log-normal de Kremer |
| `clark(tri, primes=None, forme="loglogistique" ou "weibull")` | Clark (2003) : LDF, ou Cape Cod si on fournit des primes |

## Machine learning (`machine_learning.py`)

| Fonction | Méthode |
|---|---|
| `gradient_boosting(tri, n_boot=0)` | Gradient boosting sur les taux de développement |
| `foret_aleatoire(tri, n_boot=0)` | Forêt aléatoire |
| `reseau_neurones(tri, n_boot=0)` | Réseau de neurones (MLP) |
| `ml_triangle(tri, modele, variables, borner=True, n_boot=0)` | Version générique, qui accepte aussi n'importe quel estimateur scikit-learn |
| `ml_individuel(df, branche, modele="gbm")` | Sinistre par sinistre : un modèle par horizon prédit les paiements futurs à partir du produit, de la garantie, du délai de déclaration et de l'historique de paiements. Les sinistres pas encore payés (tardifs) sont ajoutés de façon agrégée |

`n_boot > 0` rééchantillonne les observations pour mesurer l'incertitude d'estimation des modèles ML.

## Tests automatiques

```bash
pip install pytest
python -m pytest provisionnement/tests
```

## Vérifications faites

Sur le triangle de Taylor-Ashe :
* Chain Ladder = 18 680 856 (valeur publiée)
* Mack, erreur std = 2 447 095 (valeur publiée)
* GLM ODP, erreur = 2 945 646 (publié : environ 2 946 000)
* Merz-Wüthrich = 1 779 242 (environ 1 778 968 dans le package R ChainLadder ; le petit écart vient de l'extrapolation du dernier sigma²)
* Gradient boosting avec la seule ancienneté = Chain Ladder

## Limites à connaître

* Le fichier ne contient pas de primes : BF, Cape Cod et Loss Ratio utilisent une exposition de remplacement.
* Le fichier ne contient pas de charges dossier/dossier : Munich Chain Ladder et les méthodes sur les sinistres déclarés ne sont pas applicables.
* Le modèle log-normal est instable ici, car la queue est faite de petits incréments, parfois négatifs, qui sont exclus du modèle.
* Les modèles ML sur triangle n'ont que 91 observations par branche. Ils servent de point de comparaison, pas de référence.
