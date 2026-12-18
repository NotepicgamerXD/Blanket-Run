"""Deliveries module - pickup, transit, delivery, partial delivery, failure and discrepancy events.

Pickup changes reserved stock to in-transit.
Delivery must not subtract the same stock a second time.
"""
