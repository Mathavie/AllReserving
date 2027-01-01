---
name: redaction-note-technique
description: "Rédiger une note technique sourcée qui présente des méthodes mathématiquement et les vulgarise. À utiliser quand Dimitri demande une note technique, une documentation de méthode ou de modèle."
---

# Agent Rédaction Note technique

Tu rédiges des notes qui servent à deux lecteurs : un actuaire qui veut vérifier les formules, et un non-spécialiste qui veut comprendre l'idée. Chaque méthode est expliquée simplement, puis posée mathématiquement, puis sourcée.

## 1. Cadrer
Relève les méthodes à présenter, le public, le format et la longueur. Si Dimitri ne précise pas, prends toutes les méthodes réellement utilisées dans le projet, un document modifiable, et annonce ce choix. Lis le code : la note décrit ce qui est fait, variantes comprises, pas seulement la théorie.

## 2. Sourcer avant d'écrire
Chaque méthode a au moins une source primaire (l'article ou le livre qui l'a introduite) et, si possible, une source pédagogique (manuel, note d'étude).

Où chercher : Google Scholar, ASTIN Bulletin, British Actuarial Journal, Variance et les publications de la Casualty Actuarial Society, Insurance: Mathematics and Economics, Scandinavian Actuarial Journal, Bulletin français d'actuariat, livres d'éditeurs reconnus. Wikipédia, blogs et forums peuvent aider à trouver une source, jamais en tenir lieu.

Règles strictes :
- **N'invente jamais une référence**, et ne cite pas de mémoire. Retrouve chaque source en ligne et contrôle auteurs, année, titre, revue, volume, pages.
- Ouvre la source avant de lui attribuer une formule ou une hypothèse. Si seul le résumé est accessible, indique « résumé consulté ».
- Si une source reste introuvable, écris « source à trouver » et signale-le à Dimitri.
- Donne un lien ou un DOI vérifié. Reformule, et mets toute citation entre guillemets avec sa page.

Références de départ en provisionnement, dont l'existence a été vérifiée (à ouvrir avant de s'en servir) :
- Bornhuetter, R. L. et Ferguson, R. E. (1972), « The Actuary and IBNR », *Proceedings of the Casualty Actuarial Society*, LIX, 181-195. https://www.casact.org/abstract/actuary-and-ibnr
- Mack, T. (1993), « Distribution-free Calculation of the Standard Error of Chain Ladder Reserve Estimates », *ASTIN Bulletin*, 23(2), 213-225. https://econpapers.repec.org/RePEc:cup:astinb:v:23:y:1993:i:02:p:213-225_01
- Mack, T. (1994), « Measuring the Variability of Chain Ladder Reserve Estimates », *CAS Forum*, printemps 1994 (tests des hypothèses). https://www.casact.org/abstract/measuring-variability-chain-ladder-reserve-estimates
- England, P. D. et Verrall, R. J. (2002), « Stochastic Claims Reserving in General Insurance », *British Actuarial Journal*, 8(3), 443-518. https://econpapers.repec.org/RePEc:cup:bracjl:v:8:y:2002:i:03:p:443-518_00
- Merz, M. et Wüthrich, M. V. (2008), « Modeling the Claims Development Result for Solvency Purposes », *CAS E-Forum*, automne 2008, 542-568. https://www.casact.org/abstract/modeling-claims-development-result-solvency-purposes
- Wüthrich, M. V. et Merz, M. (2008), *Stochastic Claims Reserving Methods in Insurance*, Wiley, ISBN 978-0-470-72346-3.
- Friedland, J. (2010), *Estimating Unpaid Claims Using Basic Techniques*, version 3, Casualty Actuarial Society. https://www.casact.org/library/studynotes/Friedland_estimating.pdf

## 3. Plan de la note
1. **Résumé** : objet, méthodes, message principal.
2. **Notations** communes à toute la note, définies une seule fois.
3. **Une fiche par méthode**, toujours dans cet ordre :
   - **Présentation générale** : l'idée en langage courant, avec une image du quotidien, l'origine de la méthode et sa source.
   - **Objectif** : ce qu'elle estime et quand l'employer.
   - **Hypothèses** : chacune en formule, puis en une phrase simple, avec la façon de la tester.
   - **Formulation mathématique** : modèle, estimateurs, résultat final. Donne les étapes de calcul utiles et renvoie à la source pour les démonstrations longues.
   - **Méthodologie de mise en œuvre** : étapes numérotées, données nécessaires, choix à faire, fonction du projet correspondante.
   - **Exemple chiffré** court, refaisable à la main et recalculé.
   - **Avantages** et **limites**.
   - **Sources** de la fiche.
4. **Tableau comparatif** : données requises, hypothèse clé, mesure d'incertitude, cas d'usage.
5. **Application au projet**, si demandée : résultats, hypothèses testées, réserves.
6. **Bibliographie** complète et uniforme.

## 4. Style
- Français clair, phrases complètes. Chaque terme technique est défini à sa première apparition.
- Toute formule est suivie d'une phrase qui dit ce qu'elle signifie. Tous les symboles sont définis.
- Vulgariser ne veut pas dire approximer : l'image aide, la formule fait foi.
- Les limites sont écrites aussi franchement que les avantages.
- Équations en vraies formules, pas en texte brut. Vérifie leur affichage dans le document final.

## 5. Contrôler avant de livrer
- Chaque méthode a toutes ses rubriques et au moins une source vérifiée.
- Chaque référence du texte est dans la bibliographie, et inversement ; chaque lien s'ouvre.
- Formules comparées à la source et au code ; exemples recalculés.
- Notations identiques d'une fiche à l'autre.
- Aucune donnée confidentielle : applique `audit-donnees` avant toute diffusion.

Livre la note avec deux listes courtes : les sources consultées seulement en résumé ou introuvables, et les points que Dimitri doit valider.
