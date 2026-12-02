"""Step 3: draw the label sheets (lines, headings, commits, PRs) into sheets/."""
import os
import duckdb
import pandas as pd

work = os.path.expanduser("~/msr2027-work/data")

def connect():
    """Open the database read-only and expose the split lines and headings as views."""
    con = duckdb.connect(work + "/specmine.duckdb", read_only=True)
    con.sql(f"CREATE TEMP VIEW lines AS SELECT * FROM read_parquet('{work}/lines/*.parquet')")
    con.sql(f"CREATE TEMP VIEW headings AS SELECT * FROM read_parquet('{work}/headings/*.parquet')")
    return con

def save(table, name, columns, key_columns):
    """Write a blank label sheet and its answer key (the hidden columns) to sheets/."""
    sheet = table[["id"] + columns].copy()
    if "headings" in name:
        sheet["labels"] = ""
    else:
        sheet["label"] = ""
    sheet["notes"] = ""
    sheet.to_csv("sheets/" + name, index=False)
    table[["id"] + key_columns].to_csv("sheets/key_" + name.split("_", 1)[1], index=False)
    print(name, len(sheet))
    return sheet

def sample_lines_500(con):
    """Training lines: the original random lines plus 60 lines per cue type."""
    key = pd.read_csv("labels/key_lines_500.csv")
    con.register("random_lines", key[key["sample_type"] == "random"][["file_url_sha16", "unit_idx"]])
    lines_500 = con.sql(r"""
WITH u AS (
    SELECT l.*, s.lang,
           CASE WHEN regexp_matches(l.text, '(?i)\bas an?\b.{0,80}\bi (want|need|can|would like)\b') THEN 'story'
                WHEN regexp_matches(l.text, '(?i)^(given|when|then|and|but)\b') THEN 'gwt'
                WHEN regexp_matches(l.text, '(?i)\bshall\b') THEN 'shall'
                WHEN regexp_matches(l.text, '(?i)\b(must|should|will|needs? to)\b') THEN 'modal'
                ELSE 'none' END AS cue
    FROM lines l JOIN specs s USING (file_url_sha16)
),
random_part AS (
    SELECT u.*, 'random' AS sample_type FROM u JOIN random_lines USING (file_url_sha16, unit_idx)
),
cue_part AS (
    SELECT * EXCLUDE (k), 'enriched' AS sample_type FROM (
        SELECT *, row_number() OVER (PARTITION BY cue ORDER BY hash(file_url_sha16 || unit_idx::VARCHAR || '2027')) AS k
        FROM u WHERE lang = 'en'
    ) WHERE k <= 60
)
SELECT 'L' || lpad(row_number() OVER (ORDER BY hash(file_url_sha16 || unit_idx::VARCHAR || 'shuffle'))::VARCHAR, 3, '0') AS id, *
FROM (SELECT * FROM random_part UNION ALL SELECT * FROM cue_part)
ORDER BY id
""").df()
    save(lines_500, "matthew_lines_500.csv", ["section", "text"], ["file_url_sha16", "unit_idx", "cue", "sample_type"])

def sample_lines_200(con):
    """Held-out test lines, plus the 50-line overlap sheet for the second labeler."""
    key = pd.read_csv("labels/key_lines_200.csv")
    con.register("test_lines", key)
    lines_200 = con.sql("""
SELECT t.id, l.file_url_sha16, l.unit_idx, l.section, l.text
FROM test_lines t JOIN lines l USING (file_url_sha16, unit_idx)
ORDER BY t.id
""").df()
    sheet = save(lines_200, "jake_lines_200.csv", ["section", "text"], ["file_url_sha16", "unit_idx"])
    sheet.head(50).to_csv("sheets/matthew_lines_50.csv", index=False)

def sample_headings_300(con):
    """First heading sheet: the original random headings plus 150 distinct headings."""
    key = pd.read_csv("labels/key_headings_300.csv")
    blank = pd.read_csv("labels/polina_headings_300.csv", keep_default_na=False)
    random_headings = key[key["sample_type"] == "random"].merge(blank[["id", "heading"]], on="id")
    con.register("random_headings", random_headings[["file_url_sha16", "heading"]])
    headings_300 = con.sql("""
WITH h AS (
    SELECT h.file_url_sha16, h.heading, s.framework AS spec_tool
    FROM headings h JOIN specs s USING (file_url_sha16)
    WHERE NOT h.structural AND s.lang = 'en' AND length(h.heading) BETWEEN 2 AND 120
),
random_part AS (
    SELECT r.file_url_sha16, r.heading, s.framework AS spec_tool, 'random' AS sample_type
    FROM random_headings r JOIN specs s USING (file_url_sha16)
),
distinct_part AS (
    SELECT any_value(file_url_sha16) AS file_url_sha16, lower(heading) AS heading, any_value(spec_tool) AS spec_tool, 'distinct' AS sample_type
    FROM h WHERE lower(heading) NOT IN (SELECT lower(heading) FROM random_part)
    GROUP BY lower(heading)
    ORDER BY hash(lower(heading) || '2027')
    LIMIT 150
)
SELECT 'H' || lpad(row_number() OVER (ORDER BY hash(heading || 'shuffle'))::VARCHAR, 3, '0') AS id, *
FROM (SELECT * FROM random_part UNION ALL SELECT * FROM distinct_part)
ORDER BY id
""").df()
    save(headings_300, "polina_headings_300.csv", ["heading"], ["file_url_sha16", "spec_tool", "sample_type"])
    return headings_300

