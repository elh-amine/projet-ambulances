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



https://github.com/elh-amine/projet-ambulances.git

git remote add origin https://github.com/elh-amine/projet-ambulances.git
git push -u origin main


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
