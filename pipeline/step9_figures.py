"""Step 9: draw the paper figures into figures/ (PNG and PDF)."""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

work = os.path.expanduser("~/msr2027-work/data")
blue = "#2a78d6"
orange = "#eb6834"
aqua = "#1baf7a"
yellow = "#eda100"
gray = "#c9c8c2"
ink = "#0b0b0b"
muted = "#898781"
names = {"openspec": "OpenSpec", "speckit": "Spec Kit", "adhoc_other": "ad-hoc", "specs_generic": "specs/ folder",
         "docs_embedded": "in docs/", "root_bare": "repo root", "caffeine": "Caffeine", "conductor": "Conductor"}
plt.rcParams["font.size"] = 9
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False

def save(figure, name):
    """Save a figure as PNG and PDF and close it."""
    figure.savefig("figures/" + name + ".png", dpi=200, bbox_inches="tight")
    figure.savefig("figures/" + name + ".pdf", bbox_inches="tight")
    plt.close(figure)
    print("saved", name)

def plot_hypotheses(hypotheses):
    """Figure 1: odds ratio and 95% interval for each hypothesis."""
    figure, ax = plt.subplots(figsize=(7.5, 4))
    y = np.arange(len(hypotheses))[::-1]
    for i in range(len(hypotheses)):
        row = hypotheses.iloc[i]
        color = blue if row["supported"] else gray
        ax.plot([row["low"], row["high"]], [y[i], y[i]], color=color, linewidth=2)
        ax.scatter(row["odds_ratio"], y[i], color=color, s=40, zorder=3)
        if row["supported"]:
            text = "OR %.2f (%+.1f pp)" % (row["odds_ratio"], row["change_pp"])
            ax.text(1.03, y[i], text, transform=ax.get_yaxis_transform(), va="center", fontweight="bold", color=ink)
        else:
            text = "OR %.2f, not supported" % row["odds_ratio"]
            ax.text(1.03, y[i], text, transform=ax.get_yaxis_transform(), va="center", color=muted)
    ax.axvline(1, color=muted, linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xticks([0.05, 0.1, 0.25, 0.5, 1, 2])
    ax.set_xticklabels(["0.05", "0.1", "0.25", "0.5", "1", "2"])
    ax.set_yticks(y)
    ax.set_yticklabels(hypotheses["id"] + "  " + hypotheses["claim"])
    ax.set_xlabel("odds ratio with 95% interval (log scale), left of the dashed line = less likely")
    ax.set_title("What a spec contains vs. what happens afterwards", loc="left")
    save(figure, "fig1_hypotheses")

def top_frameworks(data):
    """The (up to 8) most common frameworks that have a display name."""
    frameworks = data["framework"].value_counts()
    frameworks = [f for f in frameworks.index if f in names][:8]
    return frameworks

def plot_forms(data, frameworks):
    """Figure 2: share of each requirement form by framework (also saved as a table)."""
    shares = data.groupby("framework")[["share_gherkin", "share_ears", "share_user_story", "share_prose_req", "share_other"]].mean()
    shares = shares.loc[frameworks[::-1]] * 100
    counts = data["framework"].value_counts()
    shares.assign(specs=counts).to_csv("results/forms_by_framework.csv")

    figure, ax = plt.subplots(figsize=(7.5, 3.6))
    left = np.zeros(len(shares))
    parts = [["share_gherkin", "Gherkin", blue], ["share_ears", "EARS", orange], ["share_user_story", "user story", aqua],
             ["share_prose_req", "prose requirement", yellow], ["share_other", "not a requirement", gray]]
    for column, label, color in parts:
        values = shares[column].to_numpy()
        ax.barh(np.arange(len(shares)), values, left=left, color=color, edgecolor="white", label=label)
        for i in range(len(values)):
            if values[i] >= 9:
                ax.text(left[i] + values[i] / 2, i, "%.0f%%" % values[i], ha="center", va="center", fontsize=8)
        left = left + values
    ax.set_yticks(np.arange(len(shares)))
    ax.set_yticklabels([names[f] + " (" + format(counts[f], ",") + ")" for f in shares.index])
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of requirement lines (%)")
    ax.legend(ncol=5, loc="lower left", bbox_to_anchor=(0, 1.0), frameon=False, fontsize=8)
    ax.set_title("What specs are made of, by framework", loc="left", pad=22)
    save(figure, "fig2_forms_by_framework")

def plot_sections(data, frameworks):
    """Figure 3: share of specs with each key section, by framework (also saved as a table)."""
    sections = ["has_edge_cases", "has_acceptance", "has_testing", "has_security"]
    section_names = ["edge cases", "acceptance", "testing", "security"]
    matrix = data.groupby("framework")[sections].mean().loc[frameworks] * 100
    matrix.to_csv("results/sections_by_framework.csv")
    figure, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.imshow(matrix.to_numpy(), cmap="Blues", vmin=0, vmax=100, aspect="auto")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix.iloc[i, j]
            color = "white" if value > 55 else ink
            ax.text(j, i, "%.0f%%" % value, ha="center", va="center", fontsize=8, color=color)
    ax.set_xticks(range(len(sections)))
    ax.set_xticklabels(section_names)
    ax.set_yticks(range(len(frameworks)))
    ax.set_yticklabels([names[f] for f in frameworks])
    ax.xaxis.tick_top()
    ax.set_title("Share of specs with each key section", loc="left", pad=28)
    save(figure, "fig3_sections_by_framework")

def plot_copies(data):
    """Figure 4: how often original vs. copied specs are edited later (also saved as a table)."""
    edited = data.groupby("copied")["edited_later"].mean() * 100
    sizes = data["copied"].value_counts()
    pd.DataFrame({"specs": sizes, "edited_later": edited}).to_csv("results/copies.csv")
    figure, ax = plt.subplots(figsize=(4.2, 2.8))
    bars = ax.bar([0, 1], [edited[0], edited[1]], color=[gray, blue], width=0.55)
    ax.text(0, edited[0] + 0.6, "%.1f%%" % edited[0], ha="center", fontweight="bold")
    ax.text(1, edited[1] + 0.6, "%.1f%%" % edited[1], ha="center", fontweight="bold")
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["original spec\n(" + format(sizes[0], ",") + ")", "copied from another repo\n(" + format(sizes[1], ",") + ")"])
    ax.set_ylabel("edited after it was created (%)")
    ax.set_ylim(0, edited.max() * 1.25)
    ax.set_title("Copied specs are almost never maintained", loc="left")
    save(figure, "fig4_copies")

