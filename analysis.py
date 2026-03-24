import os
from glob import glob
from functools import lru_cache

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.ticker import FuncFormatter

def _resolve_default_data_path():
    env_path = os.getenv("AI_MODELS_CSV_PATH")
    if env_path:
        return env_path

    project_dir = os.path.dirname(os.path.abspath(__file__))
    exact_match = os.path.join(project_dir, "ai_models_performance.csv")
    if os.path.exists(exact_match):
        return exact_match

    candidate_paths = sorted(
        glob(os.path.join(project_dir, "ai_models_performance*.csv")),
        key=os.path.getmtime,
        reverse=True,
    )
    if candidate_paths:
        return candidate_paths[0]

    return r"C:\Users\prana\Downloads\ai_models_performance.csv"


DATA_PATH = _resolve_default_data_path()
CHART_DPI = 160
BASIC_CHART_FILES = [
    os.path.join("static", "chart1.png"),
    os.path.join("static", "chart2.png"),
    os.path.join("static", "chart3.png"),
]
ADVANCED_CHART_FILES = [
    os.path.join("static", "advanced_chart1.png"),
    os.path.join("static", "advanced_chart2.png"),
    os.path.join("static", "advanced_chart3.png"),
]


def _parse_price(value):
    if pd.isna(value):
        return np.nan

    cleaned = str(value).strip().replace("$", "").replace(",", "")
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_context_window(value):
    if pd.isna(value):
        return np.nan

    cleaned = str(value).strip().lower().replace(" ", "")
    if not cleaned or cleaned == "nan":
        return np.nan

    multiplier = 1
    if cleaned.endswith("k"):
        multiplier = 1_000
        cleaned = cleaned[:-1]
    elif cleaned.endswith("m"):
        multiplier = 1_000_000
        cleaned = cleaned[:-1]

    numeric_value = pd.to_numeric(cleaned, errors="coerce")
    if pd.isna(numeric_value):
        return np.nan

    return float(numeric_value) * multiplier


def _context_band(tokens):
    if pd.isna(tokens):
        return "Unknown"
    if tokens <= 128_000:
        return "<= 128k"
    if tokens <= 256_000:
        return "129k - 256k"
    if tokens <= 400_000:
        return "257k - 400k"
    return "> 400k"


def _data_signature():
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(
            f"CSV file not found at {DATA_PATH}. "
            "Set AI_MODELS_CSV_PATH to override the location."
        )

    file_stats = os.stat(DATA_PATH)
    return DATA_PATH, file_stats.st_mtime_ns, file_stats.st_size


@lru_cache(maxsize=1)
def _load_data_cached(data_path, _modified_time_ns, _file_size):
    df = pd.read_csv(data_path).rename(
        columns={
            "Model": "model",
            "Context Window": "context_window",
            "Creator": "creator",
            "Intelligence Index": "intelligence_index",
            "Price (Blended USD/1M Tokens)": "price_per_million_tokens",
            "Speed(median token/s)": "speed_tokens_per_second",
            "Latency (First Answer Chunk /s)": "latency_seconds",
        }
    )

    required_columns = {
        "model",
        "context_window",
        "creator",
        "intelligence_index",
        "price_per_million_tokens",
        "speed_tokens_per_second",
        "latency_seconds",
    }
    missing_columns = sorted(required_columns.difference(df.columns))
    if missing_columns:
        raise ValueError(
            "The CSV is missing required columns: " + ", ".join(missing_columns)
        )

    df["intelligence_index"] = pd.to_numeric(df["intelligence_index"], errors="coerce")
    df["price_per_million_tokens"] = df["price_per_million_tokens"].map(_parse_price)
    df["speed_tokens_per_second"] = pd.to_numeric(
        df["speed_tokens_per_second"], errors="coerce"
    )
    df["latency_seconds"] = pd.to_numeric(df["latency_seconds"], errors="coerce")
    df["context_window_tokens"] = df["context_window"].map(_parse_context_window)

    df.loc[df["speed_tokens_per_second"] <= 0, "speed_tokens_per_second"] = np.nan
    df.loc[df["latency_seconds"] <= 0, "latency_seconds"] = np.nan

    df["value_score"] = (
        df["intelligence_index"] / df["price_per_million_tokens"]
    ).replace([np.inf, -np.inf], np.nan)
    df["responsiveness_score"] = (
        df["speed_tokens_per_second"] / df["latency_seconds"]
    ).replace([np.inf, -np.inf], np.nan)

    df["performance_band"] = pd.cut(
        df["intelligence_index"],
        bins=[-np.inf, 20, 35, 45, np.inf],
        labels=["Emerging", "Solid", "Strong", "Elite"],
    )
    df["context_band"] = df["context_window_tokens"].map(_context_band)

    return df.sort_values(
        ["intelligence_index", "speed_tokens_per_second"],
        ascending=[False, False],
        na_position="last",
    ).reset_index(drop=True)


