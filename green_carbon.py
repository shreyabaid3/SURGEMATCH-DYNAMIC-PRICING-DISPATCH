import math
import random
from dataclasses import dataclass
from typing import List, Dict, Tuple

random.seed(7)

CITY_LAT, CITY_LON = 12.9716, 77.5946
GRID_CELL_KM = 3.0  # smaller cells = tighter clustering for batching
# Emission factor: ~73g CO2/km is a commonly cited average for a
# petrol two-wheeler used in last-mile delivery (varies by vehicle/fuel type).
EMISSION_FACTOR_G_PER_KM = 73.0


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


def random_point_near(lat, lon, radius_km):
    deg_offset = radius_km / 111.0
    return (lat + random.uniform(-deg_offset, deg_offset),
            lon + random.uniform(-deg_offset, deg_offset))


def generate_orders(n: int) -> List[Order]:
    return [Order(id=i, lat=lat, lon=lon)
            for i, (lat, lon) in enumerate(random_point_near(CITY_LAT, CITY_LON, 10.0) for _ in range(n))]


def generate_partners(n: int) -> List[Partner]:
    return [Partner(id=i, lat=lat, lon=lon)
            for i, (lat, lon) in enumerate(random_point_near(CITY_LAT, CITY_LON, 10.0) for _ in range(n))]


def latlon_to_cell(lat, lon):
    km_per_deg_lat = 111.0
    km_per_deg_lon = 111.0 * math.cos(math.radians(lat))
    return (int((lon * km_per_deg_lon) // GRID_CELL_KM), int((lat * km_per_deg_lat) // GRID_CELL_KM))


def cluster_orders(orders: List[Order]) -> Dict[Tuple[int, int], List[Order]]:
    """Group orders into spatial clusters -- these become candidate delivery batches."""
    clusters: Dict[Tuple[int, int], List[Order]] = {}
    for o in orders:
        cell = latlon_to_cell(o.lat, o.lon)
        clusters.setdefault(cell, []).append(o)
    return clusters


def nearest_neighbor_route_distance(start_lat, start_lon, orders: List[Order]) -> float:
    """Greedy nearest-neighbor route visiting all orders once, starting from partner's location."""
    remaining = orders.copy()
    current_lat, current_lon = start_lat, start_lon
    total_distance = 0.0
    while remaining:
        nearest_idx = min(range(len(remaining)),
                           key=lambda i: haversine_km(current_lat, current_lon, remaining[i].lat, remaining[i].lon))
        nearest = remaining.pop(nearest_idx)
        total_distance += haversine_km(current_lat, current_lon, nearest.lat, nearest.lon)
        current_lat, current_lon = nearest.lat, nearest.lon
    return total_distance


def baseline_distance_one_partner_per_order(orders: List[Order], partners: List[Partner]) -> float:
    """Standard (non-green) mode: every order gets its own nearest available partner."""
    total = 0.0
    available = [p for p in partners if p.available]
    for order in orders:
        if not available:
            break
        nearest_idx = min(range(len(available)),
                           key=lambda i: haversine_km(order.lat, order.lon, available[i].lat, available[i].lon))
        nearest_partner = available.pop(nearest_idx)
        total += haversine_km(order.lat, order.lon, nearest_partner.lat, nearest_partner.lon)
    return total


def green_batched_distance(orders: List[Order], partners: List[Partner]) -> float:
    """
    Green mode: cluster nearby orders, assign ONE partner per cluster,
    that partner does a multi-stop route instead of separate partners per order.
    """
    clusters = cluster_orders(orders)
    available = [p for p in partners if p.available]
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


def run_green_delivery_analysis(num_orders: int, num_partners: int) -> dict:
    orders = generate_orders(num_orders)
    partners_baseline = generate_partners(num_partners)
    partners_green = [Partner(id=p.id, lat=p.lat, lon=p.lon) for p in partners_baseline]

    baseline_km = baseline_distance_one_partner_per_order(orders, partners_baseline)
    green_km = green_batched_distance(orders, partners_green)

    distance_saved_km = max(0.0, baseline_km - green_km)
    carbon_saved_g = distance_saved_km * EMISSION_FACTOR_G_PER_KM

    return {
        "num_orders": num_orders,
        "num_partners": num_partners,
        "baseline_total_km": round(baseline_km, 2),
        "green_batched_total_km": round(green_km, 2),
        "distance_saved_km": round(distance_saved_km, 2),
        "carbon_saved_grams": round(carbon_saved_g, 2),
        "carbon_saved_kg": round(carbon_saved_g / 1000, 3),
    }


if __name__ == "__main__":
    for n_orders, n_partners in [(200, 100), (1000, 400), (3000, 1200)]:
        result = run_green_delivery_analysis(n_orders, n_partners)
        print(f"\n=== {n_orders} orders, {n_partners} partners ===")
        for k, v in result.items():
            print(f"  {k}: {v}")
