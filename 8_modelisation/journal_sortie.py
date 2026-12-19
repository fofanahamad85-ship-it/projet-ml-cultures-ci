"""Outils communs aux programmes de 8_modelisation : journal de sortie et option --bloc N.

Exécution complète (sans option) : tout ce qui est affiché est aussi écrit dans
<dossier>/<nom_du_programme>.txt (par défaut 8_modelisation/sorties, utf-8, fichier remplacé à chaque exécution).
Avec --bloc N : seul le bloc N est affiché ; les blocs précédents tournent en silence,
le programme s'arrête après le bloc N, et rien n'est enregistré (ni journal, ni figures, ni résultats).
"""
import argparse
import os
import sys


class _DoubleSortie:
    """Écrit à la fois dans le terminal et dans le fichier journal."""

    def __init__(self, *flux):
        self.flux = flux

    def write(self, texte):
        for f in self.flux:
            f.write(texte)

    def flush(self):
        for f in self.flux:
            f.flush()


class Journal:
    def __init__(self, fichier_programme, dossier="8_modelisation/sorties"):
        parseur = argparse.ArgumentParser(description="Affiche tout le programme, ou seulement un bloc.")
        parseur.add_argument("--bloc", type=int, help="numéro du seul bloc à afficher (rien n'est enregistré)")
        self.bloc_demande = parseur.parse_args().bloc
        self.complet = self.bloc_demande is None          # exécution complète : on enregistre tout
        self.terminal = sys.stdout
        self.silence = open(os.devnull, "w", encoding="utf-8")
        if self.complet:
            nom = os.path.splitext(os.path.basename(fichier_programme))[0]
            os.makedirs(dossier, exist_ok=True)
            self.fichier = open(os.path.join(dossier, nom + ".txt"), "w", encoding="utf-8")
            sys.stdout = _DoubleSortie(self.terminal, self.fichier)
        else:
            sys.stdout = self.silence                     # rien n'est affiché avant le bloc demandé

    def bloc(self, numero):
        """À appeler au début de chaque bloc."""
        if self.complet:
            return
        if numero == self.bloc_demande:
            sys.stdout = self.terminal                    # on affiche le bloc demandé
        elif numero > self.bloc_demande:
            sys.stdout = self.terminal
            sys.exit(0)                                   # bloc demandé terminé : on s'arrête là
        else:
            sys.stdout = self.silence                     # bloc nécessaire au calcul, exécuté sans affichage
