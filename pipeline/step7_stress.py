"""Step 7: rerun each hypothesis under stress tests (strict outcome, held-out repositories, each framework)."""
import os
import pandas as pd
from sklearn.model_selection import train_test_split
from step6_hypotheses import hypotheses
from step6_hypotheses import test_hypothesis

work = os.path.expanduser("~/msr2027-work/data")

def held_out_repos(data):
    """Hold out a random third of the repositories."""
    repos = sorted(data["repo_name"].unique())
    kept_repos, held_repos = train_test_split(repos, test_size=1 / 3, random_state=2027)
    held = data[data["repo_name"].isin(held_repos)]
    print("held-out specs:", len(held), "repos:", held["repo_name"].nunique())
    return held

def enough_repos(table, feature, outcome):
    """Only run a check if at least 50 repos have the feature."""
    table = table[table[outcome].notna()]
    return table[table[feature] > 0]["repo_name"].nunique() >= 50

def build_checks(data, held):
    """List every (hypothesis, check, table) combination to run."""
    checks = []
    for hid, claim, feature, outcome in hypotheses:
        checks.append([hid, "main", data, feature, outcome])
        if outcome == "fix_commit":
            checks.append([hid, "strict fix outcome", data, feature, "fix_strict"])
        if enough_repos(held, feature, outcome):
            checks.append([hid, "held-out repositories", held, feature, outcome])
        for framework in ["openspec", "speckit", "adhoc_other"]:
            part = data[data["framework"] == framework]
            if enough_repos(part, feature, outcome):
                checks.append([hid, "only " + framework, part, feature, outcome])
    return checks

def run_checks(checks):
    """Run every check and save the stress test table."""
    rows = []
    for hid, check, table, feature, outcome in checks:
        result = test_hypothesis(table, feature, outcome, 100)
        rows.append([hid, check] + result)
        print(hid, check, [round(v, 3) for v in result])

    stress = pd.DataFrame(rows, columns=["id", "check", "specs", "repos", "outcome_rate", "odds_ratio", "low", "high", "p", "change_pp"])
    stress.to_csv("results/stress_tests.csv", index=False)
    print(stress.round(3))

def main():
    data = pd.read_parquet(work + "/analysis.parquet")
    held = held_out_repos(data)
    checks = build_checks(data, held)
    run_checks(checks)

if __name__ == "__main__":
    main()
