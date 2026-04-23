"""
==========================================================================
SYNTHETIC DATA GENERATOR — Order Fulfillment Operations
==========================================================================

This script creates a realistic synthetic dataset that simulates
an order fulfillment pipeline at a mid-size company.

The pipeline has 7 process steps:
    1. Order Received      → Sales team logs the order
    2. Order Validation    → Operations verifies details & payment
    3. Inventory Check     → Warehouse checks stock availability
    4. Picking & Packing   → Warehouse staff picks and packs items
    5. Quality Inspection  → QA team inspects the packed order
    6. Shipping Prep       → Logistics prepares shipping labels/docs
    7. Dispatch & Delivery → Order is shipped and delivered

INTENTIONAL BOTTLENECKS (to make the analysis interesting):
    - Inventory Check: Long wait times (simulates stock lookup delays)
    - Picking & Packing: High cycle times + errors (simulates manual labor issues)
    - Quality Inspection: High rework rates (simulates strict QA catching errors)

The data covers 6 months of operations (~2,000 orders).
Output: data/operations_data.csv
"""

# ============================================================
# IMPORTS
# ============================================================

import random           # For generating random numbers
import pandas as pd     # For creating and saving the dataset
import numpy as np      # For statistical distributions (normal, poisson)
from datetime import datetime, timedelta  # For generating realistic dates/times


# ============================================================
# CONFIGURATION — Define the process steps and their properties
# ============================================================

# Each process step has:
#   - name: What the step is called
#   - department: Which team handles it
#   - avg_cycle: Average time to complete (in minutes)
#   - cycle_std: How much the cycle time varies (standard deviation)
#   - avg_wait: Average wait time before this step starts (in minutes)
#   - wait_std: How much the wait time varies
#   - error_rate: Probability of an error occurring (0.0 to 1.0)
#   - rework_rate: Probability that an error requires rework

PROCESS_STEPS = [
    {
        "name": "Order Received",
        "department": "Sales",
        "avg_cycle": 15,        # 15 minutes to log an order
        "cycle_std": 5,
        "avg_wait": 0,          # No wait — this is the first step
        "wait_std": 0,
        "error_rate": 0.02,     # 2% error rate (typos, wrong items)
        "rework_rate": 0.01,
    },
    {
        "name": "Order Validation",
        "department": "Operations",
        "avg_cycle": 20,        # 20 minutes to verify order details
        "cycle_std": 8,
        "avg_wait": 10,         # 10 minute wait on average
        "wait_std": 5,
        "error_rate": 0.05,     # 5% error rate (payment issues, wrong address)
        "rework_rate": 0.03,
    },
    {
        "name": "Inventory Check",       # <<< BOTTLENECK — long wait times
        "department": "Warehouse",
        "avg_cycle": 25,
        "cycle_std": 10,
        "avg_wait": 45,         # 45 minute average wait! (bottleneck)
        "wait_std": 20,
        "error_rate": 0.08,     # 8% error rate (stock discrepancies)
        "rework_rate": 0.05,
    },
    {
        "name": "Picking & Packing",     # <<< BOTTLENECK — slow + error-prone
        "department": "Warehouse",
        "avg_cycle": 55,        # 55 minutes average (slow manual process)
        "cycle_std": 20,
        "avg_wait": 30,         # 30 minute wait for picker availability
        "wait_std": 15,
        "error_rate": 0.12,     # 12% error rate! (wrong items, damage)
        "rework_rate": 0.08,
    },
    {
        "name": "Quality Inspection",    # <<< BOTTLENECK — high rework
        "department": "Quality",
        "avg_cycle": 20,
        "cycle_std": 8,
        "avg_wait": 25,         # 25 minute wait for QA staff
        "wait_std": 10,
        "error_rate": 0.15,     # 15% — QA catches errors from previous steps
        "rework_rate": 0.10,    # 10% rework rate (sends items back)
    },
    {
        "name": "Shipping Preparation",
        "department": "Logistics",
        "avg_cycle": 15,
        "cycle_std": 5,
        "avg_wait": 10,
        "wait_std": 5,
        "error_rate": 0.03,     # 3% (wrong label, missing docs)
        "rework_rate": 0.02,
    },
    {
        "name": "Dispatch & Delivery",
        "department": "Logistics",
        "avg_cycle": 180,       # 3 hours average for delivery
        "cycle_std": 60,
        "avg_wait": 20,         # 20 minute wait for truck/courier
        "wait_std": 10,
        "error_rate": 0.04,     # 4% (delayed, wrong address)
        "rework_rate": 0.02,
    },
]

