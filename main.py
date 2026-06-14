import setuptools
import altair as alt
import yfinance as yf
import streamlit as st

# MUST BE FIRST
st.set_page_config(page_title="Seasonal stock charts", page_icon='https://img.icons8.com/fluency/48/null/stocks-growth.png', layout="wide")

import pandas as pd
import numpy as np
# import pandas_datareader.data as web # Removed due to TypeError in latest Pandas/Pandas-Datareader
import datetime
import os
import requests
from dotenv import load_dotenv
from fetchers import fetch_fred

# Load environment variables from .env file
load_dotenv()

months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'June', 'July', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


# API Keys (loaded from .env)
# FRED and Alpha Vantage keys are now loaded in their respective modules

def map_ticker(ticker, source):
    # Comprehensive alias mapping for YF, Stooq, and FRED
    mappings = {
        "SPX":    {"Yahoo Finance": "^GSPC",   "Stooq": "^SPX",   "FRED": None},
        "SPY":    {"Yahoo Finance": "SPY",     "Stooq": "SPY.US", "FRED": None},
        "QQQ":    {"Yahoo Finance": "QQQ",     "Stooq": "QQQ.US", "FRED": None},
        "NDX":    {"Yahoo Finance": "^NDX",    "Stooq": "^NDQ",   "FRED": None},
        "DJI":    {"Yahoo Finance": "^DJI",    "Stooq": "^DJI",   "FRED": None},
        "DIA":    {"Yahoo Finance": "DIA",     "Stooq": "DIA.US", "FRED": None},
        "RUT":    {"Yahoo Finance": "^RUT",    "Stooq": "^RUT",   "FRED": None},
        "IWM":    {"Yahoo Finance": "IWM",     "Stooq": "IWM.US", "FRED": None},
        "GOLD":   {"Yahoo Finance": "GC=F",    "Stooq": "XAUUSD", "FRED": "GOLDAMGBD228NLBM"},
        "GLD":    {"Yahoo Finance": "GLD",     "Stooq": "GLD.US", "FRED": None},
        "SILVER": {"Yahoo Finance": "SI=F",    "Stooq": "XAGUSD", "FRED": None},
        "SLV":    {"Yahoo Finance": "SLV",     "Stooq": "SLV.US", "FRED": None},
        "CL":     {"Yahoo Finance": "CL=F",    "Stooq": "CL.F",   "FRED": "DCOILWTICO"},
        "USO":    {"Yahoo Finance": "USO",     "Stooq": "USO.US", "FRED": None},
        "BTC":    {"Yahoo Finance": "BTC-USD", "Stooq": "XBTUSD", "FRED": "CBBTCUSD"},
        "EURUSD": {"Yahoo Finance": "EURUSD=X","Stooq": "EURUSD", "FRED": "DEXUSEU"},
        "GBPUSD": {"Yahoo Finance": "GBPUSD=X","Stooq": "GBPUSD", "FRED": "DEXUSUK"},
        "USDJPY": {"Yahoo Finance": "USDJPY=X","Stooq": "USDJPY", "FRED": "DEXJPUS"},
        "XAUUSD": {"Yahoo Finance": "GC=F",    "Stooq": "XAUUSD", "FRED": "GOLDAMGBD228NLBM"},
        "XAGUSD": {"Yahoo Finance": "SI=F",    "Stooq": "XAGUSD", "FRED": None},
    }
    
    ticker = ticker.upper().strip()
    if ticker in mappings:
        return mappings[ticker].get(source, ticker)
    
    # Defaults/Fallback suffixes
    if source == "Stooq":
        if ticker == "^GSPC": return "^SPX"
        if ticker == "^IXIC": return "^NDQ"
        if ticker.endswith("=X"): return ticker.replace("=X", "")
        # ETF/Stock fallback for Stooq
        if len(ticker) <= 5 and "." not in ticker and ticker.isalpha():
            return f"{ticker}.US"
    elif source == "Yahoo Finance":
        if ticker == "XAUUSD": return "GC=F"
        if len(ticker) == 6 and ticker.isalpha() and not ticker.endswith("=X"):
            return f"{ticker}=X"
            
    return ticker

@st.cache_data
def fetch_raw_data(ticker, source="Yahoo Finance"):
    # We will try STOOQ, YAHOO, and FRED and pick the one with better history
    
    def fetch_stooq_direct(t):
        try:
            url = f"https://stooq.com/q/d/l/?s={t.lower()}&i=d"
            response = requests.get(url)
            if response.status_code == 200:
                import io
                df = pd.read_csv(io.StringIO(response.text))
                if 'Date' in df.columns and ('Close' in df.columns or 'Value' in df.columns):
                    df['Date'] = pd.to_datetime(df['Date'])
                    df.set_index('Date', inplace=True)
                    # Ensure numeric
                    col = 'Close' if 'Close' in df.columns else 'Value'
                    df = df[[col]].sort_index()
                    df.columns = ['Close']
                    return df
        except:
            pass
        return None

    def try_stooq(t):
        processed = map_ticker(t, "Stooq")
        if not processed: return None, None
        
        # Use Direct CSV Fetcher (web.DataReader is broken in recent Pandas)
        direct_data = fetch_stooq_direct(processed)
        if direct_data is not None and not direct_data.empty:
             return direct_data, processed
             
        return None, None

    def try_yahoo(t):
        try:
            processed = map_ticker(t, "Yahoo Finance")
            data = yf.download(processed, start='1900-01-01', auto_adjust=True, progress=False)
            if data is not None and not data.empty:
                # Get info if possible
                try:
                    info = yf.Ticker(processed).info
                    short_name = info.get('shortName', t)
                    quote_type = info.get('quoteType', 'EQUITY')
                except:
                    short_name, quote_type = t, "EQUITY"
                return data, processed, short_name, quote_type
        except: pass
        return None, None, None, None



    def try_fred(t):
        processed = map_ticker(t, "FRED")
        if not processed:
            return None, None
        return fetch_fred(processed)

    st_data, st_ticker = try_stooq(ticker)
    yf_data, yf_ticker, yf_name, yf_type = try_yahoo(ticker)
    fr_data, fr_ticker = try_fred(ticker)


    # Decision logic: Longest History Wins
    candidates = []
    if st_data is not None: candidates.append({"data": st_data, "ticker": st_ticker, "source": "Stooq", "len": len(st_data)})
    if yf_data is not None: candidates.append({"data": yf_data, "ticker": yf_ticker, "source": "Yahoo Finance", "len": len(yf_data)})
    if fr_data is not None: candidates.append({"data": fr_data, "ticker": fr_ticker, "source": "FRED", "len": len(fr_data)})


    if not candidates: return None

    # Sort by length descending
    best = sorted(candidates, key=lambda x: x['len'], reverse=True)[0]
    
    # Pack the result
    res = {
        "data": best['data'],
        "ticker": best['ticker'],
        "source": best['source'],
        "fallback": (best['source'] != source), 
        "other_len": max([c['len'] for c in candidates if c['source'] != best['source']] + [0])
    }
    
    # Add Yahoo metadata if available
    if yf_data is not None:
        res["short_name"] = yf_name
        res["quote_type"] = yf_type
    else:
        res["short_name"] = ticker
        res["quote_type"] = "EQUITY"
        
    return res

