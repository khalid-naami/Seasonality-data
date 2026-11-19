<h1 align="center">📅 Seasonality Data — Multi-Source Seasonal Returns &amp; Cycle Terminal</h1>

<p align="center">
  <strong>An institutional-style Streamlit seasonality and recurrence analytics platform combining Yahoo Finance, Stooq (125+ year series), and FRED macro/FX feeds with automatic longest-history selection, win-rate probability profiling, and a Gaussian-smoothed Seasonal Cycle Oscillator.</strong>
</p>

<p align="center">
  <a href="#-executive-overview--capabilities"><b>Capabilities</b></a> •
  <a href="#-data-sources--longest-history-routing"><b>Data Sources</b></a> •
  <a href="#-analytical--statistical-methodology"><b>Methodology</b></a> •
  <a href="#-system-architecture"><b>Architecture</b></a> •
  <a href="#-repository-structure"><b>Structure</b></a> •
  <a href="#-installation--configuration"><b>Setup &amp; Usage</b></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Streamlit-Seasonality%20Terminal-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit" />
  <img src="https://img.shields.io/badge/Visualization-Altair%20%7C%20Pandas-0ea5e9?style=for-the-badge" alt="Altair | Pandas" />
  <img src="https://img.shields.io/badge/License-MIT-10b981?style=for-the-badge" alt="MIT License" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Data%20Feeds-Yahoo%20Finance%20%7C%20Stooq%20%7C%20FRED-6366f1?style=flat-square" alt="Yahoo Finance | Stooq | FRED" />
  <img src="https://img.shields.io/badge/Asset%20Classes-Equities%20%7C%20FX%20%7C%20Metals%20%7C%20Crypto%20%7C%20Macro-f59e0b?style=flat-square" alt="Multi-Asset" />
</p>

---

## 🎯 Executive Overview & Capabilities

**Seasonality Data** (`main.py`) evaluates multi-decade seasonal return trajectories, calendar probabilities, and recurring market turning points across equities, indices, forex pairs, commodities, cryptocurrencies, and macro series. Every asset query automatically compares historical depth across **Yahoo Finance**, **Stooq**, and **FRED** and selects the deepest full-year dataset available.

### Core Analytical Modules

| Module | What It Computes &amp; Displays | Interactive Controls |
|---|---|---|
| **📈 Performance Comparison** | Cumulative intra-year seasonal return trajectories across multiple historical regimes | Independent comparison ticker, specific year multi-select, and up to **4 custom period averages** |
| **🎯 Success Probability Analysis** | Positive-return win rates across **Daily** (day of month), **Weekly** (Mon–Fri), **Monthly** (Jan–Dec), **Quarterly** (Q1–Q4), and **Annual** horizons | Month filter for daily win rates; centered Long/Short probability scale (`-100` to `+100`) |
| **📊 Historical Statistics** | Aggregated return statistics across Weekly, Monthly, and Quarterly intervals | Sidebar `Start Date` and `End Date` range slicing restricted to full calendar years |
| **📆 Seasonal Average Returns** | Granular seasonal return distributions filtered by month, quarter, and week | Interactive filter selectors for Daily, Quarterly, and Weekly breakdowns |
| **🔥 Monthly Returns Heatmap &amp; Annual Bars** | Color-graded year-by-month performance matrix (`±15%` normalized alpha gradient) and annual return series | Full-history styled `st.dataframe` and Altair bar visualizations |
| **🔄 Seasonal Cycle Oscillator (Recurrence)** | Day-of-Year (`1–366`) recurrence score highlighting historical top and bottom calendar zones | Independent `Analysis Period` date window with confidence intensity backdrop |

---

## 🔌 Data Sources & Longest-History Routing

When an asset is queried, `fetch_raw_data()` pulls from all configured providers in parallel and enforces a **Longest History Wins** rule (`sorted(candidates, key=lambda x: x['len'], reverse=True)[0]`):

| Provider | Adapter / Endpoint | Typical Coverage | Authentication |
|---|---|---|---|
| **Yahoo Finance** | `yfinance.download(..., start='1900-01-01')` | Equities, ETFs, Indices, Futures, FX, Crypto | None required |
| **Stooq** | Direct daily CSV via `https://stooq.com/q/d/l/?s={ticker}&i=d` | Long-horizon indices (`^SPX`, `^NDQ`), metals (`XAUUSD`, `XAGUSD`), FX | None required |
| **FRED** | [`fetchers/fred.py`](fetchers/fred.py) (`api.stlouisfed.org/fred/series/observations`) | Macro series, London Gold Fix (`GOLDAMGBD228NLBM`), WTI (`DCOILWTICO`), FX (`DEXUSEU`, `DEXUSUK`, `DEXJPUS`), `CBBTCUSD` | `FRED_API_KEY` via `.env` |

### Supported Ticker Aliases (`map_ticker`)

Built-in cross-provider symbol translation handles common market inputs automatically:

| Input Alias | Yahoo Finance | Stooq | FRED Series ID |
|---|---|---|---|
| `SPX` / `SPY` | `^GSPC` / `SPY` | `^SPX` / `SPY.US` | `—` |
| `NDX` / `QQQ` | `^NDX` / `QQQ` | `^NDQ` / `QQQ.US` | `—` |
| `DJI` / `DIA` | `^DJI` / `DIA` | `^DJI` / `DIA.US` | `—` |
| `RUT` / `IWM` | `^RUT` / `IWM` | `^RUT` / `IWM.US` | `—` |
| `GOLD` / `XAUUSD` | `GC=F` | `XAUUSD` | `GOLDAMGBD228NLBM` |
| `SILVER` / `XAGUSD` | `SI=F` | `XAGUSD` | `—` |
| `CL` / `USO` | `CL=F` / `USO` | `CL.F` / `USO.US` | `DCOILWTICO` |
| `BTC` | `BTC-USD` | `XBTUSD` | `CBBTCUSD` |
| `EURUSD` / `GBPUSD` / `USDJPY` | `EURUSD=X` / `GBPUSD=X` / `USDJPY=X` | `EURUSD` / `GBPUSD` / `USDJPY` | `DEXUSEU` / `DEXUSUK` / `DEXJPUS` |

