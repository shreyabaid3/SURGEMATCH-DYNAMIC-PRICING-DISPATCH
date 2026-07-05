from fastapi.staticfiles import StaticFiles
from fastapi.staticfiles import StaticFiles
import time
import math
import random
import threading
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass
from fastapi import FastAPI
from pydantic import BaseModel
import joblib
import numpy as np

app = FastAPI(title="SurgeMatch API")
model = joblib.load("models/surge_model.pkl")

# ============ PRICING ============
CACHE: Dict[Tuple, Tuple[float, float]] = {}
CACHE_TTL_SECONDS = 30
cache_hits = 0
cache_misses = 0


class SurgeFeatures(BaseModel):
    hour: int
    day_of_week: int
    is_weekend: int
    is_peak_hour: int
    demand: int
    supply: int
    weather: int
    distance_km: float


def get_cache_key(f: SurgeFeatures) -> Tuple:
    return (f.hour, f.day_of_week, f.is_weekend, f.is_peak_hour,
            f.demand, f.supply, f.weather, f.distance_km)


def get_cached(key: Tuple):
    entry = CACHE.get(key)
    if entry is None:
        return None
    value, expiry = entry
    if time.time() > expiry:
        del CACHE[key]
        return None
    return value


def set_cached(key: Tuple, value: float):
    CACHE[key] = (value, time.time() + CACHE_TTL_SECONDS)


@app.post("/predict_surge")
def predict_surge(features: SurgeFeatures):
    global cache_hits, cache_misses
    key = get_cache_key(features)
    cached_value = get_cached(key)
    if cached_value is not None:
        cache_hits += 1
        return {"surge_multiplier": cached_value, "cached": True}

    cache_misses += 1
    X = np.array([[features.hour, features.day_of_week, features.is_weekend,
                   features.is_peak_hour, features.demand, features.supply,
                   features.weather, features.distance_km]])
    prediction = float(model.predict(X)[0])
    set_cached(key, prediction)
    return {"surge_multiplier": round(prediction, 4), "cached": False}


@app.get("/cache_stats")
def cache_stats():
    total = cache_hits + cache_misses
    hit_rate = (cache_hits / total * 100) if total > 0 else 0
    return {"cache_hits": cache_hits, "cache_misses": cache_misses,
             "hit_rate_percent": round(hit_rate, 2), "cache_size": len(CACHE)}


# ============ DISPATCH ============
CITY_LAT, CITY_LON = 12.9716, 77.5946
MAX_MATCH_RADIUS_KM = 5.0
GRID_CELL_KM = 5.0


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


@dataclass
class Partner:
    id: int
    lat: float
    lon: float
    available: bool = True


@dataclass
class Order:
    id: int
    lat: float
    lon: float
    assigned_partner_id: Optional[int] = None


def random_point_near(lat, lon, radius_km):
    deg_offset = radius_km / 111.0
    return (lat + random.uniform(-deg_offset, deg_offset),
            lon + random.uniform(-deg_offset, deg_offset))


