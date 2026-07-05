import numpy as np
import pandas as pd

np.random.seed(42)
N = 20_000

def simulate_data(n: int) -> pd.DataFrame:
    hour = np.random.randint(0, 24, n)
    day_of_week = np.random.randint(0, 7, n)
    is_peak_hour = np.isin(hour, [12, 13, 19, 20, 21, 22]).astype(int)
    base_demand = np.random.poisson(lam=15, size=n)
    demand = base_demand + is_peak_hour * np.random.poisson(lam=20, size=n)
    supply = np.random.poisson(lam=25, size=n) + 1
    weather = np.random.choice([0, 1, 2], size=n, p=[0.7, 0.22, 0.08])
    distance_km = np.round(np.random.exponential(scale=2.5, size=n) + 0.5, 2)
    is_weekend = (day_of_week >= 5).astype(int)

    demand_supply_ratio = demand / supply
    surge = 1.0
    surge += 0.15 * np.clip(demand_supply_ratio - 1, 0, None)
    surge += weather * 0.18
    surge += is_peak_hour * 0.12
    surge += 0.02 * distance_km
    surge += is_weekend * 0.05
    surge += np.random.normal(0, 0.08, n)
    surge = np.clip(surge, 1.0, 3.5)

    return pd.DataFrame({
        "hour": hour, "day_of_week": day_of_week, "is_weekend": is_weekend,
        "is_peak_hour": is_peak_hour, "demand": demand, "supply": supply,
        "weather": weather, "distance_km": distance_km, "surge_multiplier": surge,
    })

if __name__ == "__main__":
    df = simulate_data(N)
    df.to_csv("data/surge_data.csv", index=False)
    print(f"Generated {len(df)} rows -> data/surge_data.csv")
    print(df.describe())