def load_data():
    return _load_data_cached(*_data_signature()).copy(deep=True)


def _prepare_plot():
    plt.style.use("dark_background")
    sns.set_theme(style="darkgrid")
    sns.set_palette("crest")


def _format_context_tokens(value, _position=None):
    if pd.isna(value):
        return "N/A"
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.0f}k"
    return f"{value:.0f}"


def _save_placeholder_chart(title, note, output_path):
    plt.figure(figsize=(12, 7), facecolor="#0f172a")
    ax = plt.gca()
    ax.set_facecolor("#0f172a")
    ax.axis("off")
    ax.text(0.5, 0.6, title, ha="center", va="center", color="white", fontsize=18, weight="bold")
    ax.text(0.5, 0.46, note, ha="center", va="center", color="#cbd5e1", fontsize=11)
    plt.tight_layout()
    plt.savefig(output_path, dpi=CHART_DPI, bbox_inches="tight", facecolor="#0f172a")
    plt.close()


def _chart_outputs_current(output_paths):
    if not output_paths or not all(os.path.exists(path) for path in output_paths):
        return False

    source_mtime = max(os.path.getmtime(DATA_PATH), os.path.getmtime(__file__))
    oldest_output_mtime = min(os.path.getmtime(path) for path in output_paths)
    return oldest_output_mtime >= source_mtime


