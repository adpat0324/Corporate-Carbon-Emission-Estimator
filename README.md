# Corporate Carbon Emission Estimator

A Streamlit-based carbon intelligence dashboard inspired by Greenly that helps organisations
convert business activity data into greenhouse gas emission insights. Upload operational CSV
files, automatically classify each line item with AI (or built-in heuristics), apply UK
Government conversion factors, and explore interactive visualisations of your carbon footprint.

## Features

- 📥 **CSV ingestion** for expense, energy, travel, and logistics activity data.
- 🤖 **AI-assisted categorisation** using OpenAI GPT models with heuristic fallbacks.
- 📊 **Automated emission calculations** with configurable spend- and activity-based factors.
- 📈 **Interactive dashboards** powered by Altair covering scopes, departments, categories, and trends.
- 📄 **Downloadable outputs** including detailed CSV exports and optional PDF summaries.

## Project structure

```
.
├── app.py                      # Streamlit application entry point
├── carbon_estimator/           # Core processing utilities
│   ├── __init__.py
│   ├── classification.py       # Category classification helpers
│   ├── emissions.py            # Emission factor loading and aggregation
│   └── reporting.py            # PDF report generation
├── data/
│   └── ghg_factors.csv         # Sample UK Government GHG conversion factors
└── requirements.txt            # Python dependencies
```

## Getting started

1. **Install dependencies** (Python 3.10+ recommended):

   ```bash
   pip install -r requirements.txt
   ```

2. **Provide your OpenAI API key** (optional but recommended):

   ```bash
   export OPENAI_API_KEY="sk-..."
   ```

   Without an API key the app falls back to keyword heuristics for category classification.

3. **Run the Streamlit app**:

   ```bash
   streamlit run app.py
   ```

4. **Upload a CSV** containing columns such as:
   - `date`
   - `department`
   - `description`
   - `amount_spent`
   - `fuel_type`
   - `fuel_litres`
   - `electricity_kwh`
   - `distance_km`
   - `weight_tonnes`

   The app will classify each activity, map it to a conversion factor, calculate emissions,
   and display dashboards plus download options.

## Customising emission factors

Replace `data/ghg_factors.csv` with your preferred version of the UK Government GHG conversion
factors. Ensure the CSV retains the columns `category_key`, `display_name`, `unit`,
`factor_kgco2e_per_unit`, and `scope`.

## PDF summary reports

PDF report generation relies on the [`fpdf2`](https://pyfpdf.github.io/fpdf2/) package. If the
library is missing, the app will notify you and continue to provide CSV downloads.

## License

This project is provided for demonstration purposes. Validate all emission factors and
assumptions before using the tool for official carbon reporting.
