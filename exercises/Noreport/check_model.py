import pickle
import pandas as pd

with open('pcos_rf_model.pkl', 'rb') as f:
    model = pickle.load(f)

print("Model Type:", type(model))
if hasattr(model, 'feature_names_in_'):
    print("Feature Names:", model.feature_names_in_)
elif hasattr(model, 'n_features_in_'):
    print("Number of Features:", model.n_features_in_)