@st.cache_data
def run(ticker, start_date=None, end_date=None, source="Yahoo Finance"):
    res = fetch_raw_data(ticker, source)
    if not res:
        return {"error": True, "message": f"No data found for {ticker} on {source}."}
    
    data = res['data']
    short_name = res['short_name']
    quote_type = res.get('quote_type', 'EQUITY')
    processed_ticker = res['ticker']

    days_in_month = 22
    if source == "Stooq":
        if "BTC" in processed_ticker or "ETH" in processed_ticker: days_in_month = 31
    else:
        if quote_type and "crypto" in str(quote_type).lower(): days_in_month = 31

    try:
        # Standardize column extraction
        if source == "Yahoo Finance":
            target_col = 'Close'
            if isinstance(data.columns, pd.MultiIndex):
                try:
                    if processed_ticker in data.columns.get_level_values(1):
                        close_data = data.loc[:, (target_col, processed_ticker)]
                    else:
                        close_data = data[target_col]
                except KeyError:
                    close_data = data[target_col]
            else:
                close_data = data[target_col]
        else:
            close_data = data['Close']

        if isinstance(close_data, pd.DataFrame):
            close_data = close_data.iloc[:, 0]
            
        df = pd.DataFrame({
            'return': close_data.pct_change().fillna(0),
            'Close': close_data
        })

        # Filter by selected date range if provided
        if start_date:
            df = df[df.index >= pd.Timestamp(start_date)]
        if end_date:
            df = df[df.index <= pd.Timestamp(end_date)]

        # use full years only
        if df.empty:
             return {"error": True, "message": f"Not enough data to calculate returns for {ticker}."}

        # Filter for full years
        years_with_jan = df[df.index.month == 1].index.year.unique()
        years_with_dec = df[df.index.month == 12].index.year.unique()
        
        jan_indices = df[df.index.month == 1].index
        dec_indices = df[df.index.month == 12].index
        
        if jan_indices.empty or dec_indices.empty:
             return {"error": True, "message": f"Not enough historical data (need full years) for {ticker}."}

        df = df[df.index >= jan_indices[0]]
        df = df[df.index <= dec_indices[-1]]
        
        if df.empty:
            return {"error": True, "message": f"Data filtering resulted in empty dataset for {ticker}."}

        # chart
        seasonal = {}
        for year in df.index.year.unique():
            seasonal[year] = df[df.index.year == year].reset_index()['return']
        seasonal = pd.DataFrame(seasonal)

        # monthly cumsum
        longest_year = seasonal[-1:].T.dropna().index[0]
        seasonal.index = df[df.index.year == longest_year].index.strftime('%Y%m')
        seasonal_returns_df = seasonal.dropna(how='all').groupby(seasonal.index).cumsum()
        seasonal_returns_df.reset_index(drop=True, inplace=True)
        
        seasonal_returns = seasonal_returns_df.dropna(how='all').mean(axis=1)
        seasonal_min = seasonal_returns_df.dropna(how='all').min(axis=1)
        seasonal_max = seasonal_returns_df.dropna(how='all').max(axis=1)

        expr = ''
        for idx, val in enumerate(range(0, len(seasonal), days_in_month)):
            try:
                if idx < len(months):
                    expr += f"datum.label == {val} ? '{months[idx]}' : "
            except:
                pass
        expr += 'null'

        source = pd.DataFrame({
          'day': seasonal_returns.index,
          'returns': seasonal_returns.values
        })

        # data
        monthly = {}
        for year in df.index.year.unique():
            yeardf = df[df.index.year == year]
            monthly[year] = yeardf.groupby(yeardf.index.month)['return'].sum() * 100

        data = pd.concat(monthly, axis=1)
        data.columns = [col for col in data.columns] # simplified
        data.index = months

        summary = pd.DataFrame(data.mean(axis=1))
        summary.columns = ['Return %']

        return {
            "error": False,
            "title": f'{short_name} Seasonal chart',
            "meta": f"{ticker} / {data.columns[0]} - {data.columns[-1]} ({len(data.columns)} years)",
            "summary": summary.T,
            "data": data[data.columns[::-1]],
            "source": source,
            "expr": expr,
            "df_shape": df.shape[0],
            "seasonal_returns": seasonal_returns,
            "seasonal_min": seasonal_min,
            "seasonal_max": seasonal_max,
            "days_in_month": days_in_month,
            "all_seasonal_data": seasonal,
            "return_df": df,
            "fallback": res.get('fallback', False),
            "source_used": res.get('source', source),
            "other_len": res.get('other_len', 0)
        }
    except Exception as e:
        import traceback
        traceback.print_exc() # Print to console for debugging
        return {"error": True, "message": f"An error occurred: {str(e)}"}


# --- Helper Functions (Global) ---
def get_bar_color(val):
    if val > 0:
        return 'rgb(0, 255, 0)'
    else:
        return 'rgb(255, 0, 0)'

def color_map(val):
    if pd.isna(val) or val == 0:
        return 'background-color: transparent'
    
    vmax = 15.0 
    norm = min(abs(val), vmax) / vmax
    alpha = max(0.15, norm ** 0.6)
    
    if val > 0:
        color = f'rgba(0, 200, 0, {alpha:.2f})'
    else:
        color = f'rgba(200, 0, 0, {alpha:.2f})'
        
    return f'background-color: {color}'

st.title("Seasonality stock charting")
st.markdown("""
<style>
.custom-notice {
    color: #00ff85;
    font-size: 16px;
    margin-bottom: 8px;
    font-weight: 500;
}
.custom-notice a {
    color: #00ff85;
    text-decoration: underline;
}
</style>
<div class="custom-notice">
    💡 A little app that charts the seasonal returns of a stock or ETF.
</div>
<div class="custom-notice" style="text-align:center;">
    📊 <a href="https://dashboardoptions.com/" style="color:#00ff85; font-weight:700; font-size:16px; text-decoration:none;">Dashboard Options</a> — A leading platform in financial market analysis
</div>
<div class="custom-notice">
    🌐 <a href="https://dashboardoptions.com/">dashboardoptions.com</a> · <a href="https://khalidnaami.com/">Khalid Naami</a> · <a href="https://github.com/khalid-naami">GitHub</a> · <a href="https://x.com/DashboardOption">𝕏</a> · <a href="https://www.linkedin.com/company/dashboard-options/">LinkedIn</a> · <a href="https://www.instagram.com/dashboardoptions/">Instagram</a> · <a href="https://discord.gg/NRSzCYRzpJ">Discord</a> · <a href="https://t.me/dashboardoptions">Telegram</a> · <a href="https://www.youtube.com/@DashboardOptions">YouTube</a>
</div>
<div class="custom-notice" style="font-size: 14px; opacity: 0.8;">
    ⚠️ <b>NOT A FINANCIAL ADVICE. USE AT YOUR OWN RISK.</b>
</div>
""", unsafe_allow_html=True)
st.markdown("---")

# --- Global Settings in Sidebar ---
st.sidebar.markdown("""
<div style="color: #00ff85; font-size: 14px; font-weight: 500;">
    🌐 <a href="https://dashboardoptions.com/" style="color: #00ff85;">Dashboard Options</a> · <a href="https://khalidnaami.com/" style="color: #00ff85;">Khalid Naami</a><br>
    <a href="https://github.com/khalid-naami" style="color: #888;">GitHub</a> · <a href="https://x.com/DashboardOption" style="color: #888;">𝕏</a> · <a href="https://www.linkedin.com/company/dashboard-options/" style="color: #888;">LinkedIn</a> · <a href="https://www.instagram.com/dashboardoptions/" style="color: #888;">Instagram</a> · <a href="https://discord.gg/NRSzCYRzpJ" style="color: #888;">Discord</a> · <a href="https://t.me/dashboardoptions" style="color: #888;">Telegram</a> · <a href="https://www.youtube.com/@DashboardOptions" style="color: #888;">YouTube</a>
</div>
<hr style="border-color: #00ff85; opacity: 0.3;">
""", unsafe_allow_html=True)
st.sidebar.header("Global Settings")
data_source = st.sidebar.radio(
    "Data Source", 
    ["Yahoo Finance", "Stooq", "FRED"], 
    index=0, 
    help="Yahoo: Standard. Stooq: 125yrs. FRED: 50yrs Forex/Macro."
)

# --- Performance Comparison (Independent) ---
st.markdown("### Performance Comparison")

with st.expander("Comparison Settings", expanded=True):
    # 1. Independent Ticker
    c_tick, c_dummy = st.columns([1, 2])
    # Default to ^GSPC if first load, or maintain state? 
    # Let's default to ^GSPC to be safe and independent
    if data_source == "Stooq":
        comp_help = "Example: 'SPX' for S&P 500, 'AAPL.US' for Apple, 'EURUSD' for Forex"
        comp_default = "^SPX"
    elif data_source == "FRED":
        comp_help = "Example: 'GOLD' for Gold Price (London Fix), 'EURUSD' for Euro/USD, 'CPI' for Inflation"
        comp_default = "GOLD"
    elif data_source == "Dukascopy":
        comp_help = "Example: 'EURUSD' for Euro/USD, 'XAUUSD' for Gold, 'USA500IDXUSD' for S&P 500"
        comp_default = "EURUSD"
    else:
        comp_help = "Example: 'EURUSD=X' for Forex, 'GC=F' for Gold Futures, '^GSPC' for S&P 500"
        comp_default = "^GSPC"

    comp_ticker_input = c_tick.text_input(
        "Comparison Ticker", 
        value=comp_default, 
        key="comp_ticker_input",
        help=comp_help
    ).strip().upper()
    comp_ticker = comp_ticker_input if comp_ticker_input else comp_default
    
    # Fetch Data for Comparison (Full History)
    # We call run() independently for this chart
    comp_res = run(comp_ticker, start_date=None, end_date=None, source=data_source)
    
    if comp_res.get('error'):
        st.error(f"Error fetching {comp_ticker}: {comp_res.get('message')}")
        comp_data_full = pd.DataFrame()
        available_years_comp = []
    else:
        comp_data_full = comp_res['all_seasonal_data']
        available_years_comp = sorted(list(comp_data_full.columns), reverse=True)
    
    # 2. Specific Years
    c_years, c_per = st.columns([2, 1])
    
    with c_years:
            if available_years_comp:
                defs = available_years_comp[:3] if len(available_years_comp) >= 3 else available_years_comp
                selected_years = st.multiselect("Select Specific Years", available_years_comp, default=defs, key=f"sel_years_{comp_ticker}")
            else:
                selected_years = []

    # 3. Periods
    with c_per:
        st.write("") # Spacer
        do_periods = st.checkbox("Compare Periods", value=False)
    
    p1_data = None
    p2_data = None
    p3_data = None
    p4_data = None
    
    if do_periods and len(available_years_comp) > 0:
        st.markdown("##### Custom Period Averages")
        cp1, cp2 = st.columns(2)
        cp3, cp4 = st.columns(2)
        
        with cp1:
            p1_en = st.checkbox("Enable Period 1", value=True)
            idx_start_1 = min(9, len(available_years_comp)-1)
            p1_s = st.selectbox("P1 Start", available_years_comp, index=idx_start_1, key="p1s")
            p1_e = st.selectbox("P1 End", available_years_comp, index=0, key="p1e")
            
            if p1_en and p1_s and p1_e:
                y1, y2 = sorted([p1_s, p1_e])
                cols = [c for c in comp_data_full.columns if y1 <= c <= y2]
                if cols:
                    p1_data = comp_data_full[cols].mean(axis=1)

        with cp2:
            p2_en = st.checkbox("Enable Period 2", value=False)
            idx_start_2 = min(19, len(available_years_comp)-1)
            idx_end_2 = min(10, len(available_years_comp)-1)
            p2_s = st.selectbox("P2 Start", available_years_comp, index=idx_start_2, key="p2s")
            p2_e = st.selectbox("P2 End", available_years_comp, index=idx_end_2, key="p2e")
            
            if p2_en and p2_s and p2_e:
                y1, y2 = sorted([p2_s, p2_e])
                cols = [c for c in comp_data_full.columns if y1 <= c <= y2]
                if cols:
                    p2_data = comp_data_full[cols].mean(axis=1)

        with cp3:
            p3_en = st.checkbox("Enable Period 3", value=False)
            idx_start_3 = min(29, len(available_years_comp)-1)
            idx_end_3 = min(20, len(available_years_comp)-1)
            p3_s = st.selectbox("P3 Start", available_years_comp, index=idx_start_3, key="p3s")
            p3_e = st.selectbox("P3 End", available_years_comp, index=idx_end_3, key="p3e")
            
            if p3_en and p3_s and p3_e:
                y1, y2 = sorted([p3_s, p3_e])
                cols = [c for c in comp_data_full.columns if y1 <= c <= y2]
                if cols:
                    p3_data = comp_data_full[cols].mean(axis=1)

        with cp4:
            p4_en = st.checkbox("Enable Period 4", value=False)
            idx_start_4 = min(39, len(available_years_comp)-1)
            idx_end_4 = min(30, len(available_years_comp)-1)
            p4_s = st.selectbox("P4 Start", available_years_comp, index=idx_start_4, key="p4s")
            p4_e = st.selectbox("P4 End", available_years_comp, index=idx_end_4, key="p4e")
            
            if p4_en and p4_s and p4_e:
                y1, y2 = sorted([p4_s, p4_e])
                cols = [c for c in comp_data_full.columns if y1 <= c <= y2]
                if cols:
                    p4_data = comp_data_full[cols].mean(axis=1)


