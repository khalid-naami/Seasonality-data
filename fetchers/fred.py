import pandas_datareader.data as web
import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()

FRED_API_KEY = os.getenv("FRED_API_KEY")

def fetch_fred(ticker):
    """Fetch historical data from FRED (Federal Reserve Economic Data)."""
    if not ticker:
        return None, None
    
    try:
        data = web.DataReader(ticker, 'fred', start='1900-01-01', api_key=FRED_API_KEY)
        if data is not None and not data.empty:
            data.columns = ['Close']
            data = data.dropna()
            return data, ticker
    except:
        pass
    return None, None
