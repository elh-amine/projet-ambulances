"""
Étape A8 : formules théoriques de la file M/M/c (Erlang-C).

Servent de référence pour vérifier le simulateur sur un cas simplifié :
une zone, une base, c ambulances, trajet nul (le service est alors
purement exponentiel et le système est exactement une file M/M/c).

Unités : lam et mu dans la même unité de temps (ici, par minute),
seuil et trajet en minutes.
"""

import math


def erlang_c(c, a):
    """
    Probabilité qu'un appel attende dans une file M/M/c.

    c : nombre de serveurs (ambulances)
    a : charge offerte = lam / mu, avec 0 <= a < c (système stable)
    """
    if c <= 0 or a < 0 or a >= c:
        raise ValueError("Le système doit être stable : 0 <= a < c.")

    somme = sum(a**k / math.factorial(k) for k in range(c))
    terme = (a**c / math.factorial(c)) * c / (c - a)

    return terme / (somme + terme)


def attente_moyenne(c, lam, mu):
    """Temps moyen d'attente en file Wq = C(c, a) / (c mu - lam)."""
    return erlang_c(c, lam / mu) / (c * mu - lam)


def probabilite_couverture(c, lam, mu, seuil, trajet=0.0):
    """
    P(attente + trajet <= seuil) pour une file M/M/c.

    En M/M/c, P(Wq > t) = C(c, a) * exp(-(c mu - lam) t).
    """
    if trajet > seuil:
        return 0.0

    return 1 - erlang_c(c, lam / mu) * math.exp(-(c * mu - lam) * (seuil - trajet))


def utilisation(c, lam, mu):
    """Taux d'occupation moyen des serveurs rho = lam / (c mu)."""
    return lam / (c * mu)


if __name__ == "__main__":
    # Cas de référence utilisé dans tests/test_validation_erlang.py
    c, lam, mu = 3, 2 / 60, 1 / 60
    print("M/M/3, lambda = 2/h, service moyen = 60 min")
    print(f"  Probabilité d'attente : {100 * erlang_c(c, lam / mu):.2f} %")
    print(f"  Attente moyenne       : {attente_moyenne(c, lam, mu):.2f} min")
    print(f"  Utilisation           : {100 * utilisation(c, lam, mu):.2f} %")
    print(f"  Couverture à 10 min   : {100 * probabilite_couverture(c, lam, mu, 10):.2f} %")
    print(f"  Couverture à 20 min   : {100 * probabilite_couverture(c, lam, mu, 20):.2f} %")