# Build Chart Data
chart_dfs = []

# Add Specific Years
if selected_years and not comp_data_full.empty:
    sy_data = comp_data_full[selected_years].copy()
    sy_data = sy_data.cumsum()
    sy_data['Day'] = range(len(sy_data))
    sy_melt = sy_data.melt('Day', var_name='Series', value_name='Return')
    sy_melt['Type'] = 'Year'
    chart_dfs.append(sy_melt)

# Add Periods
if p1_data is not None:
    d = p1_data.cumsum().to_frame(name='Return')
    d['Day'] = range(len(d))
    d['Series'] = f"Avg {min(p1_s, p1_e)}-{max(p1_s, p1_e)}"
    d['Type'] = 'Period'
    chart_dfs.append(d)
    
if p2_data is not None:
    d = p2_data.cumsum().to_frame(name='Return')
    d['Day'] = range(len(d))
    d['Series'] = f"Avg {min(p2_s, p2_e)}-{max(p2_s, p2_e)}"
    d['Type'] = 'Period'
    chart_dfs.append(d)

if p3_data is not None:
    d = p3_data.cumsum().to_frame(name='Return')
    d['Day'] = range(len(d))
    d['Series'] = f"Avg {min(p3_s, p3_e)}-{max(p3_s, p3_e)}"
    d['Type'] = 'Period'
    chart_dfs.append(d)

if p4_data is not None:
    d = p4_data.cumsum().to_frame(name='Return')
    d['Day'] = range(len(d))
    d['Series'] = f"Avg {min(p4_s, p4_e)}-{max(p4_s, p4_e)}"
    d['Type'] = 'Period'
    chart_dfs.append(d)
    
