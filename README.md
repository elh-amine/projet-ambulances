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