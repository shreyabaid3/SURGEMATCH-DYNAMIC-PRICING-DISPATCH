import math
import random
import time
from dataclasses import dataclass
from typing import List, Optional, Dict, Tuple

random.seed(42)

CITY_LAT, CITY_LON = 12.9716, 77.5946
MAX_MATCH_RADIUS_KM = 5.0
GRID_CELL_KM = 5.0  # cell size matches match radius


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
    deg_offset = radius_km / 111.0
    return (
        lat + random.uniform(-deg_offset, deg_offset),
        lon + random.uniform(-deg_offset, deg_offset),
    )


def generate_partners(n: int) -> List[Partner]:
    return [Partner(id=i, *random_point_near(CITY_LAT, CITY_LON, 12.0)) for i in range(n)]


def generate_orders(n: int) -> List[Order]:
    return [Order(id=i, *random_point_near(CITY_LAT, CITY_LON, 12.0)) for i in range(n)]


def latlon_to_cell(lat: float, lon: float) -> Tuple[int, int]:
    # rough degree-per-km conversion, fine at city scale
    km_per_deg_lat = 111.0
    km_per_deg_lon = 111.0 * math.cos(math.radians(lat))
    cell_x = int((lon * km_per_deg_lon) // GRID_CELL_KM)
    cell_y = int((lat * km_per_deg_lat) // GRID_CELL_KM)
    return (cell_x, cell_y)


def build_grid(partners: List[Partner]) -> Dict[Tuple[int, int], List[Partner]]:
    grid: Dict[Tuple[int, int], List[Partner]] = {}
    for p in partners:
        cell = latlon_to_cell(p.lat, p.lon)
        grid.setdefault(cell, []).append(p)
    return grid


def neighbor_cells(cell: Tuple[int, int]):
    cx, cy = cell
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            yield (cx + dx, cy + dy)


def match_batch_gridded(orders: List[Order], partners: List[Partner]) -> dict:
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
    return {
        "total_orders": len(orders),
        "assigned_count": assigned_count,
        "unassigned_count": unassigned_count,
        "avg_match_distance_km": round(avg_distance, 3),
    }
