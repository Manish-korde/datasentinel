import json
import os


def save_json(profile: dict, output_dir: str) -> str:
    """
    Saves the full profile dict as a JSON file.
    Returns the path of the saved file.
    """
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "report.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, default=str)
    return path


def save_txt(profile: dict, output_dir: str, analysis: dict | None = None) -> str:
    """
    Formats the profile dict into a human-readable text report.
    Optionally includes V2 analysis sections if analysis dict is provided.
    Returns the path of the saved file.
    """
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "report.txt")
    lines = _build_txt(profile, analysis)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def generate_report(profile: dict, output_dir: str = "reports", analysis: dict | None = None) -> dict:
    """
    Master function. Saves both JSON and TXT reports.
    Merges analysis output into the saved data when provided.
    Returns a dict with the paths of both saved files.
    """
    combined = {**profile, **(analysis or {})}
    return {
        "json": save_json(combined, output_dir),
        "txt": save_txt(profile, output_dir, analysis),
    }


# ── Internal formatting helpers ────────────────────────────────────────────────

def _build_txt(profile: dict, analysis: dict | None = None) -> list[str]:
    lines = []
    _section(lines, "DATASET QUALITY REPORT")
    _basic_info(lines, profile.get("basic_info", {}))
    _dtype_summary(lines, profile.get("dtype_summary", {}))
    _missing_values(lines, profile.get("missing_values", []))
    _duplicate_rows(lines, profile.get("duplicate_rows", {}))
    _duplicate_columns(lines, profile.get("duplicate_columns", []))
    _column_info(lines, profile.get("column_info", []))
    _numeric_stats(lines, profile.get("numeric_stats", {}))
    _categorical_stats(lines, profile.get("categorical_stats", {}))
    _correlation(lines, profile.get("correlation", {}))
    if analysis:
        _section(lines, "V2 ANALYSIS")
        _task_detection(lines, analysis.get("task_detection", {}))
        _exploratory(lines, analysis.get("exploratory", {}))
        _supervised(lines, analysis.get("supervised"))
        _recommendations(lines, analysis.get("recommendations", []))
    return lines


def _section(lines: list, title: str):
    lines += ["", "=" * 60, f"  {title}", "=" * 60]


def _subsection(lines: list, title: str):
    lines += ["", f"── {title} {'─' * (54 - len(title))}"]


def _basic_info(lines: list, info: dict):
    _subsection(lines, "Basic Information")
    lines += [
        f"  File          : {info.get('filename')}",
        f"  Encoding      : {info.get('encoding')}",
        f"  File Size     : {info.get('file_size_kb')} KB",
        f"  Rows          : {info.get('num_rows')}",
        f"  Columns       : {info.get('num_columns')}",
        f"  Memory Usage  : {info.get('memory_usage_kb')} KB",
    ]


def _dtype_summary(lines: list, summary: dict):
    _subsection(lines, "Data Types")
    for dtype, count in summary.items():
        lines.append(f"  {dtype:<15} : {count} column(s)")


def _missing_values(lines: list, missing: list):
    _subsection(lines, "Missing Values")
    if not missing:
        lines.append("  No missing values found.")
        return
    lines.append(f"  {'Column':<25} {'Missing':>8}  {'%':>7}")
    lines.append(f"  {'-'*25} {'-'*8}  {'-'*7}")
    for row in missing:
        bar = "█" * int(row["missing_pct"] / 5)
        lines.append(
            f"  {row['column']:<25} {row['missing_count']:>8}  {row['missing_pct']:>6.1f}%  {bar}"
        )


def _duplicate_rows(lines: list, dupes: dict):
    _subsection(lines, "Duplicate Rows")
    count = dupes.get("duplicate_row_count", 0)
    lines.append(f"  Duplicate rows: {count}")


def _duplicate_columns(lines: list, dupes: list):
    _subsection(lines, "Duplicate Columns")
    if not dupes:
        lines.append("  No duplicate columns found.")
        return
    for pair in dupes:
        lines.append(f"  '{pair['column_a']}' == '{pair['column_b']}'")


def _column_info(lines: list, columns: list):
    _subsection(lines, "Column Overview")
    lines.append(f"  {'Column':<25} {'Type':<12} {'Missing':>8} {'Unique':>8}  Examples")
    lines.append(f"  {'-'*25} {'-'*12} {'-'*8} {'-'*8}  {'-'*20}")
    for col in columns:
        examples = ", ".join(str(e) for e in col["examples"])
        lines.append(
            f"  {col['column']:<25} {col['dtype']:<12} {col['missing']:>8} {col['unique']:>8}  {examples}"
        )


def _numeric_stats(lines: list, stats: dict):
    if not stats:
        return
    _subsection(lines, "Numeric Statistics")
    stat_keys = ["mean", "std", "min", "25%", "50%", "75%", "max"]
    header = f"  {'Column':<20}" + "".join(f"{k:>10}" for k in stat_keys)
    lines.append(header)
    lines.append("  " + "-" * (20 + 10 * len(stat_keys)))
    for col, values in stats.items():
        row = f"  {col:<20}" + "".join(
            f"{values.get(k, ''):>10}" for k in stat_keys
        )
        lines.append(row)


