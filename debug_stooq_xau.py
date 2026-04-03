# import pandas_datareader.data as web
import pandas as pd
import io
import requests

tickers = ["XAUUSD", "XAGUSD"]

print(f"{'Method':<15} | {'Ticker':<10} | {'Status':<10} | {'Rows':<6} | {'Min Date'} | {'Max Date'}")
print("-" * 80)

# Method 1: pandas_datareader
for t in tickers:
    try:
        # User mentioned 1969/1970
        data = web.DataReader(t, 'stooq', start='1960-01-01')
        if data is not None and not data.empty:
            print(f"{'DataReader':<15} | {t:<10} | {'Success':<10} | {len(data):<6} | {data.index.min().date()} | {data.index.max().date()}")
        else:
            print(f"{'DataReader':<15} | {t:<10} | {'Empty':<10} | 0      | N/A | N/A")
    except Exception as e:
        print(f"{'DataReader':<15} | {t:<10} | {'Error':<10} | 0      | {str(e)[:10]} | N/A")

# Method 2: Direct CSV
for t in tickers:
    try:
        url = f"https://stooq.com/q/d/l/?s={t.lower()}&i=d"
        r = requests.get(url)
        if r.status_code == 200:
            df = pd.read_csv(io.StringIO(r.text))
            
            # Check if it returned a valid CSV or an HTML error page
            if 'Date' in df.columns and 'Close' in df.columns:
                 df['Date'] = pd.to_datetime(df['Date'])
                 df.set_index('Date', inplace=True)
                 print(f"{'DirectCSV':<15} | {t:<10} | {'Success':<10} | {len(df):<6} | {df.index.min().date()} | {df.index.max().date()}")
            else:
                 print(f"{'DirectCSV':<15} | {t:<10} | {'BadFmt':<10} | 0      | N/A | N/A")
        else:
            print(f"{'DirectCSV':<15} | {t:<10} | {'HTTP '+str(r.status_code):<10} | 0      | N/A | N/A")
    except Exception as e:
        print(f"{'DirectCSV':<15} | {t:<10} | {'Error':<10} | 0      | {str(e)[:10]} | N/A")
