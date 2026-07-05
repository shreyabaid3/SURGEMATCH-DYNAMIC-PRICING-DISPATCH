import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error
import numpy as np
import joblib

FEATURES = ["hour", "day_of_week", "is_weekend", "is_peak_hour",
            "demand", "supply", "weather", "distance_km"]
TARGET = "surge_multiplier"

def main():
    df = pd.read_csv("data/surge_data.csv")
    X = df[FEATURES]
    y = df[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = xgb.XGBRegressor(
        n_estimators=200, max_depth=5, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, random_state=42,
    )
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    print(f"Test RMSE: {rmse:.4f}")

    importances = sorted(zip(FEATURES, model.feature_importances_), key=lambda x: -x[1])
    print("\nFeature importances:")
    for feat, imp in importances:
        print(f"  {feat:15s} {imp:.4f}")

    joblib.dump(model, "models/surge_model.pkl")
    print("\nSaved model -> models/surge_model.pkl")

if __name__ == "__main__":
    main()
