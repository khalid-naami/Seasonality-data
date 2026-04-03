# Seasonality stock charting

A little Streamlit app that charts the seasonal returns of a stock or ETF.

[ [Demo](https://ranaroussi-seasonality-main-s43qps.streamlit.app/) ] [ [Options Data](https://strikevision-master.streamlit.app/) ]

### Support the Project
To further develop the project's infrastructure, please donate via PayPal: [Donate](https://www.paypal.com/cgi-bin/webscr?cmd=_xclick&business=khalidnaami3@gmail.com&item_name=Support%20Seasonality%20Project&currency_code=USD)

The seasonality is based on the monthly cumulative returns of an asset over the years.

## Market Indicators

Here are some main indicators for each market segment you can use:

### 1. Forex

- `EURUSD=X` (Euro / US Dollar)
- `GBPUSD=X` (British Pound / US Dollar)
- `USDJPY=X` (US Dollar / Japanese Yen)
- `AUDUSD=X` (Australian Dollar / US Dollar)
- `USDCAD=X` (US Dollar / Canadian Dollar)

### 2. Crypto

- `BTC-USD` (Bitcoin)
- `ETH-USD` (Ethereum)
- `SOL-USD` (Solana)
- `ADA-USD` (Cardano)
- <code style="color: red;">DOGE-USD</code> (Dogecoin)

### 3. Commodities

- `GC=F` (Gold Futures)
- `SI=F` (Silver Futures)
- `CL=F` (Crude Oil)
- `NG=F` (Natural Gas)
- `HG=F` (Copper)

### 4. Indices

- `^GSPC` (S&P 500)
- `^DJI` (Dow Jones Industrial Average)
- `^IXIC` (NASDAQ Composite)
- `^RUT` (Russell 2000)
- `^VIX` (CBOE Volatility Index)

### 5. Stocks

- `AAPL` (Apple Inc.)
- `MSFT` (Microsoft Corp.)
- `NVDA` (NVIDIA Corp.)
- `TSLA` (Tesla Inc.)
- `AMZN` (Amazon.com Inc.)

## How to Use Locally

### 1. Prepare your environment

You should use a virtual environment to keep dependencies isolated.

**Windows:**

```powershell
# Create virtual environment
python -m venv .venv

# Activate it
.\.venv\Scripts\Activate.ps1
```

**Mac/Linux:**

```bash
# Create virtual environment
python3 -m venv .venv

# Activate it
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the application

```powershell
# If using the virtual environment on Windows:
.\.venv\Scripts\python.exe -m streamlit run main.py

# Or if you have streamlit in your PATH:
streamlit run main.py
```

## How to Upload to the Web (Streamlit Cloud)

1. Push your code to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io/).
3. Connect your GitHub account.
4. Click **"New app"**.
5. Select your repository, branch, and the main file path (`main.py`).
6. Click **"Deploy"**.

NOT A FINANCIAL ADVICE. USE AT YOUR OWN RISK.
