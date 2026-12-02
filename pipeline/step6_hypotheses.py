"""Step 6: test each hypothesis with logistic regression and repo-level bootstrap 95% intervals."""
import os
import math
import numpy as np
import pandas as pd
import duckdb
from sklearn.linear_model import LogisticRegression

work = os.path.expanduser("~/msr2027-work/data")

hypotheses = [
    ["H1", "Edge-cases section -> later fix commit", "has_edge_cases", "fix_commit"],
    ["H2", "Acceptance criteria -> later fix commit", "has_acceptance", "fix_commit"],
    ["H3", "Testing section -> later fix commit", "has_testing", "fix_commit"],
    ["H4", "Copied spec -> edited again", "copied", "edited_later"],
    ["H5", "+10 pts Gherkin lines -> later fix commit", "gherkin_x10", "fix_commit"],
    ["H6", "+10 pts EARS lines -> later fix commit", "ears_x10", "fix_commit"],
    ["H7", "Edge-cases section -> later fix PR", "has_edge_cases", "later_fix_pr"],
]

def load_data():
    """Join the specs, their outcomes and the line and heading features into one table."""
    con = duckdb.connect(work + "/specmine.duckdb", read_only=True)
    specs = con.sql("""
SELECT s.*, o.edited_later, o.fix_commit, o.fix_strict, p.later_fix_pr
FROM specs s
JOIN outcomes o USING (file_url_sha16)
LEFT JOIN pr_outcomes p USING (file_url_sha16)
""").df()
    lines = pd.read_parquet(work + "/line_features.parquet")
    headings = pd.read_parquet(work + "/heading_features.parquet")

    data = specs.merge(lines, on="file_url_sha16")
    data = data.merge(headings, on="file_url_sha16", how="left")
    for column in ["has_edge_cases", "has_acceptance", "has_testing", "has_security", "n_headings"]:
        data[column] = data[column].fillna(0)
    data = data[data["n_lines"] >= 5]
    data = data.sort_values("file_url_sha16").reset_index(drop=True)
    print("specs:", len(specs), "removed with fewer than 5 lines:", len(specs) - len(data))
    print("specs analyzed:", len(data), "repos:", data["repo_name"].nunique(), "copied:", data["copied"].sum())
    return data

def add_features(data):
    """Add the log-scaled controls, the per-10-point form shares, and the grouped framework and month."""
    data["log_words"] = np.log(data["n_words"])
    data["log_stars"] = np.log(data["repo_stars"] + 1)
    data["log_days"] = np.log(data["days_at_risk"].clip(lower=0) + 1)
    data["gherkin_x10"] = data["share_gherkin"] * 10
    data["ears_x10"] = data["share_ears"] * 10

    framework_counts = data["framework"].value_counts()
    big_frameworks = framework_counts[framework_counts >= 200].index
    data["framework_group"] = data["framework"].where(data["framework"].isin(big_frameworks), "other")
    month_counts = data["month"].value_counts()
    big_months = month_counts[month_counts >= 500].index
    data["month_group"] = data["month"].where(data["month"].isin(big_months), "other")
    return data

def make_x(table, feature):
    """The model inputs: the feature being tested, the controls, and framework and month dummies."""
    x = table[[feature, "log_words", "log_stars", "log_days"]].astype(float)
    dummies = pd.get_dummies(table[["framework_group", "month_group"]], drop_first=True, dtype=float)
    x = pd.concat([x, dummies], axis=1)
    return x

def odds_ratio(x, y, weights, feature):
    """Fit an (effectively unpenalized) logistic regression and return the odds ratio of the first column."""
    model = LogisticRegression(C=1000000, max_iter=2000)
    model.fit(x, y, sample_weight=weights)
    return math.exp(model.coef_[0][0]), model

def change_in_points(model, x, feature):
    """Average change in predicted probability, in percentage points, when the feature is switched on (or raised by one unit)."""
    with_feature = x.copy()
    without_feature = x.copy()
    if set(x[feature].unique()) <= {0.0, 1.0}:
        with_feature[feature] = 1.0
        without_feature[feature] = 0.0
    else:
        with_feature[feature] = x[feature] + 0.5
        without_feature[feature] = x[feature] - 0.5
    difference = model.predict_proba(with_feature)[:, 1] - model.predict_proba(without_feature)[:, 1]
    return difference.mean() * 100

def test_hypothesis(table, feature, outcome, rounds):
    """Specs, repos, odds ratio, bootstrap 95% interval and p-value (resampling whole repos), and change in points for one hypothesis."""
    table = table[table[outcome].notna()]
    x = make_x(table, feature)
    y = table[outcome].astype(int)
    ones = np.ones(len(table))
    estimate, model = odds_ratio(x, y, ones, feature)
    points = change_in_points(model, x, feature)
    repos = table["repo_name"].unique()
    random = np.random.default_rng(2027)
    bootstrap = []
    for i in range(rounds):
        chosen = random.choice(repos, size=len(repos), replace=True)
        counts = pd.Series(chosen).value_counts()
        weights = table["repo_name"].map(counts).fillna(0).to_numpy()
        keep = weights > 0
        value, model = odds_ratio(x[keep], y[keep], weights[keep], feature)
        bootstrap.append(value)
    bootstrap = np.array(bootstrap)
    low = np.percentile(bootstrap, 2.5)
    high = np.percentile(bootstrap, 97.5)
    above = (bootstrap >= 1).mean()
    below = (bootstrap <= 1).mean()
    p = min(1.0, 2 * min(above, below))
    return [len(table), len(repos), y.mean(), estimate, low, high, p, points]

def run_hypotheses(data):
    """Test every hypothesis and save the results table."""
    rows = []
    for hid, claim, feature, outcome in hypotheses:
        result = test_hypothesis(data, feature, outcome, 100)
        supported = result[5] < 1
        rows.append([hid, claim, feature, outcome] + result + [supported])
        print(hid, claim, [round(v, 3) for v in result], supported)

    table = pd.DataFrame(rows, columns=["id", "claim", "feature", "outcome", "specs", "repos", "outcome_rate",
                                        "odds_ratio", "low", "high", "p", "change_pp", "supported"])
    table.to_csv("results/hypotheses.csv", index=False)
    print(table.round(3))

def main():
    data = add_features(load_data())
    data.to_parquet(work + "/analysis.parquet")
    run_hypotheses(data)

if __name__ == "__main__":
    main()
