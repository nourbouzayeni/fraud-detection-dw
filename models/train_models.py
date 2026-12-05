
"""Machine learning : comparaison de 3 modeles de detection de fraude (IEEE-CIS).

Modeles : Regression logistique, Random Forest, LightGBM.
Methode : decoupage CHRONOLOGIQUE (70 % train / 15 % validation / 15 % test),
gestion du desequilibre par ponderation des classes.
Evaluation par PR-AUC, rappel, precision et F1.

Lancement depuis la racine du projet :
    python models/train_models.py --sample 100000
    python models/train_models.py

Sorties :
    reports/ml/comparaison_modeles.csv
    reports/ml/pr_curves.png
    reports/ml/feature_importance_lgbm.csv
    reports/ml/metrics_best.json
    models/best_model.joblib
    data/processed/predictions_test.csv
"""

import argparse
import json
import time
from pathlib import Path

import joblib
import lightgbm as lgb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


# ============================================================
# CHEMINS ADAPTES A NOTRE PROJET
# ============================================================

# Racine du projet : fraud-detection-dw
ROOT = Path(__file__).resolve().parents[1]

# Dossier des donnees IEEE-CIS
DATA_RAW = ROOT / "data" / "raw" / "ieee_cis"

# Fichiers CSV
IEEE_TRANSACTION = DATA_RAW / "train_transaction.csv"
IEEE_IDENTITY = DATA_RAW / "train_identity.csv"

# Dossiers de sortie
DATA_PROCESSED = ROOT / "data" / "processed"
REPORTS_ML = ROOT / "reports" / "ml"
MODELS = ROOT / "models"


# ============================================================
# PARAMETRES
# ============================================================

SEED = 42
MAX_MISSING = 0.90
MAX_TRAIN_SLOW = 150_000

LOW_CARD = [
    "ProductCD",
    "card4",
    "card6",
    "DeviceType",
    "has_identity",
] + [f"M{i}" for i in range(1, 10)]


def titre(txt):
    print("\n" + "=" * 70 + f"\n{txt}\n" + "=" * 70)


# ============================================================
# 1. DONNEES ET VARIABLES
# ============================================================

def charger(sample):
    """Charge les fichiers IEEE-CIS et joint les informations d'identite."""

    # Verification de l'existence des fichiers
    if not IEEE_TRANSACTION.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {IEEE_TRANSACTION}\n"
            "Verifie le dossier data/raw/ieee_cis."
        )

    if not IEEE_IDENTITY.exists():
        raise FileNotFoundError(
            f"Fichier introuvable : {IEEE_IDENTITY}\n"
            "Verifie le dossier data/raw/ieee_cis."
        )

    print(f"Fichier transactions : {IEEE_TRANSACTION}")
    print(f"Fichier identites    : {IEEE_IDENTITY}")

    tr = pd.read_csv(IEEE_TRANSACTION, nrows=sample)
    idt = pd.read_csv(IEEE_IDENTITY)

    idt.columns = idt.columns.str.replace("-", "_")

    df = tr.merge(
        idt,
        on="TransactionID",
        how="left",
        validate="one_to_one",
    )

    df["has_identity"] = (
        df["TransactionID"].isin(idt["TransactionID"])
        .astype(int)
        .astype(str)
    )

    del tr, idt

    for c in df.select_dtypes("float64").columns:
        df[c] = df[c].astype("float32")

    return df.sort_values("TransactionDT").reset_index(drop=True)