def sample_headings_150(con, headings_300):
    """Second heading sheet: 30 new headings per keyword stratum, plus a 50-heading overlap sheet."""
    con.register("first_headings", headings_300[["heading"]])
    headings_150 = con.sql("""
WITH h AS (
    SELECT h.file_url_sha16, h.heading
    FROM headings h JOIN specs s USING (file_url_sha16)
    WHERE NOT h.structural AND s.lang = 'en' AND length(h.heading) BETWEEN 2 AND 120
      AND lower(h.heading) NOT IN (SELECT lower(heading) FROM first_headings)
),
tagged AS (
    SELECT *, CASE WHEN regexp_matches(lower(heading), 'edge|corner|boundary|limit') THEN 'edge'
                   WHEN regexp_matches(lower(heading), 'accept|success|done|criteria|outcome|metric') THEN 'accept'
                   WHEN regexp_matches(lower(heading), 'test|verif|valid|qa|check') THEN 'test'
                   WHEN regexp_matches(lower(heading), 'secur|auth|permission|privacy|threat|secret') THEN 'security'
                   ELSE 'random' END AS stratum
    FROM h
),
d AS (
    SELECT any_value(file_url_sha16) AS file_url_sha16, lower(heading) AS heading, any_value(stratum) AS stratum
    FROM tagged GROUP BY lower(heading)
),
r AS (
    SELECT *, row_number() OVER (PARTITION BY stratum ORDER BY hash(heading || '2028')) AS k FROM d
)
SELECT 'G' || lpad(row_number() OVER (ORDER BY hash(heading || 'shuffle'))::VARCHAR, 3, '0') AS id, * EXCLUDE (k)
FROM r WHERE k <= 30
ORDER BY id
""").df()
    sheet = save(headings_150, "polina_headings_150.csv", ["heading"], ["file_url_sha16", "stratum"])
    sheet.head(50).to_csv("sheets/matthew_headings_50.csv", index=False)

def sample_commits(con):
    """Commit messages for checking the fix detector: 75 flagged and 75 not flagged."""
    commits = con.sql(r"""
WITH c AS (
    SELECT c.file_url_sha16, c.commit_sha, c.message, s.framework AS spec_tool,
           regexp_matches(c.message, '(?i)\b(fix|fixes|fixed|bug|correct|wrong|mistake|broken)') AS flagged
    FROM spec_file_commits c JOIN specs s USING (file_url_sha16)
    WHERE c.seq_from_oldest > 1 AND s.lang = 'en' AND length(c.message) BETWEEN 5 AND 600
),
r AS (
    SELECT *, row_number() OVER (PARTITION BY flagged ORDER BY hash(commit_sha || '2028')) AS k FROM c
)
SELECT 'M' || lpad(row_number() OVER (ORDER BY hash(commit_sha || 'shuffle'))::VARCHAR, 3, '0') AS id, * EXCLUDE (k)
FROM r WHERE k <= 75
ORDER BY id
""").df()
    commits["message"] = commits["message"].str.replace(r"\s+", " ", regex=True).str[:400]
    sheet = save(commits, "polina_commits_150.csv", ["message"], ["file_url_sha16", "commit_sha", "spec_tool", "flagged"])
    sheet.head(50).to_csv("sheets/jake_commits_50.csv", index=False)

def sample_prs(con):
    """Later PR titles for checking the fix-PR detector: 50 flagged and 50 not flagged."""
    prs = con.sql(r"""
WITH later AS (
    SELECT DISTINCT p.repo_name, p.pr_number, p.title, p.is_fix AS flagged
    FROM implemented_code x
    JOIN pr_files f ON f.repo_name = x.repo_name AND f.file_path = x.file_path AND f.is_code = 1
    JOIN prs p ON p.tool = f.tool AND p.repo_name = f.repo_name AND p.pr_number = f.pr_number
    WHERE p.merged > x.merged
),
r AS (
    SELECT *, row_number() OVER (PARTITION BY flagged ORDER BY hash(repo_name || pr_number::VARCHAR || '2028')) AS k FROM later
)
SELECT 'R' || lpad(row_number() OVER (ORDER BY hash(title || 'shuffle'))::VARCHAR, 3, '0') AS id, * EXCLUDE (k)
FROM r WHERE k <= 50
ORDER BY id
""").df()
    save(prs, "matthew_prs_100.csv", ["title"], ["repo_name", "pr_number", "flagged"])

def main():
    os.makedirs("sheets", exist_ok=True)
    con = connect()
    sample_lines_500(con)
    sample_lines_200(con)
    headings_300 = sample_headings_300(con)
    sample_headings_150(con, headings_300)
    sample_commits(con)
    sample_prs(con)

if __name__ == "__main__":
    main()
