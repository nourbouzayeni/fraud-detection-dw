"""
Exploration du dataset IEEE-CIS Fraud Detection (Phase 1).

Emplacement : src/exploration/explore_ieee.py
Lancement   : python src/exploration/explore_ieee.py   (depuis la racine du projet)

Sorties dans reports/exploration/ :
  - missing_transaction.csv / missing_identity.csv
  - fraud_by_<colonne>.csv
  - graphiques .png
  - fiche_sources.md (a copier dans le rapport)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")  # pas de fenetre, on sauvegarde les images
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import IEEE_IDENTITY, IEEE_TRANSACTION, REPORTS_EXPLORATION

REPORTS_EXPLORATION.mkdir(parents=True, exist_ok=True)
OUT = REPORTS_EXPLORATION

# Mettre un entier (ex. 100_000) pour tester sur un echantillon si la RAM est limitee
NROWS = None


def titre(txt):
    print("\n" + "=" * 70)
    print(txt)
    print("=" * 70)


def charger(path, nrows=NROWS):
    """Charge un CSV et reduit la memoire (float64 -> float32, int64 -> int32)."""
    df = pd.read_csv(path, nrows=nrows, low_memory=False)
    for col in df.select_dtypes("float64").columns:
        df[col] = df[col].astype("float32")
    for col in df.select_dtypes("int64").columns:
        df[col] = pd.to_numeric(df[col], downcast="integer")
    return df


def rapport_manquants(df, nom):
    miss = (df.isna().mean() * 100).round(2).sort_values(ascending=False)
    miss.rename("pct_manquant").to_csv(OUT / f"missing_{nom}.csv")
    print(f"\nColonnes avec >50 % de valeurs manquantes : {(miss > 50).sum()} / {df.shape[1]}")
    print("Top 10 :")
    print(miss.head(10).to_string())
    return miss


def fraude_par(df, col, top=15):
    t = (
        df.groupby(col, dropna=False)["isFraud"]
        .agg(nb_transactions="count", nb_fraudes="sum", taux_fraude="mean")
        .sort_values("nb_transactions", ascending=False)
        .head(top)
    )
    t["taux_fraude"] = (t["taux_fraude"] * 100).round(2)
    t.to_csv(OUT / f"fraud_by_{col}.csv")
    print(f"\nFraude par {col} :")
    print(t.to_string())
    return t


# ----------------------------------------------------------------------
# 1. Chargement
# ----------------------------------------------------------------------
titre("1. CHARGEMENT")
tr = charger(IEEE_TRANSACTION)
idt = charger(IEEE_IDENTITY)
print(f"Transactions : {tr.shape[0]:,} lignes x {tr.shape[1]} colonnes "
      f"({tr.memory_usage(deep=True).sum() / 1e6:.0f} Mo en memoire)")
print(f"Identites    : {idt.shape[0]:,} lignes x {idt.shape[1]} colonnes")

# ----------------------------------------------------------------------
# 2. Qualite : doublons, valeurs manquantes
# ----------------------------------------------------------------------
titre("2. QUALITE DES DONNEES")
dup_tr = tr["TransactionID"].duplicated().sum()
dup_id = idt["TransactionID"].duplicated().sum()
print(f"Doublons TransactionID : transaction={dup_tr}, identity={dup_id}")

print("\n--- Valeurs manquantes : transactions ---")
miss_tr = rapport_manquants(tr, "transaction")
print("\n--- Valeurs manquantes : identite ---")
miss_id = rapport_manquants(idt, "identity")

fig, ax = plt.subplots(figsize=(9, 4))
ax.hist(miss_tr.values, bins=20, color="#1f4e9c")
ax.set_xlabel("% de valeurs manquantes")
ax.set_ylabel("Nombre de colonnes")
ax.set_title("Distribution des valeurs manquantes (transactions)")
fig.tight_layout()
fig.savefig(OUT / "missing_distribution.png", dpi=150)
plt.close(fig)

# ----------------------------------------------------------------------
# 3. Jointure transaction <-> identite
# ----------------------------------------------------------------------
titre("3. COUVERTURE DE LA JOINTURE")
df = tr.merge(idt, on="TransactionID", how="left", indicator=True)
couverture = (df["_merge"] == "both").mean() * 100
print(f"Transactions avec identite associee : {couverture:.1f} %")
df["a_identite"] = (df["_merge"] == "both").astype(int)
print("\nTaux de fraude selon la presence d'une identite :")
print((df.groupby("a_identite")["isFraud"].mean() * 100).round(2).to_string())

# ----------------------------------------------------------------------
# 4. Desequilibre des classes
# ----------------------------------------------------------------------
titre("4. TAUX DE FRAUDE")
taux = df["isFraud"].mean() * 100
nb_f = int(df["isFraud"].sum())
print(f"Fraudes : {nb_f:,} / {len(df):,} = {taux:.2f} %")
print(f"Ratio normal/fraude : {(len(df) - nb_f) / nb_f:.1f} pour 1")

fig, ax = plt.subplots(figsize=(5, 4))
df["isFraud"].value_counts().sort_index().plot.bar(ax=ax, color=["#1f4e9c", "#c0392b"])
ax.set_xticklabels(["Legitime", "Fraude"], rotation=0)
ax.set_title(f"Desequilibre des classes (fraude = {taux:.2f} %)")
fig.tight_layout()
fig.savefig(OUT / "class_imbalance.png", dpi=150)
plt.close(fig)

# ----------------------------------------------------------------------
# 5. Montants
# ----------------------------------------------------------------------
titre("5. MONTANTS (TransactionAmt)")
print(df.groupby("isFraud")["TransactionAmt"].describe().round(2).to_string())
print(f"\nMontants <= 0 : {(df['TransactionAmt'] <= 0).sum()}")

fig, ax = plt.subplots(figsize=(9, 4))
for val, lab, c in [(0, "Legitime", "#1f4e9c"), (1, "Fraude", "#c0392b")]:
    ax.hist(np.log1p(df.loc[df["isFraud"] == val, "TransactionAmt"]),
            bins=60, alpha=0.6, density=True, label=lab, color=c)
ax.set_xlabel("log(1 + montant)")
ax.set_title("Distribution des montants")
ax.legend()
fig.tight_layout()
fig.savefig(OUT / "amount_distribution.png", dpi=150)
plt.close(fig)

# ----------------------------------------------------------------------
# 6. Temps (TransactionDT = secondes depuis une origine inconnue)
# ----------------------------------------------------------------------
titre("6. DIMENSION TEMPS (TransactionDT)")
duree_jours = (df["TransactionDT"].max() - df["TransactionDT"].min()) / 86400
print(f"Periode couverte : {duree_jours:.0f} jours")
DATE_DEPART = pd.Timestamp("2017-12-01")  # hypothese a documenter dans le rapport
df["datetime"] = DATE_DEPART + pd.to_timedelta(df["TransactionDT"], unit="s")
df["heure"] = df["datetime"].dt.hour
df["jour_semaine"] = df["datetime"].dt.dayofweek
print(f"Plage reconstruite : {df['datetime'].min()} -> {df['datetime'].max()}")

fraud_h = df.groupby("heure")["isFraud"].mean() * 100
print("\nTaux de fraude par heure (%) :")
print(fraud_h.round(2).to_string())

fig, ax = plt.subplots(figsize=(9, 4))
fraud_h.plot.bar(ax=ax, color="#1f4e9c")
ax.set_ylabel("Taux de fraude (%)")
ax.set_xlabel("Heure")
ax.set_title("Taux de fraude par heure (date de depart fictive)")
fig.tight_layout()
fig.savefig(OUT / "fraud_by_hour.png", dpi=150)
plt.close(fig)

# ----------------------------------------------------------------------
# 7. Fraude par variable categorielle
# ----------------------------------------------------------------------
titre("7. FRAUDE PAR CATEGORIE")
for col in ["ProductCD", "card4", "card6", "DeviceType", "P_emaildomain"]:
    if col in df.columns:
        fraude_par(df, col)

# ----------------------------------------------------------------------
# 8. Candidats pour un identifiant client
# ----------------------------------------------------------------------
titre("8. CANDIDATS POUR LA DIMENSION CLIENT")
for col in ["card1", "card2", "addr1", "P_emaildomain"]:
    print(f"{col:15s} valeurs distinctes = {df[col].nunique():>8,}  "
          f"manquantes = {df[col].isna().mean() * 100:5.1f} %")
df["client_cle"] = (
    df["card1"].astype(str) + "_" + df["addr1"].astype(str) + "_" + df["P_emaildomain"].astype(str)
)
print(f"\nCle composee card1+addr1+email : {df['client_cle'].nunique():,} clients potentiels")

# ----------------------------------------------------------------------
# 9. Fiche de sources (a copier dans le rapport)
# ----------------------------------------------------------------------
titre("9. FICHE DE SOURCES")
fiche = f"""# Fiche de sources : IEEE-CIS Fraud Detection