def creer_variables(df):
    """Creation de variables derivees."""

    df["log_amt"] = np.log1p(df["TransactionAmt"]).astype("float32")

    df["amt_decimales"] = (
        df["TransactionAmt"] - np.floor(df["TransactionAmt"])
    ).astype("float32")

    df["heure_relative"] = (
        (df["TransactionDT"] // 3600) % 24
    ).astype("int16")

    df["jour_semaine_relatif"] = (
        (df["TransactionDT"] // 86400) % 7
    ).astype("int16")

    return df


def decouper(df, p_train=0.70, p_val=0.15):
    """Decoupage chronologique train / validation / test."""

    n = len(df)

    i1 = int(n * p_train)
    i2 = int(n * (p_train + p_val))

    return (
        df.iloc[:i1].copy(),
        df.iloc[i1:i2].copy(),
        df.iloc[i2:].copy(),
    )


def preparer_features(train, val, test):
    """Selection et preparation des variables."""

    exclus = {"TransactionID", "TransactionDT", "isFraud"}

    features = [
        c for c in train.columns
        if c not in exclus
    ]

    manquants = train[features].isna().mean()

    features = [
        c for c in features
        if manquants[c] <= MAX_MISSING
    ]

    cat_cols = [
        c for c in features
        if not pd.api.types.is_numeric_dtype(train[c])
    ]

    for c in cat_cols:
        niveaux = train[c].astype("category").cat.categories

        for d in (train, val, test):
            d[c] = pd.Categorical(
                d[c],
                categories=niveaux,
            )

    num_cols = [
        c for c in features
        if c not in cat_cols
    ]

    return features, cat_cols, num_cols


# ============================================================
# 2. MODELES
# ============================================================

def pipeline_sklearn(modele, num_cols, cat_cols, scale):

    cat_bas = [
        c for c in cat_cols
        if c in LOW_CARD
    ]

    num_steps = [
        ("imp", SimpleImputer(strategy="median"))
    ]

    if scale:
        num_steps.append(("sc", StandardScaler()))

    prep = ColumnTransformer([
        ("num", Pipeline(num_steps), num_cols),

        (
            "cat",
            OneHotEncoder(
                handle_unknown="ignore",
                min_frequency=100,
                sparse_output=False,
                dtype=np.float32,
            ),
            cat_bas,
        ),
    ])

    return Pipeline([
        ("prep", prep),
        ("model", modele),
    ])


def construire_modeles(num_cols, cat_cols, scale_pos_weight):

    return {
        "Regression logistique": pipeline_sklearn(
            LogisticRegression(
                max_iter=300,
                class_weight="balanced",
                C=0.5,
            ),
            num_cols,
            cat_cols,
            scale=True,
        ),

        "Random Forest": pipeline_sklearn(
            RandomForestClassifier(
                n_estimators=150,
                max_depth=14,
                min_samples_leaf=20,
                max_features="sqrt",
                class_weight="balanced_subsample",
                n_jobs=-1,
                random_state=SEED,
            ),
            num_cols,
            cat_cols,
            scale=False,
        ),

        "LightGBM": lgb.LGBMClassifier(
            n_estimators=2000,
            learning_rate=0.05,
            num_leaves=64,
            min_child_samples=100,
            subsample=0.8,
            subsample_freq=1,
            colsample_bytree=0.5,
            reg_lambda=1.0,
            scale_pos_weight=scale_pos_weight,
            n_jobs=-1,
            random_state=SEED,
            verbose=-1,
        ),
    }


# ============================================================
# 3. EVALUATION
# ============================================================

def seuil_f1(y, s):

    p, r, t = precision_recall_curve(y, s)

    f1 = (
        2 * p[:-1] * r[:-1]
        / np.clip(p[:-1] + r[:-1], 1e-12, None)
    )

    return float(t[np.argmax(f1)])


def seuil_rappel(y, s, rappel_cible=0.80):

    p, r, t = precision_recall_curve(y, s)

    ok = np.where(r[:-1] >= rappel_cible)[0]

    return float(t[ok[-1]]) if len(ok) else float(t[0])


def metriques(y, s, seuil):

    pred = (s >= seuil).astype(int)

    tn, fp, fn, tp = confusion_matrix(
        y,
        pred,
        labels=[0, 1],
    ).ravel()

    return {
        "PR-AUC": average_precision_score(y, s),
        "ROC-AUC": roc_auc_score(y, s),
        "Precision": precision_score(y, pred, zero_division=0),
        "Rappel": recall_score(y, pred),
        "F1": f1_score(y, pred),
        "VP": int(tp),
        "FP": int(fp),
        "FN": int(fn),
        "VN": int(tn),
    }


# ============================================================
# 4. PROGRAMME PRINCIPAL
# ============================================================

def main():

    ap = argparse.ArgumentParser()

    ap.add_argument(
        "--sample",
        type=int,
        default=None,
        help="Nombre de transactions a lire (test rapide)",
    )

    args = ap.parse_args()

    # Verification de la valeur sample
    if args.sample is not None and args.sample <= 0:
        ap.error("--sample doit etre un nombre positif.")

    # Creation des dossiers de sortie
    REPORTS_ML.mkdir(parents=True, exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)

    debut = time.time()

    # --------------------------------------------------------
    # 1. DONNEES
    # --------------------------------------------------------

    titre("1. DONNEES")

    df = creer_variables(charger(args.sample))

    train, val, test = decouper(df)

    for nom, d in (
        ("train", train),
        ("validation", val),
        ("test", test),
    ):

        print(
            f"{nom:11s}: {len(d):>8,} lignes | "
            f"fraude {100 * d['isFraud'].mean():.2f} % | "
            f"DT {int(d['TransactionDT'].min()):,} -> "
            f"{int(d['TransactionDT'].max()):,}"
        )

    ids_test = test[
        [
            "TransactionID",
            "TransactionDT",
            "TransactionAmt",
            "isFraud",
        ]
    ].copy()

    features, cat_cols, num_cols = preparer_features(
        train,
        val,
        test,
    )

    print(
        f"Variables retenues : {len(features)} "
        f"({len(num_cols)} numeriques, "
        f"{len(cat_cols)} categorielles)"
    )

    Xtr, ytr = train[features], train["isFraud"].values
    Xva, yva = val[features], val["isFraud"].values
    Xte, yte = test[features], test["isFraud"].values

    spw = float(
        (ytr == 0).sum()
        / max((ytr == 1).sum(), 1)
    )

    lent = (
        train.iloc[-MAX_TRAIN_SLOW:]
        if len(train) > MAX_TRAIN_SLOW
        else train
    )

    Xlent, ylent = lent[features], lent["isFraud"].values

    # --------------------------------------------------------
    # 2. ENTRAINEMENT
    # --------------------------------------------------------

    titre("2. ENTRAINEMENT")

    modeles = construire_modeles(
        num_cols,
        cat_cols,
        spw,
    )

    resultats = []
    scores_val = {}
    scores_test = {}

    for nom, m in modeles.items():

        t0 = time.time()

        if nom == "LightGBM":

            m.fit(
                Xtr,
                ytr,
                eval_set=[(Xva, yva)],
                eval_metric="average_precision",
                callbacks=[
                    lgb.early_stopping(
                        100,
                        verbose=False,
                    )
                ],
            )

            print(
                f"{nom}: {m.best_iteration_} arbres retenus"
            )

        else:
            m.fit(Xlent, ylent)

        sv = m.predict_proba(Xva)[:, 1]
        st = m.predict_proba(Xte)[:, 1]

        scores_val[nom] = sv
        scores_test[nom] = st

        seuil = seuil_f1(yva, sv)

        mt = metriques(yte, st, seuil)

        resultats.append({
            "Modele": nom,
            "PR-AUC validation": average_precision_score(yva, sv),
            "Seuil (F1 validation)": seuil,
            **mt,
            "Duree (s)": time.time() - t0,
        })

        print(
            f"{nom:22s} PR-AUC test = {mt['PR-AUC']:.4f} | "
            f"rappel = {mt['Rappel']:.3f} | "
            f"precision = {mt['Precision']:.3f} | "
            f"{time.time() - t0:.0f} s"
        )

    # --------------------------------------------------------
    # 3. COMPARAISON
    # --------------------------------------------------------

    titre("3. COMPARAISON")

    res = pd.DataFrame(resultats).round(4)

    res.to_csv(
        REPORTS_ML / "comparaison_modeles.csv",
        index=False,
    )

    print(
        res[
            [
                "Modele",
                "PR-AUC",
                "ROC-AUC",
                "Precision",
                "Rappel",
                "F1",
                "VP",
                "FP",
                "FN",
            ]
        ].to_string(index=False)
    )

    print(
        f"\nReference sans modele : "
        f"PR-AUC = taux de fraude du test = {yte.mean():.4f}"
    )

    fig, ax = plt.subplots(figsize=(7, 5))

    for nom, s in scores_test.items():

        p, r, _ = precision_recall_curve(yte, s)

        ax.plot(
            r,
            p,
            label=(
                f"{nom} "
                f"(PR-AUC = {average_precision_score(yte, s):.3f})"
            ),
        )

    ax.axhline(
        yte.mean(),
        color="grey",
        ls="--",
        label="Hasard",
    )

    ax.set_xlabel("Rappel")
    ax.set_ylabel("Precision")
    ax.set_title("Courbes precision-rappel (jeu de test)")
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        REPORTS_ML / "pr_curves.png",
        dpi=150,
    )

    plt.close(fig)

    # --------------------------------------------------------
    # 4. MEILLEUR MODELE ET NIVEAUX DE RISQUE
    # --------------------------------------------------------

    titre("4. MEILLEUR MODELE ET NIVEAUX DE RISQUE")

    meilleur = (
        res.sort_values(
            "PR-AUC validation",
            ascending=False,
        ).iloc[0]["Modele"]
    )

    m = modeles[meilleur]
    sv = scores_val[meilleur]
    st = scores_test[meilleur]

    seuil_eleve = seuil_f1(yva, sv)

    seuil_moyen = seuil_rappel(
        yva,
        sv,
        0.80,
    )

    seuil_moyen = min(
        seuil_moyen,
        seuil_eleve,
    )

    niveau = np.where(
        st >= seuil_eleve,
        "eleve",
        np.where(
            st >= seuil_moyen,
            "moyen",
            "faible",
        ),
    )

    print(
        f"Meilleur modele (PR-AUC validation) : {meilleur}"
    )

    print(
        f"Seuils : eleve >= {seuil_eleve:.3f} | "
        f"moyen >= {seuil_moyen:.3f}"
    )

    repart = (
        pd.DataFrame({
            "niveau": niveau,
            "fraude": yte,
        })
        .groupby("niveau")["fraude"]
        .agg(["count", "sum", "mean"])
    )

    repart.columns = [
        "transactions",
        "fraudes",
        "taux_fraude",
    ]

    print(repart.round(4).to_string())

    # Sauvegarde des predictions
    out = ids_test.assign(
        score=st.round(5),
        niveau_risque=niveau,
        modele=meilleur,
    )

    out.to_csv(
        DATA_PROCESSED / "predictions_test.csv",
        index=False,
    )

    # Sauvegarde des metriques
    with open(
        REPORTS_ML / "metrics_best.json",
        "w",
        encoding="utf-8",
    ) as f:

        json.dump(
            {
                "modele": meilleur,
                "seuil_eleve": seuil_eleve,
                "seuil_moyen": seuil_moyen,
                "test": metriques(
                    yte,
                    st,
                    seuil_eleve,
                ),
            },
            f,
            indent=2,
        )

    # Sauvegarde du meilleur modele
    joblib.dump(
        {
            "modele": m,
            "nom": meilleur,
            "features": features,
            "seuil_eleve": seuil_eleve,
            "seuil_moyen": seuil_moyen,
        },
        MODELS / "best_model.joblib",
    )

    # Importance des variables LightGBM
    if "LightGBM" in modeles:

        imp = pd.Series(
            modeles["LightGBM"].booster_.feature_importance("gain"),
            index=features,
        )

        imp = (
            imp / imp.sum()
        ).sort_values(ascending=False)

        imp.rename(
            "importance_gain"
        ).to_csv(
            REPORTS_ML / "feature_importance_lgbm.csv"
        )

        print(
            "\nTop 10 variables (LightGBM) :\n"
            + imp.head(10).round(4).to_string()
        )

    print(
        f"\nTermine en {time.time() - debut:.0f} s. "
        f"Resultats dans {REPORTS_ML}"
    )


if __name__ == "__main__":
    main()
