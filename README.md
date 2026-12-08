# HyperPredict
### Hypertension classification with machine learning, featuring Pulsie 💙

HyperPredict is a university machine-learning project. It estimates whether an adult's profile resembles people who had **hypertension** in the U.S. CDC National Health and Nutrition Examination Survey (**NHANES**, August 2021 – August 2023).

It includes:
- a reproducible data pipeline;
- a trained, documented model;
- a Flask web application;
- a FastAPI backend;
- groundwork for an Arduino/ESP32 + **MAX30102** pulse sensor.

> ⚠️ **Educational prototype only.** HyperPredict is not a medical device and does not diagnose hypertension or predict future disease. Its output is a machine-learning estimate. Only a blood-pressure measurement by a qualified professional can tell whether someone has hypertension.

---

## Contents
- [Features](#features)
- [Technologies](#technologies)
- [Project structure](#project-structure)
- [Installation and setup](#installation-and-setup)
- [Running Flask](#running-the-backend-and-frontend)
- [Machine learning overview](#machine-learning-overview)
- [Arduino and MAX30102 integration status](#arduino-and-max30102-integration-status)
- [Testing](#testing)
- [Documentation](#documentation)
- [Team](#team)

## Features

**Final Flask website** - Profile information, heart rate, SpO2 and machine learning assessment.

**Backend** (`api/`, FastAPI)
- `GET /api/health`, `GET /api/schema`, `POST /api/predict`.
- Uses the existing trained pipeline; no preprocessing is duplicated in JavaScript.
- Accepts exactly the five model features and rejects anything else (SpO₂, height, weight, blood pressure).

**Machine learning** (`data_analysis/`, `machine_learning/`)
- One-command NHANES download, merge, cleaning, EDA and validation (30 checks).
- Three models compared with cross-validation on training data, plus a held-out test evaluation and a transparent selection rule.

**Earlier interface:** a Streamlit app (`app/`) is still included.

## Technologies

| Area | Tools |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| Machine learning | pandas, NumPy, scikit-learn, joblib, Matplotlib, seaborn |
| Data | CDC NHANES 2021–2023 public-use files (downloaded by script) |
| Testing | pytest (backend, ML, sensor layer) |
| Hardware | Arduino/ESP32, MAX30102, USB serial (pyserial) |
| Earlier prototype | Streamlit |

## Project structure

```text
HyperPredict/
├── flask_web/ # Final Flask website
├── api/                      # FastAPI backend serving the trained model
├── machine_learning/         # Features, candidate models, training, evaluation, inference
│   └── models/               # Trained model + schema (generated locally, not committed)
├── data_analysis/            # NHANES download, merge, cleaning, EDA, validation
├── data/                     # raw/ and processed/ data (generated locally, not committed)
├── results/
│   ├── figures/              # EDA and model evaluation charts
│   └── reports/              # Cleaning, EDA, validation and model reports
├── iot/                      # Sensor protocol, serial layer, firmware template (untested)
├── app/                      # Streamlit prototype (earlier interface)
├── tests/                    # pytest suite (no hardware needed)
├── docs/                     # DATASET.md, MODEL.md, PROJECT_PLAN.md
├── TASKS.md                  # Team task tracker
└── requirements.txt
```

## Installation and setup

**Requirements:** Python 3.10+, Git.

```bash
git clone https://github.com/SaraMAlshaye/HyperPredict.git
cd HyperPredict

# Python environment
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS / Linux:       source .venv/bin/activate
pip install -r requirements.txt
```

**Build the data and the model.** Data and trained model files are not stored in Git. These two commands recreate them exactly from the official CDC files:

```bash
python data_analysis/run_pipeline.py   # downloads NHANES, merges, cleans, EDA, 30 validation checks
python -m machine_learning.train       # trains and compares models, saves the selected one
python -m machine_learning.evaluate    # optional: re-checks the saved model
```

## Running Flask

Run python flask_web/server.py and open http://127.0.0.1:5000.

## Machine learning overview

| Item | Details |
|---|---|
| Data | NHANES 2021–2023: DEMO_L, BPXO_L, BPQ_L, BMX_L, merged on `SEQN`. 6,081 adults after cleaning. |
| Target | `Hypertension_Status` = 1 if mean BP ≥ 130/80 mmHg **or** taking prescribed BP medication (reproduces CDC/NCHS Data Brief 511; survey-weighted prevalence 47.7%) |
| Features (5) | `Age_Years`, `BMI`, `Pulse_BPM`, `Sex`, `Race_Ethnicity` |
| Never used as features | Blood-pressure readings and BP questionnaire/medication answers (they define the target), `SEQN`, SpO₂ (not measured in NHANES) |
| Method | Stratified 80/20 split; 5-fold CV on training data only; preprocessing inside the scikit-learn pipeline |
| Selected model | **Logistic Regression** (model version 3) |

**Results on the held-out test set (1,217 people):**

| Model | CV ROC-AUC | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|---|
| **Logistic Regression (selected)** | 0.788 | 0.721 | 0.733 | 0.749 | 0.741 | 0.791 |
| Decision Tree | 0.772 | 0.709 | 0.726 | 0.730 | 0.728 | 0.764 |
| Random Forest | 0.790 | 0.725 | 0.726 | 0.777 | 0.751 | 0.789 |

- **Why Logistic Regression:** Random Forest's CV ROC-AUC is only 0.002 higher. That is within the pre-set 0.01 tie margin, so the simpler, explainable model was chosen.
- **What it relies on:** age matters most, followed by BMI.
- **Performance is moderate:** about 1 in 4 people with hypertension is missed. That is suitable for an educational prototype only.
- **Model history:**
  - Version 2 removed the income-to-poverty ratio (it added almost nothing).
  - Version 3 removed waist circumference.

Full details: [docs/DATASET.md](docs/DATASET.md) and [docs/MODEL.md](docs/MODEL.md).

## Arduino and MAX30102 integration status

Hardware functionally tested with Flask. Sensor readings are display-only. Clinical accuracy has not been validated.

## Testing

Run python -m pytest.

## Documentation

| Document | Contents |
|---|---|
| [docs/DATASET.md](docs/DATASET.md) | Data source, merge, cleaning rules, target definition, leakage, EDA |
| [docs/MODEL.md](docs/MODEL.md) | Training method, results, selection, limitations, version history |
| [iot/README.md](iot/README.md) | Hardware status, wiring, message format, bring-up checklist |
| [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) · [TASKS.md](TASKS.md) | Plan and team task tracker |

## Data and privacy
- NHANES public-use data is downloaded by script and **not stored in this repository**.
- Prediction history lives only in the user's browser.
- No API keys, credentials or personal data are committed.

## Team
- **Sara Alshaye** — [@SaraMAlshaye](https://github.com/SaraMAlshaye)
- **Mashael Almojally** — [@mashaelalmojally](https://github.com/mashaelalmojally)
- **Sara Aldayel** — [@saaraaldayel](https://github.com/saaraaldayel)

## Disclaimer
This software is an educational prototype. It has not been clinically validated, and no prediction should replace assessment by a qualified healthcare professional.

