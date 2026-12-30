# AllReserving

Proposer une librairie permettant de faire du provisionnement en appliquant plusieurs familles de méthodes (déterministe, stochastique, Machine Learning).

Chaque méthode est une fonction appelable sur un triangle de développement.

* `provisionnement/` : la bibliothèque, sa [documentation](provisionnement/README.md) et un script d'exemple
* `provisionnement_notebook.ipynb` : notebook d'analyse complet

## Données

* `BD Reglements.xlsx` : base des règlements (environ 40 000 paiements, branches Automobile et Dommages aux biens), lue par le notebook et l'exemple
* `resultats_provisionnement.xlsx` : résultats de toutes les méthodes au 31/12/2018, produits par `provisionnement/exemple.py`

## Installation

```bash
pip install -r provisionnement/requirements.txt
```
