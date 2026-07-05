import time
from dispatch import generate_orders, generate_partners, match_batch

def run_test(num_orders: int, num_partners: int):
    orders = generate_orders(num_orders)
    partners = generate_partners(num_partners)

    start = time.perf_counter()
    stats = match_batch(orders, partners)
    elapsed = time.perf_counter() - start

    print(f"\n--- Test: {num_orders} orders, {num_partners} partners ---")
    print(f"Assigned: {stats['assigned_count']}")
    print(f"Unassigned: {stats['unassigned_count']}")
    print(f"Avg match distance: {stats['avg_match_distance_km']} km")
    print(f"Batch processing time: {elapsed*1000:.2f} ms")
    return elapsed


if __name__ == "__main__":
    # scale up progressively so you have real numbers at each scale
    run_test(num_orders=100, num_partners=50)
    run_test(num_orders=1000, num_partners=400)
    run_test(num_orders=5000, num_partners=2000)
