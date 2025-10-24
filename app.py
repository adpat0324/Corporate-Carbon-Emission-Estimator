"""Streamlit application for the Corporate Carbon Emission Estimator."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict

import altair as alt
import pandas as pd
import streamlit as st

from carbon_estimator import (
    SpendClassifier,
    aggregate_emissions,
    build_summary_pdf,
    load_emission_factors,
    prepare_activity_data,
)

APP_DIR = Path(__file__).resolve().parent
DEFAULT_FACTORS_PATH = APP_DIR / "data" / "ghg_factors.csv"


@st.cache_data(show_spinner=False)
def get_emission_factors(path: Path = DEFAULT_FACTORS_PATH) -> pd.DataFrame:
    return load_emission_factors(str(path))


def resolve_openai_key(user_key: str | None = None) -> str:
    if user_key:
        return user_key
    try:
        return st.secrets.get("openai_api_key", "") or st.secrets.get("OPENAI_API_KEY", "")
    except Exception:
        return os.getenv("OPENAI_API_KEY", "")


def render_sidebar() -> Dict[str, object]:
    with st.sidebar:
        st.header("Settings")
        st.markdown(
            "Configure how activities should be classified and aggregated."
        )

        use_ai = st.toggle("Enable OpenAI classification", value=True)
        user_api_key = ""
        if use_ai:
            user_api_key = st.text_input(
                "OpenAI API Key",
                type="password",
                value=resolve_openai_key(),
                help="Provide a key to send descriptions to OpenAI for classification."
            )

        granularity_options = {"Monthly": "M", "Quarterly": "Q"}
        granularity_label = st.selectbox(
            "Time aggregation",
            options=list(granularity_options.keys()),
            index=0,
        )
        granularity = granularity_options[granularity_label]

        st.markdown(
            "---\n"
            "Upload a CSV with columns such as `date`, `department`, `description`, "
            "`amount_spent`, `fuel_type`, `distance_km`, `weight_tonnes`, `electricity_kwh` "
            "or `fuel_litres`."
        )

    return {
        "use_ai": use_ai,
        "api_key": user_api_key,
        "granularity": granularity,
    }


def _chart_defaults(chart: alt.Chart) -> alt.Chart:
    return chart.properties(width="container", height=350)


def main() -> None:
    st.set_page_config(
        page_title="Corporate Carbon Emission Estimator",
        page_icon="🌿",
        layout="wide",
    )

    st.title("🌿 Corporate Carbon Emission Estimator")
    st.write(
        "Upload operational data to automatically classify activities, apply UK government "
        "conversion factors, and visualise greenhouse gas emissions across your organisation."
    )

    settings = render_sidebar()

    uploaded_file = st.file_uploader("Upload CSV data", type=["csv"])
    if not uploaded_file:
        st.info("Awaiting CSV upload to begin the estimation workflow.")
        return

    try:
        activity_df = pd.read_csv(uploaded_file)
    except Exception as exc:
        st.error(f"Unable to read CSV file: {exc}")
        return

    if activity_df.empty:
        st.warning("The uploaded file is empty.")
        return

    with st.spinner("Loading emission factors"):
        factors_df = get_emission_factors(DEFAULT_FACTORS_PATH)

    if settings["use_ai"] and not settings["api_key"]:
        st.warning(
            "OpenAI classification is enabled but no API key was provided. Falling back to heuristic categorisation."
        )

    classifier = SpendClassifier(
        api_key=resolve_openai_key(settings["api_key"]),
        enable_api=settings["use_ai"],
    )

    with st.spinner("Classifying and calculating emissions..."):
        results = prepare_activity_data(
            uploaded_df=activity_df,
            factors=factors_df,
            classifier=classifier,
            time_granularity=settings["granularity"],
        )

    total_emissions = results.classified["emissions_kgco2e"].sum()
    st.metric("Total emissions (kgCO2e)", f"{total_emissions:,.2f}")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Emissions by scope")
        if not results.by_scope.empty:
            scope_chart = _chart_defaults(
                alt.Chart(results.by_scope).mark_arc().encode(
                    theta="emissions_kgco2e",
                    color="scope:N",
                    tooltip=["scope", "emissions_kgco2e"],
                )
            )
            st.altair_chart(scope_chart, use_container_width=True)
        else:
            st.info("No scope data available.")

    with col2:
        st.subheader("Emissions by category")
        if not results.by_category.empty:
            category_chart = _chart_defaults(
                alt.Chart(results.by_category).mark_bar().encode(
                    x=alt.X("category", sort="-y"),
                    y="emissions_kgco2e",
                    tooltip=["category", "emissions_kgco2e"],
                )
            )
            st.altair_chart(category_chart, use_container_width=True)
        else:
            st.info("No category data available.")

    st.subheader("Emissions over time")
    if not results.by_time.empty:
        time_chart = _chart_defaults(
            alt.Chart(results.by_time.dropna(subset=["period"]))
            .mark_line(point=True)
            .encode(
                x="period:T",
                y="emissions_kgco2e",
                tooltip=["period", "emissions_kgco2e"],
            )
        )
        st.altair_chart(time_chart, use_container_width=True)
    else:
        st.info("No temporal data available. Ensure a `date` column is present.")

    st.subheader("Detailed classified activity")
    st.dataframe(
        results.classified,
        use_container_width=True,
        height=400,
    )

    st.markdown("---")
    st.subheader("Download reports")

    csv_data = results.classified.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download emissions CSV",
        data=csv_data,
        file_name="classified_emissions.csv",
        mime="text/csv",
    )

    summary_tables = aggregate_emissions(results)
    try:
        pdf_bytes = build_summary_pdf(summary_tables)
        st.download_button(
            label="Download summary PDF",
            data=pdf_bytes,
            file_name="emission_summary.pdf",
            mime="application/pdf",
        )
    except RuntimeError as exc:
        st.info(f"PDF generation unavailable: {exc}")

    st.caption(
        "Emission factors sourced from the UK Government GHG Conversion Factors dataset."
    )


if __name__ == "__main__":
    main()
