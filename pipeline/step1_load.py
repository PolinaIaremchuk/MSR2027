"""Step 1: load SpecMine into DuckDB and build the specs, outcomes and PR link tables."""
import os
import duckdb

data = os.path.abspath("../specmine-zenodo")
work = os.path.expanduser("~/msr2027-work/data")

def connect():
    """Open (or create) the project DuckDB database in the work folder."""
    os.makedirs(work, exist_ok=True)
    return duckdb.connect(work + "/specmine.duckdb")

def load_tables(con):
    """Expose the SpecMine parquet files as views and copy the spec text into a table."""
    con.sql(f"CREATE OR REPLACE VIEW spec_files AS SELECT * FROM read_parquet('{data}/data/spec_files.parquet')")
    con.sql(f"CREATE OR REPLACE VIEW spec_content_features AS SELECT * FROM read_parquet('{data}/data/spec_content_features.parquet')")
    con.sql(f"CREATE OR REPLACE VIEW spec_file_commits AS SELECT * FROM read_parquet('{data}/data/spec_file_commits.parquet')")
    con.sql(f"CREATE OR REPLACE VIEW pull_requests AS SELECT * FROM read_parquet('{data}/data/pull_requests.parquet')")
    con.sql(f"CREATE OR REPLACE VIEW pr_files AS SELECT * FROM read_parquet('{data}/data/pr_files.parquet')")
    con.sql(f"CREATE TABLE IF NOT EXISTS spec_text AS SELECT file_url_sha16, content FROM read_json_auto('{data}/specs.jsonl.gz')")

def find_copies(con):
    """Flag specs whose exact content appears in another repo and was committed later than the first copy."""
    con.sql("""
CREATE OR REPLACE TABLE copies AS
SELECT file_url_sha16,
       COUNT(DISTINCT repo_name) OVER (PARTITION BY file_content_sha) > 1 AS exact_copy,
       TRY_CAST(file_first_commit_at AS TIMESTAMP) > MIN(TRY_CAST(file_first_commit_at AS TIMESTAMP)) OVER (PARTITION BY file_content_sha) AS later_than_first
FROM spec_files
""")

def build_specs(con):
    """Build the specs table: one row per usable spec with its metadata and copy flag."""
    con.sql("""
CREATE OR REPLACE TABLE specs AS
SELECT sf.file_url_sha16,
       sf.repo_name,
       sf.spec_tool AS framework,
       sf.file_path,
       coalesce(sf.repo_stars, 0) AS repo_stars,
       TRY_CAST(sf.file_first_commit_at AS TIMESTAMP) AS first_commit_at,
       strftime(TRY_CAST(sf.file_first_commit_at AS TIMESTAMP), '%Y-%m') AS month,
       date_diff('day', TRY_CAST(sf.file_first_commit_at AS TIMESTAMP), TIMESTAMP '2026-07-11') AS days_at_risk,
       f.n_words,
       f.lang,
       (c.exact_copy AND c.later_than_first)::INT AS copied
FROM spec_files sf
JOIN spec_content_features f USING (file_url_sha16)
JOIN copies c USING (file_url_sha16)
WHERE sf.commit_history_status = 'done'
  AND sf.content_fetch_status = 'done'
  AND f.n_words >= 30
""")

def build_outcomes(con):
    """Build the commit outcomes per spec: edited later, fix commit, and strict fix commit."""
    con.sql(r"""
CREATE OR REPLACE TABLE outcomes AS
SELECT c.file_url_sha16,
       MAX(CASE WHEN c.seq_from_oldest > 1 THEN 1 ELSE 0 END) AS edited_later,
       MAX(CASE WHEN c.seq_from_oldest > 1
                 AND regexp_matches(c.message, '(?i)\b(fix|fixes|fixed|bug|correct|wrong|mistake|broken)')
                THEN 1 ELSE 0 END) AS fix_commit,
       MAX(CASE WHEN c.seq_from_oldest > 1
                 AND regexp_matches(c.message, '(?i)\b(fix|fixes|fixed|bug|correct|wrong|mistake|broken)')
                 AND NOT regexp_matches(c.message, '(?i)(typo|spell|format|lint|whitespace|prettier|style|link|grammar|wording|indent|markdown|cosmetic|rename|emoji|heading)')
                THEN 1 ELSE 0 END) AS fix_strict
FROM spec_file_commits c
JOIN specs s USING (file_url_sha16)
GROUP BY c.file_url_sha16
""")

