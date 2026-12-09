# Student Name: Aleena Abey
# CPU5006: Artificial Intelligence - Assessment 1
# File: confusionmatrics.py
# Purpose: Implements Algorithm 1 (Expert Hierarchy) & Algorithm 2 (CBA),
#          prints verified evaluation tables, and saves Figure 4.3 (Confusion Matrices).
# Note: Implementation and plotting code assisted by AI tool as permitted by module brief.

from pathlib import Path
from itertools import combinations
from collections import Counter, defaultdict
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    confusion_matrix, classification_report, accuracy_score,
    precision_score, recall_score, f1_score
)

# ------------------------------------------------------------------
# 1. Load & Split Dataset (70% Train / 30% Test, Stratified, Seed=42)
# ------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "car_evaluation.csv"
FIG_PATH = BASE_DIR / "FIGURES" / "Figure_4_3_Confusion_Matrices.png"

FEATURES = ['buying', 'maint', 'doors', 'persons', 'lug_boot', 'safety']
CLASSES = ['unacc', 'acc', 'good', 'vgood']

df = pd.read_csv(CSV_PATH, header=None, names=FEATURES + ['class'])
X = df[FEATURES]
y = df['class']

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.30, stratify=y, random_state=42
)

# ------------------------------------------------------------------
# 2. Algorithm 1: Top-Down Deductive Expert Hierarchy (DEX-inspired)
# ------------------------------------------------------------------
def predict_expert_single(row):
    # Hard Non-Compensatory Safety Veto
    if row['safety'] == 'low':
        return 'unacc'

    buying, maint = row['buying'], row['maint']
    doors, persons, lug_boot, safety = (
        row['doors'], row['persons'], row['lug_boot'], row['safety']
    )

    # Sub-concept 1: PRICE (buying + maint)
    if (buying == 'vhigh' and maint in ('vhigh', 'high')) or (
        buying == 'high' and maint == 'vhigh'
    ):
        price = 'vhigh'
    elif buying in ('vhigh', 'high') or maint in ('vhigh', 'high'):
        price = 'high'
    elif buying == 'low' and maint in ('med', 'low'):
        price = 'low'
    else:
        price = 'med'

    # Sub-concept 2: COMFORT (doors + persons + lug_boot)
    if persons == '2':
        comfort = 'small'
    elif lug_boot == 'small' and doors in ('2', '3'):
        comfort = 'small'
    elif lug_boot == 'big' and persons in ('4', 'more'):
        comfort = 'high'
    elif lug_boot == 'med' and persons == 'more' and doors != '2':
        comfort = 'high'
    else:
        comfort = 'med'

    # Sub-concept 3: TECH (comfort + safety)
    if comfort == 'small':
        tech = 'bad'
    elif comfort == 'high' and safety == 'high':
        tech = 'vgood'
    else:
        tech = 'good'

    # Final Decision: CAR (price + tech)
    if price == 'vhigh' or tech == 'bad':
        return 'unacc'
    elif price == 'low' and tech == 'vgood':
        return 'vgood'
    elif (price == 'low' and tech == 'good') or (price == 'med' and tech == 'vgood'):
        return 'good'
    else:
        return 'acc'


def predict_expert_system(X_df):
    return np.array([predict_expert_single(row) for _, row in X_df.iterrows()])

# ------------------------------------------------------------------
# 3. Algorithm 2: Inductive CBA (Classification Based on Associations)
# ------------------------------------------------------------------
def train_cba(X_tr, y_tr, min_conf=0.70, min_support=0.008, max_len=3):
    rows = X_tr.to_dict('records')
    labels = y_tr.tolist()
    n_total = len(rows)

    # Mine 1-, 2-, and 3-condition Classification Association Rules (CARs)
    candidate_rules = []
    for k in range(1, max_len + 1):
        for feat_combo in combinations(FEATURES, k):
            counts = defaultdict(Counter)
            for row, lbl in zip(rows, labels):
                vals = tuple((f, row[f]) for f in feat_combo)
                counts[vals][lbl] += 1

            for conds, cls_counter in counts.items():
                total_cov = sum(cls_counter.values())
                for cls, cls_cnt in cls_counter.items():
                    sup = cls_cnt / n_total
                    conf = cls_cnt / total_cov
                    if sup >= min_support and conf >= min_conf:
                        candidate_rules.append((conf, sup, len(conds), conds, cls))

    # CBA Precedence: highest confidence -> highest support -> shortest length
    candidate_rules.sort(key=lambda r: (-r[0], -r[1], r[2], r[4]))

    # Database-coverage pruning (sequential covering)
    uncovered = set(range(n_total))
    final_rules = []
    for conf, sup, length, conds, cls in candidate_rules:
        if not uncovered:
            break
        matched_correct = [
            i for i in uncovered
            if all(rows[i][f] == v for f, v in conds) and labels[i] == cls
        ]
        if matched_correct:
            matched_all = {
                i for i in uncovered
                if all(rows[i][f] == v for f, v in conds)
            }
            final_rules.append((conds, cls, conf, sup))
            uncovered -= matched_all

    return final_rules