| Attribut | train_transaction.csv | train_identity.csv |
|---|---|---|
| Format | CSV | CSV |
| Lignes | {tr.shape[0]:,} | {idt.shape[0]:,} |
| Colonnes | {tr.shape[1]} | {idt.shape[1]} |
| Cle de jointure | TransactionID | TransactionID |
| Doublons sur la cle | {dup_tr} | {dup_id} |
| Colonnes > 50 % manquantes | {(miss_tr > 50).sum()} | {(miss_id > 50).sum()} |
| Proprietaire | Vesta Corporation (Kaggle) | Vesta Corporation (Kaggle) |
| Sensibilite RGPD | Anonymise | Anonymise |

## Indicateurs cles
- Taux de fraude : {taux:.2f} % ({nb_f:,} fraudes)
- Couverture de la jointure (transactions avec identite) : {couverture:.1f} %
- Periode couverte : {duree_jours:.0f} jours (date de depart fictive : {DATE_DEPART.date()})
- Montant moyen : {df['TransactionAmt'].mean():.2f} | median : {df['TransactionAmt'].median():.2f}

## Points d'attention
- Forte proportion de valeurs manquantes, surtout dans les colonnes id_* et V*.
- TransactionDT est un delta en secondes, pas une vraie date.
- Aucun identifiant client explicite : reconstruction a partir de card1, addr1, P_emaildomain.
"""
(OUT / "fiche_sources.md").write_text(fiche, encoding="utf-8")
print(fiche)
print(f"\nTous les resultats sont dans : {OUT}")
