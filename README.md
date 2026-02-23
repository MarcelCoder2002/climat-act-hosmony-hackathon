Voici la version **Markdown structurée en instructions pour IA**, prête à être utilisée dans un README, un system prompt ou une spec technique.

---

# PROJET 11 — HOSMONY — ClimatAct

## État actuel du dépôt (implémentation)

Ce dépôt contient une application **Python / Streamlit** fonctionnelle permettant de :

- Saisir des données d'activité (formulaire + import CSV)
- Calculer les émissions par poste et le total (kgCO2e)
- Afficher des graphiques (bar + pie)
- Générer un plan d'action priorisé (Top 5)
- Visualiser une trajectoire simplifiée + une MACC simplifiée
- Exporter un rapport **PDF** (ReportLab), **HTML** et un **CSV** des résultats
- Sauvegarder et consulter l'historique dans une base **SQLite** locale

### Prérequis

- Python 3.10+

### Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Lancer l'application

```bash
streamlit run app.py
```

### Structure du projet

- `app.py` : UI Streamlit (saisie, résultats, plan d'action, trajectoire, historique, export)
- `config.py` : facteurs d'émission (`EMISSION_FACTORS`) et leviers d'action (`ACTION_LEVERS`)
- `calculations.py` : calcul émissions + scoring actions
- `db.py` : persistance SQLite (`carbon_agent.db`)
- `report.py` : génération rapport PDF + HTML
- `donnees_exemple.csv` : exemple de fichier d'entrée

### Format CSV d'entrée

Le CSV attendu (1 ligne) utilise les colonnes suivantes :

- `electricity_kwh`
- `fuel_liters`
- `flight_km`
- `train_km`
- `freight_tkm`

### Notes / limites actuelles

- Les facteurs d'émission et leviers d'action sont **embarqués dans le code** (pas de CSV de facteurs dans ce repo).
- Le projet ne consomme pas de LLM/API externe : la partie “IA / NLP” décrite plus bas correspond à une **piste** (non implémentée).
- La base SQLite `carbon_agent.db` est un fichier local : l'historique est spécifique à la machine.

### Utilisation (parcours rapide)

Dans l'application Streamlit, tu peux suivre ce flux :

- **📋 Saisie des données**
  - Renseigne les activités (électricité, gazole, avion, train, fret)
  - Ou importe `donnees_exemple.csv` (colonnes attendues ci-dessous)
  - Clique **CALCULER LES ÉMISSIONS** pour générer un diagnostic et l'enregistrer en base
- **📊 Résultats & Graphiques**
  - KPIs + bar chart + pie chart
  - Détail du Top 3 contributeurs
- **🎯 Plan d'action**
  - Top 5 actions priorisées par score gain/effort
  - Résumé exécutif (template)
- **📈 Trajectoire**
  - Courbe baseline vs scénario (top 3 actions)
  - MACC simplifiée (gain vs effort)
- **📁 Historique**
  - Liste des diagnostics stockés en SQLite + suppression par ID
- **📄 Export**
  - Téléchargement du rapport PDF/HTML + CSV des résultats

### Exemple de CSV d'entrée

Le projet fournit `donnees_exemple.csv`.

```csv
electricity_kwh,fuel_liters,flight_km,train_km,freight_tkm
350000,45000,280000,35000,120000
```

### Exports

Les exports sont générés **à la demande** et proposés en téléchargement dans la page **📄 Export** :

- Rapport PDF : `rapport-carbone-<annee>.pdf`
- Rapport HTML : `rapport-carbone-<annee>.html`
- Données : `resultats-carbone-<annee>.csv`

### Persistance (SQLite)

- Le fichier de base de données est `carbon_agent.db` à la racine du projet.
- L'historique est alimenté lors du clic sur **CALCULER LES ÉMISSIONS**.
- Pour repartir de zéro, il suffit de supprimer le fichier `carbon_agent.db` (attention : cela efface l'historique).

### Dépendances

Les dépendances sont listées dans `requirements.txt` :

- `streamlit`
- `pandas`
- `plotly`
- `reportlab`
- `requests` (appel HTTP à Ollama)

### Résumé exécutif IA (Ollama) — optionnel

Pour activer le bouton **✨ Générer un résumé IA** dans l'onglet **🎯 Plan d'action** :

- démarrer Ollama en local
- s'assurer d'avoir un modèle disponible (ex: `ollama pull llama3.1`)
- créer un fichier `.env` (tu peux partir de `.env.example`)
- optionnel : définir `OLLAMA_HOST` (par défaut : `http://localhost:11434`)
- optionnel : définir `OLLAMA_MODEL` (par défaut : `llama3.1`)

Exemple :

```bash
cp .env.example .env
# puis édite .env
streamlit run app.py
```

### Roadmap (non implémenté dans ce dépôt)

- Intégration LLM (résumé et recommandations générées) + gestion de clés API via variables d'environnement
- Table de facteurs d'émission chargée depuis un CSV externe (au lieu de `config.py`)
- Mix électrique par pays (API ou dataset)

## 🎯 Objectif

Construire un **agent IA de diagnostic carbone rapide (scope simplifié)** capable de :

* Estimer les émissions (kgCO2e)
* Identifier les principaux postes d’impact
* Générer un plan d’action priorisé et pédagogique
* Produire un rapport exportable

---

# 🧭 Contexte

* Une empreinte carbone = émissions liées aux activités :
  **énergie, déplacements, achats, transport, etc.**
* Les entreprises ont besoin d’un **premier diagnostic rapide** avant audit complet.
* Le défi principal :

  * appliquer des **facteurs d’émission**
  * rendre le résultat **compréhensible et actionnable**

---

# 👤 Utilisateur & Scénario

## Entrée utilisateur

Un dirigeant renseigne quelques données simples :

* factures d’énergie
* km véhicules
* fret
* etc.

## Comportement attendu de l’agent IA

L’agent doit :

1. Calculer les postes principaux d’émissions
2. Expliquer les ordres de grandeur
3. Proposer **5 actions prioritaires**
4. Garder un ton **pédagogique et orienté décision rapide**

---

# ⚙️ Hypothèses MVP (48h)

## Scope fonctionnel

* Limiter à **5–8 postes d’activité courants**
* Utiliser des **facteurs d’émission embarqués (CSV)**
* Valeurs **indicatives (non auditables)**

---

# 🚀 Mission de l’agent (MVP 48h)

## 1. Ingestion des données

Supporter :

* Formulaire manuel
* Upload CSV

### Unités possibles en entrée

* kWh
* litres
* km
* tonnes-km

---

## 2. Calcul des émissions

Pour chaque poste :

```
émissions (kgCO2e) = activité × facteur_d’émission
```

L’agent doit produire :

* émissions par poste
* total global
* visualisations :

  * bar chart
  * pie chart

---

## 3. Plan d’action automatique

Générer un plan priorisé basé sur :

* impact carbone (gain)
* effort estimé

Format attendu :

* priorisation claire
* justification pédagogique
* quick wins identifiés

---

## 4. Export

Générer un rapport prêt à partager :

* PDF ou HTML
* lisible par un dirigeant non expert

---

# 📊 Données utilisables

## Obligatoire

* Jeu de données exemple (1 entreprise)
* Table de facteurs d’émission pour :

  * électricité
  * carburants
  * avion
  * train
  * fret

## Optionnel

* Récupération du **mix électrique du pays**

  * sinon utiliser une valeur fixe
* Base de **leviers d’action** en JSON :

  * sobriété
  * efficacité
  * substitution

---

# 🧪 Pipeline technique recommandé

## Calcul

Pipeline simple :

```
ETL → mapping → calcul → agrégation → priorisation
```

Prioriser automatiquement les **top 3 postes émetteurs**.

---

## IA / NLP

Utiliser un LLM pour générer :

* résumé exécutif
* explications pédagogiques
* recommandations priorisées

Entrée du LLM :

* résultats calculés structurés (JSON)

---

## Stack suggérée

* Python
* Streamlit **ou** FastAPI
* SQLite

---

# 📦 Livrables attendus

## Obligatoire

* Démo fonctionnelle
* Rapport exporté
* README documentant :

  * périmètre
  * hypothèses
  * facteurs utilisés

## Présentation

Une slide montrant :

> trajectoire si on applique 3 actions

---

# ⭐ Bonus (si temps disponible)

* Courbe de réduction :

  ```
  baseline vs scénario
  ```
* Courbe **MACC simplifiée** :

  ```
  gain CO2 vs effort/coût
  ```

---

# 🧠 Critères de qualité de l’agent IA

L’agent doit être :

* pédagogique
* rapide
* explicable
* orienté décision
* robuste aux données partielles

---

Si tu veux, je peux ensuite te générer :

* ✅ le schéma de données idéal
* ✅ un exemple de CSV d’entrée
* ✅ la table de facteurs prête à utiliser
* ✅ ou le pseudo-code du pipeline

Dis-moi ce que tu veux en priorité.