---

## 🧮 Analytical & Statistical Methodology

1. **Full-Year Cumulative Seasonality (`run()`)**:
   Daily returns $R_t = \frac{P_t}{P_{t-1}} - 1$ are bounded between the first available January and last available December so partial years do not skew seasonal averages. Monthly cumulative sums are averaged across all selected years alongside historical min/max envelopes.
2. **Long/Short Probability Mapping (`create_prob_chart`)**:
   Empirical win rates $W \in [0, 100]\%$ (fraction of observations with $R > 0$) are centered onto $[-100, +100]$:
   $$\text{VisualRate} = 2 \cdot (W - 50)$$
3. **Seasonal Cycle Oscillator (`1–366` Day-of-Year Recurrence)**:
   - Local peaks and troughs are identified via a 20-day centered rolling extremum (`window=20, center=True`).
   - Peak and trough counts per Day-of-Year (`1..366`) are smoothed using a 30-day centered Gaussian kernel ($\sigma = 10$, falling back to a simple rolling mean if Gaussian weighting is unavailable).
   - The normalized Net Recurrence Score is computed as:
     $$\text{Score}(d) = 100 \times \frac{\text{Peak}_{\text{smooth}}(d) - \text{Trough}_{\text{smooth}}(d)}{\max_k |\text{Peak}_{\text{smooth}}(k) - \text{Trough}_{\text{smooth}}(k)|}$$
   - Values toward $+100$ mark recurring seasonal top zones; values toward $-100$ mark recurring seasonal bottom zones, backed by peak/trough intensity confidence bands.

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    subgraph Sources["🌐 Multi-Source Data Feeds"]
        YF["Yahoo Finance (yfinance)"]
        STQ["Stooq Direct CSV (stooq.com)"]
        FRED["FRED API (fetchers/fred.py)"]
    end

    subgraph Router["⚙️ Ingestion & Normalization (main.py)"]
        Map["map_ticker()\nCross-Provider Symbol Aliasing"]
        Select["fetch_raw_data()\nLongest-History-Wins Selector"]
        Calc["run()\nFull-Year Return Aggregation"]
    end

    subgraph Analytics["📊 Streamlit + Altair Views"]
        Comp["Performance Comparison\nYears & 4 Custom Period Averages"]
        Prob["Success Probability Charts\nDaily / Weekly / Monthly / Quarterly / Annual"]
        Heat["Monthly Heatmap & Historical Stats"]
        Osc["Seasonal Cycle Oscillator\n20d Rolling Extrema + 30d Gaussian Kernel"]
    end

    YF --> Select
    STQ --> Select
    FRED --> Select
    Map --> Select --> Calc
    Calc --> Comp
    Calc --> Prob
    Calc --> Heat
    Calc --> Osc
```

---

## 📂 Repository Structure

```text
Seasonality-data/
├── .devcontainer/
│   └── devcontainer.json       # Python 3.11 DevContainer auto-running streamlit run main.py
├── .env_template               # Template placeholder for environment configuration
├── .gitattributes              # Git attributes configuration
├── LICENSE                     # MIT License (Copyright 2026 khalidnaami7)
├── README.md                   # Project documentation
├── debug_stooq_xau.py          # Diagnostic script verifying Stooq CSV depth for XAUUSD / XAGUSD
├── fred_log.txt                # Historical FRED diagnostic output log
├── main.py                     # Main Streamlit seasonality & cycle analytics application
├── requirements.txt            # Python package dependencies
├── fetchers/
│   ├── __init__.py             # Exports fetch_fred
│   └── fred.py                 # St. Louis Fed (FRED) JSON API client
└── Seasonal data/
    ├── .gitattributes          # Nested Git attributes file
    └── LICENSE                 # Nested MIT License copy
```

---

## 🛠️ Installation & Configuration

### Prerequisites

- **Python**: `3.11+` recommended (matches `.devcontainer/devcontainer.json`)
- **FRED API Key** *(Optional — required only for FRED macro/FX data)*: Obtain a free key from [fred.stlouisfed.org](https://fred.stlouisfed.org/docs/api/api_key.html)

### 1. Clone the Repository

```bash
git clone https://github.com/khalid-naami/Seasonality-data.git
cd Seasonality-data
```

### 2. Create & Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables (Optional for FRED)

Create a `.env` file in the repository root (referencing `.env_template`) and add your FRED API key:

```env
FRED_API_KEY=your_fred_api_key_here
```

If `FRED_API_KEY` is omitted, Yahoo Finance and Stooq data feeds continue operating automatically.

### 5. Launch the App

```bash
streamlit run main.py
```

---

## ⚠️ Disclaimer & License

- **Not Financial Advice**: All seasonal averages, win rates, and cycle oscillator projections reflect historical statistical distributions and do not guarantee future performance. Use strictly for research and educational analysis.
- **Links**: [dashboardoptions.com](https://dashboardoptions.com/) • [khalidnaami.com](https://khalidnaami.com/) • [@DashboardOption](https://x.com/DashboardOption)
- **License**: Licensed under the **MIT License**. See [`LICENSE`](LICENSE) for full terms.