if chart_dfs:
    final_comp_df = pd.concat(chart_dfs)
    
    c = alt.Chart(final_comp_df).mark_line(strokeWidth=2).encode(
        x=alt.X('Day:Q', title="Trading Day"),
        y=alt.Y('Return:Q', title="Cumulative Return", axis=alt.Axis(format='%')),
        color=alt.Color('Series:N', legend=alt.Legend(title="Series")),
        strokeDash=alt.condition(
            alt.datum.Type == 'Period',
            alt.value([5, 5]),  # Dashed for periods
            alt.value([0])      # Solid for years
        ),
        tooltip=['Series', 'Day', alt.Tooltip('Return:Q', format='.2%')]
    ).properties(height=650, title=f"Comparison: {comp_ticker}")
    
    rule = alt.Chart(pd.DataFrame({'Return': [0]})).mark_rule(color='white', strokeDash=[2,2]).encode(y='Return')
    
    # --- DELIMITERS (Comparison) ---
    days_in_month_comp = comp_res.get('days_in_month', 22)
    
    # 1. Start of Quarter (Yellow) - Jan, Apr, Jul, Oct
    # Indices: 0, 3*dim, 6*dim, 9*dim
    start_q_indices = [0, 3 * days_in_month_comp, 6 * days_in_month_comp, 9 * days_in_month_comp]
    
    yellow_rules_df = pd.DataFrame({'Day': start_q_indices})
    yellow_rules = alt.Chart(yellow_rules_df).mark_rule(
        color='#FFFF00', # Bright Yellow
        strokeWidth=2,
        strokeDash=[5, 5],
        opacity=0.9
    ).encode(x='Day:Q')

    # 2. End of Quarter (White) - Mar, Jun, Sep, Dec
    # Indices: 3*dim-1, 6*dim-1, 9*dim-1, 12*dim-1
    # We use -1 to place it visually at the end of the previous month block
    end_q_indices = [
        3 * days_in_month_comp - 1, 
        6 * days_in_month_comp - 1, 
        9 * days_in_month_comp - 1, 
        12 * days_in_month_comp - 1
    ]
    
    white_rules_df = pd.DataFrame({'Day': end_q_indices})
    white_rules = alt.Chart(white_rules_df).mark_rule(
        color='white',
        strokeWidth=1,
        strokeDash=[5, 5],
        opacity=0.7
    ).encode(x='Day:Q')

    st.altair_chart(c + rule + yellow_rules + white_rules, use_container_width=True)

    # --- Success Probability Analysis (New) ---
    st.markdown("### Success Probability Analysis")
    
    # Month filter for Daily Probability
    dp_col1, dp_col2 = st.columns([1, 1])
    daily_prob_month = dp_col1.selectbox("Filter Daily Prob by Month", ["All Months"] + months, index=0, key="daily_prob_month")
    
    prob_daily_data = []
    prob_weekly_data = []
    prob_monthly_data = []
    prob_quarterly_data = []
    prob_annual_data = []

    def process_probs(rdf, name):
        if rdf.empty: return
        
        # Daily (1-31) - Filtered by Month if requested
        drdf = rdf.copy()
        if daily_prob_month != "All Months":
            m_idx = months.index(daily_prob_month) + 1
            drdf = drdf[drdf.index.month == m_idx]
            
        if not drdf.empty:
            d = drdf.groupby(drdf.index.day)['return'].apply(lambda x: (x > 0).mean() * 100).reset_index()
            d.columns = ['Day', 'WinRate']
            d['Series'] = name
            prob_daily_data.append(d)
        
        # Weekly (Mon-Fri) - Overall
        w = rdf[rdf.index.dayofweek < 5].groupby(rdf.index.dayofweek)['return'].apply(lambda x: (x > 0).mean() * 100).reset_index()
        w.columns = ['Weekday_Idx', 'WinRate']
        w['Series'] = name
        prob_weekly_data.append(w)
        
        # Monthly (Jan-Dec) - Overall
        m = rdf.groupby(rdf.index.month)['return'].apply(lambda x: (x > 0).mean() * 100).reset_index()
        m.columns = ['Month_Idx', 'WinRate']
        m['Series'] = name
        prob_monthly_data.append(m)

        # Quarterly (Q1-Q4) - Overall
        q = rdf.groupby(rdf.index.quarter)['return'].apply(lambda x: (x > 0).mean() * 100).reset_index()
        q.columns = ['Quarter', 'WinRate']
        q['Series'] = name
        prob_quarterly_data.append(q)

        # Annual (Yearly Win Rate for the period)
        # Group by year first to get annual return, then calc % of positive years
        annual_rets = rdf.groupby(rdf.index.year)['return'].sum()
        win_rate = (annual_rets > 0).mean() * 100
        a = pd.DataFrame({'Year': ['All'], 'WinRate': [win_rate], 'Series': [name]})
        prob_annual_data.append(a)

    # Fetch relevant return data for each series
    if not comp_res.get('error') and 'return_df' in comp_res:
        base_rdf = comp_res['return_df']
        
        # Specific Years
        for y in selected_years:
            process_probs(base_rdf[base_rdf.index.year == y], str(y))
        
        # Period 1
        if p1_data is not None:
            y1, y2 = sorted([p1_s, p1_e])
            p_name = f"Avg {y1}-{y2}"
            process_probs(base_rdf[(base_rdf.index.year >= y1) & (base_rdf.index.year <= y2)], p_name)
            
        # Period 2
        if p2_data is not None:
            y1, y2 = sorted([p2_s, p2_e])
            p_name = f"Avg {y1}-{y2}"
            process_probs(base_rdf[(base_rdf.index.year >= y1) & (base_rdf.index.year <= y2)], p_name)

        # Period 3
        if p3_data is not None:
            y1, y2 = sorted([p3_s, p3_e])
            p_name = f"Avg {y1}-{y2}"
            process_probs(base_rdf[(base_rdf.index.year >= y1) & (base_rdf.index.year <= y2)], p_name)

        # Period 4
        if p4_data is not None:
            y1, y2 = sorted([p4_s, p4_e])
            p_name = f"Avg {y1}-{y2}"
            process_probs(base_rdf[(base_rdf.index.year >= y1) & (base_rdf.index.year <= y2)], p_name)    

    # Helper to create the standard probability chart
    def create_prob_chart(df, x_field, title, x_title, sort_order=None):
        if df.empty: return None
        # VisualWinRate: -100 to 100 (0 at 50% winrate)
        df['VisualRate'] = (df['WinRate'] - 50) * 2
        
        # Determine sorting
        x_sort = sort_order if sort_order else alt.SortField(field=x_field, order='ascending')

        chart = alt.Chart(df).mark_bar(opacity=0.9).encode(
            x=alt.X(f'{x_field}:O', title=x_title, sort=x_sort),
            y=alt.Y('VisualRate:Q', title="Probability (Long/Short)", scale=alt.Scale(domain=[-100, 100])),
            color=alt.condition(
                alt.datum.VisualRate > 0,
                alt.value("#00FF00"), # Green for positive probability
                alt.value("#FF0000")  # Red for negative probability
            ),
            xOffset='Series:N',
            tooltip=['Series', x_field, alt.Tooltip('WinRate:Q', format='.1f', title='Win Rate %')]
        ).properties(height=350, title=title)

        # Text Labels for bars (Numerical results on columns)
        text_pos = alt.Chart(df).mark_text(
            align='center', baseline='middle', dy=-12, color='white', fontSize=11, fontWeight='bold'
        ).encode(
            x=alt.X(f'{x_field}:O', sort=x_sort),
            y=alt.Y('VisualRate:Q'),
            xOffset='Series:N',
            text=alt.Text('WinRate:Q', format='.0f')
        ).transform_filter(alt.datum.VisualRate > 0)

        text_neg = alt.Chart(df).mark_text(
            align='center', baseline='middle', dy=12, color='white', fontSize=11, fontWeight='bold'
        ).encode(
            x=alt.X(f'{x_field}:O', sort=x_sort),
            y=alt.Y('VisualRate:Q'),
            xOffset='Series:N',
            text=alt.Text('WinRate:Q', format='.0f')
        ).transform_filter(alt.datum.VisualRate <= 0)
        
        # Add horizontal lines for visual markers
        rules = alt.Chart(pd.DataFrame({'y': [0, 50, -50, 100, -100]})).mark_rule(
            color='white', strokeDash=[2, 2], opacity=0.3
        ).encode(y='y')
        
        # Axis Labels for Long/Short
        labels = alt.Chart(pd.DataFrame({
            'y': [90, -90],
            'text': ['100% LONG', '100% SHORT']
        })).mark_text(align='left', dx=5, color='gray', fontSize=10).encode(
            y='y:Q', text='text:N'
        )

        # Add a dummy legend for Series since 'color' is now a 'value' condition
        legend_proxy = alt.Chart(df).mark_point(opacity=0).encode(
            color=alt.Color('Series:N', legend=alt.Legend(title="Series Selected"))
        )
        
        # Combine
        return (chart + text_pos + text_neg + rules + labels + legend_proxy)

    # Render three charts
    if prob_daily_data:
        st.subheader("Daily Average (Probability)")
        df_d = pd.concat(prob_daily_data)
        d_title = f"Daily Success Probability ({daily_prob_month})" if daily_prob_month != "All Months" else "Daily Success Probability (Day of Month)"
        st.altair_chart(create_prob_chart(df_d, 'Day', d_title, "Day of Month"), use_container_width=True)
        
    if prob_weekly_data:
        st.subheader("Weekly Average (Probability)")
        df_w = pd.concat(prob_weekly_data)
        weekday_map = {0: 'Mon', 1: 'Tue', 2: 'Wed', 3: 'Thu', 4: 'Fri'}
        weekday_order = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']
        df_w['Weekday'] = df_w['Weekday_Idx'].map(weekday_map)
        st.altair_chart(create_prob_chart(df_w, 'Weekday', "Weekly Success Probability (Mon-Fri)", "Day of Week", sort_order=weekday_order), use_container_width=True)
        
    if prob_monthly_data:
        st.subheader("Monthly Average (Probability)")
        df_m = pd.concat(prob_monthly_data)
        m_map = {i+1: months[i] for i in range(12)}
        df_m['Month'] = df_m['Month_Idx'].map(m_map)
        st.altair_chart(create_prob_chart(df_m, 'Month', "Monthly Success Probability (Jan-Dec)", "Month", sort_order=months), use_container_width=True)

    if prob_quarterly_data:
        st.subheader("Quarterly Average (Probability)")
        df_q = pd.concat(prob_quarterly_data)
        st.altair_chart(create_prob_chart(df_q, 'Quarter', "Quarterly Success Probability (Q1-Q4)", "Quarter"), use_container_width=True)

    if prob_annual_data:
        st.subheader("Annual Average (Probability)")
        df_a = pd.concat(prob_annual_data)
        st.altair_chart(create_prob_chart(df_a, 'Year', "Annual Success Probability (Positive Year %)", "Selection"), use_container_width=True)
else:
    st.info("Select years or enable periods to view comparison chart.")
st.markdown("""---""")

if data_source == "Stooq":
    main_help = "Stooq format (e.g. '^SPX' for S&P 500, 'AAPL.US' for Apple, 'EURUSD' for Forex)"
    main_default = "^SPX"
elif data_source == "FRED":
    main_help = "FRED format (e.g. 'GOLD' for Gold, 'EURUSD' for Forex, 'CPI' for inflation data)"
    main_default = "GOLD"
elif data_source == "Dukascopy":
    main_help = "Dukascopy format (e.g. 'EURUSD' for Euro/USD, 'XAUUSD' for Gold, 'USA500IDXUSD' for S&P 500)"
    main_default = "EURUSD"
else:
    main_help = "Yahoo format (e.g. '^GSPC' for S&P 500, 'EURUSD=X' for Forex, 'GC=F' for Gold Futures)"
    main_default = "^GSPC"


ticker_input = st.text_input(
    'Enter the asset ticker', 
    main_default,
    help=main_help
)

if not ticker_input:
    st.error("Please select an asset.")
