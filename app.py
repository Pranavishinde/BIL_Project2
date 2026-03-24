import io
import os

import pandas as pd
from flask import Flask, jsonify, render_template, request, send_file

from analysis import DATA_PATH, generate_advanced_charts, generate_charts, load_data

app = Flask(__name__)
DEBUG_MODE = os.getenv("FLASK_DEBUG", "0") == "1"
RELOAD_MODE = os.getenv("FLASK_RELOAD", "1") == "1"
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.jinja_env.auto_reload = True
CONTEXT_BAND_ORDER = ["<= 128k", "129k - 256k", "257k - 400k", "> 400k", "Unknown"]


def _serialize_records(df):
    display_df = df.copy()
    numeric_columns = [
        "intelligence_index",
        "price_per_million_tokens",
        "speed_tokens_per_second",
        "latency_seconds",
        "value_score",
        "responsiveness_score",
    ]

    for column in numeric_columns:
        if column in display_df.columns:
            display_df[column] = display_df[column].round(2)

    return display_df.astype(object).where(pd.notnull(display_df), None).to_dict(
        orient="records"
    )


def _metric_summary(series):
    clean_series = series.dropna()
    if clean_series.empty:
        return {"min": None, "max": None, "avg": None}

    return {
        "min": round(clean_series.min(), 2),
        "max": round(clean_series.max(), 2),
        "avg": round(clean_series.mean(), 2),
    }


def _serialize_record(row):
    if row is None:
        return None

    return _serialize_records(pd.DataFrame([row.to_dict()]))[0]


def _top_record(df, column, ascending=False):
    clean_df = df.dropna(subset=[column])
    if clean_df.empty:
        return None

    return clean_df.sort_values(column, ascending=ascending).iloc[0]


def _static_file_version(filename):
    file_path = os.path.join(app.static_folder, filename)
    if not os.path.exists(file_path):
        return "0"

    return str(int(os.path.getmtime(file_path)))


@app.context_processor
def inject_asset_helpers():
    return {"asset_version": _static_file_version}


