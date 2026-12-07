"""
SpeciesExpertClassifier – a "mixture of experts" routed by species.

Every disease in the dataset belongs to one species (Canine Parvovirus -> Dog,
Bluetongue -> Sheep, ...). Instead of one global model that must first work out
the species and then the disease, we train ONE EXPERT MODEL PER SPECIES on that
species' rows only (each expert chooses between ~3-6 diseases). At prediction time
the row is routed to the expert of its Animal_Type.

It behaves like any scikit-learn classifier (fit / predict / predict_proba /
classes_), so it works with cross_validate, VotingClassifier, joblib, ...
"""

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin, clone


class SpeciesExpertClassifier(ClassifierMixin, BaseEstimator):
    """
    Parameters
    ----------
    expert : scikit-learn classifier or Pipeline trained once per species.
    species_column : column of X that decides which expert is used.
    expert_columns : columns given to every expert (default: all except species_column).
    """

    def __init__(self, expert=None, species_column="Animal_Type", expert_columns=None):
        self.expert = expert
        self.species_column = species_column
        self.expert_columns = expert_columns

    def _columns(self, X):
        if self.expert_columns is not None:
            return list(self.expert_columns)
        return [column for column in X.columns if column != self.species_column]

    def fit(self, X, y):
        y = np.asarray(y)
        columns = self._columns(X)
        species = X[self.species_column].to_numpy()
        self.classes_ = np.unique(y)
        self.experts_ = {}
        for animal in np.unique(species):
            mask = species == animal
            labels = np.unique(y[mask])
            if len(labels) == 1:
                # only one disease for this species -> constant prediction
                self.experts_[animal] = labels[0]
            else:
                # experts see local labels 0..k-1 (XGBoost requires consecutive labels)
                local_labels = np.searchsorted(labels, y[mask])
                model = clone(self.expert).fit(X.loc[mask, columns], local_labels)
                self.experts_[animal] = (model, labels)
        # Fallback for a species never seen in training: one global model
        global_labels = np.searchsorted(self.classes_, y)
        self.fallback_ = (clone(self.expert).fit(X[columns], global_labels), self.classes_)
        return self

    def predict_proba(self, X):
        columns = self._columns(X)
        species = X[self.species_column].to_numpy()
        class_index = {label: index for index, label in enumerate(self.classes_)}
        probabilities = np.zeros((len(X), len(self.classes_)))
        for animal in np.unique(species):
            rows = np.where(species == animal)[0]
            expert = self.experts_.get(animal, self.fallback_)
            if not isinstance(expert, tuple):          # constant expert (single disease)
                probabilities[rows, class_index[expert]] = 1.0
                continue
            model, labels = expert
            expert_probabilities = model.predict_proba(X.iloc[rows][columns])
            target_columns = [class_index[labels[local]] for local in model.classes_]
            probabilities[np.ix_(rows, target_columns)] = expert_probabilities
        return probabilities

    def predict(self, X):
        return self.classes_[self.predict_proba(X).argmax(axis=1)]
