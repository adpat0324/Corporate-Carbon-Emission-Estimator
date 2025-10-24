"""Emission factor handling and calculation utilities."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import pandas as pd

ACTIVITY_COLUMN_MAP: Dict[str, Tuple[str, ...]] = {
    "gbp": ("amount_spent",),
    "usd": ("amount_spent",),
    "eur": ("amount_spent",),
    "cad": ("amount_spent",),
    "aud": ("amount_spent",),
    "kwh": ("electricity_kwh", "energy_kwh"),
    "kwh_per_year": ("electricity_kwh", "energy_kwh"),
    "kwh_per_month": ("electricity_kwh", "energy_kwh"),
    "litre": ("fuel_litres", "volume_litres"),
    "liter": ("fuel_litres", "volume_litres"),
    "litres": ("fuel_litres", "volume_litres"),
    "km": ("distance_km",),
    "tonne_km": ("tonne_km",),
    "passenger_km": ("passenger_km", "distance_km"),
    "night": ("nights", "quantity"),
}


@dataclass
class EmissionResults:
    """Container for processed emissions data."""

    classified: pd.DataFrame
    by_scope: pd.DataFrame
    by_category: pd.DataFrame
    by_department: pd.DataFrame
    by_time: pd.DataFrame


def load_emission_factors(path: str) -> pd.DataFrame:
    """Load emission factors from a CSV file."""

    factors = pd.read_csv(path)
    expected_cols = {
        "category_key",
        "display_name",
        "unit",
        "factor_kgco2e_per_unit",
        "scope",
    }
    missing = expected_cols.difference(factors.columns)
    if missing:
        raise ValueError(f"Emission factor file is missing columns: {sorted(missing)}")
    factors["category_key"] = factors["category_key"].astype(str)
    factors["unit"] = factors["unit"].str.lower()
    return factors


def _determine_activity_value(row: pd.Series, unit: str, category_key: str) -> float:
    unit_lower = (unit or "").lower()

    if unit_lower == "tonne_km":
        distance = pd.to_numeric(row.get("distance_km"), errors="coerce")
        weight = pd.to_numeric(row.get("weight_tonnes"), errors="coerce")
        if pd.notna(distance) and pd.notna(weight):
            return float(distance * weight)
        return float("nan")

    candidate_columns = ACTIVITY_COLUMN_MAP.get(unit_lower, ())
    for column in candidate_columns:
        value = pd.to_numeric(row.get(column), errors="coerce")
        if pd.notna(value):
            return float(value)

    # Category-specific fallbacks
    if category_key in {"road_transport_km", "short_haul_flight", "long_haul_flight"}:
        value = pd.to_numeric(row.get("distance_km"), errors="coerce")
        if pd.notna(value):
            return float(value)

    if category_key in {"road_freight_tonne_km"}:
        distance = pd.to_numeric(row.get("distance_km"), errors="coerce")
        weight = pd.to_numeric(row.get("weight_tonnes"), errors="coerce")
        if pd.notna(distance) and pd.notna(weight):
            return float(distance * weight)

    if category_key in {"diesel_fuel", "petrol_fuel", "natural_gas"}:
        value = pd.to_numeric(row.get("fuel_litres"), errors="coerce")
        if pd.isna(value):
            value = pd.to_numeric(row.get("volume_litres"), errors="coerce")
        if pd.notna(value):
            return float(value)

    return float("nan")


def prepare_activity_data(
    uploaded_df: pd.DataFrame,
    factors: pd.DataFrame,
    classifier,
    time_granularity: str = "M",
) -> EmissionResults:
    """Enrich activity data with emission calculations and aggregates."""

    df = uploaded_df.copy()
    df.columns = [col.strip().lower() for col in df.columns]

    records = df.to_dict(orient="records")
    df["category_key"] = list(classifier.classify_rows(records))

    enriched = df.merge(factors, on="category_key", how="left", suffixes=("", "_factor"))

    enriched["activity_value"] = enriched.apply(
        lambda row: _determine_activity_value(row, row.get("unit"), row.get("category_key")),
        axis=1,
    )

    enriched["emissions_kgco2e"] = (
        pd.to_numeric(enriched["activity_value"], errors="coerce")
        * pd.to_numeric(enriched["factor_kgco2e_per_unit"], errors="coerce")
    )

    enriched["emissions_kgco2e"] = enriched["emissions_kgco2e"].fillna(0.0)

    # Normalise date column if available
    if "date" in enriched.columns:
        enriched["date"] = pd.to_datetime(enriched["date"], errors="coerce")
        enriched["period"] = enriched["date"].dt.to_period(time_granularity).dt.to_timestamp()
    else:
        enriched["period"] = pd.NaT

    by_scope = (
        enriched.groupby("scope", dropna=False)["emissions_kgco2e"].sum().reset_index()
    )
    by_scope = by_scope.sort_values("emissions_kgco2e", ascending=False)

    by_category = (
        enriched.groupby(["display_name", "category_key"], dropna=False)["emissions_kgco2e"]
        .sum()
        .reset_index()
        .rename(columns={"display_name": "category"})
    )
    by_category = by_category.sort_values("emissions_kgco2e", ascending=False)

    by_department = (
        enriched.groupby("department", dropna=False)["emissions_kgco2e"].sum().reset_index()
    )
    by_department = by_department.sort_values("emissions_kgco2e", ascending=False)

    by_time = (
        enriched.groupby("period", dropna=False)["emissions_kgco2e"].sum().reset_index()
    )

    return EmissionResults(
        classified=enriched,
        by_scope=by_scope,
        by_category=by_category,
        by_department=by_department,
        by_time=by_time,
    )


def aggregate_emissions(results: EmissionResults) -> Dict[str, pd.DataFrame]:
    return {
        "by_scope": results.by_scope,
        "by_category": results.by_category,
        "by_department": results.by_department,
        "by_time": results.by_time,
    }
