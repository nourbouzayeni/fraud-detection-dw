import joblib

model = joblib.load("models/best_model.joblib")

print("Nom du modele :", model["nom"])
print("Variables :", model["features"])
print("Seuil risque eleve :", model["seuil_eleve"])
print("Seuil risque moyen :", model["seuil_moyen"])

print("\nModele sauvegarde :")
print(model["modele"])