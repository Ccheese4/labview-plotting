# -*- coding: utf-8 -*-
"""
Created on Thu Oct  2 13:56:05 2025

@author: Cchee
"""

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import timedelta

# === Step 1: Load daily files ===
import pandas as pd

files = ["Day 1.txt", "Day 2.txt", "Day 3.txt"]

dfs = []
for f in files:
    df = pd.read_csv(
        f,
        sep="\t",
        skip_blank_lines=True,   # ignore empty rows
        comment="#",             # in case there are comments/headers
    )
    
    # build datetime column safely
    df['Datetime'] = pd.to_datetime(
        df['Date'] + " " + df['Time'],
        errors='coerce'          # invalid parse → NaT
    )
    
    # drop rows with bad or missing datetime
    df = df.dropna(subset=['Datetime'])
    
    dfs.append(df)

data = pd.concat(dfs, ignore_index=True).sort_values("Datetime")


# === Step 2: Build profile (hourly) ===
A1_Induced = {
    'deltaTime': [
        '0:00:00','1:00:00','2:00:00','3:00:00','4:00:00','5:00:00',
        '6:00:00','7:00:00','8:00:00','9:00:00','10:00:00','11:00:00',
        '12:00:00','13:00:00','14:00:00','15:00:00','16:00:00','17:00:00',
        '18:00:00','19:00:00','20:00:00','21:00:00','22:00:00','23:00:00'
    ],
    'Temperature (degF)': [
        95,95,94,94,92,92,91,97,104,111,124,133,
        145,156,158,160,158,153,145,131,118,105,103,99
    ]
}

profile = pd.DataFrame(A1_Induced)
profile['deltaTime'] = pd.to_timedelta(profile['deltaTime'])

# Assume each test day starts at 5:00 AM on Day 1
start_time = data['Datetime'].min().normalize() + pd.Timedelta(hours=5)
profile['Datetime'] = start_time + profile['deltaTime']

# Resample profile to 1-minute intervals
# Resample to 1-minute, then use linear interpolation
profile = profile.set_index('Datetime').resample('1T').asfreq()
profile['Temperature (degF)'] = profile['Temperature (degF)'].interpolate(method='linear')

# Add tolerance bands (say ±2°F — adjust as needed)
profile['UpperTol'] = profile['Temperature (degF)'] + 2
profile['LowerTol'] = profile['Temperature (degF)'] - 2

# === Step 3: Merge with chamber data (optional) ===
data = data.dropna(subset=['Datetime'])
profile = profile.reset_index().dropna(subset=['Datetime'])

# We just need both on same timeline for plotting
merged = pd.merge_asof(
    data.sort_values("Datetime"),
    profile.sort_values("Datetime"),
    on="Datetime"
)

# === Step 4: Plotly ===
fig = go.Figure()

# Chamber Actual
fig.add_trace(go.Scatter(
    x=merged['Datetime'], y=merged['Chamber Temp Rand'],
    mode='lines', name='Chamber Actual'
))

# Thermocouples
for col in ['TC-A', 'TC-B', 'TC-C']:
    fig.add_trace(go.Scatter(
        x=merged['Datetime'], y=merged[col],
        mode='lines', name=col
    ))

# Profile target
fig.add_trace(go.Scatter(
    x=profile.index, y=profile['Temperature (degF)'],
    mode='lines', name='Profile Target', line=dict(dash='dot', color='black')
))

# Correct tolerance band polygon
import numpy as np

x_band = np.concatenate([profile.index.values, profile.index.values[::-1]])
y_band = np.concatenate([profile['UpperTol'].values, profile['LowerTol'].values[::-1]])

fig.add_trace(go.Scatter(
    x=x_band,
    y=y_band,
    fill='toself',
    fillcolor='rgba(0,100,80,0.2)',  # semi-transparent green
    line=dict(color='rgba(0,0,0,0)'),  # hide outline
    name='Tolerance Band',
    showlegend=True
))


fig.update_layout(
    title="Environmental Chamber Profile vs Test Data",
    xaxis_title="Time",
    yaxis_title="Temperature (°F)",
    template="plotly_white"
)

config = {'scrollZoom': True}

fig.show(config=config)