else:
    ticker = ticker_input.strip().upper()
    
    # 1. Fetch raw data first to find TRUE history limits
    raw_res = fetch_raw_data(ticker, data_source)
    
    if not raw_res:
        st.error(f"Cannot find asset with ticker `{ticker}` on {data_source}. Please verify the ticker format.")
    else:
        # Date Selection in Sidebar based on ACTUAL data
        st.sidebar.header("Data Selection")
        
        min_date_avail = raw_res['data'].index.min().date()
        max_date_avail = raw_res['data'].index.max().date()
        
        # We give the user the full range by default
        # Using keys based on ticker and source ensures they reset when switching assets
        start_date = st.sidebar.date_input(
            "Start Date", 
            min_date_avail, 
            min_value=min_date_avail, 
            max_value=max_date_avail,
            key=f"start_{ticker}_{data_source}",
            help=f"Earliest data available: {min_date_avail}"
        )
        end_date = st.sidebar.date_input(
            "End Date", 
            max_date_avail, 
            min_value=min_date_avail, 
            max_value=max_date_avail,
            key=f"end_{ticker}_{data_source}",
            help=f"Latest data available: {max_date_avail}"
        )
        
        if start_date > end_date:
            st.sidebar.error("Error: End Date must fall after Start Date.")
            data = {"error": True, "message": "End Date must fall after Start Date."}
        else:
            # Pass the global data_source to the run function
            data = run(ticker, start_date, end_date, source=data_source)

    if 'data' in locals() and data.get('error'):
        st.error(data.get('message', "An error occurred during analysis."))
    elif 'data' in locals():
        # --- Statistics Calculation ---
        # 2. Monthly Calculation (needed for the success message below)
        all_months_data = data['data'].values.flatten()
        all_months_data = all_months_data[~np.isnan(all_months_data)]
        total_months = len(all_months_data)
        
        # Get actual range used from the dataframe index
        actual_start = data['return_df'].index.min().strftime('%Y-%m-%d')
        actual_end = data['return_df'].index.max().strftime('%Y-%m-%d')
        
        st.success(f"Successfully retrieved history for {ticker} from **{actual_start}** to **{actual_end}** ({total_months/12:.1f} years)")
        
        source_used = data.get('source_used', data_source)
        other_years = data.get('other_len', 0) / 252 # Approximation
        
        if data.get('fallback'):
            st.warning(f"⚠️ **Note**: The requested source ({data_source}) was not available or significantly shorter. Automatically using **{source_used}** for maximum historical depth ({total_months/12:.1f} years).")
        else:
            msg = f"📊 **Source**: {source_used} (Longest available history"
            if other_years > 0:
                msg += f" vs {other_years:.1f} years on alternative sources"
            msg += ")"
            st.info(msg)
        st.markdown("""---""")
        st.subheader(data['title'])
        st.write(data['meta'])

        # 1. Annual Calculation
        monthly_returns = data['data'].T 
        annual_returns = monthly_returns.sum(axis=1)
        
        pos_years = annual_returns[annual_returns > 0].count()
        total_years = annual_returns.count()
        annual_win_rate = (pos_years / total_years) * 100 if total_years > 0 else 0
        annual_loss_rate = 100 - annual_win_rate

        pos_months = (all_months_data > 0).sum()
        total_months = len(all_months_data)
        monthly_win_rate = (pos_months / total_months) * 100 if total_months > 0 else 0
        monthly_loss_rate = 100 - monthly_win_rate

        # --- Helper for Donut Charts ---
        def create_donut_chart(win_rate, title_text):
            loss_rate = 100 - win_rate
            source_donut = pd.DataFrame({
                "Category": ["Positive Pattern", "Rest"],
                "Value": [win_rate, loss_rate]
            })
            
            base = alt.Chart(source_donut).encode(
                theta=alt.Theta("Value", stack=True)
            )
            
            pie = base.mark_arc(outerRadius=80, innerRadius=55).encode(
                color=alt.Color("Category", 
                    scale=alt.Scale(
                        domain=["Positive Pattern", "Rest"], 
                        range=["#00FF00", "#FF0000"]
                    ), 
                    legend=None
                ), 
                order=alt.Order("Value", sort="descending"),
                tooltip=["Category", "Value"]
            )
            
            text = base.mark_text(radius=95, fontSize=14, fontWeight='bold').encode(
                text=alt.Text("Value:Q", format=".1f"),
                order=alt.Order("Value", sort="descending"),
                color=alt.condition(
                    alt.datum.Category == 'Positive Pattern',
                    alt.value("#00FF00"),
                    alt.value("#FF0000")
                )
            )
            
            text_percent = base.mark_text(radius=95, fontSize=14, fontWeight='bold', dx=20).encode(
                text=alt.value("%"),
                order=alt.Order("Value", sort="descending"),
                color=alt.condition(
                    alt.datum.Category == 'Positive Pattern',
                    alt.value("#00FF00"),
                    alt.value("#FF0000")
                )
            )
            
            return (pie + text + text_percent).properties(height=250, title=alt.TitleParams(title_text, anchor='middle'))

        # --- Main Chart with Gradient Area (Price Path Range) ---
        # Use source data returned by run()
        source = data['source']
        seasonal_returns = data['seasonal_returns']
        
        # Add Min/Max to source for Price Path Range
        if 'seasonal_min' in data and 'seasonal_max' in data:
            source['min_ret'] = data['seasonal_min'].values
            source['max_ret'] = data['seasonal_max'].values
            has_range = True
        else:
            has_range = False

        # Base Chart
        base = alt.Chart(source).encode(x=alt.X('day:Q', title="Trading Day (Approx)"))

        # Layer 1: Price Path Range (Shaded Area)
        if has_range:
            range_area = base.mark_area(opacity=0.3, color='gray').encode(
                y=alt.Y('min_ret:Q'),
                y2='max_ret:Q',
                tooltip=[
                    alt.Tooltip('day:Q', title='Day'),
                    alt.Tooltip('min_ret:Q', format='.2f', title='Min Return %'),
                    alt.Tooltip('max_ret:Q', format='.2f', title='Max Return %')
                ]
            )
        
        # Layer 2: Main Average Line
        line = base.mark_line(
            color='white',
            strokeWidth=3
        ).encode(
            y=alt.Y('returns:Q', title="Cumulative Return %"),
            tooltip=['day', alt.Tooltip('returns', format='.2f', title='Avg Return %')]
        )
        
        if has_range:
            c = range_area + line
        else:
            c = line
        expr = data['expr']
        df_shape_0 = data['df_shape']

        main_chart_base = alt.Chart(source).encode(
            x=alt.X(
                'day',
                title="Trading Day",
                axis=alt.Axis(
                    tickCount=df_shape_0,
                    grid=False,
                    labelExpr=expr,
                    labelAngle=0,
                    titlePadding=10
                )
            ),
             y=alt.Y(
                'returns',
                title="Return %",
                axis=alt.Axis(format='%', titlePadding=10)
            ),
            tooltip=['day', alt.Tooltip('returns', format='.2%')]
        )

        # Line Chart - White line
        area = main_chart_base.mark_line(
            color='white',
            interpolate='monotone',
            strokeWidth=2
        ).properties(
            height=650,  # Match Comparison Chart
            title=alt.TitleParams("Annual Seasonality", anchor='start', fontSize=24)
        )

        # 0% reference line - Bright Yellow
        line_rule = alt.Chart(pd.DataFrame({'returns': [0]})).mark_rule(
            color='#FFFF00',  # Bright yellow
            strokeWidth=2
        ).encode(y='returns')
        
        # --- DELIMITERS (Annual) ---
        # days_in_month approximation consistent with axis labels
        days_in_month = data.get('days_in_month', 22) # Fetch from data or default
        
        # --- 1. Start of Quarter (Yellow) - Jan, Apr, Jul, Oct ---
        start_q_indices = [0, 3 * days_in_month, 6 * days_in_month, 9 * days_in_month]
        # Filter out indices > len
        start_q_indices = [x for x in start_q_indices if x < len(source)]
        
        yellow_rules_df = pd.DataFrame()
        if start_q_indices and not source.empty:
            try:
                # Map integer indices to the 'day' label used in x-axis
                yellow_days = source.iloc[start_q_indices]['day'].values
                yellow_rules_df = pd.DataFrame({'day': yellow_days})
            except IndexError: pass

        # --- 2. End of Quarter (White) - Mar, Jun, Sep, Dec ---
        end_q_indices = [
            3 * days_in_month - 1, 
            6 * days_in_month - 1, 
            9 * days_in_month - 1, 
            12 * days_in_month - 1
        ]
        end_q_indices = [x for x in end_q_indices if x < len(source) and x >= 0]
        
        white_rules_df = pd.DataFrame()
        if end_q_indices and not source.empty:
            try:
                white_days = source.iloc[end_q_indices]['day'].values
                white_rules_df = pd.DataFrame({'day': white_days})
            except IndexError: pass
        
        # Calculate Layout & Add Rules
        final_chart = area + line_rule
        
        if not yellow_rules_df.empty:
            final_chart += alt.Chart(yellow_rules_df).mark_rule(
                color='#FFFF00', strokeWidth=2, strokeDash=[5, 5], opacity=0.9
            ).encode(x='day')
            
        if not white_rules_df.empty:
             final_chart += alt.Chart(white_rules_df).mark_rule(
                color='white', strokeWidth=1, strokeDash=[5, 5], opacity=0.7
            ).encode(x='day')
            


        # --- Layout ---
        # Full width layout (removed side column)
        col_main = st.container()
        
        with col_main:

            st.altair_chart(final_chart, use_container_width=True)
            # --- NEW Historical Statistics Section ---
        # --- Historical Statistics Section ---
        st.header("Historical Statistics")
        
        col_stat1, col_stat2, col_stat3 = st.columns(3)
        
        # --- 1. Weekly Analysis (New) ---
        with col_stat1:
            st.subheader("Weekly Analysis")
            
            # Data: return_df has daily returns
            rdf = data['return_df'].copy()
            rdf['DayOfWeek'] = rdf.index.dayofweek # 0=Mon, 4=Fri
            
            dow_map = {0: 'Monday', 1: 'Tuesday', 2: 'Wednesday', 3: 'Thursday', 4: 'Friday'}
            week_options = ["All Days"] + list(dow_map.values())
            
            selected_day = st.selectbox("Filter by Day", week_options, index=0, key="stats_weekly_filter")
            
            if selected_day != "All Days":
                # Reverse map
                d_idx = [k for k, v in dow_map.items() if v == selected_day][0]
                w_data = rdf[rdf['DayOfWeek'] == d_idx]['return']
                w_title = f"{selected_day} Success"
            else:
                w_data = rdf['return']
                w_title = "Overall Daily Success"
            
            # Stats
            if not w_data.empty:
                 # Avg return is usually small for daily, maybe display in bps? Or just % with 2 decimals
                 w_avg = w_data.mean() * 100 
                 w_pos = (w_data > 0).sum()
                 w_tot = len(w_data)
                 w_win_rate = (w_pos / w_tot) * 100 if w_tot > 0 else 0
            else:
                 w_avg = 0
                 w_win_rate = 0

            w_color = "#00FF00" if w_avg > 0 else "#FF0000"
            w_win_color = "#00FF00" if w_win_rate > 50 else "#FF0000"

            w1a, w1b = st.columns(2)
            w1a.markdown(f"<p style='margin-bottom: 5px;'><strong>Avg Return</strong></p>", unsafe_allow_html=True)
            w1a.markdown(f"<h3 style='color: {w_color}; margin: 0; padding-bottom: 10px;'>{w_avg:.2f}%</h3>", unsafe_allow_html=True)
            w1b.markdown(f"<p style='margin-bottom: 5px;'><strong>Win Rate</strong></p>", unsafe_allow_html=True)
            w1b.markdown(f"<h3 style='color: {w_win_color}; margin: 0; padding-bottom: 10px;'>{w_win_rate:.1f}%</h3>", unsafe_allow_html=True)
            
            donut_w = create_donut_chart(w_win_rate, w_title)
            st.altair_chart(donut_w, use_container_width=True)

        # --- 2. Monthly Analysis (Existing) ---
        with col_stat2:
            st.subheader("Monthly Analysis")
            
            # --- Month Filter ---
            month_options = ["All Months"] + months
            selected_month = st.selectbox("Filter by Month", month_options, index=0, key="stats_month_filter")
            
            if selected_month == "All Months":
                # Original logic: Overall average of all non-NaN monthly returns
                all_months_data = data['data'].values.flatten()
                all_months_data = all_months_data[~np.isnan(all_months_data)]
                pos_m_count = (all_months_data > 0).sum()
                tot_m_count = len(all_months_data)
                
                m_win_rate = (pos_m_count / tot_m_count) * 100 if tot_m_count > 0 else 0
                m_avg = all_months_data.mean() if tot_m_count > 0 else 0
                m_title = "Overall Monthly Success"
            else:
                # Filter for a specific month across all years
                try:
                    month_data = data['data'].loc[selected_month]
                    month_data = month_data[~np.isnan(month_data)]
                    pos_m_count = (month_data > 0).sum()
                    tot_m_count = len(month_data)
                    
                    m_win_rate = (pos_m_count / tot_m_count) * 100 if tot_m_count > 0 else 0
                    m_avg = month_data.mean() if tot_m_count > 0 else 0
                    m_title = f"{selected_month} Success Rate"
                except KeyError:
                     m_win_rate = 0
                     m_avg = 0
                     m_title = "No Data"

            mon_color = "#00FF00" if m_avg > 0 else "#FF0000"
            m_win_status_color = "#00FF00" if m_win_rate > 50 else "#FF0000"

            m1a, m1b = st.columns(2)
            m1a.markdown(f"<p style='margin-bottom: 5px;'><strong>Avg Return</strong></p>", unsafe_allow_html=True)
            m1a.markdown(f"<h3 style='color: {mon_color}; margin: 0; padding-bottom: 10px;'>{m_avg:.2f}%</h3>", unsafe_allow_html=True)
            m1b.markdown(f"<p style='margin-bottom: 5px;'><strong>Win Rate</strong></p>", unsafe_allow_html=True)
            m1b.markdown(f"<h3 style='color: {m_win_status_color}; margin: 0; padding-bottom: 10px;'>{m_win_rate:.1f}%</h3>", unsafe_allow_html=True)
            
            donut_mon = create_donut_chart(m_win_rate, m_title)
            st.altair_chart(donut_mon, use_container_width=True)
            
        # --- 3. Quarterly Analysis (Replaces Annual) ---
        with col_stat3:
            st.subheader("Quarterly Analysis")
            
            # Data: 'data' is Monthly Matrix (Rows=Months, Cols=Years)
            # We need to construct Quarterly returns
            # Q1=Jan+Feb+Mar, etc.
            
            m_matrix = data['data'] # Index: Jan, Feb... values are % returns
            
            # Initialize Quarterly DataFrame
            q_data = pd.DataFrame(index=['Q1', 'Q2', 'Q3', 'Q4'], columns=m_matrix.columns)
            
            # Map months
            q_map = {
                'Q1': ['Jan', 'Feb', 'Mar'],
                'Q2': ['Apr', 'May', 'Jun'],
                'Q3': ['Jul', 'Aug', 'Sep'],
                'Q4': ['Oct', 'Nov', 'Dec']
            }
            
            for q, ms in q_map.items():
                # Sum the monthly returns for the quarter (approx for simple returns, close enough for heatmap style)
                # Or exact if we had full series. Since we have % monthly, sum is standard alloc.
                # Actually, compounding is correct: (1+r1)*(1+r2) - 1.
                # Let's do simple sum for consistency with other parts or compound?
                # The app seems to use sum for Annual in previous code (line 820: sum(axis=1)).
                # So we sticks to Sum.
                
                # Check which months exist in index
                valid_ms = [m for m in ms if m in m_matrix.index]
                if valid_ms:
                    q_data.loc[q] = m_matrix.loc[valid_ms].sum()
            
            # Filter
            q_options = ["All Quarters", "Q1", "Q2", "Q3", "Q4"]
            selected_q = st.selectbox("Filter by Quarter", q_options, index=0, key="stats_q_filter")
            
            if selected_q == "All Quarters":
                # Flatten
                all_q_data = q_data.values.flatten()
                # Remove NaNs (quarters that didn't happen yet or partial)
                # Actually sum might result in 0 if empty?
                # Best to ensure we treat NaNs correctly. 
                # If m_matrix had NaNs, sum might be valid if min_count=0.
                
                # Let's assume numeric
                all_q_data = pd.to_numeric(all_q_data, errors='coerce')
                all_q_data = all_q_data[~np.isnan(all_q_data)]
                
                if len(all_q_data) > 0:
                    q_pos = (all_q_data > 0).sum()
                    q_tot = len(all_q_data)
                    q_win_rate = (q_pos / q_tot) * 100
                    q_avg = all_q_data.mean()
                else:
                    q_win_rate = 0; q_avg = 0
                q_title = "Overall Quarterly"
            else:
                # Specific Quarter
                sq_data = pd.to_numeric(q_data.loc[selected_q], errors='coerce')
                sq_data = sq_data[~np.isnan(sq_data)]
                
                if len(sq_data) > 0:
                    q_pos = (sq_data > 0).sum()
                    q_tot = len(sq_data)
                    q_win_rate = (q_pos / q_tot) * 100
                    q_avg = sq_data.mean()
                else:
                    q_win_rate=0; q_avg=0
                q_title = f"{selected_q} Success"
                
            q_color = "#00FF00" if q_avg > 0 else "#FF0000"
            q_win_color = "#00FF00" if q_win_rate > 50 else "#FF0000"

            q1a, q1b = st.columns(2)
            q1a.markdown(f"<p style='margin-bottom: 5px;'><strong>Avg Return</strong></p>", unsafe_allow_html=True)
            q1a.markdown(f"<h3 style='color: {q_color}; margin: 0; padding-bottom: 10px;'>{q_avg:.2f}%</h3>", unsafe_allow_html=True)
            q1b.markdown(f"<p style='margin-bottom: 5px;'><strong>Win Rate</strong></p>", unsafe_allow_html=True)
            q1b.markdown(f"<h3 style='color: {q_win_color}; margin: 0; padding-bottom: 10px;'>{q_win_rate:.1f}%</h3>", unsafe_allow_html=True)
            
            donut_q = create_donut_chart(q_win_rate, q_title)
            st.altair_chart(donut_q, use_container_width=True)

        st.markdown("---")

        # --- Seasonality Bar Charts (Daily, Quarterly) ---
        st.subheader("Seasonal Average Returns")
        
        col_sea1, col_sea2 = st.columns(2)
        
        # 1. Daily Seasonality (Filtered by Month)
        with col_sea1:
            st.markdown("##### Daily (Filter by Month)")
            rdf_daily = data['return_df'].copy()
            
            # Month Filter
            d_month_options = ["All Months"] + months
            selected_d_month = st.selectbox("Select Month", d_month_options, index=0, key="sea_daily_month")
            
            if selected_d_month != "All Months":
                # Filter by month name
                rdf_daily = rdf_daily[rdf_daily.index.month_name().str[:3] == selected_d_month]

            rdf_daily['DayName'] = rdf_daily.index.day_name()
            days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
            
            if not rdf_daily.empty:
                daily_stats = rdf_daily.groupby('DayName')['return'].mean().reindex(days_order) * 100 
            else:
                 daily_stats = pd.Series(0, index=days_order)
            
            daily_df = daily_stats.reset_index().rename(columns={'return': 'Avg Return'})
            daily_df['Color'] = daily_df['Avg Return'].apply(lambda x: "#00FF00" if x > 0 else "#FF0000")
            
            # Chart
            d_base = alt.Chart(daily_df).encode(x=alt.X('DayName', sort=days_order, title=None))
            d_bars = d_base.mark_bar().encode(
                y=alt.Y('Avg Return', title='Avg Return %'),
                color=alt.Color('Color', scale=None, legend=None),
                tooltip=['DayName', alt.Tooltip('Avg Return', format='.2f')]
            )
            d_text = d_base.mark_text(dy=-5, color='white').encode(
                text=alt.Text('Avg Return', format='.2f'),
                y=alt.Y('Avg Return')
            )
            st.altair_chart((d_bars + d_text).properties(height=300), use_container_width=True)

        # 2. Quarterly Seasonality (Filtered by Quarter or Year)
        with col_sea2:
            st.markdown("##### Quarterly (Filters)")
            
            qc1, qc2 = st.columns(2)
            with qc1:
                # Quarter Filter
                q_options_filter = ["All Quarters", "Q1", "Q2", "Q3", "Q4"]
                selected_q_filter = st.selectbox("Quarter", q_options_filter, index=0, key="sea_quart_filter_view")
            
            with qc2:
                # Year Filter (New)
                available_years_q = sorted(list(data['data'].columns), reverse=True)
                q_year_options = ["All Years"] + [str(y) for y in available_years_q]
                selected_q_year = st.selectbox("Year", q_year_options, index=0, key="sea_quart_year_view")

            m_matrix_q = data['data']
            
            # Logic: 
            # If Specific Year selected -> Filter matrix to that year first
            if selected_q_year != "All Years":
                target_year = int(selected_q_year)
                if target_year in m_matrix_q.columns:
                    m_matrix_q = m_matrix_q[[target_year]] # Keep as DF
            
            q_stats = pd.Series(index=['Q1', 'Q2', 'Q3', 'Q4'], dtype=float)
            q_map_cycle = {
                'Q1': ['Jan', 'Feb', 'Mar'],
                'Q2': ['Apr', 'May', 'Jun'],
                'Q3': ['Jul', 'Aug', 'Sep'],
                'Q4': ['Oct', 'Nov', 'Dec']
            }
            
            for q, ms in q_map_cycle.items():
                valid_ms = [m for m in ms if m in m_matrix_q.index]
                if valid_ms:
                    q_sums = m_matrix_q.loc[valid_ms].sum() 
                    q_stats[q] = q_sums.mean()
            
            # Filter the result by Quarter
            if selected_q_filter != "All Quarters":
                q_stats = q_stats[q_stats.index == selected_q_filter]

            qt_df = q_stats.reset_index().rename(columns={'index': 'Quarter', 0: 'Avg Return'})
            qt_df['Color'] = qt_df['Avg Return'].apply(lambda x: "#00FF00" if x > 0 else "#FF0000")
            
            # Chart
            q_base = alt.Chart(qt_df).encode(x=alt.X('Quarter', sort=None, title=None))
            q_bars = q_base.mark_bar().encode(
                y=alt.Y('Avg Return', title='Avg Return %'),
                color=alt.Color('Color', scale=None, legend=None),
                tooltip=['Quarter', alt.Tooltip('Avg Return', format='.2f')]
            )
            q_text = q_base.mark_text(dy=-5, color='white').encode(
                text=alt.Text('Avg Return', format='.2f'),
                y=alt.Y('Avg Return')
            )
            st.altair_chart((q_bars + q_text).properties(height=300), use_container_width=True)
            
        # 3. Weekly Seasonality (Filters)
        st.markdown("##### Weekly (Filters)")
        
        col_w1, col_w2, _ = st.columns([1, 1, 2]) 
        
        rdf_weekly = data['return_df'].copy()
        avail_years_w = sorted(rdf_weekly.index.year.unique().tolist(), reverse=True)

        with col_w1:
             # History Filter
            w_hist_options = ["All History", "Last 5 Years", "Last 10 Years", "Last 20 Years"]
            selected_w_hist = st.selectbox("History", w_hist_options, index=0, key="sea_week_hist")
        
        with col_w2:
            # Year Filter
            w_year_options = ["All Years"] + [str(y) for y in avail_years_w]
            selected_w_year = st.selectbox("Specific Year", w_year_options, index=0, key="sea_week_year")

        
        # Filter Logic
        if selected_w_year != "All Years":
            # Specific Year selected -> Ignore History Filter
            target_w_year = int(selected_w_year)
            rdf_weekly = rdf_weekly[rdf_weekly.index.year == target_w_year]
        else:
            # All Years selected -> Apply History Filter
            if selected_w_hist != "All History":
                 cutoff_w = int(selected_w_hist.split()[1])
                 min_year = rdf_weekly.index.year.max() - cutoff_w + 1
                 rdf_weekly = rdf_weekly[rdf_weekly.index.year >= min_year]

        rdf_weekly['Week'] = rdf_weekly.index.isocalendar().week
        
        if not rdf_weekly.empty:
            weekly_stats = rdf_weekly.groupby('Week')['return'].mean() * 100
        else:
            weekly_stats = pd.Series()
        
        w_df = weekly_stats.reset_index().rename(columns={'return': 'Avg Return'})
        w_df['Color'] = w_df['Avg Return'].apply(lambda x: "#00FF00" if x > 0 else "#FF0000")
        
        w_base = alt.Chart(w_df).encode(x=alt.X('Week:O', title='Week Number'))
        w_bars = w_base.mark_bar().encode(
            y=alt.Y('Avg Return', title='Avg Return %'),
            color=alt.Color('Color', scale=None, legend=None),
            tooltip=['Week', alt.Tooltip('Avg Return', format='.2f')]
        )
        st.altair_chart(w_bars.properties(height=300), use_container_width=True)

        st.markdown("---")
            

        # (Duplicate Heatmap Removed)

        # --- Monthly Avg Return (Altair Column Table) ---
        st.markdown("### Average Monthly Return")
        
        # Calculate Monthly Statistics
        monthly_stats = pd.DataFrame(index=months)
        monthly_stats['Avg Return'] = data['data'].mean(axis=1)
        
        # Debug: Check if data exists
        if monthly_stats['Avg Return'].isna().all():
            st.warning("No data available for monthly statistics")
        else:
            monthly_stats = monthly_stats.reset_index().rename(columns={'index': 'Month'})
            
            # Calculate y-axis domain for better visibility
            max_abs = monthly_stats['Avg Return'].abs().max()
            y_domain = [-max_abs * 1.2, max_abs * 1.2]  # Add 20% padding
            
            
            # Add color column to dataframe
            monthly_stats['Color'] = monthly_stats['Avg Return'].apply(get_bar_color)
            
            # Base Chart
            base = alt.Chart(monthly_stats).encode(
                x=alt.X('Month:N', sort=months, title=None, axis=alt.Axis(labelAngle=0, labelFontWeight='bold', labelFontSize=12)),
            )
            
            # Bars with heatmap-style colors
            bars = base.mark_bar().encode(
                y=alt.Y('Avg Return:Q', title='Return %', scale=alt.Scale(domain=y_domain), axis=alt.Axis(labelFontSize=12)),
                color=alt.Color('Color:N', scale=None, legend=None),
                tooltip=['Month:N', alt.Tooltip('Avg Return:Q', format='.2f', title='Avg Return %')]
            )
            
            # Text Labels (Values)
            text = base.mark_text(
                align='center',
                dy=-8,
                color='white',
                fontSize=11,
                fontWeight='bold'
            ).encode(
                text=alt.Text('Avg Return:Q', format='.2f'),
                y=alt.Y('Avg Return:Q', scale=alt.Scale(domain=y_domain))
            )
            
            # Combine
            chart = (bars + text).properties(
                height=400,  # Increased from 250 to 400
            )
            
            st.altair_chart(chart, use_container_width=True)

        # --- Annual Returns Chart ---
        st.markdown("### Annual Returns")
        
        # Prepare data for Annual Returns Chart
        annual_stats = pd.DataFrame({
            'Year': annual_returns.index,
            'Return': annual_returns.values
        })
        
        # Calculate y-axis domain
        max_ann_abs = annual_stats['Return'].abs().max()
        y_ann_domain = [-max_ann_abs * 1.2, max_ann_abs * 1.2]
        
        # Add color column
        annual_stats['Color'] = annual_stats['Return'].apply(get_bar_color)
        
        # Base Chart
        ann_base = alt.Chart(annual_stats).encode(
            x=alt.X('Year:O', title=None, axis=alt.Axis(labelAngle=-45, labelFontWeight='bold', labelFontSize=12)),
        )
        
        # Bars
        ann_bars = ann_base.mark_bar().encode(
            y=alt.Y('Return:Q', title='Return %', scale=alt.Scale(domain=y_ann_domain), axis=alt.Axis(labelFontSize=12)),
            color=alt.Color('Color:N', scale=None, legend=None),
            tooltip=['Year', alt.Tooltip('Return:Q', format='.2f', title='Annual Return %')]
        )
        
        # Text Labels
        ann_text = ann_base.mark_text(
            align='center',
            dy=-8,
            color='white',
            fontSize=11,
            fontWeight='bold'
        ).encode(
            text=alt.Text('Return:Q', format='.1f'),
            y=alt.Y('Return:Q', scale=alt.Scale(domain=y_ann_domain))
        )
        
        # Combine
        ann_chart = (ann_bars + ann_text).properties(
            height=400,
        )
        
        st.altair_chart(ann_chart, use_container_width=True)


            
        st.markdown("---")

        # --- Monthly Returns Heatmap (Restored) ---
        st.markdown("### Monthly Returns Heatmap")
        
        # Styled Heatmap
        heatmap_data = data['data']
        

        styled_df = heatmap_data.style.map(color_map).format("{:.2f}%")
        st.dataframe(styled_df, use_container_width=True, height=500)

        st.markdown("---")
        # --- Reversal Density Chart (New Location) ---
        st.markdown("### Detailed Timing Analysis")
        
        # Independent Date Range for this section
        rdf_full = data['return_df']
        if not rdf_full.empty:
            min_d = rdf_full.index.min().date()
            max_d = rdf_full.index.max().date()
            
            st.markdown("##### Analysis Period (Independent)")
            col_d1, col_d2 = st.columns(2)
            with col_d1:
                dta_start = st.date_input("Start Date", min_d, min_value=min_d, max_value=max_d, key="dta_start_key")
            with col_d2:
                dta_end = st.date_input("End Date", max_d, min_value=min_d, max_value=max_d, key="dta_end_key")
            
            # Filter Data
            rdf = rdf_full[(rdf_full.index.date >= dta_start) & (rdf_full.index.date <= dta_end)]
        else:
            rdf = rdf_full

        # --- Shared Chart Elements (Quarterly Delimiters) ---
        q_starts = [pd.Timestamp("2024-01-01"), pd.Timestamp("2024-04-01"), pd.Timestamp("2024-07-01"), pd.Timestamp("2024-10-01")]
        q_ends = [pd.Timestamp("2024-03-31"), pd.Timestamp("2024-06-30"), pd.Timestamp("2024-09-30"), pd.Timestamp("2024-12-31")]
        
        rule_q_start = alt.Chart(pd.DataFrame({'Date': q_starts})).mark_rule(color='yellow', opacity=0.8, strokeWidth=2).encode(x='Date:T')
        rule_q_end = alt.Chart(pd.DataFrame({'Date': q_ends})).mark_rule(color='white', opacity=0.6, strokeDash=[5,5]).encode(x='Date:T')



        # --- Pattern Recurrence (Seasonal Cycle Oscillator) ---
        st.markdown("#### Seasonal Cycle Oscillator (Recurrence)")
        st.write("Net Recurrence Score: (Frequency of Tops) - (Frequency of Bottoms). High values = Recurring Top zone. Low values = Recurring Bottom zone.")
        
        if 'Close' in rdf.columns:
            # 1. Identify local peaks/troughs
            window_size = 20
            rolling_max = rdf['Close'].rolling(window=window_size, center=True).max()
            rolling_min = rdf['Close'].rolling(window=window_size, center=True).min()
            
            is_peak = (rdf['Close'] == rolling_max)
            is_trough = (rdf['Close'] == rolling_min)
            
            peaks_doy = rdf.index[is_peak].dayofyear
            troughs_doy = rdf.index[is_trough].dayofyear
            
            # 2. Aggregate counts by Day of Year (1-366)
            # Create a full index 1-366 to ensure continuity
            days_index = range(1, 367)
            p_counts = pd.Series(0, index=days_index)
            t_counts = pd.Series(0, index=days_index)
            
            p_counts = p_counts.add(peaks_doy.value_counts(), fill_value=0)
            t_counts = t_counts.add(troughs_doy.value_counts(), fill_value=0)
            
            # 3. Smooth the counts (Gaussian Kernel equivalent)
            # Using rolling mean with gaussian window
            # Fill NaN created by rolling with 0
            smoother_win = 30
            try:
                p_smooth = p_counts.rolling(window=smoother_win, win_type='gaussian', center=True).mean(std=10).fillna(0)
                t_smooth = t_counts.rolling(window=smoother_win, win_type='gaussian', center=True).mean(std=10).fillna(0)
            except Exception:
                # Fallback if scipy is not installed (required for gaussian)
                p_smooth = p_counts.rolling(window=smoother_win, center=True).mean().fillna(0)
                t_smooth = t_counts.rolling(window=smoother_win, center=True).mean().fillna(0)
            
            # 4. Calculate Oscillator (Net Score)
            # We normalize to a relative range, e.g. -100 to 100 based on max range
            raw_osc = p_smooth - t_smooth
            
            # Scaling: Map max abs value to 100 for better visualization
            max_abs = raw_osc.abs().max()
            if max_abs == 0: max_abs = 1 # Avoid div/0
            osc_scaled = (raw_osc / max_abs) * 100
            
            # Create Date column for X-axis (Use a dummy leap year 2024 to handle day 366)
            dummy_dates = [pd.Timestamp(f"2024-01-01") + pd.Timedelta(days=i-1) for i in days_index]
            
            osc_df = pd.DataFrame({
                'Day': days_index,
                'Date': dummy_dates,
                'Score': osc_scaled
            })
            
            # 5. Peak/Trough Intensity Heatmap (Confidence Backdrop)
            total_years = len(rdf.index.year.unique())
            if total_years > 0:
                p_intensity = (p_smooth / total_years)
                t_intensity = (t_smooth / total_years)
                
                osc_df['PeakIntensity'] = p_intensity.values
                osc_df['TroughIntensity'] = t_intensity.values
            else:
                osc_df['PeakIntensity'] = 0
                osc_df['TroughIntensity'] = 0

            # Find Thresholds for "High Confidence" (e.g. 0.8 / total_years equivalent?) 
            # Actually, let's use a relative scaling for the "glow"
            
            # Base Chart for Oscillator
            osc_base = alt.Chart(osc_df).encode(
                x=alt.X('Date:T', axis=alt.Axis(
                    format='%b', 
                    title=None, 
                    tickCount=12, 
                    labelFontSize=12, 
                    labelColor='white',
                    grid=False 
                ))
            )
            
            # Main Oscillator Line
            osc_line = osc_base.mark_line(color='#3366CC', strokeWidth=2).encode(
                y=alt.Y('Score:Q', 
                        title='Seasonal Sentiment Score', 
                        scale=alt.Scale(domain=[-150, 150]),
                        axis=alt.Axis(
                            labelColor='white', 
                            titleColor='white',
                            values=[-100, -50, 0, 50, 100], 
                            grid=False 
                        )
                ),
                tooltip=[alt.Tooltip('Date:T', format='%B %d'), alt.Tooltip('Score:Q', format='.1f')]
            )
            
            # Zero Line (White)
            rule_0 = alt.Chart(pd.DataFrame({'y': [0]})).mark_rule(color='white', opacity=0.8, strokeWidth=1).encode(y='y')
            
            # Thresholds (+100 Red, -100 Green)
            rule_100t = alt.Chart(pd.DataFrame({'y': [100]})).mark_rule(color='#FF0000', opacity=1.0, strokeWidth=2).encode(y='y')
            rule_100b = alt.Chart(pd.DataFrame({'y': [-100]})).mark_rule(color='#00FF00', opacity=1.0, strokeWidth=2).encode(y='y')

            # Thresholds (+50, -50)
            rule_50t = alt.Chart(pd.DataFrame({'y': [50]})).mark_rule(color='#FF0000', opacity=0.6, strokeDash=[5,5], strokeWidth=1.5).encode(y='y')
            rule_50b = alt.Chart(pd.DataFrame({'y': [-50]})).mark_rule(color='#00FF00', opacity=0.6, strokeDash=[5,5], strokeWidth=1.5).encode(y='y')

            # Confidence Backdrop (Glow)
            top_glow = osc_base.mark_area(opacity=0.3, color='#FF0000').encode(
                y=alt.YValue(50),
                y2=alt.YValue(150),
                opacity=alt.Opacity('PeakIntensity:Q', scale=alt.Scale(domain=[0, 0.5], range=[0, 0.6]), legend=None)
            ).transform_filter(alt.datum.PeakIntensity > 0.1)

            bottom_glow = osc_base.mark_area(opacity=0.3, color='#00FF00').encode(
                y=alt.YValue(-50),
                y2=alt.YValue(-150),
                opacity=alt.Opacity('TroughIntensity:Q', scale=alt.Scale(domain=[0, 0.5], range=[0, 0.6]), legend=None)
            ).transform_filter(alt.datum.TroughIntensity > 0.1)

            # Combine
            osc_chart = (top_glow + bottom_glow + rule_0 + rule_100t + rule_100b + rule_50t + rule_50b + rule_q_start + rule_q_end + osc_line).properties(height=650)
            
            st.altair_chart(osc_chart, use_container_width=True)



