def _categorical_stats(lines: list, stats: dict):
    if not stats:
        return
    _subsection(lines, "Categorical Statistics")
    for col, info in stats.items():
        lines.append(f"\n  {col}")
        lines.append(f"    Unique values  : {info['unique_count']}")
        lines.append(f"    Most frequent  : {info['most_frequent']} ({info['most_frequent_count']} times)")
        lines.append(f"    Top 10 values  :")
        for val, count in list(info["value_counts"].items())[:10]:
            lines.append(f"      {str(val):<30} {count}")


def _correlation(lines: list, corr: dict):
    if not corr:
        return
    _subsection(lines, "Correlation Matrix (Pearson)")
    cols = list(corr.keys())
    header = f"  {'':20}" + "".join(f"{c[:8]:>10}" for c in cols)
    lines.append(header)
    lines.append("  " + "-" * (20 + 10 * len(cols)))
    for col in cols:
        row = f"  {col:<20}" + "".join(
            f"{corr[col].get(c, ''):>10}" for c in cols
        )
        lines.append(row)


# ── V2 formatting helpers ──────────────────────────────────────────────────────

def _task_detection(lines: list, task: dict):
    _subsection(lines, "Task Detection")
    mode = task.get("mode", "unknown")
    lines.append(f"  Mode        : {mode.upper()}")
    if mode == "supervised":
        lines.append(f"  Task        : {task.get('task_type', '').upper()}")
        lines.append(f"  Target      : {task.get('target')}")
        lines.append(f"  Confidence  : {task.get('confidence')}")
        lines.append(f"  Reason      : {task.get('reason')}")
    else:
        lines.append(f"  Reason      : {task.get('reason')}")


def _exploratory(lines: list, exp: dict):
    _subsection(lines, "Exploratory Analysis")

    outliers = exp.get("outliers", [])
    lines.append(f"\n  Outliers ({len(outliers)} column(s) affected)")
    for row in outliers:
        lines.append(f"    {row['column']:<25} {row['outlier_count']} outliers ({row['outlier_pct']}%)  bounds [{row['lower_bound']}, {row['upper_bound']}]")

    skewness = exp.get("skewness", [])
    lines.append(f"\n  Skewness ({len(skewness)} column(s) flagged)")
    for row in skewness:
        lines.append(f"    {row['column']:<25} skew={row['skew']}  {row['direction']}-skewed  severity={row['severity']}")

    nzv = exp.get("near_zero_variance", [])
    lines.append(f"\n  Near-Zero Variance ({len(nzv)} column(s) flagged)")
    for row in nzv:
        lines.append(f"    {row['column']:<25} dominant='{row['dominant_value']}' ({row['dominant_pct']}%)")

    hc = exp.get("high_cardinality", [])
    lines.append(f"\n  High Cardinality ({len(hc)} column(s) flagged)")
    for row in hc:
        lines.append(f"    {row['column']:<25} {row['unique_count']} unique values ({round(row['unique_ratio']*100, 1)}%)")

    mc = exp.get("multicollinearity", [])
    lines.append(f"\n  Multicollinearity ({len(mc)} pair(s) found)")
    for row in mc:
        lines.append(f"    {row['column_a']} <-> {row['column_b']}  corr={row['correlation']}")


def _supervised(lines: list, sup: dict | None):
    if not sup:
        return
    _subsection(lines, "Supervised Analysis")

    imbalance = sup.get("class_imbalance", {})
    if imbalance:
        lines.append(f"\n  Class Imbalance")
        lines.append(f"    Target    : {imbalance.get('target')}")
        lines.append(f"    Severity  : {imbalance.get('severity', 'none').upper()}")
        lines.append(f"    Majority  : {imbalance.get('majority_pct')}%")
        for cls, pct in imbalance.get("class_percentages", {}).items():
            lines.append(f"    Class {str(cls):<10}: {pct}%")

    leakage = sup.get("leakage", [])
    lines.append(f"\n  Leakage Indicators ({len(leakage)} suspect(s))")
    for row in leakage:
        lines.append(f"    {row['column']:<25} confidence={row['confidence']}")
        for reason in row["reasons"]:
            lines.append(f"      - {reason}")

    importance = sup.get("feature_importance", [])
    lines.append(f"\n  Feature Importance (MI scores)")
    lines.append(f"    {'Feature':<25} {'MI Score':>10}  Flag")
    lines.append(f"    {'-'*25} {'-'*10}  {'-'*15}")
    for row in importance:
        flag = "LOW IMPORTANCE" if row["low_importance"] else ""
        lines.append(f"    {row['column']:<25} {row['mi_score']:>10}  {flag}")


def _recommendations(lines: list, recs: list):
    _subsection(lines, "Recommendations")
    if not recs:
        lines.append("  No recommendations generated.")
        return
    lines.append(f"  {'Priority':<10} {'Column':<30} {'Action'}")
    lines.append(f"  {'-'*10} {'-'*30} {'-'*35}")
    for rec in recs:
        lines.append(f"  [{rec['priority']:<6}]  {rec['column']:<30} {rec['action']}")
        lines.append(f"             Reason: {rec['reason']}")
