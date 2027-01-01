# Note technique des méthodes de provisionnement

1er janvier 2027 · Dimitri MEKONTSO TEDJEUGUIM

> La PR 2 a été fusionnée le 1er janvier 2027, après la rédaction de cette note.

## Résumé

L’outil AllReserving calcule une provision par 24 méthodes : 12 déterministes, 8 stochastiques et 4 d’apprentissage statistique. Aucune n’est la meilleure partout : la fiabilité d’un montant se juge à l’accord entre plusieurs méthodes et au respect de leurs hypothèses.

- **Chain Ladder est le point de référence.** Mack, Merz-Wüthrich et le modèle de Poisson sur-dispersé donnent la même provision, et y ajoutent une mesure d’incertitude.
- **Quand peu de paiements sont connus**, Bornhuetter-Ferguson et Cape Cod sont plus stables, à condition de disposer d’une information extérieure fiable.
- **Les modèles d’apprentissage sur triangle** servent de comparaison, pas de référence : un triangle contient trop peu d’observations.

La note décrit le code de la branche `arretes-fin-de-mois` ([PR 2](https://github.com/Mathavie/AllReserving/pull/2), encore ouverte au 1er janvier 2027). Cinq écarts entre le code, sa documentation et les sources sont signalés dans la section « Écarts ».

Chaque fiche suit le même ordre : présentation, objectif, hypothèses, formulation, mise en œuvre, exemple, avantages, limites, sources. Un lecteur non spécialiste peut lire seulement la présentation, l’objectif et les limites.

## Notations et exemple commun

Un **triangle de développement** range les paiements par année de survenance (en ligne) et par ancienneté (en colonne). Les sinistres anciens sont presque entièrement payés, les récents à peine : compléter la partie vide du triangle donne la provision.

| Symbole | Signification |
| --- | --- |
| i = 1, …, n | année de survenance (origine) |
| j = 0, …, J | ancienneté, en années depuis la survenance |
| X(i,j) | paiements de l’origine i pendant l’ancienneté j (incrément) |
| C(i,j) | paiements cumulés de l’origine i jusqu’à l’ancienneté j |
| a(i) | dernière ancienneté observée de l’origine i |
| P(i) | prime, ou exposition de remplacement, de l’origine i |
| f(j) | facteur de développement de j à j+1 |
| F(j) | facteur cumulé de j à l’ultime |
| p(j) = 1/F(j) | cadence : part de l’ultime déjà payée à l’ancienneté j |
| U(i) | charge ultime de l’origine i |
| R(i) = U(i) − C(i,a(i)) | provision de l’origine i ; R est leur somme |

Dans les formules, un chapeau désigne une valeur estimée. Le **MSEP** est l’erreur quadratique moyenne de prédiction ; sa racine est l’**erreur standard**. Le **coefficient de variation** est l’erreur standard divisée par la provision.

Tous les exemples utilisent le même petit triangle, inventé pour cette note. Ce ne sont pas des données réelles. Les montants calculés viennent de l’outil et se refont à la main pour la plupart des méthodes.

| Survenance | C(i,0) | C(i,1) | C(i,2) | C(i,3) | Prime |
| --- | --- | --- | --- | --- | --- |
| 2021 | 1 000 | 1 500 | 1 650 | 1 700 | 2 400 |
| 2022 | 1 100 | 1 700 | 1 850 |  | 2 600 |
| 2023 | 1 200 | 1 750 |  |  | 2 700 |
| 2024 | 1 300 |  |  |  | 3 000 |

Nombres cumulés de sinistres, pour les méthodes qui en ont besoin :

| Survenance | Ancienneté 0 | 1 | 2 | 3 |
| --- | --- | --- | --- | --- |
| 2021 | 100 | 120 | 124 | 125 |
| 2022 | 105 | 128 | 132 |  |
| 2023 | 110 | 132 |  |  |
| 2024 | 120 |  |  |  |

Le S/P a priori des exemples vaut 75 %. Avec seulement dix cellules, ces exemples montrent le calcul, pas la qualité statistique d’une méthode.

## Choix propres à l’outil

Quatre choix s’appliquent à toutes les méthodes. Ils ont été retenus pour ce projet et ne viennent pas d’un article.

### Arrêtés à toute fin de mois

Les anciennetés sont calées sur la date d’arrêté. Au 30 juin, toutes les survenances sont observées à 6, 18, 30 mois, etc. On compare donc toujours des années au même âge. Une date qui n’est pas une fin de mois est refusée.

Le premier âge vaut alors m/12 d’année, où m est le nombre de mois écoulés, et les suivants augmentent d’un an.

### Réserve en un seul montant

L’année en cours est projetée jusqu’à son ultime sur douze mois. Avant le 31 décembre, le montant réunit donc deux choses :

- le reste à payer des sinistres déjà survenus à la date d’arrêté ;
- le coût attendu des sinistres qui surviendront d’ici la fin de l’année.

⚠️ En cours d’année, ce montant dépasse une provision pour sinistres à payer, qui porte seulement sur les sinistres survenus. Les deux coïncident au 31 décembre. Les primes ou expositions fournies doivent être celles de l’année entière.

### Taux d’écoulement moyen sur 5 ans

L’année en cours peut être estimée par la moyenne des taux d’écoulement des cinq années précédentes, lus au même âge. La fiche 7 donne le calcul.

### Bornhuetter-Ferguson sans primes

Faute de primes dans la base, l’ultime attendu de l’année en cours peut être la moyenne des cinq ultimes précédents. La fiche 8 donne le calcul.

Le choix entre ces deux dernières méthodes change beaucoup le résultat. Sur la branche Auto, l’ultime de la survenance 2018 vaut, en millions :

| Arrêté | Chain Ladder | Taux d’écoulement | Variante Bornhuetter-Ferguson |
| --- | --- | --- | --- |
| 30/06/2018 | 3 716 | 4 022 | 1 823 |
| 31/12/2018 | 3 350 | 3 751 | 2 326 |

Vu un an plus tard, par Chain Ladder au 31/07/2019, cet ultime est de 3 839 millions, encore provisoire. La variante Bornhuetter-Ferguson est stable, mais elle suit mal une hausse de l’activité.

## Méthodes déterministes

Une méthode déterministe donne un montant, sans mesure d’incertitude.

### 1. Chain Ladder

**Présentation générale.** Un enfant de 2 ans a en général atteint la moitié de sa taille adulte : connaître sa taille suffit pour estimer celle qu’il aura. Chain Ladder fait de même avec les sinistres. Il mesure de combien les paiements ont grandi d’un âge au suivant dans le passé, puis applique la même croissance aux années récentes. [Mack (1993)](https://econpapers.repec.org/RePEc:cup:astinb:v:23:y:1993:i:02:p:213-225_01) lui a donné un cadre statistique.

**Objectif.** Estimer l’ultime de chaque survenance à partir du seul triangle. C’est la méthode de départ quand l’historique est assez long et régulier.

**Hypothèses.**

```math
\mathbb{E}\left[C_{i,j+1}\mid C_{i,0},\dots,C_{i,j}\right]=f_j\,C_{i,j}
```

- Le facteur de développement est le même pour toutes les survenances. Test : corrélation des facteurs successifs, [Mack (1994)](https://www.mnb.hu/letoltes/szkonz031mack.pdf), annexe G.
- Les survenances sont indépendantes. Test : effet d’année calendaire, même article, annexe H.

**Formulation mathématique.**

```math
\hat f_j=\frac{\sum_{i} C_{i,j+1}}{\sum_{i} C_{i,j}},\qquad \hat F_j=\prod_{k=j}^{J-1}\hat f_k,\qquad \hat U_i=C_{i,a(i)}\,\hat F_{a(i)}
```

Les sommes portent sur les survenances observées aux deux âges. L’ultime est le payé multiplié par tous les facteurs restants.

L’outil propose trois autres moyennes des facteurs individuels : arithmétique (`simple`), géométrique (`geometrique`) et régression sans constante (`regression`) :

```math
\hat f_j^{\,\text{reg}}=\frac{\sum_i C_{i,j}\,C_{i,j+1}}{\sum_i C_{i,j}^2}
```

**Mise en œuvre.** Fonction `chain_ladder(tri)`.

1. Cumuler les paiements par survenance et ancienneté.
2. Calculer un facteur par colonne. `n_periodes` limite le calcul aux survenances récentes et `exclure_extremes` retire le plus petit et le plus grand facteur.
3. Compléter le triangle, puis soustraire le payé.

**Exemple.** f(0) = 4 950 / 3 300 = 1,5000 ; f(1) = 3 500 / 3 200 = 1,0938 ; f(2) = 1 700 / 1 650 = 1,0303. Pour 2024 : 1 300 × 1,6903 = 2 197,4, soit une provision de 897,4. Total : **1 175,6**. Les trois autres moyennes donnent de 1 172,2 à 1 178,8.

**Avantages.** Simple, transparent, sans donnée extérieure.

**Limites.** Un premier paiement anormal est multiplié par le facteur cumulé. Une survenance sans paiement reçoit une provision nulle. Un changement de cadence ou d’inflation fausse la projection.

**Sources.** Mack (1993) ; Mack (1994) ; [Friedland (2010)](https://www.casact.org/library/studynotes/Friedland_estimating.pdf), chapitre 7.

### 2. Facteur de queue

**Présentation générale.** Le triangle s’arrête parfois avant le dernier paiement. Le facteur de queue prolonge la courbe, comme on prolonge à l’œil une descente qui s’aplatit.

**Objectif.** Ajouter le développement postérieur à la dernière ancienneté du triangle. À employer si la branche a des règlements longs.

**Hypothèses.** Les facteurs décroissent vers 1 selon une loi régulière, ce qui se vérifie en traçant ln(f(j) − 1) : les points doivent s’aligner.

```math
\text{exponentielle : }\ \ln(f_j-1)=a+b\,j\qquad\qquad \text{puissance inverse : }\ \ln(f_j-1)=a+b\,\ln(j+1)
```

**Formulation mathématique.** Les coefficients a et b viennent d’une régression sur les facteurs supérieurs à 1. Le facteur de queue multiplie ensuite tous les ultimes :

```math
\hat f_{\text{queue}}=\prod_{j=J}^{J+H-1}\left(1+e^{\hat a+\hat b\,x_j}\right),\qquad x_j=j\ \text{ou}\ \ln(j+1)
```

H est l’horizon d’extrapolation, fixé à 100 périodes. Si b est positif ou nul, l’outil renvoie 1, donc pas de queue.

**Mise en œuvre.** `chain_ladder(tri, queue="exponentielle")`, `queue="puissance_inverse"`, ou un nombre imposé.

1. Tracer les facteurs et vérifier leur décroissance.
2. Comparer les deux courbes.
3. Confronter la queue à l’expérience de la branche avant de la retenir.

**Exemple.** La courbe exponentielle donne 1,0091 et une provision de **1 246,0**. La puissance inverse donne 1,0486 et 1 553,5.

**Avantages.** Évite d’oublier les paiements très tardifs.

**Limites.** Le résultat repose sur l’extrapolation. Avec la puissance inverse, il dépend aussi de l’horizon H : voir l’écart 4.

**Sources.** [Sherman (1984)](https://casact.org/sites/default/files/database/proceed_proceed84_84122.pdf) ; [Boor (2006)](https://www.casact.org/pubs/forum/06wforum/06w348.pdf), section 5.3, pour la décroissance exponentielle.

### 3. S/P a priori

**Présentation générale.** Avant un voyage, on estime son budget d’après le prix moyen d’une journée, sans attendre les premières factures. Ici, l’ultime est la prime multipliée par un rapport sinistres sur primes fixé à l’avance.

**Objectif.** Estimer une survenance trop récente, ou une branche nouvelle, pour laquelle les paiements n’apprennent encore rien.

**Hypothèses.**

```math
\mathbb{E}[U_i]=P_i\,q_i
```

Le S/P attendu q(i) est bien choisi et ne dépend pas du triangle. Il se contrôle en le comparant aux S/P ultimes des années mûres.

**Formulation mathématique.**

```math
\hat U_i=P_i\,q_i,\qquad \hat R_i=P_i\,q_i-C_{i,a(i)}
```

La provision est ce qui reste du budget après les paiements déjà faits.

**Mise en œuvre.** `loss_ratio(tri, primes, sp_a_priori)`.

1. Réunir les primes acquises, ou une exposition de remplacement.
2. Fixer le S/P d’après le tarif, le budget ou les années mûres.
3. Vérifier qu’aucune provision n’est négative.

**Exemple.** Pour 2024 : 3 000 × 75 % − 1 300 = 950. Total : **1 425,0**.

**Avantages.** Très stable, utilisable dès le premier jour.

**Limites.** Ignore complètement les paiements observés. La provision devient négative si le payé dépasse le budget.

**Sources.** Friedland (2010), chapitre 8 ; [documentation MathWorks](https://ch.mathworks.com/help/risk/overview-of-claims-estimation-for-non-life-insurance.html), qui résume la même technique.

### 4. Bornhuetter-Ferguson

**Présentation générale.** À la mi-temps d’un match, on garde les buts déjà marqués et on prévoit la seconde période d’après le niveau habituel des équipes, pas d’après la première. La méthode garde le payé et estime le reste par un budget fixé à l’avance. Elle vient de [Bornhuetter et Ferguson (1972)](https://www.casact.org/sites/default/files/database/proceed_proceed72_72181.pdf).

**Objectif.** Stabiliser les survenances récentes ou volatiles, quand un premier paiement exceptionnel ne doit pas fausser la provision.

**Hypothèses.**

```math
\mathbb{E}\left[U_i-C_{i,a(i)}\right]=\left(1-p_{a(i)}\right)P_i\,q_i
```

- Le reste à payer ne dépend pas de ce qui a déjà été payé.
- Le S/P a priori q(i) est indépendant du triangle. Cela se vérifie par son origine, pas par un test.
- La cadence p(j) vaut pour toutes les survenances, comme dans Chain Ladder.

**Formulation mathématique.**

```math
\hat U_i^{BF}=C_{i,a(i)}+\left(1-\frac{1}{\hat F_{a(i)}}\right)P_i\,q_i
```

Le terme entre parenthèses est la part de l’ultime encore à payer.

**Mise en œuvre.** `bornhuetter_ferguson(tri, primes, sp_a_priori)`.

1. Calculer la cadence par Chain Ladder, ou fournir des `facteurs`.
2. Fixer le S/P a priori hors du triangle.
3. Ajouter au payé la part attendue restante.

**Exemple.** Pour 2024 : 2 250 × (1 − 1/1,6903) = 918,9. Total : **1 204,3**.

**Avantages.** Peu sensible aux premiers paiements, donc utile en début d’année.

**Limites.** Un mauvais a priori se retrouve presque entier dans la provision récente. Une exposition tirée du même triangle retire l’essentiel de l’intérêt.

**Sources.** Bornhuetter et Ferguson (1972), p. 186-187 ; Friedland (2010), chapitre 9.

### 5. Benktander

**Présentation générale.** C’est un compromis entre les deux précédentes approches : on applique Bornhuetter-Ferguson, puis on recommence en prenant son résultat comme nouveau budget. Gunnar Benktander l’a proposé en 1976 et Esa Hovinen en 1981, d’après [Mack (2000)](https://www.casact.org/library/astin/vol30no2/333.pdf).

**Objectif.** Donner aux paiements un poids qui augmente avec l’ancienneté, sans choisir ce poids à la main.

**Hypothèses.** Celles de Bornhuetter-Ferguson. Le poids donné à Chain Ladder est égal à la part déjà payée :

```math
\hat U_i^{GB}=\left(1-(1-p)^2\right)\hat U_i^{CL}+(1-p)^2\,P_i\,q_i,\qquad p=p_{a(i)}
```

**Formulation mathématique.** On part de U⁽⁰⁾ = P(i) q(i), puis on répète :

```math
\hat U_i^{(k)}=C_{i,a(i)}+\left(1-p_{a(i)}\right)\hat U_i^{(k-1)}
```

Une itération donne Bornhuetter-Ferguson, deux donnent Benktander, et un grand nombre ramène à Chain Ladder.

**Mise en œuvre.** `benktander(tri, primes, sp_a_priori, iterations=2)`. Les étapes sont celles de la fiche 4, plus le nombre d’itérations.

**Exemple.** Pour 2024 : 1 300 + 0,4084 × 2 218,9 = 2 206,2, soit 906,2. Total : **1 185,0**. Avec 200 itérations, l’outil retrouve 1 175,6, comme Chain Ladder.

**Avantages.** Selon Mack (2000), son erreur quadratique est souvent inférieure à celles de Chain Ladder et de Bornhuetter-Ferguson.

**Limites.** Hérite des défauts des deux méthodes : a priori mal choisi et cadence instable.

**Sources.** Mack (2000), p. 334-340.

### 6. Cape Cod

**Présentation générale.** Bornhuetter-Ferguson demande un S/P a priori. Cape Cod le calcule à partir des données, en rapportant tous les paiements à la seule part des primes qui a déjà « servi ». [Stanard (1985)](https://www.casact.org/pubs/proceed/proceed85/85124.pdf) l’a testé et l’attribue à un texte non publié de Bühlmann (1983). [Gluck (1997)](https://casact.org/sites/default/files/database/proceed_proceed97_97482.pdf) l’a généralisé.

**Objectif.** Obtenir la stabilité de Bornhuetter-Ferguson sans fixer le S/P soi-même.

**Hypothèses.**

```math
\mathbb{E}[U_i]=P_i\,q\quad\text{avec le même } q \text{ pour toutes les origines}
```

- Le S/P est commun. Il se contrôle en traçant le payé divisé par la prime utilisée, survenance par survenance : aucune tendance ne doit apparaître.
- Les primes sont ramenées à un même niveau tarifaire.

**Formulation mathématique.**

```math
\hat q_i=\frac{\sum_k D^{|i-k|}\,C_{k,a(k)}}{\sum_k D^{|i-k|}\,P_k/\hat F_{a(k)}},\qquad \hat U_i=C_{i,a(i)}+\left(1-\frac{1}{\hat F_{a(i)}}\right)P_i\,\hat q_i
```

Avec D = 1, le S/P est commun : c’est la version classique. Avec D < 1, les années proches pèsent plus. D = 0 ramène à Chain Ladder.

**Mise en œuvre.** `cape_cod(tri, primes, decroissance=1.0)`.

1. Mettre les primes au même niveau tarifaire.
2. Calculer la cadence, puis la prime utilisée.
3. Choisir D. Gluck indique des valeurs usuelles de 50 % à 100 %, avec 75 % par défaut.

**Exemple.** Payé total 6 600, prime utilisée 9 094,3, soit un S/P de 72,57 %. Pour 2024 : 3 000 × 72,57 % × 0,4084 = 889,2. Total : **1 165,3**. Avec D = 0,75 : 1 168,5.

**Avantages.** Pas d’a priori à fixer ; toutes les années participent à l’estimation.

**Limites.** Un S/P qui dérive, par l’inflation ou le tarif, biaise le résultat si D = 1. L’outil ne corrige pas les primes lui-même.

**Sources.** Stanard (1985), p. 131-135 ; Gluck (1997), p. 495-498 ; Friedland (2010), chapitre 10.

### 7. Taux d’écoulement moyen

**Présentation générale.** Un magasin sait qu’à fin juin il réalise en moyenne 40 % de ses ventes annuelles. Il divise donc ses ventes de juin par 40 % pour prévoir l’année. La méthode fait de même avec les paiements.

**Objectif.** Estimer la seule année en cours. Les autres survenances gardent leur ultime Chain Ladder.

**Hypothèses.** L’année en cours s’écoule comme la moyenne des m années précédentes, avec m = 5 par défaut :

```math
\frac{C_{n,a}}{U_n}\approx\bar\tau,\qquad a=a(n)
```

On le contrôle en regardant la dispersion des m taux passés : s’ils varient beaucoup, leur moyenne n’est pas fiable.

**Formulation mathématique.**

```math
\tau_i=\frac{C_{i,a}}{\hat U_i^{CL}},\qquad \bar\tau=\frac{1}{m}\sum_{i=n-m}^{n-1}\tau_i,\qquad \hat U_n=\frac{C_{n,a}}{\bar\tau}
```

Le taux τ(i) est la part de l’ultime payée au même âge. La moyenne est simple : chaque année compte autant.

**Mise en œuvre.** `taux_ecoulement(tri, n_origines=5)`.

1. Calculer les ultimes Chain Ladder des années précédentes.
2. Lire leurs taux au même âge et en faire la moyenne.
3. Diviser le payé de l’année en cours par cette moyenne.

**Exemple.** Trois années précédentes seulement : les taux sont 58,82 %, 57,71 % et 60,85 %, en moyenne 59,13 %. Pour 2024 : 1 300 / 0,5913 = 2 198,6. Total : **1 176,7**.

**Avantages.** Facile à expliquer, sans primes, réactive à l’année en cours.

**Limites.** Très proche de Chain Ladder, donc aussi instable en début d’année. Au 30/06/2018, le taux Auto n’est que de 6,1 % : un écart de 1 million sur le payé déplace l’ultime d’environ 16 millions. Si le taux moyen est nul, l’outil renvoie une valeur manquante.

**Sources.** Choix du projet. Aucune source primaire trouvée pour cette formule précise. Elle se rattache à Chain Ladder (fiche 1).

### 8. Bornhuetter-Ferguson sans primes

**Présentation générale.** C’est la fiche 4 avec un autre budget : faute de primes, on suppose que l’année en cours ressemblera à la moyenne des précédentes.

**Objectif.** Stabiliser l’année en cours dans les premiers mois, sans donnée extérieure.

**Hypothèses.**

```math
\mathbb{E}[U_n]=\frac{1}{m}\sum_{i=n-m}^{n-1}\mathbb{E}[U_i]
```

- Le portefeuille ne grossit pas et ne se dégrade pas. On le contrôle en traçant les ultimes passés : ils ne doivent pas avoir de tendance.
- Le reste à payer ne dépend pas de ce qui est déjà payé.

**Formulation mathématique.**

```math
\hat U_n=C_{n,a}+\left(1-\bar\tau\right)\hat U^{0},\qquad \hat U^{0}=\frac{1}{m}\sum_{i=n-m}^{n-1}\hat U_i^{CL}
```

L’ultime attendu Û⁰ peut être remplacé par une valeur choisie, avec `ultime_a_priori`.

**Mise en œuvre.** `taux_ecoulement(tri, bf=True)`.

1. Calculer le taux moyen de la fiche 7.
2. Retenir l’ultime attendu, ou en fournir un meilleur.
3. Ajouter au payé la part attendue restante.

**Exemple.** Ultime attendu : (1 700 + 1 906,1 + 1 972,1) / 3 = 1 859,4. Pour 2024 : 1 859,4 × (1 − 0,5913) = 760,0. Total : **1 038,1**. Le total est plus bas que les autres parce que 2024 démarre plus haut que les années passées.

**Avantages.** Stable dès janvier, sans primes.

**Limites.** Sous-estime une année en hausse, surestime une année en baisse. L’a priori vient du même triangle : il n’apporte pas d’information nouvelle, contrairement à la méthode d’origine.

**Sources.** Choix du projet, adapté de Bornhuetter et Ferguson (1972). Aucune source trouvée pour cet a priori précis.

### 9. London Chain

**Présentation générale.** Une course de taxi coûte une prise en charge fixe plus un prix au kilomètre. London Chain ajoute de la même façon une partie fixe au facteur de Chain Ladder.

**Objectif.** Mieux décrire une branche où les paiements suivants ne sont pas proportionnels aux premiers.

**Hypothèses.**

```math
\mathbb{E}\left[C_{i,j+1}\mid C_{i,j}\right]=\lambda_j\,C_{i,j}+\alpha_j
```

La relation est une droite, pas forcément issue de l’origine. On la contrôle sur un nuage de points C(i,j), C(i,j+1).

**Formulation mathématique.** Une régression par moindres carrés est faite colonne par colonne :

```math
\hat\lambda_j=\frac{\sum_i(C_{i,j}-\bar C_j)(C_{i,j+1}-\bar C_{j+1})}{\sum_i(C_{i,j}-\bar C_j)^2},\qquad \hat\alpha_j=\bar C_{j+1}-\hat\lambda_j\,\bar C_j
```

Les moyennes portent sur les survenances observées aux deux âges.

**Mise en œuvre.** `london_chain(tri)`.

1. Ajuster une droite par colonne. Avec moins de trois points, l’outil revient au facteur Chain Ladder.
2. Compléter le triangle.
3. Vérifier que les pentes sont positives et que les constantes ont un sens.

**Exemple.** Première colonne : pente 1,25 et constante 275. Pour 2024 : 1 300 × 1,25 + 275 = 1 900, puis × 1,1269 = 2 141,1. Total : **1 119,2**.

**Avantages.** Plus souple que Chain Ladder, dont elle est une généralisation.

**Limites.** Deux paramètres par colonne. Une constante négative ou une pente négative donne des projections absurdes, comme le note [Brosius (1993)](https://casact.org/sites/default/files/database/studynotes_brosius6.pdf) pour une méthode voisine.

**Sources.** [Benjamin et Eagles (1986)](https://www.casact.org/abstract/reserves-lloyds-and-london-market), résumé consulté ; [Charpentier, cours ENSAE](https://www.slideshare.net/charthur/slides-ensae201610), diapositives 92-96, pour les formules ; [Clarke (1988)](https://www.casact.org/pubs/forum/88fforum/88ff025.pdf), qui présente la droite d’origine comme reliant le payé à l’ultime.

### 10. Moindres carrés de De Vylder

**Présentation générale.** Chaque paiement annuel est le produit de deux nombres : la taille de l’année et la part payée à cet âge. La méthode cherche les nombres qui collent le mieux au triangle.

**Objectif.** Estimer ensemble les ultimes et la cadence, sur les paiements annuels plutôt que cumulés.

**Hypothèses.**

```math
\mathbb{E}[X_{i,j}]=a_i\,b_j,\qquad \sum_j b_j=1
```

La cadence b(j) est commune à toutes les survenances, et la dispersion est la même dans toutes les cases. Le contrôle se fait sur les écarts X(i,j) − a(i) b(j), qui ne doivent pas grandir avec les montants.

**Formulation mathématique.**

```math
\min_{a,b}\sum_{\text{observé}}\left(X_{i,j}-a_i\,b_j\right)^2
```

On alterne deux calculs jusqu’à stabilité, puis on ramène la somme des b(j) à 1 :

```math
a_i=\frac{\sum_j X_{i,j}\,b_j}{\sum_j b_j^2},\qquad b_j=\frac{\sum_i X_{i,j}\,a_i}{\sum_i a_i^2}
```

**Mise en œuvre.** `moindres_carres_de_vylder(tri)`.

1. Passer aux incréments.
2. Itérer, 500 fois au plus.
3. Remplacer chaque case vide par a(i) b(j).

**Exemple.** Cadence : 59,17 %, 29,53 %, 8,34 %, 2,95 %. Pour 2024 : 1 300 / 0,5917 = 2 197,2. Total : **1 178,5**.

**Avantages.** Une seule optimisation sur tout le triangle, incréments négatifs acceptés.

**Limites.** Les gros montants dominent l’ajustement. L’outil ne prévient pas si les 500 itérations ne suffisent pas. Pas de queue.

**Sources.** [De Vylder (1978)](https://www.casact.org/abstract/estimation-ibnr-claims-least-squares), notice seulement ; [CAS, Actuarial Review](https://ar.casact.org/?p=2073), qui décrit le modèle et l’algorithme.

### 11. Séparation de Taylor

**Présentation générale.** Un plein d’essence coûte plus cher parce que le réservoir est plus vide, ou parce que le prix a monté. La méthode sépare ces deux effets : le rythme de règlement et l’inflation de l’année de paiement. Référence : [Taylor (1977)](https://www.casact.org/library/astin/vol9no1and2/219.pdf).

**Objectif.** Projeter une branche où l’inflation ou une réforme touche tous les paiements d’une même année.

**Hypothèses.**

```math
\mathbb{E}\left[\frac{X_{i,j}}{N_i}\right]=r_j\,\lambda_{i+j},\qquad \sum_j r_j=1
```

- N(i) est le nombre de sinistres, r(j) la cadence et λ(k) le niveau de coût de l’année de paiement k.
- La cadence est stable. On la contrôle en comparant les X(i,j) / N(i) ajustés et observés par âge.
- Le triangle couvre tout le développement.

**Formulation mathématique.** Avec d(k) la somme de la diagonale k et v(j) celle de la colonne j, pour un triangle de n années numérotées de 0 à n − 1, on remonte depuis la dernière diagonale :

```math
\hat\lambda_k=\frac{d_k}{1-\sum_{j>k}\hat r_j},\qquad \hat r_k=\frac{v_k}{\sum_{h\ge k}\hat\lambda_h}
```

Les λ futurs suivent une tendance exponentielle, ou une inflation imposée g :

```math
\hat X_{i,j}=N_i\,\hat r_j\,\hat\lambda_{i+j},\qquad \hat\lambda_{k}=\hat\lambda_{n-1}(1+g)^{k-n+1}\ \text{ si } g \text{ est imposé}
```

**Mise en œuvre.** `methode_separation(tri, nombres, inflation_future=None)`. Le triangle doit être carré.

1. Estimer le nombre ultime de sinistres par survenance.
2. Calculer les cadences et les niveaux de coût.
3. Choisir l’inflation future, puis projeter.

**Exemple.** Cadence : 59,9 %, 29,2 %, 8,0 %, 2,8 %. Les niveaux de coût vont de 13,35 à 14,16. Total : **1 190,4**. Sans les nombres, la tendance donne 1 179,5 ; avec 3 % d’inflation imposée, 1 075,0.

**Avantages.** Rend l’hypothèse d’inflation visible et modifiable.

**Limites.** Très sensible à l’inflation future retenue. Sans nombres de sinistres, λ mélange l’inflation et la croissance du portefeuille.

**Sources.** Taylor (1977), p. 221-226. L’outil utilise le nombre ultime de sinistres, alors que Taylor part des sinistres réglés ou en cours à la fin de la première année.

### 12. Coût moyen

**Présentation générale.** Pour prévoir la dépense d’une cantine, on multiplie le nombre de repas par le prix d’un repas. Ici, on multiplie le nombre de sinistres par leur coût moyen.

**Objectif.** Comprendre si la provision vient de la fréquence ou du coût, et traiter deux évolutions différentes.

**Hypothèses.**

```math
U_i=N_i^{\text{ult}}\,M_i^{\text{ult}},\qquad M_{i,j}=\frac{C_{i,j}}{N_{i,j}}
```

Les nombres et les coûts moyens se développent chacun avec des facteurs stables. Les tests de la fiche 1 s’appliquent aux deux triangles.

**Formulation mathématique.**

```math
\hat U_i=\left(N_{i,a(i)}\prod_{j\ge a(i)}\hat f_j^{N}\right)\left(M_{i,a(i)}\prod_{j\ge a(i)}\hat f_j^{M}\right)
```

**Mise en œuvre.** `cout_moyen(tri_montants, tri_nombres)`.

1. Construire le triangle des nombres, ici les sinistres ayant reçu un premier paiement.
2. Diviser les cumuls par les nombres.
3. Projeter chaque triangle par Chain Ladder, puis multiplier.

**Exemple.** Pour 2024 : 150,64 sinistres × 14,595 = 2 198,6. Total : **1 177,0**.

**Avantages.** Sépare fréquence et coût, donc plus facile à discuter avec la gestion des sinistres.

**Limites.** Demande deux triangles cohérents. Une survenance sans sinistre payé reçoit un coût moyen de remplacement.

**Sources.** Friedland (2010), chapitre 11, sommaire consulté.

## Méthodes stochastiques

Une méthode stochastique donne un montant et une mesure de son incertitude. Cette incertitude a deux sources : le **risque de processus**, c’est-à-dire le hasard des paiements futurs, et le **risque d’estimation**, l’erreur sur les paramètres.

### 13. Mack

**Présentation générale.** La météo annonce 20 degrés, à 2 degrés près. Mack garde la prévision de Chain Ladder et calcule le « à peu près », sans supposer de loi de probabilité. Référence : [Mack (1993)](https://econpapers.repec.org/RePEc:cup:astinb:v:23:y:1993:i:02:p:213-225_01).

**Objectif.** Mesurer l’erreur de la provision Chain Ladder jusqu’à l’ultime, par survenance et au total.

**Hypothèses.** Celles de Chain Ladder, plus une hypothèse de variance :

```math
\mathrm{Var}\left[C_{i,j+1}\mid C_{i,0},\dots,C_{i,j}\right]=\sigma_j^2\,C_{i,j}
```

La dispersion augmente avec le montant déjà payé. On la contrôle en traçant les résidus pondérés contre C(i,j) : leur étalement doit rester constant.

**Formulation mathématique.** Avec n(j) facteurs observés dans la colonne j :

```math
\hat\sigma_j^2=\frac{1}{n_j-1}\sum_i C_{i,j}\left(\frac{C_{i,j+1}}{C_{i,j}}-\hat f_j\right)^2
```

La dernière colonne n’a qu’un facteur. Sa variance est extrapolée :

```math
\hat\sigma_{J-1}^2=\min\left(\hat\sigma_{J-2}^4/\hat\sigma_{J-3}^2,\ \hat\sigma_{J-3}^2,\ \hat\sigma_{J-2}^2\right)
```

Erreur par survenance, avec S(j) la somme des C(i,j) qui servent à estimer f(j) :

```math
\widehat{\text{MSEP}}(\hat R_i)=\hat U_i^2\sum_{j=a(i)}^{J-1}\frac{\hat\sigma_j^2}{\hat f_j^2}\left(\frac{1}{\hat C_{i,j}}+\frac{1}{S_j}\right)
```

Le premier terme est le risque de processus, le second le risque d’estimation. Au total, les survenances partagent les mêmes facteurs, d’où un terme de covariance :

```math
\widehat{\text{MSEP}}(\hat R)=\sum_i\widehat{\text{MSEP}}(\hat R_i)+2\sum_{i<k}\hat U_i\hat U_k\sum_{j=a(i)}^{J-1}\frac{\hat\sigma_j^2}{\hat f_j^2\,S_j}
```

**Mise en œuvre.** `mack(tri)`.

1. Calculer les facteurs, puis les variances par colonne.
2. Tester les hypothèses de Mack (1994).
3. Lire l’erreur par survenance et au total dans `resume()`.

**Exemple.** σ²(0) = 2,178, σ²(1) = 0,110 et σ²(2) = 0,0056. Pour 2022, l’erreur est de 4,7 pour une provision de 56,1. Total : **1 175,6**, erreur standard 78,1, soit un coefficient de variation de 6,6 %.

**Avantages.** Aucune loi à choisir, calcul immédiat, décomposition des deux risques.

**Limites.** L’erreur n’a de sens que si les hypothèses de Chain Ladder tiennent. La méthode ne donne pas de quantile sans supposer une loi. Avec peu de colonnes, les variances sont mal estimées.

**Sources.** Mack (1993), résumé consulté ; [Mack (1994)](https://www.mnb.hu/letoltes/szkonz031mack.pdf) pour les formules et les tests.

### 14. Merz-Wüthrich

**Présentation générale.** Mack demande : « de combien puis-je me tromper au bout du compte ? » Merz et Wüthrich demandent : « de combien mon estimation peut-elle bouger d’ici un an ? » Référence : [Merz et Wüthrich (2008)](https://www.casact.org/pubs/forum/08fforum/21merz_wuetrich.pdf).

**Objectif.** Mesurer l’incertitude à un an du boni ou mali de liquidation, l’horizon utilisé par Solvabilité II.

**Hypothèses.** Celles de Mack, avec des cumuls qui ne dépendent que de la dernière valeur connue (propriété de Markov). Le boni ou mali est la différence entre deux estimations successives du même ultime :

```math
\text{CDR}_i=\hat U_i^{(I)}-\hat U_i^{(I+1)}
```

Sa prévision est zéro ; la méthode mesure l’écart possible autour de zéro.

**Formulation mathématique.** Notons v(j) = σ²(j)/f(j)², S(j) et S⁺(j) les sommes de la colonne j sans, puis avec la dernière diagonale, et D(j) la valeur de la dernière diagonale dans la colonne j. Avec a = a(i), l’outil calcule :

```math
\begin{aligned}
\hat\Gamma_i&=\left(1+\frac{v_a}{C_{i,a}}\right)\prod_{j=a+1}^{J-1}\left(1+\frac{v_j\,D_j}{(S_j^{+})^2}\right)-1\\
\hat\Delta_i&=\frac{v_a}{S_a}+\sum_{j=a+1}^{J-1}\left(\frac{D_j}{S_j^{+}}\right)^2\frac{v_j}{S_j}
\end{aligned}
```

```math
\widehat{\text{MSEP}}(\text{CDR}_i)=\hat U_i^2\left(\hat\Gamma_i+\hat\Delta_i\right)
```

Le premier terme vient du hasard de l’année à venir, le second de l’erreur sur les facteurs. Le total ajoute des covariances de même forme.

**Mise en œuvre.** `merz_wuthrich(tri)`. Le triangle doit être carré.

1. Calculer facteurs et variances comme pour Mack.
2. Combiner la dernière diagonale et les sommes de colonnes.
3. Comparer l’erreur à un an à celle de Mack.

**Exemple.** Provision **1 175,6**, erreur à un an 75,7, contre 78,1 à l’ultime. Les deux sont proches parce que presque tout se règle dès l’année suivante dans ce petit triangle.

**Avantages.** Formule fermée, adaptée au risque de réserve à un an.

**Limites.** Hérite de toutes les hypothèses de Mack. En cours d’année, l’erreur porte aussi sur la part à survenir de l’année en cours : ce n’est plus le risque de réserve au sens strict.

**Sources.** Merz et Wüthrich (2008), p. 547-559 et annexe.

### 15. GLM Poisson sur-dispersé

**Présentation générale.** Chaque paiement est vu comme le produit d’un effet « année » et d’un effet « âge », comme le prix d’un billet dépend de la destination et de la saison. Un modèle linéaire généralisé estime ces effets. [Renshaw et Verrall (1998)](https://ideas.repec.org/a/cup/bracjl/v4y1998i04p903-923_00.html) ont présenté ce modèle sous-jacent à Chain Ladder.

**Objectif.** Retrouver la provision Chain Ladder avec une erreur de prédiction issue d’un modèle statistique complet.

**Hypothèses.**

```math
\ln\mathbb{E}[X_{i,j}]=c+\alpha_i+\beta_j,\qquad \mathrm{Var}[X_{i,j}]=\varphi\,\mathbb{E}[X_{i,j}]
```

- Les incréments sont indépendants.
- La variance est proportionnelle à la moyenne. On la contrôle sur les résidus de Pearson, tracés par origine, par âge et par année calendaire.
- La somme des incréments de chaque colonne est positive.

**Formulation mathématique.** Les paramètres sont estimés par quasi-vraisemblance. Avec N cellules et p paramètres :

```math
\hat\varphi=\frac{1}{N-p}\sum_{i,j}\frac{(X_{i,j}-\hat m_{i,j})^2}{\hat m_{i,j}},\qquad \hat R=\sum_{\text{futur}}\hat m_{i,j}
```

```math
\widehat{\text{MSEP}}(\hat R)=\hat\varphi\sum_{\text{futur}}\hat m_{i,j}+\hat m^{\top}\,\widehat{\mathrm{Cov}}(\hat\eta)\,\hat m
```

η est le prédicteur linéaire des cellules futures. Le premier terme est le risque de processus, le second le risque d’estimation.

**Mise en œuvre.** `glm_poisson_surdisperse(tri)`.

1. Passer aux incréments.
2. Ajuster le modèle par moindres carrés repondérés. Une ligne ou une colonne de somme négative ou nulle est écartée.
3. Examiner les résidus avant d’utiliser l’erreur.

**Exemple.** Dispersion φ = 2,296. Provision **1 175,6**, identique à Chain Ladder, erreur standard 88,8.

**Avantages.** Lien exact avec Chain Ladder, résidus exploitables, quelques incréments négatifs tolérés.

**Limites.** Un paramètre par ligne et par colonne, donc beaucoup pour peu de données. Une seule dispersion pour tout le triangle.

**Sources.** Renshaw et Verrall (1998), résumé consulté ; [England et Verrall (2002)](https://www.actuaries.org.uk/system/files/documents/pdf/sm0201.pdf), sections 2.3 et 7.2.

### 16. GLM Gamma

**Présentation générale.** Même construction que la fiche précédente, avec une autre idée du hasard : un gros paiement est proportionnellement aussi incertain qu’un petit.

**Objectif.** Vérifier si la provision change quand l’hypothèse de variance change.

**Hypothèses.**

```math
\ln\mathbb{E}[X_{i,j}]=c+\alpha_i+\beta_j,\qquad \mathrm{Var}[X_{i,j}]=\varphi\,\mathbb{E}[X_{i,j}]^2
```

Le coefficient de variation est constant, ce qui se lit sur les résidus divisés par la valeur ajustée. Les incréments doivent être strictement positifs.

**Formulation mathématique.** La provision est la somme des moyennes futures. Le risque de processus devient :

```math
\hat\varphi\sum_{\text{futur}}\hat m_{i,j}^{\,2},\qquad \hat\varphi=\frac{1}{N-p}\sum_{i,j}\left(\frac{X_{i,j}-\hat m_{i,j}}{\hat m_{i,j}}\right)^2
```

**Mise en œuvre.** `glm_gamma(tri)`. Les étapes sont celles de la fiche 15. L’outil écarte les incréments négatifs ou nuls et affiche leur nombre.

**Exemple.** Provision **1 168,0**, erreur standard 94,2.

**Avantages.** Adapté si la dispersion relative est stable.

**Limites.** Écarter les incréments négatifs pousse la provision vers le haut. Les petits montants de la queue pèsent autant que les gros.

**Sources.** England et Verrall (2002), sections 3.3 et 7.8.

### 17. Bootstrap ODP

**Présentation générale.** On ne peut pas revivre le passé, mais on peut le rejouer. Le bootstrap mélange les écarts observés entre le modèle et la réalité pour fabriquer des milliers de triangles plausibles, puis calcule une provision sur chacun. Références : England et Verrall [(1999)](https://ideas.repec.org/a/eee/insuma/v25y1999i3p281-293.html) et (2002).

**Objectif.** Obtenir toute la distribution de la provision, donc ses quantiles, et pas seulement une erreur standard.

**Hypothèses.** Celles du modèle de Poisson sur-dispersé. De plus, les résidus sont interchangeables :

```math
r_{i,j}=\frac{X_{i,j}-\hat m_{i,j}}{\sqrt{\hat m_{i,j}}}\quad\text{indépendants et de même loi}
```

Aucune structure ne doit apparaître dans ces résidus par origine, âge ou année calendaire.

**Formulation mathématique.** Les résidus sont corrigés du nombre de paramètres, puis tirés avec remise :

```math
r^{adj}_{i,j}=r_{i,j}\sqrt{\frac{N}{N-p}},\qquad X^{*}_{i,j}=\hat m_{i,j}+r^{*}\sqrt{\hat m_{i,j}}
```

Chain Ladder est réestimé sur chaque triangle simulé. Chaque paiement futur est ensuite tiré dans une loi de moyenne m\* et de variance φ m\*, Gamma par défaut.

**Mise en œuvre.** `bootstrap_odp(tri, n_sim=10000, processus="gamma")`, puis `quantiles()`.

1. Ajuster Chain Ladder et calculer les résidus. Les deux coins du triangle, ajustés exactement, sont exclus.
2. Simuler les triangles et réestimer les facteurs.
3. Ajouter le risque de processus.
4. Lire la moyenne, l’écart-type et les quantiles.

**Exemple.** Provision moyenne **1 176,3**, erreur standard 96,3. Le quantile à 75 % est 1 240,4 et celui à 99,5 % est 1 435,2. Ces valeurs dépendent de la graine, fixée à 42.

**Avantages.** Donne une distribution complète et se communique facilement.

**Limites.** La provision affichée est la moyenne des simulations, donc légèrement différente de Chain Ladder. Le tirage ne peut pas créer un choc jamais observé. Peu de résidus, donc peu de diversité.

**Sources.** England et Verrall (2002), section 8.2 ; [Shapland (2016)](https://www.casact.org/sites/default/files/2021-03/7_Shapland.pdf), p. 12-13, pour la correction, les résidus nuls et la loi Gamma ; England et Verrall (1999), notice seulement.

### 18. Log-normal de Kremer

**Présentation générale.** On travaille sur les logarithmes des paiements : les multiplications deviennent des additions, et une régression classique suffit. Référence : [Kremer (1982)](https://www.casact.org/abstract/ibnr-claims-and-two-way-model-anova).

**Objectif.** Obtenir une distribution de la provision à partir d’une loi explicite.

**Hypothèses.**

```math
\ln X_{i,j}=c+\alpha_i+\beta_j+\varepsilon_{i,j},\qquad \varepsilon_{i,j}\sim\mathcal N(0,\sigma^2)
```

- Les incréments sont strictement positifs.
- Les erreurs sont normales, indépendantes et de même variance. On les contrôle par un graphique quantile-quantile et par les résidus selon l’âge.

**Formulation mathématique.** La moyenne d’une log-normale n’est pas l’exponentielle de la moyenne des logarithmes. Il faut une correction :

```math
\hat m_{i,j}=\exp\left(\hat\eta_{i,j}+\tfrac12\left(\hat\sigma^2+\widehat{\mathrm{Var}}(\hat\eta_{i,j})\right)\right)
```

L’outil simule les paramètres, puis les paiements. La provision est la moyenne des simulations, qui tend vers la somme de ces valeurs.

**Mise en œuvre.** `modele_lognormal(tri, n_sim=10000)`.

1. Écarter les incréments négatifs ou nuls ; leur nombre est dans `cellules_exclues`.
2. Ajuster la régression.
3. Simuler, puis lire moyenne, écart-type et quantiles.

**Exemple.** σ² = 0,0047. Provision **1 172,9**, erreur standard 94,4.

**Avantages.** Modèle classique, résidus faciles à tester, quantiles directs.

**Limites.** Instable dès que la queue contient de petits montants ou des montants négatifs : une grande variance gonfle la moyenne. L’incertitude sur σ² n’est pas simulée.

**Sources.** Kremer (1982), notice seulement ; England et Verrall (2002), sections 3.2 et 7.7, pour la correction.

### 19. Clark, variante LDF

**Présentation générale.** Au lieu d’un facteur par âge, on trace une courbe lisse de 0 % à 100 %, comme une courbe de croissance chez le pédiatre. Elle se lit à n’importe quel âge, y compris après la fin du triangle. Référence : [Clark (2003)](https://www.casact.org/pubs/forum/03fforum/03ff041.pdf).

**Objectif.** Lisser la cadence, estimer la queue et l’incertitude dans un même modèle.

**Hypothèses.** La part payée à l’âge moyen x suit l’une de ces deux courbes :

```math
G(x)=\frac{x^{\omega}}{x^{\omega}+\theta^{\omega}}\ \text{(log-logistique)},\qquad G(x)=1-e^{-(x/\theta)^{\omega}}\ \text{(Weibull)}
```

- La cadence est la même pour toutes les survenances.
- Les incréments sont indépendants et leur variance est proportionnelle à leur moyenne.
- On contrôle les deux points sur les résidus normalisés, tracés par âge, par année calendaire et par montant attendu.

**Formulation mathématique.** Les paramètres maximisent la quasi-vraisemblance de Poisson :

```math
\max\sum_{i,j}\left(X_{i,j}\ln\mu_{i,j}-\mu_{i,j}\right),\qquad \mu_{i,j}=U_i\left[G(x_j)-G(x_{j-1})\right]
```

```math
\hat R_i=\hat U_i\left[G(x_{\max})-G(x_{a(i)})\right]
```

Sans troncature, G(x max) vaut 1. Le risque de processus est φ R ; le risque d’estimation vient de la matrice d’information, par la méthode delta.

Pour une année de survenance complète, l’âge moyen est x(j) = j + 0,5. Si seule une part t de l’année est écoulée, l’outil utilise :

```math
G^{*}(x_0)=t\,G(t/2),\qquad G^{*}(x_j)=G(j+t-0{,}5)\ \text{ pour } j\ge 1
```

**Mise en œuvre.** `clark(tri, forme="loglogistique", age_troncature=None)`.

1. Comparer les deux courbes.
2. Fixer un âge de troncature si la courbe log-logistique est retenue.
3. Vérifier `convergence` dans les détails, puis les résidus.

**Exemple.** Weibull : ω = 0,779 et θ = 0,599. Pour 2024 : 2 240,2 × (1 − 0,5803) = 940,2. Total : **1 327,2**, erreur standard 102,6. La courbe log-logistique, sans troncature, donne 1 780,9.

**Avantages.** Deux paramètres de cadence seulement, queue incluse, âges partiels traités.

**Limites.** Le choix de la courbe change fortement la provision. La log-logistique, réglage par défaut de l’outil, a une queue épaisse : sans troncature, elle peut surestimer. Un ultime par survenance reste à estimer.

**Sources.** Clark (2003), p. 46-65 et 86-88.

### 20. Clark, variante Cape Cod

**Présentation générale.** Même courbe que la fiche 19, mais les primes fixent la taille de chaque année. Un seul S/P remplace tous les ultimes.

**Objectif.** Réduire l’incertitude quand une exposition fiable existe.

**Hypothèses.** Celles de la fiche 19, et un S/P commun, contrôlé comme dans la fiche 6 :

```math
\mu_{i,j}=P_i\,q\left[G(x_j)-G(x_{j-1})\right]
```

**Formulation mathématique.**

```math
\hat q=\frac{\sum_i C_{i,a(i)}}{\sum_i P_i\,G(x_{a(i)})},\qquad \hat R_i=P_i\,\hat q\left[G(x_{\max})-G(x_{a(i)})\right]
```

Il ne reste que trois paramètres : ω, θ et q.

**Mise en œuvre.** `clark(tri, primes, forme="weibull")`. Les étapes sont celles de la fiche 19, après mise des primes au même niveau tarifaire.

**Exemple.** Weibull : q = 73,88 %. Pour 2024 : 3 000 × 73,88 % × (1 − 0,5819) = 926,7. Total : **1 305,3**, erreur standard 75,0, contre 102,6 pour la variante LDF.

**Avantages.** Très peu de paramètres, donc une erreur d’estimation plus faible.

**Limites.** Une dérive du S/P n’est pas vue. Avec une exposition tirée du triangle, la précision affichée est trop optimiste.

**Sources.** Clark (2003), p. 67-70.

## Méthodes d’apprentissage statistique

Les fiches 21 à 23 partagent la même structure : seul l’algorithme change. Un modèle apprend le taux de développement à partir de l’ancienneté et du montant déjà payé, puis complète le triangle case par case :

```math
y_{i,j}=\frac{C_{i,j}}{C_{i,j-1}}-1,\qquad \hat C_{i,j}=\hat C_{i,j-1}\left(1+\hat g\left(j,\ \ln(1+\hat C_{i,j-1})\right)\right)
```

Chaque observation est pondérée par C(i,j−1). Avec une moyenne par ancienneté comme modèle, on retrouverait exactement Chain Ladder. Par défaut, chaque taux prédit est limité à l’intervalle déjà observé au même âge (`borner=True`). L’option `n_boot` rééchantillonne les observations, mais ne mesure que le risque d’estimation.

### 21. Gradient boosting

**Présentation générale.** Une équipe de relecteurs corrige un texte à la chaîne : chacun corrige seulement les fautes laissées par le précédent. Le gradient boosting additionne ainsi de petits arbres de décision. Référence : [Friedman (2001)](https://www.doi.org/10.1214/AOS/1013203451).

**Objectif.** Chercher des effets que Chain Ladder ignore, par exemple une croissance qui dépend du montant.

**Hypothèses.** Les taux futurs suivent la même relation que les taux passés :

```math
\mathbb{E}\left[y_{i,j}\mid j,\ C_{i,j-1}\right]=g\left(j,\ C_{i,j-1}\right)
```

On le contrôle en cachant les dernières diagonales, puis en comparant les prévisions aux paiements réels.

**Formulation mathématique.** Le modèle est une somme de M arbres h(m), ajoutés avec un pas ν :

```math
g_M(x)=g_0+\nu\sum_{m=1}^{M}h_m(x),\qquad h_m\approx\arg\min_h\sum_{\ell}w_\ell\left(y_\ell-g_{m-1}(x_\ell)-h(x_\ell)\right)^2+\lambda\lVert h\rVert^2
```

Chaque arbre corrige les erreurs restantes. Réglages : M = 300, ν = 0,05, λ = 1, au moins 5 observations par feuille.

**Mise en œuvre.** `gradient_boosting(tri)`.

1. Calculer les taux et leurs poids.
2. Ajuster le modèle.
3. Projeter de proche en proche, avec les bornes.
4. Comparer à Chain Ladder et expliquer tout écart.

**Exemple.** Six taux seulement : les arbres ne peuvent pas se diviser et prédisent partout la moyenne pondérée, 2 000 / 8 150 = 24,5 %. Les bornes ramènent ce taux à 45,8 %, 10,0 % et 3,0 % selon l’âge. Pour 2024 : 1 300 × 1,4583 × 1,1000 × 1,0303 = 2 148,6. Total : **1 138,0**. L’exemple montre surtout le rôle des bornes.

**Avantages.** Capte des relations non linéaires sans les spécifier.

**Limites.** Un triangle de 14 années ne contient que 91 taux. Sur le triangle de référence Taylor-Ashe, la provision est de 16,1 millions, 14 % sous Chain Ladder. Un arbre n’extrapole pas au-delà de ce qu’il a vu.

**Sources.** Friedman (2001), résumé consulté. Aucune source trouvée pour cette application précise au triangle.

### 22. Forêt aléatoire

**Présentation générale.** On demande l’avis de 500 personnes qui ont chacune vu une partie différente du dossier, puis on fait la moyenne. Référence : [Breiman (2001)](https://dx.doi.org/10.1023/A%3A1010933404324).

**Objectif.** Même but que la fiche 21, avec un modèle moins sensible aux réglages.

**Hypothèses.** Identiques à la fiche 21, avec le même contrôle sur les dernières diagonales.

**Formulation mathématique.** Chaque arbre T(b) est ajusté sur un tirage avec remise des observations. La prévision est leur moyenne :

```math
\hat g(x)=\frac{1}{B}\sum_{b=1}^{B}T_b(x),\qquad B=500
```

**Mise en œuvre.** `foret_aleatoire(tri)`. Les étapes sont celles de la fiche 21. Chaque feuille contient au moins 3 observations.

**Exemple.** Total : **1 138,0**, comme la fiche 21. Les bornes décident ici de tous les taux.

**Avantages.** Assez stable : de 16,1 à 16,3 millions sur Taylor-Ashe selon la graine.

**Limites.** Mélange des âges voisins quand les données manquent, ce qui tire les premiers facteurs vers le bas. Environ 14 % sous Chain Ladder sur Taylor-Ashe.

**Sources.** Breiman (2001), résumé consulté. Aucune source trouvée pour cette application précise au triangle.

### 23. Réseau de neurones

**Présentation générale.** Un réseau de neurones enchaîne des calculs simples dont les réglages s’ajustent jusqu’à reproduire les exemples. [Wüthrich (2018a)](https://link.springer.com/article/10.1007/s13385-018-0184-4) l’a appliqué à Chain Ladder pour tenir compte des caractéristiques des sinistres.

**Objectif.** Même but que la fiche 21, avec une fonction continue au lieu d’arbres.

**Hypothèses.** Identiques à la fiche 21. L’ancienneté est codée par une indicatrice par âge.

**Formulation mathématique.** Deux couches cachées, de 32 et 16 neurones, avec la fonction d’activation ψ(u) = max(0, u) :

```math
\hat g(x)=w_0+W_3\,\psi\left(b_2+W_2\,\psi\left(b_1+W_1x\right)\right)
```

Les poids W minimisent l’erreur quadratique pondérée, avec une pénalité de 0,001 sur leur taille.

**Mise en œuvre.** `reseau_neurones(tri)`. Les variables sont d’abord centrées et réduites. Il faut relancer le calcul avec plusieurs valeurs de `graine`.

**Exemple.** Total : **1 093,8** avec la graine 42.

**Avantages.** Souple, et utile avec des données individuelles nombreuses.

**Limites.** Instable sur un triangle : de 16,4 à 21,8 millions sur Taylor-Ashe selon la graine. Difficile à expliquer. L’outil diffère de Wüthrich (2018a), qui utilise des caractéristiques individuelles et un réseau par âge.

**Sources.** Wüthrich (2018a), [prépublication de 2017](https://actuaries.org/app/uploads/2025/06/AFIR_PAPER__Wuthrich.pdf), p. 2-10.

### 24. Modèle individuel

**Présentation générale.** Au lieu de regarder la forêt, on regarde chaque arbre. Le modèle prévoit les paiements futurs sinistre par sinistre, d’après son profil et son historique. L’idée vient de [Wüthrich (2018b)](https://ideas.repec.org/a/taf/sactxx/v2018y2018i6p465-480.html), mais l’algorithme de l’outil est différent.

**Objectif.** Exploiter les informations perdues dans le triangle : produit, garantie, mois de survenance, délai de déclaration.

**Hypothèses.**

```math
\mathbb{E}\left[X_{s,j+h}\mid Z_{s,j}\right]=g_h\left(Z_{s,j}\right)
```

- Z(s,j) décrit le sinistre s à l’âge j : profil, cumul payé, dernier paiement, nombre d’années avec paiement.
- À état égal, un sinistre récent se comporte comme un ancien. On le contrôle en cachant les dernières années calendaires.
- Les sinistres sans aucun paiement apparaissent au rythme passé.

**Formulation mathématique.** Un modèle par horizon h donne la projection K(i,j) des sinistres connus. Les sinistres tardifs, S(i,j), s’ajoutent par un ratio historique ν(j) :

```math
\nu_j=\frac{\sum_i\text{premiers paiements en } j+1}{\sum_i C_{i,j}}
```

```math
S_{i,j+1}=S_{i,j}\,\frac{K_{i,j+1}}{K_{i,j}}+\nu_j\left(K_{i,j}+S_{i,j}\right),\qquad \hat U_i=K_{i,J}+S_{i,J}
```

Les tardifs déjà apparus grandissent comme les sinistres connus.

**Mise en œuvre.** `ml_individuel(df, branche, modele="gbm")`. Cette fonction prend la base de règlements, pas le triangle.

1. Construire l’historique annuel de chaque sinistre.
2. Ajuster un modèle par horizon.
3. Projeter les sinistres connus, puis ajouter les tardifs.
4. Lire séparément `reserve_sinistres_connus` et `reserve_tardifs`.

**Exemple.** Une année a payé 1 000. Le modèle prévoit 180 de paiements l’an prochain sur les sinistres connus, et ν = 5 %. Le cumul attendu est 1 000 + 180 + 50 = **1 230**.

**Avantages.** Utilise des centaines de milliers d’observations : 410 194 en Auto au 31/12/2018.

**Limites.** La part des tardifs reste agrégée et peut dominer : 2 443 millions sur 3 787 en Auto au 31/12/2018. Aucune erreur standard. Le produit et la garantie retenus sont les plus fréquents sur tout l’historique du sinistre, y compris après l’âge j : une légère fuite d’information est possible.

**Sources.** Wüthrich (2018b), résumé consulté ; [Richman et Wüthrich (2026)](https://arxiv.org/pdf/2602.15385), qui décrit l’approche de 2018 comme une simulation pas à pas. L’outil prévoit directement les montants par horizon.

## Comparaison et choix

Aucune méthode ne suffit seule. Le schéma indique par laquelle commencer ; une deuxième méthode, d’une autre famille, sert à la contrôler.

```mermaid
flowchart TD
  Q1{"Assez de paiements déjà connus ?"}
  Q2{"Primes ou exposition fiables ?"}
  Q3{"Hypothèses de Chain Ladder tenues ?"}
  A["<b>S’appuyer dessus</b><br/>Bornhuetter-Ferguson<br/>Benktander<br/>Cape Cod, Clark<br/>S/P a priori"]
  B["<b>Années passées</b><br/>Variante sans primes (fiche 8),<br/>à corriger si l’activité monte"]
  C["<b>Chain Ladder</b><br/>Mack : à l’ultime<br/>Merz-Wüthrich : à un an<br/>Bootstrap : quantiles"]
  D["<b>Cibler la cause</b><br/>Inflation : Taylor<br/>Fréquence : coût moyen<br/>Part fixe : London Chain<br/>Queue longue : Clark"]
  Q1 -- non --> Q2
  Q1 -- oui --> Q3
  Q2 -- oui --> A
  Q2 -- non --> B
  Q3 -- oui --> C
  Q3 -- non --> D
```

La dernière colonne donne la provision obtenue sur l’exemple commun. Elle permet de retrouver un calcul, pas de classer les méthodes.

| N° | Méthode | Données requises | Hypothèse clé | Mesure d’incertitude | Cas d’usage | Provision, exemple |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Chain Ladder | Triangle | Facteurs stables | Non | Historique régulier | 1 175,6 |
| 2 | Facteur de queue (exponentiel) | Triangle | Facteurs décroissants | Non | Règlements longs | 1 246,0 |
| 3 | S/P a priori | Primes, S/P | S/P bien choisi | Non | Année ou branche nouvelle | 1 425,0 |
| 4 | Bornhuetter-Ferguson | Triangle, primes, S/P | Reste à payer indépendant du payé | Non | Années récentes | 1 204,3 |
| 5 | Benktander | Triangle, primes, S/P | Poids égal à la part payée | Non | Compromis entre 1 et 4 | 1 185,0 |
| 6 | Cape Cod | Triangle, primes | S/P commun | Non | Primes fiables, pas d’a priori | 1 165,3 |
| 7 | Taux d’écoulement | Triangle | Cadence moyenne récente | Non | Année en cours, second semestre | 1 176,7 |
| 8 | Bornhuetter-Ferguson sans primes | Triangle | Activité stable | Non | Année en cours, premiers mois | 1 038,1 |
| 9 | London Chain | Triangle | Relation en droite | Non | Développement non proportionnel | 1 119,2 |
| 10 | De Vylder | Triangle | Produit année × âge | Non | Contrôle sur les incréments | 1 178,5 |
| 11 | Séparation de Taylor | Triangle, nombres | Inflation par année de paiement | Non | Inflation ou réforme | 1 190,4 |
| 12 | Coût moyen | Deux triangles | Nombres et coûts stables | Non | Analyse fréquence et coût | 1 177,0 |
| 13 | Mack | Triangle | Variance proportionnelle au cumul | Ultime | Incertitude de référence | 1 175,6 |
| 14 | Merz-Wüthrich | Triangle carré | Celles de Mack | Un an | Risque de réserve Solvabilité II | 1 175,6 |
| 15 | GLM Poisson sur-dispersé | Triangle | Variance proportionnelle à la moyenne | Ultime | Examen des résidus | 1 175,6 |
| 16 | GLM Gamma | Triangle positif | Dispersion relative constante | Ultime | Sensibilité à la variance | 1 168,0 |
| 17 | Bootstrap ODP | Triangle | Résidus interchangeables | Ultime, quantiles | Distribution complète | 1 176,3 |
| 18 | Log-normal | Triangle positif | Logarithmes normaux | Ultime, quantiles | Triangle sans montant négatif | 1 172,9 |
| 19 | Clark LDF (Weibull) | Triangle | Courbe de cadence | Ultime | Queue et âges partiels | 1 327,2 |
| 20 | Clark Cape Cod (Weibull) | Triangle, primes | Courbe et S/P commun | Ultime | Peu de données, primes fiables | 1 305,3 |
| 21 | Gradient boosting | Triangle | Relation stable, à apprendre | Estimation, en option | Comparaison | 1 138,0 |
| 22 | Forêt aléatoire | Triangle | Relation stable, à apprendre | Estimation, en option | Comparaison | 1 138,0 |
| 23 | Réseau de neurones | Triangle | Relation stable, à apprendre | Estimation, en option | Comparaison | 1 093,8 |
| 24 | Modèle individuel | Base des règlements | Sinistres semblables dans le temps | Non | Changement de mix de sinistres | sans objet |

La fiche 24 ne peut pas s’appliquer à l’exemple, qui n’a pas de détail par sinistre.

## Écarts entre le code, sa documentation et les sources

Cinq écarts ont été trouvés et recalculés sur le triangle publié de Taylor et Ashe, livré avec l’outil. Aucun ne touche Chain Ladder ni l’erreur de Mack.

| N° | Endroit | Constat | Effet mesuré | Correction proposée |
| --- | --- | --- | --- | --- |
| 1 | README, Merz-Wüthrich | L’écart avec le logiciel R est attribué au dernier σ². Il vient en réalité de la forme du calcul : produit dans l’outil, approximation linéaire dans l’autre cas. | 1 779 242 contre 1 778 968. Avec la forme linéaire et le même σ², on obtient 1 778 967,7. | Corriger la phrase du README |
| 2 | README, gradient boosting | L’égalité avec Chain Ladder, sur la seule ancienneté, est fausse avec les réglages par défaut. | 18 208 740 contre 18 680 856. L’égalité demande `l2_regularization=0` et `min_samples_leaf=1`. | Préciser ces réglages |
| 3 | `clark`, paramètre `age_troncature` | Clark lit la courbe à l’âge moyen, soit 234 mois pour une troncature à 240. L’outil n’enlève pas cette demi-année. | 29 139 451 avec 20 ans, 28 925 122 avec 19,5. Clark publie 28 987 633. | Retirer une demi-période, ou l’écrire dans l’aide |
| 4 | `facteur_queue`, puissance inverse | Le facteur dépend de l’horizon, fixé à 100 périodes. Sherman s’arrête à 80 ans. | 1,157 pour 10 périodes, 1,292 pour 100, 1,318 pour 1 000. | Exposer l’horizon dans `chain_ladder` et le justifier |
| 5 | `reseau_neurones` | Le résultat dépend fortement de la graine, sans avertissement. | De 16,4 à 21,8 millions pour les graines 1 à 5. | Moyenner plusieurs graines ou avertir |

**Variantes assumées.** Trois méthodes portent le nom d’un auteur mais s’en éloignent un peu :

- **London Chain** relie deux âges successifs. Selon Clarke (1988), la droite d’origine relie le payé à l’ultime.
- **Séparation de Taylor** divise par le nombre ultime de sinistres, pas par celui estimé à la fin de la première année.
- **Modèle individuel** prévoit directement des montants par horizon, alors que Wüthrich (2018b) simule l’évolution pas à pas.

**Points à valider par Dimitri.**

- [ ] Retenir ou non les cinq corrections proposées.
- [ ] Garder la courbe log-logistique sans troncature comme réglage par défaut de `clark`, ou passer à Weibull.
- [ ] Confirmer la définition de la réserve en cours d’année, qui inclut les sinistres à survenir.

## Bibliographie

Toutes les références ont été retrouvées en ligne, sauf celles des deux dernières listes. Le niveau de lecture est indiqué, car il limite ce que la source peut garantir.

### Texte consulté

La lecture a porté sur les passages utiles, parfois à partir d’un texte numérisé dont les formules sont mal rendues.

- Boor, J. (2006), « [Estimating Tail Development Factors: What to do When the Triangle Runs Out](https://www.casact.org/pubs/forum/06wforum/06w348.pdf) », *CAS Forum*, hiver 2006, 345-390.
- Bornhuetter, R. L. et Ferguson, R. E. (1972), « [The Actuary and IBNR](https://www.casact.org/sites/default/files/database/proceed_proceed72_72181.pdf) », *Proceedings of the CAS*, LIX, 181-195.
- Brosius, E. (1993), « [Loss Development Using Credibility](https://casact.org/sites/default/files/database/studynotes_brosius6.pdf) », note d’étude CAS.
- Casualty Actuarial Society, « [Actuarial Expertise](https://ar.casact.org/?p=2073) », *Actuarial Review*, article sur la méthode de De Vylder.
- Charpentier, A., « [Actuariat de l’assurance non-vie, n° 10](https://www.slideshare.net/charthur/slides-ensae201610) », cours ENSAE, diapositives 92-100.
- Clark, D. R. (2003), « [LDF Curve-Fitting and Stochastic Reserving: A Maximum Likelihood Approach](https://www.casact.org/pubs/forum/03fforum/03ff041.pdf) », *CAS Forum*, automne 2003.
- Clarke, H. (1988), « [Recent Developments in Reserving for Losses in the London Reinsurance Market](https://www.casact.org/pubs/forum/88fforum/88ff025.pdf) », *CAS Forum*, automne 1988.
- England, P. D. et Verrall, R. J. (2002), « [Stochastic Claims Reserving in General Insurance](https://www.actuaries.org.uk/system/files/documents/pdf/sm0201.pdf) », *British Actuarial Journal*, 8(3), 443-518. Les pages et sections citées sont celles de la version présentée en séance.
- Gluck, S. M. (1997), « [Balancing Development and Trend in Loss Reserve Analysis](https://casact.org/sites/default/files/database/proceed_proceed97_97482.pdf) », *Proceedings of the CAS*, LXXXIV, 482 et suivantes.
- Mack, T. (1994), « [Measuring the Variability of Chain Ladder Reserve Estimates](https://www.mnb.hu/letoltes/szkonz031mack.pdf) », *CAS Forum*, printemps 1994.
- Mack, T. (2000), « [Credible Claims Reserves: The Benktander Method](https://www.casact.org/library/astin/vol30no2/333.pdf) », *ASTIN Bulletin*, 30(2), 333-347.
- Merz, M. et Wüthrich, M. V. (2008), « [Modeling the Claims Development Result for Solvency Purposes](https://www.casact.org/pubs/forum/08fforum/21merz_wuetrich.pdf) », *CAS E-Forum*, automne 2008, 542-568.
- Richman, R. et Wüthrich, M. V. (2026), « [From Chain-Ladder to Individual Claims Reserving](https://arxiv.org/pdf/2602.15385) », arXiv 2602.15385.
- Shapland, M. R. (2016), *[Using the ODP Bootstrap Model: A Practitioner’s Guide](https://www.casact.org/sites/default/files/2021-03/7_Shapland.pdf)*, CAS Monograph n° 4.
- Sherman, R. E. (1984), « [Extrapolating, Smoothing and Interpolating Development Factors](https://casact.org/sites/default/files/database/proceed_proceed84_84122.pdf) », *Proceedings of the CAS*, 122-155.
- Stanard, J. N. (1985), « [A Simulation Test of Prediction Errors of Loss Reserve Estimation Techniques](https://www.casact.org/pubs/proceed/proceed85/85124.pdf) », *Proceedings of the CAS*, 124 et suivantes.
- Taylor, G. C. (1977), « [Separation of Inflation and Other Effects from the Distribution of Non-Life Insurance Claim Delays](https://www.casact.org/library/astin/vol9no1and2/219.pdf) », *ASTIN Bulletin*, 9(1-2), 219-230.
- Wüthrich, M. V. (2018a), « [Neural networks applied to chain-ladder reserving](https://link.springer.com/article/10.1007/s13385-018-0184-4) », *European Actuarial Journal*, 8(2), 407-436. Lu dans sa [prépublication de 2017](https://actuaries.org/app/uploads/2025/06/AFIR_PAPER__Wuthrich.pdf).

### Résumé, sommaire ou notice seulement

- Ashe, F. R. et Taylor, G. C., « [Second Moments of Estimates of Outstanding Claims](https://casact.org/abstract/second-moments-estimates-outstanding-claims) », triangle de référence. Paru dans le *Journal of Econometrics*, 23, 37-61, 1983. Notice.
- Benjamin, S. et Eagles, L. M. (1986), « [Reserves in Lloyd’s and the London Market](https://www.casact.org/abstract/reserves-lloyds-and-london-market) », *Journal of the Institute of Actuaries*, 113, 197-256. Résumé.
- Breiman, L. (2001), « [Random Forests](https://dx.doi.org/10.1023/A%3A1010933404324) », *Machine Learning*, 45, 5-32. Résumé.
- De Vylder, F. (1978), « [Estimation of IBNR Claims by Least Squares](https://www.casact.org/abstract/estimation-ibnr-claims-least-squares) », *Bulletin de l’Association suisse des actuaires*, p. 249. Notice.
- England, P. et Verrall, R. (1999), « [Analytic and bootstrap estimates of prediction errors in claims reserving](https://ideas.repec.org/a/eee/insuma/v25y1999i3p281-293.html) », *Insurance: Mathematics and Economics*, 25(3), 281-293. Notice.
- Friedland, J. (2010), *[Estimating Unpaid Claims Using Basic Techniques](https://www.casact.org/library/studynotes/Friedland_estimating.pdf)*, Casualty Actuarial Society. Sommaire et premiers chapitres ; les chapitres 7 à 11 n’ont pas pu être lus.
- Friedman, J. H. (2001), « [Greedy function approximation: A gradient boosting machine](https://www.doi.org/10.1214/AOS/1013203451) », *Annals of Statistics*, 29(5), 1189-1232. Résumé.
- Kremer, E. (1982), « [IBNR Claims and the Two-Way Model of ANOVA](https://www.casact.org/abstract/ibnr-claims-and-two-way-model-anova) », *Scandinavian Actuarial Journal*, 47-55. Notice.
- Mack, T. (1993), « [Distribution-free Calculation of the Standard Error of Chain Ladder Reserve Estimates](https://econpapers.repec.org/RePEc:cup:astinb:v:23:y:1993:i:02:p:213-225_01) », *ASTIN Bulletin*, 23(2), 213-225. Résumé.
- MathWorks, « [Overview of Claims Estimation Methods for Non-Life Insurance](https://ch.mathworks.com/help/risk/overview-of-claims-estimation-for-non-life-insurance.html) ». Documentation en ligne.
- Renshaw, A. E. et Verrall, R. J. (1998), « [A Stochastic Model Underlying the Chain-Ladder Technique](https://ideas.repec.org/a/cup/bracjl/v4y1998i04p903-923_00.html) », *British Actuarial Journal*, 4(4), 903-923. Résumé.
- Wüthrich, M. V. (2018b), « [Machine learning in individual claims reserving](https://ideas.repec.org/a/taf/sactxx/v2018y2018i6p465-480.html) », *Scandinavian Actuarial Journal*, 2018(6), 465-480. Résumé.

### Cité par un autre auteur

- Benktander (1976) et Hovinen (1981), d’après Mack (2000).
- Bühlmann (1983), texte non publié, d’après Stanard (1985).

### Source à trouver

- Taux d’écoulement moyen sur cinq ans (fiche 7) et Bornhuetter-Ferguson sans primes (fiche 8), sous la forme exacte retenue par le projet.
- Gradient boosting et forêt aléatoire appliqués aux taux d’un triangle agrégé (fiches 21 et 22).