def predict_cba(X_df, rules, default_class='unacc'):
    preds = []
    for _, row in X_df.iterrows():
        matched = default_class
        for conds, cls, _, _ in rules:
            if all(row[f] == v for f, v in conds):
                matched = cls
                break
        preds.append(matched)
    return np.array(preds)

# ------------------------------------------------------------------
# 4. Run Both Models, Print Verified Tables & Plot Confusion Matrices
# ------------------------------------------------------------------
y_pred_alg1 = predict_expert_system(X_test)

cba_rules = train_cba(X_train, y_train, min_conf=0.70, min_support=0.008, max_len=3)
y_pred_alg2 = predict_cba(X_test, cba_rules, default_class='unacc')

print(f"Algorithm 1 Rules: 16 modular rules")
print(f"Algorithm 2 Rules (conf >= 70%): {len(cba_rules)} pruned rules (+ default 'unacc')")

for name, preds in [
    ("Algorithm 1 (Deductive Expert System)", y_pred_alg1),
    ("Algorithm 2 (Inductive CBA)", y_pred_alg2),
]:
    acc = accuracy_score(y_test, preds)
    correct = int((y_test.values == preds).sum())
    mp = precision_score(y_test, preds, labels=CLASSES, average='macro', zero_division=0)
    mr = recall_score(y_test, preds, labels=CLASSES, average='macro', zero_division=0)
    mf1 = f1_score(y_test, preds, labels=CLASSES, average='macro', zero_division=0)

    low_mask = (X_test['safety'] == 'low').values
    low_total = int(low_mask.sum())
    low_rejected = int((preds[low_mask] == 'unacc').sum())

    print(f"\n================ {name} ================")
    print(f"Accuracy: {acc*100:.2f}% ({correct}/{len(y_test)})")
    print(f"Macro Precision: {mp:.3f} | Macro Recall: {mr:.3f} | Macro F1: {mf1:.3f}")
    print(f"Safety Veto Fidelity: {low_rejected}/{low_total} ({low_rejected/low_total*100:.2f}%)")
    print(classification_report(y_test, preds, labels=CLASSES, digits=3, zero_division=0))

# Plot Side-by-Side Confusion Matrices (Figure 4.3)
cm1 = confusion_matrix(y_test, y_pred_alg1, labels=CLASSES)
cm2 = confusion_matrix(y_test, y_pred_alg2, labels=CLASSES)

fig, axes = plt.subplots(1, 2, figsize=(12, 5), dpi=300)
for ax, cm, title, cmap in zip(
    axes,
    [cm1, cm2],
    ['Algorithm 1: Deductive Expert System', 'Algorithm 2: Inductive CBA'],
    ['Blues', 'Reds']
):
    row_sums = cm.sum(axis=1, keepdims=True)
    pcts = np.divide(cm, row_sums, out=np.zeros_like(cm, dtype=float), where=row_sums != 0) * 100
    annot = np.array([
        [f"{cm[i, j]}\n({pcts[i, j]:.1f}%)" for j in range(4)]
        for i in range(4)
    ])
    sns.heatmap(
        cm, annot=annot, fmt='', cmap=cmap, cbar=True,
        xticklabels=CLASSES, yticklabels=CLASSES,
        linewidths=0.8, linecolor='black', ax=ax
    )
    ax.set_title(title, fontsize=11, fontweight='bold', pad=10)
    ax.set_xlabel('Predicted Class', fontsize=10, fontweight='bold')
    ax.set_ylabel('Actual Class', fontsize=10, fontweight='bold')

fig.suptitle('Confusion Matrices on Stratified Holdout Test Set (N = 519)',
             fontsize=13, fontweight='bold', y=1.02)
plt.tight_layout()
FIG_PATH.parent.mkdir(parents=True, exist_ok=True)
plt.savefig(FIG_PATH, dpi=300, bbox_inches='tight')
plt.close()
print(f"\nSaved Confusion Matrix image to: {FIG_PATH}")