def build_pr_links(con):
    """Link specs to the PR that implemented them and find later fix PRs on the same code."""
    con.sql(r"""
CREATE OR REPLACE TABLE prs AS
SELECT tool, repo_name, pr_number, title, touches_code,
       TRY_CAST(merged_at AS TIMESTAMP) AS merged,
       regexp_matches(title, '(?i)\b(fix|fixes|fixed|bug|bugfix|hotfix|patch|revert|regression|broken)\b') AS is_fix
FROM pull_requests
WHERE is_merged = 1
""")

    con.sql("""
CREATE OR REPLACE TABLE implementing_pr AS
SELECT s.file_url_sha16,
       arg_min(p.tool, p.merged) AS tool,
       arg_min(p.repo_name, p.merged) AS repo_name,
       arg_min(p.pr_number, p.merged) AS pr_number,
       MIN(p.merged) AS merged
FROM pr_files f
JOIN prs p USING (tool, repo_name, pr_number)
JOIN specs s ON s.repo_name = f.repo_name AND s.file_path = f.file_path
WHERE f.is_spec = 1 AND p.touches_code = 1
GROUP BY s.file_url_sha16
""")

    con.sql("""
CREATE OR REPLACE TABLE implemented_code AS
SELECT i.file_url_sha16, i.repo_name, i.merged, f.file_path
FROM implementing_pr i
JOIN pr_files f ON f.tool = i.tool AND f.repo_name = i.repo_name AND f.pr_number = i.pr_number
WHERE f.is_code = 1
""")

    con.sql("""
CREATE OR REPLACE TABLE pr_outcomes AS
SELECT i.file_url_sha16,
       coalesce(MAX(CASE WHEN p.is_fix THEN 1 ELSE 0 END), 0) AS later_fix_pr
FROM implementing_pr i
LEFT JOIN implemented_code x ON x.file_url_sha16 = i.file_url_sha16
LEFT JOIN pr_files f ON f.repo_name = x.repo_name AND f.file_path = x.file_path AND f.is_code = 1
LEFT JOIN prs p ON p.tool = f.tool AND p.repo_name = f.repo_name AND p.pr_number = f.pr_number AND p.merged > x.merged
GROUP BY i.file_url_sha16
""")

def print_summary(con):
    """Print row counts, the specs each filter removes, and outcome rates as a quick sanity check."""
    print(con.sql("""
SELECT COUNT(*) AS spec_files,
       COUNT(DISTINCT repo_name) AS repos,
       SUM(CASE WHEN commit_history_status = 'done' AND content_fetch_status = 'done' THEN 1 ELSE 0 END) AS fully_fetched
FROM spec_files
""").df())
    print(con.sql("SELECT COUNT(*) AS specs, COUNT(DISTINCT repo_name) AS repos, SUM(copied) AS copied FROM specs").df())
    print(con.sql("SELECT AVG(edited_later), AVG(fix_commit), AVG(fix_strict) FROM outcomes").df())
    print(con.sql("SELECT COUNT(*) AS linked_specs, AVG(later_fix_pr) FROM pr_outcomes").df())

def main():
    con = connect()
    load_tables(con)
    find_copies(con)
    build_specs(con)
    build_outcomes(con)
    build_pr_links(con)
    print_summary(con)

if __name__ == "__main__":
    main()
