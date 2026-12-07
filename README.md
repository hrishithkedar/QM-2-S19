# Commerce Profitability Lab

An interactive Streamlit decision-support application for analysing order-level commercial profitability and exploring explicitly hypothetical management scenarios.

## Run locally

Requires Python 3.15. On Windows, create an isolated environment and install dependencies with its interpreter explicitly:

```powershell
py -3.15 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS/Linux:

```sh
python3.15 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

The app starts without assuming any local dataset. Upload a compatible CSV in the browser. Uploaded data is processed in the Streamlit session's memory, is not written to disk, cached, or sent to external services. Do not upload confidential or personal data to this public classroom app.

## Deploy

For Streamlit Community Cloud, select this repository and `app.py` as the entry point, and choose Python 3.15 (matching the local runtime). Cloud installs dependencies from `requirements.txt`. Confirm cloud support for Python 3.15 before deployment. Do not include input datasets in the repository; users upload their CSV through the app.

## Data contract and measures

Required columns: `Net_Sales_INR`, `Gross_Sales_INR`, `Units`, `Unit_Cost_INR`, `Delivery_Cost_INR`, `Return_Handling_Cost_INR`, and `Returned`. The return flag accepts Yes/No, True/False, or 1/0. Optional segment fields include `Category`, `Campaign`, `City`, `Product`, and `Sales_Channel`; `Order_Date`, `Customer_Rating`, and delivery timing fields add filters or context when present.

Contribution profit is reconciled as **Net sales − (units × unit cost) − delivery cost − return-handling cost**. Contribution margin is contribution profit divided by net sales. Gross sales and net sales are read as supplied; discount is gross less net, floored at zero. No unsupplied refund, tax, overhead, or payment cost is imputed. The supplied contribution-profit field is not used in the headline measure; its reconciliation difference is shown when available. Check whether net sales already reflects refunds before interpreting returned-order economics.

Scenario results hold volume and mix constant. Discount reductions flow one-for-one to contribution; return reduction uses average contribution for currently returned records as a proxy; delivery savings apply to recorded delivery expense. These independent levers may interact in reality. The goal-seeking check scales the combined bounded uplift proportionally and labels an unsuccessful search as not proven unattainable. Historical associations are descriptive, not causal evidence.