def generate_charts(force=False):
    os.makedirs("static", exist_ok=True)
    if not force and _chart_outputs_current(BASIC_CHART_FILES):
        return False

    df = load_data()
    _prepare_plot()

    value_df = df.dropna(subset=["price_per_million_tokens", "intelligence_index", "value_score"]).copy()
    highlighted_models = value_df.nlargest(6, "value_score")
    if value_df.empty:
        _save_placeholder_chart(
            "Which Models Offer The Best Value?",
            "There is not enough price and intelligence data in the CSV to draw this chart yet.",
            "static/chart1.png",
        )
    else:
        plt.figure(figsize=(13, 8), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")
        sns.scatterplot(
            data=value_df,
            x="price_per_million_tokens",
            y="intelligence_index",
            color="#38bdf8",
            s=90,
            alpha=0.35,
            edgecolor=None,
        )
        sns.scatterplot(
            data=highlighted_models,
            x="price_per_million_tokens",
            y="intelligence_index",
            color="#f59e0b",
            s=180,
            edgecolor="white",
            linewidth=0.8,
            label="Highlighted best-value models",
        )
        for _, row in highlighted_models.iterrows():
            ax.text(
                row["price_per_million_tokens"] + 0.08,
                row["intelligence_index"] + 0.12,
                row["model"],
                fontsize=8,
                color="white",
            )
        plt.xlabel("Price (USD per 1M tokens, lower is better)", color="white")
        plt.ylabel("Intelligence Index (higher is better)", color="white")
        plt.title("Which Models Offer The Best Value?", color="white", pad=16)
        plt.figtext(
            0.02,
            0.01,
            "Look for points that are high and to the left. Orange points are the strongest value picks.",
            color="#cbd5e1",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig("static/chart1.png", dpi=CHART_DPI, bbox_inches="tight", facecolor="#0f172a")
        plt.close()

    creator_summary = (
        df.groupby("creator")
        .agg(models=("model", "count"), avg_intelligence=("intelligence_index", "mean"))
        .query("models >= 2")
        .sort_values(["avg_intelligence", "models"], ascending=[False, False])
        .head(10)
        .sort_values("avg_intelligence")
    )
    if creator_summary.empty:
        creator_summary = (
            df.groupby("creator")
            .agg(models=("model", "count"), avg_intelligence=("intelligence_index", "mean"))
            .sort_values(["avg_intelligence", "models"], ascending=[False, False])
            .head(10)
            .sort_values("avg_intelligence")
        )
    if creator_summary.empty:
        _save_placeholder_chart(
            "Which Creators Score Best On Average?",
            "There is not enough creator data in the CSV to compare averages yet.",
            "static/chart2.png",
        )
    else:
        plt.figure(figsize=(12, 8), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")
        sns.barplot(
            x=creator_summary["avg_intelligence"],
            y=creator_summary.index,
            orient="h",
            palette="viridis",
        )
        for index, (creator, row) in enumerate(creator_summary.iterrows()):
            ax.text(
                row["avg_intelligence"] + 0.2,
                index,
                f"n={int(row['models'])}",
                va="center",
                color="white",
                fontsize=9,
            )
        plt.xlabel("Average Intelligence Index", color="white")
        plt.ylabel("Creator", color="white")
        plt.title("Which Creators Score Best On Average?", color="white", pad=16)
        plt.figtext(
            0.02,
            0.01,
            "Only creators with at least two models are highlighted. Labels show how many models each creator has.",
            color="#cbd5e1",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig("static/chart2.png", dpi=CHART_DPI, bbox_inches="tight", facecolor="#0f172a")
        plt.close()

    speed_df = (
        df.dropna(subset=["speed_tokens_per_second"])
        .sort_values("speed_tokens_per_second", ascending=False)
        .head(10)
        .sort_values("speed_tokens_per_second")
    )
    if speed_df.empty:
        _save_placeholder_chart(
            "Which Models Respond The Fastest?",
            "There is not enough valid speed data in the CSV to draw this chart yet.",
            "static/chart3.png",
        )
    else:
        plt.figure(figsize=(12, 8), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")
        sns.barplot(
            data=speed_df,
            x="speed_tokens_per_second",
            y="model",
            color="#38bdf8",
        )
        for index, row in enumerate(speed_df.itertuples()):
            latency_text = (
                f"{row.latency_seconds:.2f}s latency"
                if pd.notna(row.latency_seconds)
                else "latency N/A"
            )
            ax.text(
                row.speed_tokens_per_second + 2,
                index,
                latency_text,
                va="center",
                color="white",
                fontsize=9,
            )
        plt.xlabel("Speed (tokens/second, higher is better)", color="white")
        plt.ylabel("Model", color="white")
        plt.title("Which Models Respond The Fastest?", color="white", pad=16)
        plt.figtext(
            0.02,
            0.01,
            "Bars show the fastest models in your CSV. Labels add first-response latency for quick comparison.",
            color="#cbd5e1",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig("static/chart3.png", dpi=CHART_DPI, bbox_inches="tight", facecolor="#0f172a")
        plt.close()
    return True


def generate_advanced_charts(force=False):
    os.makedirs("static", exist_ok=True)
    if not force and _chart_outputs_current(ADVANCED_CHART_FILES):
        return False

    df = load_data()
    _prepare_plot()

    top_models = (
        df.dropna(subset=["intelligence_index"])
        .nlargest(10, "intelligence_index")
        .sort_values("intelligence_index")
    )
    if top_models.empty:
        _save_placeholder_chart(
            "Top 10 Models By Intelligence",
            "There is not enough intelligence data in the CSV to rank models yet.",
            "static/advanced_chart1.png",
        )
    else:
        plt.figure(figsize=(13, 9), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")
        sns.barplot(
            data=top_models,
            x="intelligence_index",
            y="model",
            color="#22c55e",
        )
        for index, row in enumerate(top_models.itertuples()):
            price_text = (
                f"${row.price_per_million_tokens:.2f}/1M"
                if pd.notna(row.price_per_million_tokens)
                else "price N/A"
            )
            ax.text(row.intelligence_index + 0.15, index, price_text, va="center", color="white", fontsize=9)
        plt.xlabel("Intelligence Index", color="white")
        plt.ylabel("Model", color="white")
        plt.title("Top 10 Models By Intelligence", color="white", pad=16)
        plt.figtext(
            0.02,
            0.01,
            "Longer bars are stronger. Labels show price so you can spot expensive versus efficient leaders.",
            color="#cbd5e1",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig(
            "static/advanced_chart1.png",
            dpi=CHART_DPI,
            bbox_inches="tight",
            facecolor="#0f172a",
        )
        plt.close()

    lowest_latency_df = (
        df.dropna(subset=["latency_seconds"])
        .nsmallest(10, "latency_seconds")
        .sort_values("latency_seconds", ascending=False)
    )
    if lowest_latency_df.empty:
        _save_placeholder_chart(
            "Which Models Answer First?",
            "There is not enough latency data in the CSV to compare first-answer speed yet.",
            "static/advanced_chart2.png",
        )
    else:
        plt.figure(figsize=(12, 8), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")
        sns.barplot(
            data=lowest_latency_df,
            x="latency_seconds",
            y="model",
            color="#f59e0b",
        )
        for index, row in enumerate(lowest_latency_df.itertuples()):
            speed_text = (
                f"{row.speed_tokens_per_second:.0f} tok/s"
                if pd.notna(row.speed_tokens_per_second)
                else "speed N/A"
            )
            ax.text(
                row.latency_seconds + 0.05,
                index,
                speed_text,
                va="center",
                color="white",
                fontsize=9,
            )
        plt.xlabel("Latency To First Answer (seconds, lower is better)", color="white")
        plt.ylabel("Model", color="white")
        plt.title("Which Models Answer First?", color="white", pad=16)
        plt.figtext(
            0.02,
            0.01,
            "Shorter bars are better. Labels show token speed so you can balance quick starts with throughput.",
            color="#cbd5e1",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig(
            "static/advanced_chart2.png",
            dpi=CHART_DPI,
            bbox_inches="tight",
            facecolor="#0f172a",
        )
        plt.close()

    context_df = (
        df.dropna(subset=["context_window_tokens"])
        .nlargest(10, "context_window_tokens")
        .sort_values("context_window_tokens")
    )
    if context_df.empty:
        _save_placeholder_chart(
            "Which Models Handle The Longest Inputs?",
            "There is not enough context-window data in the CSV to compare long-input support yet.",
            "static/advanced_chart3.png",
        )
    else:
        plt.figure(figsize=(12, 8), facecolor="#0f172a")
        ax = plt.gca()
        ax.set_facecolor("#0f172a")
        sns.barplot(
            data=context_df,
            x="context_window_tokens",
            y="model",
            color="#a78bfa",
        )
        ax.xaxis.set_major_formatter(FuncFormatter(_format_context_tokens))
        offset = context_df["context_window_tokens"].max() * 0.01
        for index, row in enumerate(context_df.itertuples()):
            intelligence_text = (
                f"Intelligence {row.intelligence_index:.2f}"
                if pd.notna(row.intelligence_index)
                else "intelligence N/A"
            )
            ax.text(
                row.context_window_tokens + offset,
                index,
                intelligence_text,
                va="center",
                color="white",
                fontsize=9,
            )
        plt.xlabel("Context Window", color="white")
        plt.ylabel("Model", color="white")
        plt.title("Which Models Handle The Longest Inputs?", color="white", pad=16)
        plt.figtext(
            0.02,
            0.01,
            "Longer bars mean larger prompts or documents can fit into one request.",
            color="#cbd5e1",
            fontsize=10,
        )
        plt.tight_layout()
        plt.savefig(
            "static/advanced_chart3.png",
            dpi=CHART_DPI,
            bbox_inches="tight",
            facecolor="#0f172a",
        )
        plt.close()
    return True


if __name__ == "__main__":
    generate_charts()
    generate_advanced_charts()