def latlon_to_cell(lat, lon):
    km_per_deg_lat = 111.0
    km_per_deg_lon = 111.0 * math.cos(math.radians(lat))
    return (int((lon * km_per_deg_lon) // GRID_CELL_KM), int((lat * km_per_deg_lat) // GRID_CELL_KM))


def build_grid(partners):
    grid = {}
    for p in partners:
        cell = latlon_to_cell(p.lat, p.lon)
        grid.setdefault(cell, []).append(p)
    return grid


def neighbor_cells(cell):
    cx, cy = cell
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            yield (cx + dx, cy + dy)


def match_batch_gridded(orders, partners):
    grid = build_grid(partners)
    assigned_count = 0
    unassigned_count = 0
    total_distance = 0.0
    for order in orders:
        order_cell = latlon_to_cell(order.lat, order.lon)
        best_partner = None
        best_dist = float("inf")
        for cell in neighbor_cells(order_cell):
            for partner in grid.get(cell, []):
                if not partner.available:
                    continue
                dist = haversine_km(order.lat, order.lon, partner.lat, partner.lon)
                if dist < best_dist and dist <= MAX_MATCH_RADIUS_KM:
                    best_dist = dist
                    best_partner = partner
        if best_partner is not None:
            order.assigned_partner_id = best_partner.id
            best_partner.available = False
            assigned_count += 1
            total_distance += best_dist
        else:
            unassigned_count += 1
    avg_distance = (total_distance / assigned_count) if assigned_count > 0 else 0.0
    return {"total_orders": len(orders), "assigned_count": assigned_count,
            "unassigned_count": unassigned_count, "avg_match_distance_km": round(avg_distance, 3)}


class DispatchRequest(BaseModel):
    num_orders: int = 100
    num_partners: int = 50


@app.post("/dispatch_batch")
def dispatch_batch(req: DispatchRequest):
    orders: List[Order] = []
    for i in range(req.num_orders):
        lat, lon = random_point_near(CITY_LAT, CITY_LON, 12.0)
        orders.append(Order(id=i, lat=lat, lon=lon))

    partners: List[Partner] = []
    for i in range(req.num_partners):
        lat, lon = random_point_near(CITY_LAT, CITY_LON, 12.0)
        partners.append(Partner(id=i, lat=lat, lon=lon))

    start = time.perf_counter()
    stats = match_batch_gridded(orders, partners)
    elapsed_ms = (time.perf_counter() - start) * 1000
    stats["processing_time_ms"] = round(elapsed_ms, 2)
    return stats


# ============ ECO LEDGER ============
POINTS_PER_KM_SAVED = 10


@dataclass
class UserLedgerEntry:
    balance: int = 0
    total_km_saved: float = 0.0
    transaction_count: int = 0


_ledger_accounts: Dict[str, UserLedgerEntry] = {}
_ledger_lock = threading.Lock()


class EcoCreditRequest(BaseModel):
    user_id: str
    km_saved: float


@app.post("/credit_eco_points")
def credit_eco_points(req: EcoCreditRequest):
    with _ledger_lock:
        if req.user_id not in _ledger_accounts:
            _ledger_accounts[req.user_id] = UserLedgerEntry()
        account = _ledger_accounts[req.user_id]
        points = round(req.km_saved * POINTS_PER_KM_SAVED)
        account.balance += points
        account.total_km_saved += req.km_saved
        account.transaction_count += 1
        return {"user_id": req.user_id, "points_credited": points,
                "new_balance": account.balance, "total_transactions": account.transaction_count}


@app.get("/eco_balance/{user_id}")
def eco_balance(user_id: str):
    account = _ledger_accounts.get(user_id)
    if account is None:
        return {"user_id": user_id, "balance": 0, "total_km_saved": 0.0, "transaction_count": 0}
    return {"user_id": user_id, "balance": account.balance,
            "total_km_saved": round(account.total_km_saved, 2),
            "transaction_count": account.transaction_count}


@app.get("/health")
def health():
    return {"status": "ok"}






# ============ GREEN DELIVERY / CARBON-AWARE BATCHING ============
GREEN_GRID_CELL_KM = 3.0
EMISSION_FACTOR_G_PER_KM = 73.0


def green_latlon_to_cell(lat, lon):
    km_per_deg_lat = 111.0
    km_per_deg_lon = 111.0 * math.cos(math.radians(lat))
    return (int((lon * km_per_deg_lon) // GREEN_GRID_CELL_KM), int((lat * km_per_deg_lat) // GREEN_GRID_CELL_KM))


def cluster_orders_for_green(orders: List[Order]) -> Dict[Tuple[int, int], List[Order]]:
    clusters: Dict[Tuple[int, int], List[Order]] = {}
    for o in orders:
        cell = green_latlon_to_cell(o.lat, o.lon)
        clusters.setdefault(cell, []).append(o)
    return clusters


def nearest_neighbor_route_distance(start_lat, start_lon, orders_list):
    remaining = orders_list.copy()
    current_lat, current_lon = start_lat, start_lon
    total_distance = 0.0
    while remaining:
        nearest_idx = min(range(len(remaining)),
                           key=lambda i: haversine_km(current_lat, current_lon, remaining[i].lat, remaining[i].lon))
        nearest = remaining.pop(nearest_idx)
        total_distance += haversine_km(current_lat, current_lon, nearest.lat, nearest.lon)
        current_lat, current_lon = nearest.lat, nearest.lon
    return total_distance


def baseline_distance_one_partner_per_order(orders_list, partners_list):
    total = 0.0
    available = [p for p in partners_list if p.available]
    for order in orders_list:
        if not available:
            break
        nearest_idx = min(range(len(available)),
                           key=lambda i: haversine_km(order.lat, order.lon, available[i].lat, available[i].lon))
        nearest_partner = available.pop(nearest_idx)
        total += haversine_km(order.lat, order.lon, nearest_partner.lat, nearest_partner.lon)
    return total


def green_batched_distance(orders_list, partners_list):
    clusters = cluster_orders_for_green(orders_list)
    available = [p for p in partners_list if p.available]
    total_distance = 0.0
    for cluster_orders_list in clusters.values():
        if not available:
            break
        centroid_lat = sum(o.lat for o in cluster_orders_list) / len(cluster_orders_list)
        centroid_lon = sum(o.lon for o in cluster_orders_list) / len(cluster_orders_list)
        nearest_idx = min(range(len(available)),
                           key=lambda i: haversine_km(centroid_lat, centroid_lon, available[i].lat, available[i].lon))
        assigned_partner = available.pop(nearest_idx)
        total_distance += nearest_neighbor_route_distance(
            assigned_partner.lat, assigned_partner.lon, cluster_orders_list
        )
    return total_distance


class GreenDeliveryRequest(BaseModel):
    num_orders: int = 200
    num_partners: int = 100


@app.post("/green_delivery_analysis")
def green_delivery_analysis(req: GreenDeliveryRequest):
    orders_list: List[Order] = []
    for i in range(req.num_orders):
        lat, lon = random_point_near(CITY_LAT, CITY_LON, 10.0)
        orders_list.append(Order(id=i, lat=lat, lon=lon))

    partners_baseline: List[Partner] = []
    for i in range(req.num_partners):
        lat, lon = random_point_near(CITY_LAT, CITY_LON, 10.0)
        partners_baseline.append(Partner(id=i, lat=lat, lon=lon))
    partners_green = [Partner(id=p.id, lat=p.lat, lon=p.lon) for p in partners_baseline]

    baseline_km = baseline_distance_one_partner_per_order(orders_list, partners_baseline)
    green_km = green_batched_distance(orders_list, partners_green)

    distance_saved_km = max(0.0, baseline_km - green_km)
    carbon_saved_g = distance_saved_km * EMISSION_FACTOR_G_PER_KM

    return {
        "baseline_total_km": round(baseline_km, 2),
        "green_batched_total_km": round(green_km, 2),
        "distance_saved_km": round(distance_saved_km, 2),
        "carbon_saved_grams": round(carbon_saved_g, 2),
        "carbon_saved_kg": round(carbon_saved_g / 1000, 3),
    }

app.mount("/", StaticFiles(directory="static", html=True), name="static")

