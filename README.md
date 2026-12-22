# Redéploiement dynamique des ambulances — région Fès-Meknès

Projet fédérateur ENSMR, filière Productique.
Simulation à événements discrets (SimPy) du système d'ambulances de la Protection civile
de la région Fès-Meknès : 199 zones de demande, 18 bases, 57 ambulances (19 ALS, 38 BLS).

- **Partie A** (terminée) : simulateur, vérification, validation et résultats de la politique
  de référence « retour à la base d'origine ».
- **Partie B** (à venir) : politique de redéploiement par apprentissage par renforcement.

Données : [Zenodo 6416058](https://zenodo.org/records/6416058) (cas 18 bases, flotte option 1).

---

## Installation

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Commandes, dans l'ordre

| Commande | Étape | Résultat |
|---|---|---|
| `python src/donnees.py` | A1 | Lit l'Excel, contrôle les données, crée `data/processed/` |
| `pytest` | A2–A8 | 27 tests (appels, dispatcher, intervention, Erlang-C, cas extrêmes, trace) |
| `python -m src.main` | A2–A6 | Une simulation détaillée (92 jours) |
| `python -m src.trace` | A8 | Trace d'événements à vérifier à la main → `results/trace_exemple.csv` |
| `python -m src.mesures` | A7 | 30 réplications de la politique de référence → `results/reference_retour_base.csv` |
| `python -m src.validation` | A9 | Tableau de référence (k par base) et test +1,5 appel/h → `results/validation_*.csv` |
| `python -m src.analyse_little` | A9 | Contrôle de cohérence par la loi de Little |
| `python -m src.erlang` | A8 | Valeurs théoriques M/M/3 |

Les scripts `analyse_flotte`, `analyse_reduction_flotte`, `analyse_sensibilite`, `analyse_service`
et `diagnostic` sont des analyses exploratoires complémentaires.

## Structure

```
data/raw/            fichier Excel du dataset (jamais modifié)
data/processed/      données propres générées par donnees.py (non versionnées)
docs/                énoncé et documents de travail
src/donnees.py       A1  lecture Excel, contrôles, répartition initiale de la flotte
src/simulation.py    A2  horloge, générateurs aléatoires, génération des appels
src/ressources.py    A3  ambulances et bases
src/dispatcher.py    A4–A6  ambulance la plus proche, files FIFO, libération, politique de retour, trace
src/intervention.py  A5  déroulement d'une intervention
src/main.py          A2–A7  moteur de simulation paramétrable (executer_simulation)
src/mesures.py       A7  réplications et IC 95 % de la politique de référence
src/erlang.py        A8  formules M/M/c (Erlang-C)
src/trace.py         A8  trace d'événements
src/validation.py    A9  validation contre les valeurs de l'énoncé
tests/               A8  tests pytest
results/             tableaux de résultats
```

## Conventions

- Temps en **minutes**, t = 0 à minuit du jour 1.
- Période : jour 7 h–22 h, nuit 22 h–7 h.
- Indices à partir de 0 : zones 0–198, bases 0–17, type 0 = ALS, 1 = BLS.

## Hypothèses retenues

| Hypothèse | Choix | Justification |
|---|---|---|
| Couverture | attente en file + trajet ≤ 10 min (ALS) / 20 min (BLS) | Étape A5 de l'énoncé |
| Temps de service | trajet aller + exponentielle de moyenne 40 / 60 / 80 min selon la province (`service_inclut_trajet=False`) | Plus proche du tableau de référence de l'énoncé pour k = 1 (variante testée en A9) |
| Table 6 du dataset | non utilisée | L'énoncé impose les moyennes par province |
| Flotte | constante : 19 ALS, 38 BLS (option 1, valeur de jour) | Version de base de l'énoncé |
| Répartition initiale | 1 ALS et 2 BLS minimum par base, le reste au prorata de la demande du bassin (zones dont la base est la plus proche), au plus 5 par type | Aucune base vide ; Taounate (49 zones) reste desservie |
| Durée | 2 jours de mise en régime + 90 jours mesurés | Énoncé |
| Aléatoire | un générateur indépendant par usage (délais, zones, services) | Mêmes appels pour toutes les politiques à graine égale (comparaisons appariées) |

## Résultats de la partie A

### Vérification (A8)

**File M/M/3** (1 zone, 1 base, 3 ambulances, 2 appels/h, service 60 min, trajet nul) :
la simulation retrouve la probabilité d'attente (44,4 %), l'attente moyenne (26,7 min),
la couverture (62,4 % à 10 min, 68,2 % à 20 min) et l'utilisation (66,7 %).

**Cas extrêmes** : avec une flotte illimitée, chaque appel est servi sans attente depuis la base
la plus proche, et la couverture atteint le plafond théorique (41,0 % ALS, 65,8 % BLS) ;
avec une seule ambulance par type, la file s'allonge avec la durée simulée.

### Validation (A9), 10 réplications, IC 95 %

**Même nombre k d'ambulances de chaque type dans chaque base :**

| k | Énoncé ALS / BLS | Simulation ALS / BLS |
|---|---|---|
| 1 | 33,6 % / 52,3 % | 34,5 % / 51,3 % |
| 2 | 40,1 % / 64,3 % | 40,8 % / 64,2 % |
| 3 | 40,9 % / 65,8 % | 41,5 % / 65,7 % |
| 4 | 41,4 % / 66,0 % | 41,5 % / 65,8 % |

**+1,5 appel/h sur chaque taux régional** (flotte option 1) : ALS 36,0 → 31,5 %,
BLS 65,3 → 64,8 %. La couverture baisse comme dans l'énoncé (ALS 36,7 → 30,6 %, BLS 63,0 → 59,4 %).

**Loi de Little** (nombre moyen d'ambulances occupées) : ALS 1,980 mesuré contre 1,980 = λW ;
BLS 3,467 contre 3,468.

### Politique de référence : retour à la base d'origine (A7), 30 réplications

| Indicateur | Moyenne | IC 95 % |
|---|---|---|
| Couverture ALS (≤ 10 min) | 35,6 % | ± 0,3 |
| Couverture BLS (≤ 20 min) | 65,2 % | ± 0,2 |
| **Score global (ALS + BLS)** | **1,008** | [1,004 ; 1,012] |
| Attente moyenne en file | 0 min | — |
| Occupation ALS / BLS | 10,2 % / 9,2 % | — |

Avec cette flotte et une charge d'environ 2 ambulances occupées sur 19 (ALS), une file ne se forme
quasiment jamais : l'attente est nulle et la couverture dépend presque uniquement de la position
des ambulances libres. C'est ce levier que le redéploiement dynamique (partie B) cherchera à exploiter.

## Limites du modèle

- Aucune donnée réelle de couverture pour comparer le modèle à la réalité.
- Les hôpitaux ne sont pas modélisés ; les temps de trajet sont des moyennes par période.
- Le temps de service ne dépend pas de la distance parcourue.
- Le temps de traitement de l'appel par le centre n'est pas compté.
