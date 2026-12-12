import os
import csv
import pandas as pd

#output_dir = "/home/guochu/gem5/output/task_mapping/Tables/vips/"

def parse_performance_stats(file_path, num_cores):
    """
    Parses gem5 statistics file to extract network and cache performance metrics.
    Returns a dictionary of extracted values for the current iteration.
    """

    # Initialize dictionaries/counters
    sums = {
        "packets_received": 0.0,
        "flits_received": 0.0,
        "cache_level_messages": 0,
        "average_packet_delay": 0.0,  # We'll sum up vnet_0, vnet_1, vnet_2 total delay
        "total_NoCWriteHitDuration": 0.0,
        "total_NoCReadMissDuration": 0.0,
        "vnet_0_total_delay": 0.0,
        "vnet_1_total_delay": 0.0,
        "vnet_2_total_delay": 0.0
    }

    latencies = {
        "average_packet_queueing_latency": 0.0,
        "average_packet_network_latency": 0.0,
        "average_packet_latency": 0.0,
        "average_flit_queueing_latency": 0.0,
        "average_flit_network_latency": 0.0,
        "average_flit_latency": 0.0,
        "average_hops": 0.0,
        "average_link_utilization": 0.0
    }

    dump_count = 0
    total_writehit_counter = 0
    total_readmiss_counter = 0
    writehit_counters = {}
    readmiss_counters = {}

    # We'll store some placeholders for the vnet means, so we can compute total
    vnet_0_delay = 0.0
    vnet_1_delay = 0.0
    vnet_2_delay = 0.0

    with open(file_path, 'r') as f:
        for line in f:
            if "Begin Simulation Statistics" in line:
                dump_count += 1

            # Basic network stats
            if "system.ruby.network.packets_received::total" in line:
                sums["packets_received"] += float(line.split()[1])
            elif "system.ruby.network.flits_received::total" in line:
                sums["flits_received"] += float(line.split()[1])
            elif "L1Dcache.total_cache_level_messages" in line:
                sums["cache_level_messages"] += int(line.split()[1])

            # VNET delays
            elif "system.ruby.delayVCHist.vnet_0::mean" in line:
                vnet_0_delay = float(line.split()[1])
            elif "system.ruby.delayVCHist.vnet_0::total" in line:
                vnet_0_samples = int(line.split()[1])
                sums["vnet_0_total_delay"] = vnet_0_delay * vnet_0_samples

            elif "system.ruby.delayVCHist.vnet_1::mean" in line:
                vnet_1_delay = float(line.split()[1])
            elif "system.ruby.delayVCHist.vnet_1::total" in line:
                vnet_1_samples = int(line.split()[1])
                sums["vnet_1_total_delay"] = vnet_1_delay * vnet_1_samples

            elif "system.ruby.delayVCHist.vnet_2::mean" in line:
                vnet_2_delay = float(line.split()[1])
            elif "system.ruby.delayVCHist.vnet_2::total" in line:
                vnet_2_samples = int(line.split()[1])
                sums["vnet_2_total_delay"] = vnet_2_delay * vnet_2_samples

            # Latency stats
            elif "system.ruby.network.average_packet_queueing_latency" in line:
                latencies["average_packet_queueing_latency"] += float(line.split()[1])
            elif "system.ruby.network.average_packet_network_latency" in line:
                latencies["average_packet_network_latency"] += float(line.split()[1])
            elif "system.ruby.network.average_packet_latency" in line:
                latencies["average_packet_latency"] += float(line.split()[1])
            elif "system.ruby.network.average_flit_queueing_latency" in line:
                latencies["average_flit_queueing_latency"] += float(line.split()[1])
            elif "system.ruby.network.average_flit_network_latency" in line:
                latencies["average_flit_network_latency"] += float(line.split()[1])
            elif "system.ruby.network.average_flit_latency" in line:
                latencies["average_flit_latency"] += float(line.split()[1])
            elif "system.ruby.network.average_hops" in line:
                latencies["average_hops"] += float(line.split()[1])
            elif "system.ruby.network.avg_link_utilization" in line:
                latencies["average_link_utilization"] += float(line.split()[1])

            # NoC Write Hit / Read Miss
            for i in range(num_cores):
                if f"system.ruby.l1_cntrl{i}" in line:
                    if "L1Dcache.NoCwriteHitCounter" in line:
                        writehit_counters[i] = int(line.split()[1])
                    elif "L1Dcache.NoCreadMissCounter" in line:
                        readmiss_counters[i] = int(line.split()[1])
                    elif "L1Dcache.totalNoCWriteHitDuration" in line:
                        duration = float(line.split()[1])
                        if duration > 0 and i in writehit_counters:
                            sums["total_NoCWriteHitDuration"] += duration
                            total_writehit_counter += writehit_counters[i]
                    elif "L1Dcache.totalNoCReadMissDuration" in line:
                        duration = float(line.split()[1])
                        if duration > 0 and i in readmiss_counters:
                            sums["total_NoCReadMissDuration"] += duration
                            total_readmiss_counter += readmiss_counters[i]

    # Summation of packet delays across vnets
    sums["average_packet_delay"] = sums["vnet_0_total_delay"] + sums["vnet_1_total_delay"] + sums["vnet_2_total_delay"]

    # If we have multiple dumps, average out the latencies
    if dump_count > 0:
        for k in latencies:
            latencies[k] = latencies[k] / dump_count

    # Build the final dictionary
    averages = {
        "average_packet_delay": sums["average_packet_delay"],
        "average_packet_network_latency": latencies["average_packet_network_latency"],
        "average_packet_latency": latencies["average_packet_latency"],
        "average_packet_queueing_latency": latencies["average_packet_queueing_latency"],
        "average_flit_network_latency": latencies["average_flit_network_latency"],
        "average_flit_latency": latencies["average_flit_latency"],
        "average_flit_queueing_latency": latencies["average_flit_queueing_latency"],
        "average_hops": latencies["average_hops"],
        "average_link_utilization": latencies["average_link_utilization"],
        "packets_received": sums["packets_received"],
        "flits_received": sums["flits_received"],
        "total_cache_level_messages": sums["cache_level_messages"],
        "total_average_write_hit_time": (
            round(sums["total_NoCWriteHitDuration"] / total_writehit_counter, 2)
            if total_writehit_counter > 0 else 0
        ),
        "total_average_readmiss_time": (
            round(sums["total_NoCReadMissDuration"] / total_readmiss_counter, 2)
            if total_readmiss_counter > 0 else 0
        )
    }

    return averages
    
