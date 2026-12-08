# HyperPredict
### Hypertension classification with machine learning

HyperPredict is a university machine-learning project. It estimates whether an adult's profile resembles people who had **hypertension** in the U.S. CDC National Health and Nutrition Examination Survey (**NHANES**, August 2021 – August 2023).

It includes:
- a reproducible data pipeline (download, merge, cleaning, EDA, validation);
- shared preprocessing and feature definitions;
- training and comparison of three models, with held-out evaluation;
- a validated prediction module for the trained model.

> ⚠️ **Educational prototype only.** HyperPredict is not a medical device and does not diagnose hypertension or predict future disease. Its output is a machine-learning estimate. Only a blood-pressure measurement by a qualified professional can tell whether someone has hypertension.

---

## Contents
- [Technologies](#technologies)
- [Project structure](#project-structure)
- [Installation and setup](#installation-and-setup)
- [Making predictions](#making-predictions)
- [Machine learning overview](#machine-learning-overview)
- [Testing](#testing)
- [Documentation](#documentation)
- [Team](#team)

## Technologies

| Area | Tools |
|---|---|
| Language | Python 3.10+ |
| Machine learning | pandas, NumPy, scikit-learn, joblib |
| Visualisation | Matplotlib, seaborn |
| Data | CDC NHANES 2021–2023 public-use files (downloaded by script) |
| Testing | pytest |

## Project structure

```text
HyperPredict/
├── data_analysis/            # NHANES download, merge, cleaning, EDA, validation
│   ├── nhanes_config.py      # Shared paths, columns and cleaning rules
│   └── run_pipeline.py       # Runs every data step in order
├── data/                     # raw/ and processed/ data (generated locally, not committed)
├── machine_learning/
│   ├── features.py           # Feature lists, preprocessing, train/test split
│   ├── models.py             # Candidate models and hyperparameter grids
│   ├── train.py              # Tune, compare, select and save the model
│   ├── evaluate.py           # Reload the saved model and re-check it
│   ├── inference.py          # Load the model, validate inputs, predict
│   ├── check_income_ablation.py
│   └── models/               # Trained model + schema (generated locally, not committed)
├── results/
│   ├── figures/              # EDA and model evaluation charts
│   └── reports/              # Cleaning, EDA, validation and model reports
├── tests/                    # pytest suite
├── docs/                     # DATASET.md, MODEL.md, PROJECT_PLAN.md
├── TASKS.md                  # Team task tracker
└── requirements.txt
```

## Installation and setup

**Requirements:** Python 3.10+, Git.

```bash
git clone https://github.com/SaraMAlshaye/HyperPredict.git
cd HyperPredict

python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS / Linux:       source .venv/bin/activate
pip install -r requirements.txt
```

**Build the data and the model.** Data and trained model files are not stored in Git. These commands recreate them exactly from the official CDC files:

```bash
python data_analysis/run_pipeline.py   # downloads NHANES, merges, cleans, EDA, 30 validation checks
python -m machine_learning.train       # trains and compares models, saves the selected one
python -m machine_learning.evaluate    # optional: re-checks the saved model
```

## Making predictions

Run from the project root after training:

```python
from machine_learning.inference import build_input_row, load_artifacts, predict

model, schema = load_artifacts()
row, errors = build_input_row(
    {"Age_Years": 55, "BMI": 31.2, "Pulse_BPM": 72,
     "Sex": "Female", "Race_Ethnicity": "Non-Hispanic Black"},
    schema,
)
if errors:
    print(errors)
else:
    print(predict(model, schema, row))   # {"probability": ..., "label": ..., "label_text": ...}
```

- `Age_Years`, `Sex` and `Race_Ethnicity` are required; `BMI` and `Pulse_BPM` may be `None` (filled with the training median).
- Values are range-checked, and any input that is not one of the 5 model features is rejected.
- Allowed categories and ranges are stored in `machine_learning/models/feature_schema.json`.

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

## Testing

```bash
python -m pytest            # feature checks, input validation and inference
```

Tests that need the trained model are skipped until `python -m machine_learning.train` has been run.

## Documentation

| Document | Contents |
|---|---|
| [docs/DATASET.md](docs/DATASET.md) | Data source, merge, cleaning rules, target definition, leakage, EDA |
| [docs/MODEL.md](docs/MODEL.md) | Training method, results, selection, limitations, version history |
| [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) · [TASKS.md](TASKS.md) | Plan and team task tracker |

## Data and privacy
- NHANES public-use data is downloaded by script and **not stored in this repository**.
- No API keys, credentials or personal data are committed.

## Team
- **Sara Alshaye** — [@SaraMAlshaye](https://github.com/SaraMAlshaye)
- **Mashael Almojally** — [@mashaelalmojally](https://github.com/mashaelalmojally)
- **Sara Aldayel** — [@saaraaldayel](https://github.com/saaraaldayel)

## Disclaimer
This software is an educational prototype. It has not been clinically validated, and no prediction should replace assessment by a qualified healthcare professional.
