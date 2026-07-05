import time
import copy
from dispatch import generate_orders, generate_partners, match_batch
from dispatch_gridded import match_batch_gridded

def run_comparison(num_orders: int, num_partners: int):
    orders_base = generate_orders(num_orders)
    partners_base = generate_partners(num_partners)

    orders1 = copy.deepcopy(orders_base)
    partners1 = copy.deepcopy(partners_base)
    start = time.perf_counter()
    stats1 = match_batch(orders1, partners1)
    time1 = (time.perf_counter() - start) * 1000

    orders2 = copy.deepcopy(orders_base)
    partners2 = copy.deepcopy(partners_base)
    start = time.perf_counter()
    stats2 = match_batch_gridded(orders2, partners2)
    time2 = (time.perf_counter() - start) * 1000

    speedup = time1 / time2 if time2 > 0 else float("inf")

    print(f"\n=== {num_orders} orders, {num_partners} partners ===")
    print(f"Naive:   {time1:.2f} ms | assigned={stats1['assigned_count']} | avg_dist={stats1['avg_match_distance_km']}km")
    print(f"Gridded: {time2:.2f} ms | assigned={stats2['assigned_count']} | avg_dist={stats2['avg_match_distance_km']}km")
    print(f"Speedup: {speedup:.2f}x")


if __name__ == "__main__":
    run_comparison(100, 50)
    run_comparison(1000, 400)
    run_comparison(5000, 2000)
