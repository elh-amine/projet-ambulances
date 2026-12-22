#docs_struct

projet-ambulances/
├── data/
│   ├── raw/dataset.xlsx        # fichier original, jamais modifié
│   └── processed/              # données propres générées
├── src/
│   ├── __init__.py             # fichier vide
│   ├── donnees.py              # A1 : lecture Excel + répartition de la flotte
│   ├── simulation.py           # A2 à A6 : appels, ambulances, dispatcher, interventions
│   ├── mesures.py              # A7 : couverture, attente, occupation, IC 95 %
│   └── erlang.py               # A8 : formule M/M/c
├── tests/                      # A8 : tests pytest
├── notebooks/                  # exploration, traçage, graphiques
├── results/                    # tableaux et figures
├── config.yaml                 # tous les paramètres
├── pytest.ini                  # contient : [pytest]  pythonpath = .
└── requirements.txt





Configuration M/M/3
Paramètre	                                              Valeur
Nombre de bases	                                        1
Nombre de zones	                                        1
Ambulances ALS	                                        3
Ambulances BLS	                                        3
Arrivées par type	                                      2 appels/heure
Service moyen	                                          60 minutes
Temps de trajet	                                        0 minute
Durée de chauffe	                                      1 jour
Durée de mesure	                                        90 jours
Résultats théoriques
Indicateur	                                            Valeur
Utilisation des ambulances	                            66,67 %
Probabilité d'attente	                                  44,44 %
Attente moyenne	                                        26,67 min
Appels couverts ALS	                                    62,38 %
Appels couverts BLS	                                    68,16 %




### A9.5 – Vérification de la loi de Little

La cohérence du modèle de simulation a été vérifiée à l'aide de la loi de Little :

\[
L=\lambda W
\]

où \(L\) représente le nombre moyen d'ambulances occupées, \(\lambda\) le débit moyen des interventions affectées et \(W\) la durée moyenne d'occupation d'une ambulance.

L'expérience a été réalisée sur 10 réplications indépendantes, avec une période de chauffe de 2 jours et une période de mesure de 90 jours.

Les résultats obtenus sont les suivants :

| Indicateur | ALS | BLS |
|---|---:|---:|
| \(L\) mesuré | 1,9801 | 3,4672 |
| \(\lambda W\) | 1,9798 | 3,4676 |
| Erreur relative moyenne | 0,05 % | 0,03 % |

Les deux estimations présentent une très forte concordance. L'erreur relative moyenne reste inférieure à 0,1 % pour les deux types d'ambulances.

Cette vérification confirme la cohérence des calculs de débit, de durée d'occupation et de disponibilité des ressources dans le modèle de simulation.




### A7 – Établissement des résultats de référence

Le modèle de simulation a été évalué à travers 30 réplications indépendantes, chacune comprenant une période de chauffe de 2 jours et une période de mesure de 90 jours.

Les résultats indiquent un taux de couverture moyen de 35,615 % pour les ambulances ALS et de 65,150 % pour les ambulances BLS. Le score global moyen atteint 1,0077, avec un intervalle de confiance à 95 % compris entre 1,0035 et 1,0118.

Aucune attente ni aucun appel non affecté n'ont été observés au cours des réplications. Les taux d'occupation moyens sont respectivement de 10,214 % pour les ALS et de 9,214 % pour les BLS.

Ces résultats constituent la configuration de référence du système, avec une politique de retour des ambulances à leur base d'origine. Ils serviront de point de comparaison pour évaluer les politiques alternatives de redéploiement dynamique.