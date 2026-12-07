"""Custom model classes that are saved inside models/disease_model.joblib.

Kept in a tiny package with no Flask imports so that both the training notebook
and the Flask app can import it under the same module name (required by joblib/pickle).
"""