# Footer
st.divider()
st.markdown(
    """
    <div style='text-align: center; color: #666;'>
        Institutional Grade Seasonality Terminal • Data provided by Yahoo Finance & Dedicated Fetchers •
        <a href='https://dashboardoptions.com/' style='color: #00ff85; text-decoration: none;'>dashboardoptions.com</a> ·
        <a href='https://khalidnaami.com/' style='color: #00ff85; text-decoration: none;'>Khalid Naami</a> ·
        <a href='https://github.com/khalid-naami' style='color: #666; text-decoration: none;'>GitHub</a> ·
        <a href='https://x.com/DashboardOption' style='color: #666; text-decoration: none;'>𝕏</a> ·
        <a href='https://www.linkedin.com/company/dashboard-options/' style='color: #666; text-decoration: none;'>LinkedIn</a> ·
        <a href='https://www.instagram.com/dashboardoptions/' style='color: #666; text-decoration: none;'>Instagram</a> ·
        <a href='https://discord.gg/NRSzCYRzpJ' style='color: #666; text-decoration: none;'>Discord</a> ·
        <a href='https://t.me/dashboardoptions' style='color: #666; text-decoration: none;'>Telegram</a> ·
        <a href='https://www.youtube.com/@DashboardOptions' style='color: #666; text-decoration: none;'>YouTube</a>
    </div>
    """,
    unsafe_allow_html=True
)
