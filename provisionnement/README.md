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
| `construire_triangle(df, branche, produit, garantie, nature, debut=2005, date_arrete="2018-12-31", periode="annee", valeur="montant", cumule=True, survenances_comparables=False)` | Triangle de développement. `periode` = `annee`, `semestre` ou `trimestre`. `valeur` = `montant`, `nombre_sinistres` ou `nombre_reglements` |
| `cumuler(tri)` / `decumuler(tri)` | Passage incrémental et cumulé |
| `triangle_taylor_ashe()` | Triangle de référence (Mack 1993), utile pour vérifier |
| `comparer_methodes(*resultats, par_origine=False)` | Tableau comparatif des méthodes |

Par défaut, on prend les survenances de 2005 à 2018, arrêtées au 31/12/2018. Les paiements ne sont observés que depuis 2005, et 2019 n'est connu que jusqu'au 28 août.

**Filtres :** `produit="Automobile"` ne prend que ce libellé exact. Si le libellé n'existe pas tel quel, il est cherché comme morceau de libellé, avec un avertissement qui liste les libellés retenus. `"*Automobile*"` prend tous les libellés qui contiennent le mot.

**Date d'arrêté :** toute fin de mois est acceptée, les autres dates sont refusées. Voir « Arrêté en cours d'année » ci-dessous.

**Autres branches :** `charger_reglements(chemin, correspondance_branches={"Transport": "TRANSPORT"})` donne un code aux libellés non reconnus.

## Arrêté en cours d'année (`arretes.py`)

```python
pv.provisionner(df, pv.mack, branche="AUTO", date_arrete="2018-06-30").resume()
pv.provisionner(df, pv.bornhuetter_ferguson, branche="AUTO", date_arrete="2018-06-30",
                exposition="nombre", sp_a_priori=1_000_000)
pv.ml_individuel(df, branche="AUTO", date_arrete="2018-06-30")
```

`provisionner(df, methode, branche, produit, garantie, nature, debut, date_arrete, periode, valeur, exposition, **options)` applique n'importe quelle méthode sur triangle :

* Pour chaque survenance, seuls les paiements versés jusqu'à la date d'arrêté comptent. Les anciennetés sont calées sur elle : 6, 18, 30... mois au 30/06.
* **La réserve couvre les sinistres survenus à la date d'arrêté, et eux seuls.** L'année en cours est projetée avec les sinistres survenus pendant les mêmes mois des années passées. Sinon, la réserve au 30/06 contiendrait les sinistres du second semestre, pas encore survenus.
* `exposition` : `"nombre"` (nombre ultime de sinistres survenus à date), `"triangle_nombres"` (pour `cout_moyen` et `methode_separation`), ou des primes par année. Pour l'année en cours, donner la prime de l'année entière : elle est prise au prorata des mois écoulés.
* L'erreur standard totale suppose l'année en cours indépendante des années passées. Mesurée au 31/12, cette simplification la sous-estime de 0 à 12 %.
* Au 31/12, le résultat est exactement celui de `methode(construire_triangle(...))`.

Appeler une méthode directement sur `construire_triangle(..., date_arrete="2018-06-30")` projette l'année en cours entière ; un avertissement le rappelle. En début d'année, l'année en cours a peu de paiements : Chain Ladder y est instable, Bornhuetter-Ferguson et Cape Cod sont préférables.

## Méthodes déterministes (`deterministes.py`)

| Fonction | Méthode |
|---|---|
| `chain_ladder(tri, methode_facteurs="ponderee", n_periodes=None, queue=None)` | Chain Ladder. Facteurs : `ponderee`, `simple`, `geometrique` ou `regression`. Queue : nombre, `exponentielle` ou `puissance_inverse` |
| `facteurs_developpement(tri, ...)`, `facteur_queue(facteurs, ...)` | Facteurs de développement et facteur de queue |
| `loss_ratio(tri, primes, sp_a_priori)` | S/P a priori |
| `bornhuetter_ferguson(tri, primes, sp_a_priori)` | Bornhuetter-Ferguson |
| `benktander(tri, primes, sp_a_priori, iterations=2)` | Benktander-Hovinen (BF itéré) |
| `cape_cod(tri, primes, decroissance=1.0)` | Cape Cod (Stanard-Bühlmann), avec une version généralisée si `decroissance` < 1 |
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
