"""Step 2: split every spec into requirement lines and headings, saved as parquet parts."""
import os
import re
import duckdb
import pandas as pd

work = os.path.expanduser("~/msr2027-work/data")

bullet = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?")
heading = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
markup = re.compile(r"\*\*|__|`|~~")
structural = re.compile(r"^(?:requirement|scenario)\s*:|^(?:added|modified|removed|renamed)\s+requirements\b", re.I)

def clean(text):
    """Strip list bullets, checkboxes and markdown emphasis from one line."""
    text = bullet.sub("", text)
    text = markup.sub("", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def split_spec(spec_id, content):
    """Split one spec into its text lines (with section) and its headings, skipping code, comments and tables."""
    lines = []
    headings = []
    if content is None:
        content = ""
    section = ""
    number = 0
    in_code = False
    in_comment = False
    for raw in content.splitlines():
        line = raw.strip()
        if line.startswith("```") or line.startswith("~~~"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if in_comment or "<!--" in line:
            in_comment = "-->" not in line
            continue
        match = heading.match(line)
        if match:
            text = clean(match.group(2))
            is_structural = structural.match(text) is not None
            headings.append([spec_id, text[:200], is_structural])
            section = text
            continue
        if line == "":
            continue
        if line.startswith("|") or line.startswith(">"):
            continue
        if set(line) <= set("-=*_ "):
            continue
        text = clean(line)
        if len(text.split()) >= 4:
            lines.append([spec_id, number, section[:120], text[:400]])
            number = number + 1
    return lines, headings

def write_part(part, lines, headings):
    """Save one batch of lines and headings as numbered parquet files."""
    lines = pd.DataFrame(lines, columns=["file_url_sha16", "unit_idx", "section", "text"])
    headings = pd.DataFrame(headings, columns=["file_url_sha16", "heading", "structural"])
    lines.to_parquet(f"{work}/lines/part-{part:03d}.parquet")
    headings.to_parquet(f"{work}/headings/part-{part:03d}.parquet")
    return len(lines), len(headings)

def main():
    os.makedirs(work + "/lines", exist_ok=True)
    os.makedirs(work + "/headings", exist_ok=True)
    con = duckdb.connect(work + "/specmine.duckdb", read_only=True)
    cursor = con.execute("SELECT file_url_sha16, content FROM spec_text WHERE file_url_sha16 IN (SELECT file_url_sha16 FROM specs)")

    part = 0
    total_lines = 0
    total_headings = 0
    while True:
        rows = cursor.fetchmany(20000)
        if len(rows) == 0:
            break
        lines = []
        headings = []
        for spec_id, content in rows:
            spec_lines, spec_headings = split_spec(spec_id, content)
            lines.extend(spec_lines)
            headings.extend(spec_headings)
        n_lines, n_headings = write_part(part, lines, headings)
        total_lines = total_lines + n_lines
        total_headings = total_headings + n_headings
        part = part + 1
        print(part, total_lines, total_headings)

    print("lines:", total_lines, "headings:", total_headings)

if __name__ == "__main__":
    main()