def plot_stress(hypotheses):
    """Figure 5: each hypothesis's odds ratio under every stress test."""
    stress = pd.read_csv("results/stress_tests.csv")
    checks = [["main", "main model", blue, "o"], ["strict fix outcome", "strict fix outcome", orange, "s"],
              ["held-out repositories", "held-out repositories", aqua, "D"], ["only openspec", "OpenSpec only", yellow, "^"],
              ["only speckit", "Spec Kit only", "#e87ba4", "v"], ["only adhoc_other", "ad-hoc only", "#6250d6", "P"]]
    ids = list(hypotheses["id"])
    figure, ax = plt.subplots(figsize=(7.5, 0.7 * len(ids) + 1.2))
    base = np.arange(len(ids))[::-1]
    offsets = np.linspace(0.3, -0.3, len(checks))
    for k in range(len(checks)):
        check, shown, color, marker = checks[k]
        labeled = False
        rows = stress[stress["check"] == check]
        for i in range(len(ids)):
            row = rows[rows["id"] == ids[i]]
            if len(row) == 0:
                continue
            row = row.iloc[0]
            y_value = base[i] + offsets[k]
            ax.plot([row["low"], row["high"]], [y_value, y_value], color=color, linewidth=1.5)
            label = None
            if not labeled:
                label = shown
                labeled = True
            ax.scatter(row["odds_ratio"], y_value, color=color, marker=marker, s=30, zorder=3, label=label)
    ax.axvline(1, color=muted, linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xticks([0.05, 0.1, 0.25, 0.5, 1, 2, 4])
    ax.set_xticklabels(["0.05", "0.1", "0.25", "0.5", "1", "2", "4"])
    ax.set_yticks(base)
    ax.set_yticklabels(hypotheses["id"] + "  " + hypotheses["claim"])
    for tick, supported in zip(ax.get_yticklabels(), hypotheses["supported"]):
        tick.set_color(ink if supported else muted)
    ax.legend(ncol=3, loc="lower left", bbox_to_anchor=(0, 1.0), frameon=False, fontsize=8)
    ax.set_xlabel("odds ratio with 95% interval (log scale)")
    ax.set_title("Do the findings survive the stress tests?", loc="left", pad=40)
    save(figure, "fig5_stress_tests")

def plot_line_classifiers():
    """Figure 6: macro F1 of each line classifier on the validation lines."""
    comparison = pd.read_csv("results/lines_comparison.csv")
    figure, ax = plt.subplots(figsize=(5.5, 2.8))
    comparison = comparison.sort_values("f1")
    colors = [blue if i == len(comparison) - 1 else gray for i in range(len(comparison))]
    ax.barh(comparison["model"], comparison["f1"], color=colors)
    for i in range(len(comparison)):
        ax.text(comparison["f1"].iloc[i] + 0.01, i, "%.2f" % comparison["f1"].iloc[i], va="center")
    ax.set_xlim(0, 1)
    ax.set_xlabel("macro F1 on the validation lines")
    ax.set_title("Line-form classifiers compared", loc="left")
    save(figure, "fig6_line_classifiers")

def plot_confusion_matrix():
    """Figure 7: confusion matrix of the line classifier on the test lines."""
    matrix = pd.read_csv("results/lines_confusion_matrix.csv", index_col=0)
    figure, ax = plt.subplots(figsize=(4.6, 4))
    ax.imshow(matrix.to_numpy(), cmap="Blues")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix.iloc[i, j]
            color = "white" if value > matrix.to_numpy().max() / 2 else ink
            ax.text(j, i, str(value), ha="center", va="center", color=color)
    ax.set_xticks(range(len(matrix.columns)))
    ax.set_xticklabels(matrix.columns, rotation=35, ha="right")
    ax.set_yticks(range(len(matrix.index)))
    ax.set_yticklabels(matrix.index)
    ax.set_xlabel("predicted")
    ax.set_ylabel("human label")
    ax.set_title("Line classifier on the test lines", loc="left")
    save(figure, "fig7_line_confusion_matrix")

def main():
    hypotheses = pd.read_csv("results/hypotheses.csv")
    plot_hypotheses(hypotheses)
    data = pd.read_parquet(work + "/analysis.parquet")
    frameworks = top_frameworks(data)
    plot_forms(data, frameworks)
    plot_sections(data, frameworks)
    plot_copies(data)
    plot_stress(hypotheses)
    plot_line_classifiers()
    plot_confusion_matrix()

if __name__ == "__main__":
    main()
