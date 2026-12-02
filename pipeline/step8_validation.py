"""Step 8: precision and recall of the fix detectors, and agreement between labelers (kappa)."""
import os
import duckdb
import pandas as pd
from sklearn.metrics import cohen_kappa_score

work = os.path.expanduser("~/msr2027-work/data")

def load_sheet(labels_file, key_file):
    """Join a labeled sheet to its key and mark which rows were flagged and which are real corrections."""
    table = pd.read_csv(labels_file, keep_default_na=False)
    keys = pd.read_csv(key_file, dtype=str)
    table = table.merge(keys, on="id")
    table["flagged"] = table["flagged"] == "True"
    table["correction"] = table["label"].str.strip() == "correction"
    return table

def flagged_shares():
    """Share of all later commits and all later PRs that the keyword detectors flag."""
    con = duckdb.connect(work + "/specmine.duckdb", read_only=True)
    flagged_share_commits = con.sql(r"""
SELECT AVG(CASE WHEN regexp_matches(c.message, '(?i)\b(fix|fixes|fixed|bug|correct|wrong|mistake|broken)') THEN 1 ELSE 0 END)
FROM spec_file_commits c JOIN specs s USING (file_url_sha16)
WHERE c.seq_from_oldest > 1 AND s.lang = 'en' AND length(c.message) BETWEEN 5 AND 600
""").fetchone()[0]
    flagged_share_prs = con.sql("""
SELECT AVG(CASE WHEN flagged THEN 1 ELSE 0 END) FROM (
    SELECT DISTINCT p.repo_name, p.pr_number, p.title, p.is_fix AS flagged
    FROM implemented_code x
    JOIN pr_files f ON f.repo_name = x.repo_name AND f.file_path = x.file_path AND f.is_code = 1
    JOIN prs p ON p.tool = f.tool AND p.repo_name = f.repo_name AND p.pr_number = f.pr_number
    WHERE p.merged > x.merged
)
""").fetchone()[0]
    print("share flagged in the data:", round(flagged_share_commits, 3), round(flagged_share_prs, 3))
    return flagged_share_commits, flagged_share_prs

def detector_scores(commits, prs, flagged_share_commits, flagged_share_prs):
    """Precision from the flagged rows; recall estimated by reweighting flagged and unflagged rows to their share in the data."""
    rows = []
    for name, table, share in [["fix commits", commits, flagged_share_commits], ["fix PRs", prs, flagged_share_prs]]:
        print(name)
        print(pd.crosstab(table["flagged"], table["label"].str.strip()))
        precision = table[table["flagged"]]["correction"].mean()
        missed = table[table["flagged"] == False]["correction"].mean()
        recall = precision * share / (precision * share + missed * (1 - share))
        rows.append([name, len(table), share, precision, recall])

    detectors = pd.DataFrame(rows, columns=["detector", "labeled", "flagged_share", "precision", "recall"])
    detectors.to_csv("results/detectors.csv", index=False)
    print(detectors.round(3))

def same(value):
    """Normalize a label cell (lowercase, sorted, ';'-separated) so multi-label answers compare equal."""
    parts = [p.strip().lower() for p in value.split(";") if p.strip() != ""]
    parts.sort()
    return ";".join(parts)

def compare(first_file, second_file, column):
    """Rows labeled by both, percent agreement and Cohen's kappa between two sheets."""
    first = pd.read_csv(first_file, keep_default_na=False)[["id", column]]
    second = pd.read_csv(second_file, keep_default_na=False)[["id", column]]
    both = first.merge(second, on="id", suffixes=["_first", "_second"])
    both = both[(both[column + "_first"].str.strip() != "") & (both[column + "_second"].str.strip() != "")]
    a = both[column + "_first"].apply(same)
    b = both[column + "_second"].apply(same)
    return [len(both), (a == b).mean(), cohen_kappa_score(a, b)]

def labeler_agreement():
    """Agreement before the meeting (blind labels) and after it (final labels) on the rows two labelers both labeled."""
    pairs = [
        ["commits", "labels/blind/polina_commits_150.csv", "labels/polina_commits_150.csv", "labels/jake_commits_50.csv", "label"],
        ["round-2 headings", "labels/blind/polina_headings_150.csv", "labels/polina_headings_150.csv", "labels/matthew_headings_50.csv", "labels"],
        ["test lines", "labels/jake_lines_200.csv", "labels/jake_lines_200.csv", "labels/matthew_lines_50.csv", "label"],
    ]
    rows = []
    for name, blind_file, final_file, second_file, column in pairs:
        before = compare(blind_file, second_file, column)
        after = compare(final_file, second_file, column)
        rows.append([name] + before + after[1:])

    agreement = pd.DataFrame(rows, columns=["sheet", "rows_labeled_by_both", "agreement", "kappa", "agreement_after", "kappa_after"])
    agreement.to_csv("results/agreement.csv", index=False)
    print(agreement.round(3))

def main():
    commits = load_sheet("labels/polina_commits_150.csv", "labels/key_commits_150.csv")
    prs = load_sheet("labels/matthew_prs_100.csv", "labels/key_prs_100.csv")
    flagged_share_commits, flagged_share_prs = flagged_shares()
    detector_scores(commits, prs, flagged_share_commits, flagged_share_prs)
    labeler_agreement()

if __name__ == "__main__":
    main()
