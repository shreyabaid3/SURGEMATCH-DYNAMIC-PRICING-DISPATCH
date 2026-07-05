from locust import HttpUser, task, between
import random

class SurgeMatchUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(3)
    def predict_surge(self):
        payload = {
            "hour": random.randint(0, 23),
            "day_of_week": random.randint(0, 6),
            "is_weekend": random.choice([0, 1]),
            "is_peak_hour": random.choice([0, 1]),
            "demand": random.randint(5, 60),
            "supply": random.randint(5, 40),
            "weather": random.choice([0, 1, 2]),
            "distance_km": round(random.uniform(0.5, 8.0), 2),
        }
        self.client.post("/predict_surge", json=payload)

    @task(1)
    def dispatch_batch(self):
        payload = {
            "num_orders": random.randint(50, 300),
            "num_partners": random.randint(20, 150),
        }
        self.client.post("/dispatch_batch", json=payload)

    @task(2)
    def credit_eco_points(self):
        payload = {
            "user_id": f"user_{random.randint(1, 100)}",
            "km_saved": round(random.uniform(0.5, 5.0), 2),
        }
        self.client.post("/credit_eco_points", json=payload)
