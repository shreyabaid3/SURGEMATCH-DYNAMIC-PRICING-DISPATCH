import math
import random
from dataclasses import dataclass, field
from typing import List, Optional

random.seed(42)

# Simulate partners/orders roughly within a city-sized area (~15km radius)
CITY_LAT, CITY_LON = 12.9716, 77.5946  # Bangalore-ish center, arbitrary
MAX_MATCH_RADIUS_KM = 5.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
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


def random_point_near(lat: float, lon: float, radius_km: float):
    # rough degree offset; fine for simulation purposes at city scale
    deg_offset = radius_km / 111.0
    return (
        lat + random.uniform(-deg_offset, deg_offset),
        lon + random.uniform(-deg_offset, deg_offset),
    )


def generate_partners(n: int) -> List[Partner]:
    partners = []
    for i in range(n):
        lat, lon = random_point_near(CITY_LAT, CITY_LON, 12.0)
        partners.append(Partner(id=i, lat=lat, lon=lon))
    return partners


def generate_orders(n: int) -> List[Order]:
    orders = []
    for i in range(n):
        lat, lon = random_point_near(CITY_LAT, CITY_LON, 12.0)
        orders.append(Order(id=i, lat=lat, lon=lon))
    return orders


def match_batch(orders: List[Order], partners: List[Partner]) -> dict:
    """
    Greedy batched assignment: for each order (processed in order),
    find the nearest available partner within MAX_MATCH_RADIUS_KM.
    Returns stats about the batch run.
    """
    assigned_count = 0
    unassigned_count = 0
    total_distance = 0.0

    available_partners = [p for p in partners if p.available]

    for order in orders:
        best_partner = None
        best_dist = float("inf")

        for partner in available_partners:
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

    return {
        "total_orders": len(orders),
        "assigned_count": assigned_count,
        "unassigned_count": unassigned_count,
        "avg_match_distance_km": round(avg_distance, 3),
    }
