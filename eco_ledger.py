import threading
import time
import random
from dataclasses import dataclass, field
from typing import Dict

# Eco-points awarded per km of fleet distance saved via batching
POINTS_PER_KM_SAVED = 10


@dataclass
class UserLedger:
    balance: int = 0
    total_km_saved: float = 0.0
    transaction_count: int = 0


class EcoLedger:
    def __init__(self):
        self._accounts: Dict[str, UserLedger] = {}
        self._lock = threading.Lock()
        self._race_condition_mode = False  # toggle to demonstrate the bug

    def _get_or_create(self, user_id: str) -> UserLedger:
        if user_id not in self._accounts:
            self._accounts[user_id] = UserLedger()
        return self._accounts[user_id]

    def credit_eco_points_unsafe(self, user_id: str, km_saved: float):
        """Deliberately NOT thread-safe -- used to demonstrate the race condition."""
        account = self._get_or_create(user_id)
        current_balance = account.balance
        points = round(km_saved * POINTS_PER_KM_SAVED)
        time.sleep(0.0001)  # simulate a tiny delay, widens the race window
        account.balance = current_balance + points
        account.total_km_saved += km_saved
        account.transaction_count += 1

    def credit_eco_points_safe(self, user_id: str, km_saved: float):
        """Thread-safe version using a lock."""
        with self._lock:
            account = self._get_or_create(user_id)
            points = round(km_saved * POINTS_PER_KM_SAVED)
            account.balance += points
            account.total_km_saved += km_saved
            account.transaction_count += 1

    def get_balance(self, user_id: str) -> int:
        account = self._accounts.get(user_id)
        return account.balance if account else 0


def run_concurrency_test(unsafe: bool, num_threads: int = 50, credits_per_thread: int = 20):
    ledger = EcoLedger()
    user_id = "test_user_1"
    km_saved_per_credit = 0.5  # each credit represents 0.5km saved

    def worker():
        for _ in range(credits_per_thread):
            if unsafe:
                ledger.credit_eco_points_unsafe(user_id, km_saved_per_credit)
            else:
                ledger.credit_eco_points_safe(user_id, km_saved_per_credit)

    threads = [threading.Thread(target=worker) for _ in range(num_threads)]

    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = (time.perf_counter() - start) * 1000

    expected_balance = num_threads * credits_per_thread * round(km_saved_per_credit * POINTS_PER_KM_SAVED)
    actual_balance = ledger.get_balance(user_id)
    lost_updates = expected_balance - actual_balance

    mode = "UNSAFE (no lock)" if unsafe else "SAFE (with lock)"
    print(f"\n--- {mode} ---")
    print(f"Threads: {num_threads}, credits/thread: {credits_per_thread}")
    print(f"Expected balance: {expected_balance}")
    print(f"Actual balance:   {actual_balance}")
    print(f"Lost updates (race condition damage): {lost_updates}")
    print(f"Time taken: {elapsed:.2f} ms")


if __name__ == "__main__":
    run_concurrency_test(unsafe=True)
    run_concurrency_test(unsafe=False)
