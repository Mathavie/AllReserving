# AllReserving

Proposer une librairie permettant de faire du provisionnement en appliquant plusieurs familles de méthodes (déterministe, stochastique, Machine Learning).

Chaque méthode est une fonction appelable sur un triangle de développement.

* `provisionnement/` : la bibliothèque, sa [documentation](provisionnement/README.md) et un script d'exemple
* `provisionnement_notebook.ipynb` : notebook d'analyse complet

## Données

Le fichier `BD Reglements.xlsx` et les résultats chiffrés ne sont pas versionnés, car ils contiennent des données de sinistres et de polices. Placez le fichier Excel à la racine du dépôt pour lancer le notebook ou l'exemple. Pensez à effacer les sorties du notebook avant chaque commit.

## Installation

```bash
pip install -r provisionnement/requirements.txt
```
