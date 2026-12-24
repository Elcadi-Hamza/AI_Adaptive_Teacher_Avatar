KIT DE TEST EXTERNE OCR - P1

8 PNG numériques créés par rendu mathématique déterministe (Matplotlib / DejaVu Sans).
Le jeu d'entraînement utilise la police STIX ; les PNG fournis restent synthétiques.
Les huit labels ont été comparés aux 5 000 équations du CSV du projet : aucune
correspondance exacte après suppression des espaces et normalisation des exposants simples.
radical_01 a été remplacée par sqrt{5x+11}=6 pour éviter une duplication de l'entraînement.

INSTRUCTIONS
1. Fusionner le dossier real_world avec deep-learning/evaluation/real_world/.
2. Les 8 PNG sont dans images/digital/.
3. Ouvrir ou imprimer Feuille_a_photographier.pdf, puis photographier chaque équation
   séparément. Enregistrer dans images/photographed/ sous les mêmes noms de base
   (par ex. linear_01.jpg). Isoler l'équation, sans libellé ou informations privées.
4. Réécrire à la main les mêmes huit équations et photographier chacune.
   Enregistrer dans images/handwritten/ sous les mêmes noms (jpg ou png).
5. equations.csv contient les huit références LaTeX. Les annotations des 24 images
   seront générées après la collecte pour tenir compte des extensions réelles.
6. Les photos réelles et manuscrites ne sont PAS générées dans ce kit.
   Ne pas utiliser ces images test pour ajuster ou réentraîner le modèle.

Le protocole est un test apparié de 8 équations dans 3 conditions, pas 24 équations indépendantes.
