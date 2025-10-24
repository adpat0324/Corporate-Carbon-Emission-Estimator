"""Utilities for categorising spend/activity rows into emission categories."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, Optional
import json
import logging
import os

try:
    from openai import OpenAI  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    OpenAI = None  # type: ignore


LOGGER = logging.getLogger(__name__)


DEFAULT_MODEL = "gpt-4o-mini"


@dataclass
class SpendClassifier:
    """Classifies activity rows into greenhouse gas emission categories."""

    api_key: Optional[str] = None
    model: str = DEFAULT_MODEL
    enable_api: bool = True
    _client: Optional["OpenAI"] = field(init=False, default=None)
    _cache: Dict[str, str] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        if not self.enable_api:
            return
        api_key = self.api_key or os.getenv("OPENAI_API_KEY")
        if not api_key:
            LOGGER.info("No OpenAI API key provided. Falling back to heuristic classifier.")
            self.enable_api = False
            return
        if OpenAI is None:
            LOGGER.warning(
                "openai package is not installed. Install `openai` to enable AI classification."
            )
            self.enable_api = False
            return
        try:
            self._client = OpenAI(api_key=api_key)
        except Exception as exc:  # pragma: no cover - network
            LOGGER.warning("Failed to instantiate OpenAI client: %s", exc)
            self.enable_api = False

    @staticmethod
    def _heuristic_category(row: Dict[str, object]) -> Optional[str]:
        """Infer a category using keyword and column heuristics."""

        description = str(row.get("description", "")).lower()
        department = str(row.get("department", "")).lower()
        fuel_type = str(row.get("fuel_type", "")).lower()

        keyword_map = {
            "diesel": "diesel_fuel",
            "petrol": "petrol_fuel",
            "gas": "natural_gas",
            "electric": "office_electricity",
            "flight": "short_haul_flight",
            "hotel": "business_accommodation",
            "freight": "road_freight_tonne_km",
            "logistics": "road_freight_tonne_km",
            "taxi": "road_transport_km",
            "uber": "road_transport_km",
            "commute": "commute_transport",
        }

        for keyword, category in keyword_map.items():
            if keyword in description or keyword in department:
                return category

        fuel_map = {
            "diesel": "diesel_fuel",
            "petrol": "petrol_fuel",
            "gas": "natural_gas",
            "lng": "natural_gas",
            "electricity": "office_electricity",
        }
        if fuel_type:
            for key, category in fuel_map.items():
                if key in fuel_type:
                    return category

        return None

    @staticmethod
    def _format_row(row: Dict[str, object]) -> str:
        """Format a row dictionary into a text block for prompting."""

        formatted_items = [f"{key}: {value}" for key, value in row.items() if value not in (None, "")]
        return "\n".join(formatted_items)

    def _classify_with_ai(self, row: Dict[str, object]) -> Optional[str]:
        if not self.enable_api or self._client is None:
            return None

        prompt = (
            "You are a carbon accounting assistant. Categorise business activities into "
            "emission categories that align with UK Government GHG Conversion Factors. "
            "Return a JSON object with a single key `category_key` containing one of the known "
            "category identifiers such as diesel_fuel, natural_gas, office_electricity, "
            "short_haul_flight, long_haul_flight, road_transport_km, road_freight_tonne_km, "
            "business_accommodation, commute_transport, spend_based_misc. If nothing fits, "
            "respond with `other`."
        )

        user_message = (
            "Classify the following activity using the available context. "
            "Choose the best fitting `category_key`.\n\n"
            f"Activity:\n{self._format_row(row)}"
        )

        try:
            response = self._client.chat.completions.create(  # type: ignore[attr-defined]
                model=self.model,
                temperature=0,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": user_message},
                ],
            )
        except Exception as exc:  # pragma: no cover - network
            LOGGER.warning("OpenAI classification failed: %s", exc)
            return None

        try:
            content = response.choices[0].message.content  # type: ignore[index]
        except (AttributeError, IndexError) as exc:  # pragma: no cover
            LOGGER.warning("Unexpected OpenAI response format: %s", exc)
            return None

        if not content:
            return None

        content = content.strip()
        try:
            data = json.loads(content)
            category = data.get("category_key")
            if isinstance(category, str):
                return category.strip()
        except json.JSONDecodeError:
            pass

        return content.split()[0].strip().lower()

    def classify(self, row: Dict[str, object]) -> str:
        """Classify the provided row and return a category key."""

        cache_key = json.dumps(row, sort_keys=True)
        if cache_key in self._cache:
            return self._cache[cache_key]

        category = self._heuristic_category(row)
        if category is None:
            category = self._classify_with_ai(row)

        if not category:
            category = "other"

        self._cache[cache_key] = category
        return category

    def classify_rows(self, rows: Iterable[Dict[str, object]]) -> Iterable[str]:
        """Classify multiple rows, yielding each category."""

        for row in rows:
            yield self.classify(row)