def save_performance_to_csv(iteration, averages, output_dir):
    """
    Saves the extracted performance stats for each iteration to a CSV file.
    If an entry for the same iteration exists, it will be replaced.
    """

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "performance_iteration_stats.csv")

    fieldnames = [
        "iteration",
        "average_packet_delay",
        "average_packet_network_latency",
        "average_packet_latency",
        "average_packet_queueing_latency",
        "average_flit_network_latency",
        "average_flit_latency",
        "average_flit_queueing_latency",
        "average_hops",
        "average_link_utilization",
        "packets_received",
        "flits_received",
        "total_cache_level_messages",
        "total_average_write_hit_time",
        "total_average_readmiss_time"
    ]

    # Create the row data
    row_data = {"iteration": iteration}
    for key in fieldnames:
        if key == "iteration":
            continue
        row_data[key] = averages.get(key, 0)

    # If the file exists, load and filter out any existing entry for this iteration
    if os.path.isfile(output_path):
        df = pd.read_csv(output_path)
        df = df[df["iteration"] != iteration]  # Remove duplicate if exists
        df = pd.concat([df, pd.DataFrame([row_data])], ignore_index=True)
    else:
        # Create a new DataFrame with just the current row
        df = pd.DataFrame([row_data])

    # Save the updated DataFrame
    df = df.sort_values(by="iteration")
    df.to_csv(output_path, index=False)

'''
def save_performance_to_csv(iteration, averages, output_dir):
    """
    Saves the extracted performance stats for each iteration to a CSV file.
    Ensures the correct directory structure exists. The first row in the CSV
    is the metric names (headers). Each subsequent row is the data for one iteration.
    """

    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "performance_iteration_stats.csv")

    # We define the order of columns we want in the CSV
    fieldnames = [
        "iteration",
        "average_packet_delay",
        "average_packet_network_latency",
        "average_packet_latency",
        "average_packet_queueing_latency",
        "average_flit_network_latency",
        "average_flit_latency",
        "average_flit_queueing_latency",
        "average_hops",
        "average_link_utilization",
        "packets_received",
        "flits_received",
        "total_cache_level_messages",
        "total_average_write_hit_time",
        "total_average_readmiss_time"
    ]

    # Check if file exists to decide whether we write the header
    file_exists = os.path.isfile(output_path)

    # Insert the iteration number into the dictionary
    row_data = {"iteration": iteration}
    for key in fieldnames:
        if key == "iteration":
            continue
        # Fill from 'averages' if present, else 0
        row_data[key] = averages.get(key, 0)

    with open(output_path, "a", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        # If this is a new file, write the header first
        if not file_exists:
            writer.writeheader()

        # Write the row for this iteration
        writer.writerow(row_data)







    #print(f"? Performance stats saved for iteration {iteration} in {output_path}")
'''