@app.after_request
def add_no_cache_headers(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


def _top_n(df, column, count=5, ascending=False):
    clean_df = df.dropna(subset=[column])
    if clean_df.empty:
        return []

    return _serialize_records(
        clean_df.sort_values(column, ascending=ascending).head(count)
    )


def _format_metric(value, prefix="", suffix="", precision=2):
    if value is None or pd.isna(value):
        return "N/A"

    return f"{prefix}{value:.{precision}f}{suffix}"


def _build_recommendations(df):
    top_model = _top_record(df, "intelligence_index")
    best_value = _top_record(df, "value_score")
    fastest = _top_record(df, "speed_tokens_per_second")
    lowest_latency = _top_record(df, "latency_seconds", ascending=True)
    longest_context = _top_record(df, "context_window_tokens")

    recommendation_specs = [
        (
            "Best Overall",
            "Highest intelligence score in your CSV.",
            top_model,
            "Intelligence",
            lambda row: _format_metric(row["intelligence_index"]),
            lambda row: f"Price {_format_metric(row['price_per_million_tokens'], prefix='$')} / 1M",
        ),
        (
            "Best Budget",
            "Strongest intelligence-per-dollar balance.",
            best_value,
            "Value Score",
            lambda row: _format_metric(row["value_score"]),
            lambda row: f"Price {_format_metric(row['price_per_million_tokens'], prefix='$')} / 1M",
        ),
        (
            "Fastest Output",
            "Highest median tokens per second.",
            fastest,
            "Speed",
            lambda row: _format_metric(row["speed_tokens_per_second"], suffix=" tok/s"),
            lambda row: f"Latency {_format_metric(row['latency_seconds'], suffix=' s')}",
        ),
        (
            "Lowest Latency",
            "Fastest first answer chunk.",
            lowest_latency,
            "Latency",
            lambda row: _format_metric(row["latency_seconds"], suffix=" s"),
            lambda row: f"Speed {_format_metric(row['speed_tokens_per_second'], suffix=' tok/s')}",
        ),
        (
            "Longest Context",
            "Best for large prompts and long documents.",
            longest_context,
            "Context Window",
            lambda row: row["context_window"],
            lambda row: f"Intelligence {_format_metric(row['intelligence_index'])}",
        ),
    ]

    recommendations = []
    for title, description, row, metric_label, metric_builder, supporting_builder in recommendation_specs:
        if row is None:
            continue

        recommendations.append(
            {
                "title": title,
                "description": description,
                "model": row["model"],
                "creator": row["creator"],
                "metric_label": metric_label,
                "metric_value": metric_builder(row),
                "supporting_value": supporting_builder(row),
                "performance_band": row.get("performance_band") or "N/A",
            }
        )

    return recommendations


def _build_rankings(df):
    return {
        "top_intelligence": _top_n(df, "intelligence_index"),
        "top_value": _top_n(df, "value_score"),
        "top_speed": _top_n(df, "speed_tokens_per_second"),
        "top_low_latency": _top_n(df, "latency_seconds", ascending=True),
        "top_long_context": _top_n(df, "context_window_tokens"),
    }


@app.errorhandler(FileNotFoundError)
def handle_missing_file(error):
    return str(error), 500


@app.errorhandler(ValueError)
def handle_invalid_csv(error):
    return str(error), 500


@app.route("/")
def home():
    df = load_data()

    top_model = _top_record(df, "intelligence_index")
    stats = {
        "total_models": len(df),
        "total_creators": df["creator"].nunique(),
        "avg_intelligence": round(df["intelligence_index"].mean(), 2),
        "top_model": top_model["model"] if top_model is not None else "N/A",
    }
    creator_options = sorted(df["creator"].dropna().unique().tolist())
    context_options = [
        band for band in CONTEXT_BAND_ORDER if band in set(df["context_band"].dropna())
    ]

    return render_template(
        "index.html",
        data=_serialize_records(df),
        stats=stats,
        recommendations=_build_recommendations(df),
        creator_options=creator_options,
        context_options=context_options,
        data_path=DATA_PATH,
        source_file=os.path.basename(DATA_PATH),
    )


@app.route("/api/models")
def api_models():
    df = load_data()
    return jsonify(_serialize_records(df))


@app.route("/api/stats")
def api_stats():
    df = load_data()

    fastest = _top_record(df, "speed_tokens_per_second")
    cheapest = _top_record(df, "price_per_million_tokens", ascending=True)
    best_value = _top_record(df, "value_score")
    lowest_latency = _top_record(df, "latency_seconds", ascending=True)

    stats = {
        "data_source": DATA_PATH,
        "total_models": len(df),
        "total_creators": df["creator"].nunique(),
        "creators": df["creator"].value_counts().to_dict(),
        "metrics": {
            "intelligence_index": _metric_summary(df["intelligence_index"]),
            "price_per_million_tokens": _metric_summary(df["price_per_million_tokens"]),
            "speed_tokens_per_second": _metric_summary(df["speed_tokens_per_second"]),
            "latency_seconds": _metric_summary(df["latency_seconds"]),
        },
        "leaders": {
            "fastest": _serialize_record(fastest),
            "cheapest": _serialize_record(cheapest),
            "best_value": _serialize_record(best_value),
            "lowest_latency": _serialize_record(lowest_latency),
        },
    }

    return jsonify(stats)


@app.route("/charts")
def charts():
    generate_charts()
    chart_versions = {
        "chart1": _static_file_version("chart1.png"),
        "chart2": _static_file_version("chart2.png"),
        "chart3": _static_file_version("chart3.png"),
    }
    return render_template(
        "charts.html",
        source_file=os.path.basename(DATA_PATH),
        chart_versions=chart_versions,
    )


@app.route("/insights", methods=["GET", "POST"])
def insights():
    answer = None
    question = None

    if request.method == "POST":
        question = request.form["question"].strip()
        df = load_data()
        question_lower = question.lower()

        strongest = _top_record(df, "intelligence_index")
        cheapest = _top_record(df, "price_per_million_tokens", ascending=True)
        fastest = _top_record(df, "speed_tokens_per_second")
        quickest = _top_record(df, "latency_seconds", ascending=True)
        best_value = _top_record(df, "value_score")
        widest_context = _top_record(df, "context_window_tokens")

        if any(
            keyword in question_lower
            for keyword in ["best", "strong", "smart", "intelligence", "top model"]
        ) and strongest is not None:
            answer = (
                f"{strongest['model']} from {strongest['creator']} leads the dataset "
                f"with an intelligence index of {strongest['intelligence_index']:.2f}."
            )
        elif any(
            keyword in question_lower for keyword in ["cheap", "price", "cost", "affordable"]
        ) and cheapest is not None:
            answer = (
                f"{cheapest['model']} from {cheapest['creator']} is the lowest-cost option "
                f"at ${cheapest['price_per_million_tokens']:.2f} per 1M tokens."
            )
        elif any(keyword in question_lower for keyword in ["fast", "speed", "throughput"]) and fastest is not None:
            answer = (
                f"{fastest['model']} is the fastest model in this file at "
                f"{fastest['speed_tokens_per_second']:.2f} tokens per second."
            )
        elif any(keyword in question_lower for keyword in ["latency", "quick", "response"]) and quickest is not None:
            answer = (
                f"{quickest['model']} has the lowest latency in the dataset at "
                f"{quickest['latency_seconds']:.2f} seconds to first answer chunk."
            )
        elif any(keyword in question_lower for keyword in ["value", "efficient", "deal"]) and best_value is not None:
            answer = (
                f"{best_value['model']} offers the strongest value score at "
                f"{best_value['value_score']:.2f}, combining intelligence with price efficiency."
            )
        elif any(keyword in question_lower for keyword in ["context", "window", "token limit"]) and widest_context is not None:
            answer = (
                f"{widest_context['model']} has the largest context window at "
                f"{widest_context['context_window']}."
            )
        elif any(keyword in question_lower for keyword in ["creator", "company", "vendor"]) and not df.empty:
            creator_counts = df["creator"].value_counts()
            answer = (
                f"{creator_counts.index[0]} has the largest model lineup in this file "
                f"with {int(creator_counts.iloc[0])} entries."
            )
        else:
            answer = (
                "Try questions like: Which model has the highest intelligence? "
                "Which model is cheapest? Which creator has the most entries? "
                "Which model is fastest?"
            )

    return render_template(
        "insights.html",
        question=question,
        answer=answer,
        source_file=os.path.basename(DATA_PATH),
    )


@app.route("/export/<format>")
def export_data(format):
    df = load_data()

    if format == "csv":
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)

        return send_file(
            io.BytesIO(output.getvalue().encode()),
            mimetype="text/csv",
            as_attachment=True,
            download_name=os.path.basename(DATA_PATH),
        )

    if format == "json":
        return jsonify(_serialize_records(df))

    return "Invalid format", 400


