import requests
import pandas as pd
import os
import io
from dotenv import load_dotenv

load_dotenv()

FRED_API_KEY = os.getenv("FRED_API_KEY")

def fetch_fred(ticker):
    """Fetch historical data from FRED (Federal Reserve Economic Data) using direct API."""
    if not ticker or not FRED_API_KEY:
        return None, None
    
    try:
        # Use direct FRED API URL for JSON data
        url = f"https://api.stlouisfed.org/fred/series/observations?series_id={ticker}&api_key={FRED_API_KEY}&file_type=json"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            json_data = response.json()
            observations = json_data.get('observations', [])
            
            if not observations:
                return None, None
                
            df = pd.DataFrame(observations)
            df['date'] = pd.to_datetime(df['date'])
            df['value'] = pd.to_numeric(df['value'], errors='coerce')
            df.set_index('date', inplace=True)
            
            df = df[['value']].dropna()
            df.columns = ['Close']
            
            if not df.empty:
                return df.sort_index(), ticker
                
    except Exception as e:
        print(f"Error fetching FRED data for {ticker}: {e}")
        
    return None, None
