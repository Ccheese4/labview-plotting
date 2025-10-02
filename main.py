# -*- coding: utf-8 -*-
"""
Created on Thu Oct  2 09:44:37 2025

@author: Cchee
"""

import pandas as pd
import openpyxl
import plotly.express as px
import numpy as np
import plotly.io as pio
import plotly.graph_objects as go
from datetime import datetime, timedelta

pio.renderers.default = 'browser'


inputs = pd.read_excel("inputs.xlsx", sheet_name=None)
inputs_opxl = openpyxl.load_workbook("inputs.xlsx")

data_files = inputs["Import Options"]["Files to import"].dropna()

df_combined = pd.DataFrame()

for file in data_files:
    df = pd.read_csv(file, sep='\t')
    df_combined = pd.concat([df_combined, df], ignore_index=True)
    
#drop N/A
df_combined['Date'] = df_combined['Date'].replace(['nan', 'NaN', ''], pd.NA)
df_combined['Time'] = df_combined['Time'].replace(['nan', 'NaN', ''], pd.NA)
df_combined = df_combined.dropna(subset=['Date','Time'])

#convert date and time to datetime and combine them
df_combined['Date'] = pd.to_datetime(df_combined['Date'], errors='coerce')
df_combined['Time'] = pd.to_datetime(df_combined['Time'], format='%I:%M %p', errors='coerce').dt.time

df_combined['datetime'] = pd.to_datetime(
    df_combined['Date'].astype(str) + ' ' + df_combined['Time'].astype(str),
    errors='coerce'
)

# Create dataframes for 810 profiles
tolerance = 3.6 #+/- degF
A1_Induced = {
    'deltaTime':['0:00:00','1:00:00','2:00:00','3:00:00','4:00:00','5:00:00',
                 '6:00:00','7:00:00','8:00:00','9:00:00','10:00:00','11:00:00',
                 '12:00:00','13:00:00','14:00:00','15:00:00','16:00:00','17:00:00',
                 '18:00:00','19:00:00','20:00:00','21:00:00','22:00:00','23:00:00'],
    'Temperature (degF)': [95,95,94,94,92,92,91,97,104,111,124,133,
                           145,156,158,160,158,153,145,131,118,105,103,99],
    'Humidity (%RH)': [6,6,7,7,7,7,7,5,4,4,3,2,2,1,1,1,1,1,2,2,3,5,6,6]
}

# --- Build multi-day profile (repeat daily at 05:00) ---
base_profile = pd.DataFrame(A1_Induced)
base_profile['deltaTime'] = pd.to_timedelta(base_profile['deltaTime'])
base_profile = base_profile.rename(columns={'Temperature (degF)': 'target_temp'})

# Determine test day range
data_start = df_combined['datetime'].min().normalize()
data_end = df_combined['datetime'].max().normalize()
test_days = pd.date_range(start=data_start, end=data_end, freq='D')

all_profiles = []
for day in test_days:
    profile_start_time = pd.to_datetime(day) + pd.Timedelta(hours=5)
    prof = base_profile.copy()
    prof['datetime'] = profile_start_time + prof['deltaTime']
    all_profiles.append(prof[['datetime', 'target_temp']])

profile_df = pd.concat(all_profiles).sort_values('datetime').reset_index(drop=True)

# --- Build timeline & do linear interpolation using numpy.interp ---
df_combined['datetime'] = pd.to_datetime(df_combined['datetime'], errors='coerce')
timeline = df_combined[['datetime']].dropna().sort_values('datetime').reset_index(drop=True)

# Ensure sorted
profile_df = profile_df.sort_values('datetime').reset_index(drop=True)

profile_times_ns = profile_df['datetime'].astype('int64').values  # ns
timeline_times_ns = timeline['datetime'].astype('int64').values  # ns

target_interp = np.interp(
    timeline_times_ns.astype(np.float64),
    profile_times_ns.astype(np.float64),
    profile_df['target_temp'].astype(np.float64)
)

profile_expanded = pd.DataFrame({
    'datetime': timeline['datetime'].values,
    'target_temp': target_interp
})

# Add tolerance bands
profile_expanded['upper_band'] = profile_expanded['target_temp'] + tolerance
profile_expanded['lower_band'] = profile_expanded['target_temp'] - tolerance

# Merge back
df_combined = df_combined.merge(profile_expanded, on='datetime', how='left')


# --- Plot ---
fig = go.Figure()

fig.add_trace(go.Scatter(
    x=df_combined['datetime'],
    y=df_combined['Chamber Temp Rand'],
    mode='lines',
    name='Measured Temperature',
    line=dict(color='blue')
))

fig.add_trace(go.Scatter(
    x=df_combined['datetime'],
    y=df_combined['target_temp'],
    mode='lines',
    name='Target Profile',
    line=dict(color='red', dash='dash')
))

fig.add_trace(go.Scatter(
    x=pd.concat([df_combined['datetime'], df_combined['datetime'][::-1]]),
    y=pd.concat([df_combined['upper_band'], df_combined['lower_band'][::-1]]),
    fill='toself',
    fillcolor='rgba(255,0,0,0.1)',
    line=dict(color='rgba(255,255,255,0)'),
    hoverinfo="skip",
    showlegend=True,
    name='±3.6°F Tolerance'
))

fig.update_layout(
    title="Chamber Temperature vs. Nominal Profile (A1_Induced)",
    xaxis_title="Time",
    yaxis_title="Temperature (°F)",
    template="plotly_white",
    legend=dict(x=0, y=1.1, orientation='h')
)

config = {'scrollZoom': True}
fig.show(config=config)