@app.route("/compare")
def compare():
    df = load_data()
    models = df.sort_values(
        ["intelligence_index", "value_score", "speed_tokens_per_second"],
        ascending=[False, False, False],
        na_position="last",
    ).head(15)

    return render_template(
        "compare.html",
        models=_serialize_records(models),
        source_file=os.path.basename(DATA_PATH),
    )


@app.route("/trends")
def trends():
    df = load_data()
    generate_advanced_charts()
    chart_versions = {
        "advanced_chart1": _static_file_version("advanced_chart1.png"),
        "advanced_chart2": _static_file_version("advanced_chart2.png"),
        "advanced_chart3": _static_file_version("advanced_chart3.png"),
    }

    creator_summary = (
        df.groupby("creator")
        .agg(
            models=("model", "count"),
            avg_intelligence=("intelligence_index", "mean"),
            avg_price=("price_per_million_tokens", "mean"),
            avg_speed=("speed_tokens_per_second", "mean"),
            avg_latency=("latency_seconds", "mean"),
            avg_value=("value_score", "mean"),
        )
        .round(2)
        .sort_values(["avg_intelligence", "models"], ascending=[False, False])
        .reset_index()
    )

    return render_template(
        "trends.html",
        recommendations=_build_recommendations(df),
        rankings=_build_rankings(df),
        trends=_serialize_records(creator_summary),
        source_file=os.path.basename(DATA_PATH),
        chart_versions=chart_versions,
    )


if __name__ == "__main__":
    app.run(debug=DEBUG_MODE, use_reloader=RELOAD_MODE, host="0.0.0.0", port=5000)
