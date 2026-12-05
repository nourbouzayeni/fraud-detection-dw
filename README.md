# Système intelligent de détection des fraudes financières

## Présentation du projet

Ce projet BI a pour objectif d'analyser les transactions financières afin d'identifier et d'étudier les transactions frauduleuses à partir du dataset **IEEE-CIS Fraud Detection**.

Le projet repose sur la conception d'un Data Warehouse, la mise en place d'un processus ETL, l'analyse des données avec SQL et la création d'un tableau de bord interactif avec Power BI.

## Technologies utilisées  

- Python : extraction, transformation et chargement des données.
- PostgreSQL : stockage du Data Warehouse.
- SQL : création des tables et analyse des transactions.
- Power BI : visualisation et analyse des résultats.

## Architecture du Data Warehouse

Le Data Warehouse utilise un modèle en étoile composé de :

**Table de faits :**
- `dw.fait_transaction`

**Tables de dimensions :**
- `dw.dim_temps`
- `dw.dim_produit`
- `dw.dim_carte`
- `dw.dim_appareil`
- `dw.dim_email`
- `dw.dim_identite`

## Processus ETL

Le processus ETL est développé en Python et organisé en trois étapes :

1. **Extract** : extraction des données depuis les fichiers CSV IEEE-CIS.
2. **Transform** : transformation et préparation des données.
3. **Load** : chargement des données dans PostgreSQL.

Les scripts sont disponibles dans `src/etl/`.

## Analyse SQL : 

Des requêtes SQL ont été réalisées pour étudier notamment :

- La répartition des transactions normales et frauduleuses.
- Le taux de fraude selon les produits et les cartes.
- Les types d'appareils et les domaines e-mail.
- Les informations d'identité.
- L'évolution temporelle de la fraude.
- Les montants des transactions.

## Dashboard Power BI

Le fichier `Fraud_Detection_Dashboard.pbix` contient trois pages :

1. **Vue générale** : indicateurs clés et répartition des transactions.
2. **Facteurs de fraude** : analyse des caractéristiques associées à la fraude.
3. **Analyse temporelle et financière** : évolution du taux de fraude et comparaison des montants moyens.

## Contrôles de qualité

Des contrôles ont été réalisés après le chargement des données afin de vérifier :

- Le nombre de transactions chargées.
- L'absence de doublons dans la table de faits.
- La validité des clés étrangères.
- La cohérence des montants.
- La validité des indicateurs de fraude.

Le rapport de qualité est disponible dans `reports/data_quality/`.

## Installation

Créer et activer un environnement virtuel :

```bash
python -m venv .venv
.venv\Scripts\activate
```

Installer les dépendances :

```bash
pip install -r requirements.txt
```

## Données

Le projet utilise le dataset **IEEE-CIS Fraud Detection**, composé principalement de :

- `train_transaction.csv`
- `train_identity.csv`

Les fichiers doivent être placés dans :

`data/raw/ieee_cis/`

## Structure du projet

- `data/` : données du projet.
- `sql/` : scripts SQL de création et de préparation du Data Warehouse.
- `src/` : scripts Python du processus ETL.
- `reports/` : rapports de qualité des données.
- `Fraud_Detection_Dashboard.pbix` : tableau de bord Power BI.
- `requirements.txt` : dépendances Python.

## Résultat

Le chargement complet a permis d'intégrer **590 540 transactions**, dont **20 663 transactions frauduleuses**, soit un taux de fraude global d'environ **3,50 %**.

Le projet permet ainsi d'explorer les caractéristiques des transactions et de visualiser les principaux indicateurs liés à la fraude financière.