# Employee IDs for each department (simulates real workforce)
EMPLOYEES = {
    "Sales": ["EMP_S01", "EMP_S02", "EMP_S03", "EMP_S04"],
    "Operations": ["EMP_O01", "EMP_O02", "EMP_O03"],
    "Warehouse": ["EMP_W01", "EMP_W02", "EMP_W03", "EMP_W04", "EMP_W05", "EMP_W06"],
    "Quality": ["EMP_Q01", "EMP_Q02"],          # Only 2 QA staff — contributes to bottleneck
    "Logistics": ["EMP_L01", "EMP_L02", "EMP_L03", "EMP_L04"],
}

# Order priority levels and their probabilities
PRIORITIES = ["Standard", "Express", "Rush"]
PRIORITY_WEIGHTS = [0.60, 0.30, 0.10]   # 60% standard, 30% express, 10% rush

# Priority affects speed — multiplier for cycle/wait times
# Rush orders get processed faster (0.6x), standard orders are normal (1.0x)
PRIORITY_SPEED = {
    "Standard": 1.0,
    "Express": 0.8,
    "Rush": 0.6,
}


# ============================================================
# DATA GENERATION FUNCTION
# ============================================================

def generate_operations_data(num_orders: int = 2000, seed: int = 42) -> pd.DataFrame:
    """
    Generates a realistic synthetic dataset of order fulfillment operations.

    Args:
        num_orders: How many orders to simulate (default 2000).
        seed: Random seed for reproducibility — same seed = same data every time.

    Returns:
        A pandas DataFrame with one row per process step per order.
        For 2000 orders x 7 steps = 14,000 rows.
    """

    # Set random seeds so the data is the same every time you run this
    random.seed(seed)
    np.random.seed(seed)

    # This list will hold all the rows of our dataset
    all_records = []

    # Generate orders spread across 6 months (Jan 2025 to Jun 2025)
    start_date = datetime(2025, 1, 1)
    end_date = datetime(2025, 6, 30)
    total_days = (end_date - start_date).days   # ~180 days

    for order_num in range(1, num_orders + 1):

        # --- Generate order-level properties ---

        # Create an order ID like "ORD-0001"
        order_id = f"ORD-{order_num:04d}"

        # Pick a random date within our 6-month range
        random_day = random.randint(0, total_days)
        order_date = start_date + timedelta(days=random_day)

        # Add a random time of day (business hours: 7am to 6pm)
        order_hour = random.randint(7, 17)
        order_minute = random.randint(0, 59)
        current_time = order_date.replace(hour=order_hour, minute=order_minute)

        # Pick order priority (Standard / Express / Rush)
        priority = random.choices(PRIORITIES, weights=PRIORITY_WEIGHTS, k=1)[0]
        speed_multiplier = PRIORITY_SPEED[priority]

        # Generate a random order value ($50 to $5000)
        order_value = round(random.uniform(50, 5000), 2)

        # Determine number of items (1 to 20, higher value = more items likely)
        num_items = max(1, int(np.random.poisson(lam=3 + order_value / 1000)))
        num_items = min(num_items, 20)  # Cap at 20 items

        # Add a "month effect" — busier months have slightly worse performance
        # Months 3-5 (March-May) are peak season
        month = order_date.month
        if month in [3, 4, 5]:
            seasonal_factor = 1.3   # 30% slower during peak season
        elif month in [1, 6]:
            seasonal_factor = 0.9   # 10% faster during slow months
        else:
            seasonal_factor = 1.0   # Normal

        # --- Generate data for each process step ---

        for step_config in PROCESS_STEPS:

            # Calculate wait time for this step
            # Uses a normal distribution centered on the average wait time
            avg_wait = step_config["avg_wait"] * speed_multiplier * seasonal_factor
            wait_time = max(0, np.random.normal(avg_wait, step_config["wait_std"]))
            wait_time = round(wait_time, 1)

            # Calculate cycle time (how long the step actually takes)
            avg_cycle = step_config["avg_cycle"] * speed_multiplier * seasonal_factor
            # More items = longer cycle time for warehouse steps
            if step_config["department"] == "Warehouse":
                avg_cycle *= (1 + num_items * 0.05)  # 5% longer per item
            cycle_time = max(5, np.random.normal(avg_cycle, step_config["cycle_std"]))
            cycle_time = round(cycle_time, 1)

            # Calculate start and end times
            step_start = current_time + timedelta(minutes=wait_time)
            step_end = step_start + timedelta(minutes=cycle_time)

            # Determine if errors occurred (random chance based on error_rate)
            error_occurred = random.random() < step_config["error_rate"]
            error_count = 1 if error_occurred else 0

            # Determine if rework was needed
            rework_occurred = random.random() < step_config["rework_rate"]
            rework_count = 1 if rework_occurred else 0

            # If rework happened, add extra time
            if rework_count > 0:
                rework_time = round(cycle_time * 0.5, 1)  # Rework takes 50% of original cycle
                cycle_time += rework_time
                step_end += timedelta(minutes=rework_time)

            # Pick a random employee from the department
            employee = random.choice(EMPLOYEES[step_config["department"]])

            # Total time = wait + cycle (this is the end-to-end time for this step)
            total_time = round(wait_time + cycle_time, 1)

            # --- Build the record (one row in our dataset) ---
            record = {
                "order_id": order_id,
                "order_date": order_date.strftime("%Y-%m-%d"),
                "process_step": step_config["name"],
                "step_number": PROCESS_STEPS.index(step_config) + 1,
                "department": step_config["department"],
                "employee_id": employee,
                "priority": priority,
                "num_items": num_items,
                "order_value": order_value,
                "wait_time_min": wait_time,
                "cycle_time_min": cycle_time,
                "total_time_min": total_time,
                "start_time": step_start.strftime("%Y-%m-%d %H:%M"),
                "end_time": step_end.strftime("%Y-%m-%d %H:%M"),
                "error_count": error_count,
                "rework_count": rework_count,
                "month": month,
                "day_of_week": order_date.strftime("%A"),
            }

            all_records.append(record)

            # Move current_time forward so the next step starts after this one ends
            current_time = step_end

    # Convert list of records to a pandas DataFrame
    df = pd.DataFrame(all_records)

    return df


# ============================================================
# MAIN — Run this script to generate the dataset
# ============================================================

if __name__ == "__main__":
    print("Generating synthetic operations data...")
    print("  - 2,000 orders x 7 process steps = 14,000 records")
    print("  - Date range: January 2025 to June 2025")
    print("  - Intentional bottlenecks in: Inventory Check, Picking & Packing, Quality Inspection")
    print()

    # Generate the data
    df = generate_operations_data(num_orders=2000)

    # Save to CSV file
    output_path = "data/operations_data.csv"
    df.to_csv(output_path, index=False)

    # Print a summary
    print(f"Dataset saved to: {output_path}")
    print(f"Total records: {len(df):,}")
    print(f"Columns: {list(df.columns)}")
    print()

    # Show a quick preview
    print("Preview (first 5 rows):")
    print(df.head().to_string(index=False))
    print()

    # Show basic stats per process step
    print("Average times per process step:")
    summary = df.groupby("process_step").agg({
        "cycle_time_min": "mean",
        "wait_time_min": "mean",
        "error_count": "mean",
    }).round(1)
    print(summary.to_string())
