import pandas as pd
import numpy as np
import datetime
import os

def preprocess_data(input_path):
    print(f"Loading data from {input_path}...")
    df = pd.read_csv(input_path)
    
    # Basic Cleaning
    df['visit_time'] = pd.to_datetime(df['visit_time'])
    df = df.sort_values(['user_id', 'visit_time'])
    
    # Path Construction
    # We group by user_id and session_id to get paths
    # But often MTA uses user-level paths
    
    journeys = df.groupby('user_id').agg({
        'channel': lambda x: ' > '.join(list(x)),
        'conversions': 'max',
        'revenue': 'sum'
    }).reset_index()
    
    journeys.columns = ['user_id', 'path', 'has_converted', 'total_revenue']
    
    # Prepare for R (channelAttribution needs path, total_conversions, total_null)
    # Since we have user-level aggregation, we can group by path
    
    r_df = journeys.groupby('path').agg({
        'has_converted': ['sum', 'count']
    }).reset_index()
    
    r_df.columns = ['path', 'total_conversions', 'total_journeys']
    r_df['total_null'] = r_df['total_journeys'] - r_df['total_conversions']
    
    output_path = "journeys_for_r.csv"
    r_df[['path', 'total_conversions', 'total_null']].to_csv(output_path, index=False)
    print(f"Journey data saved to {output_path}")
    
    return journeys

if __name__ == "__main__":
    preprocess_data("bq.csv")
