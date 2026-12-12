##this file is to collect the coherence behaviour stats

import re
import torch
import os

#def parse_stats(file_path, num_cores):
def parse_stats(file_path, num_cores, output_file="/data/guochu/gem5/3paper/4c/vips/synthetic/{2,3,1,0}_metrics.txt"):
    dump_count = 0  # Count the number of dumps

    # Initialize dictionaries to store summed values
    write_miss_duration, read_miss_duration, write_hit_duration = {}, {}, {}
    busy_cycles, total_cycles, clock_speed = {}, {}, 0.0
    computation_time, execution_time = {}, {}  # Initialize computation and execution time
    num_l1_l1_messages = {}
    average_hop_count = 0.0
    valid_dumps = {}
    l1_demand_hits, l1_demand_accesses = {}, {}  # New dictionaries for L1 hit ratio

    cores = []  # Store core IDs

    # Initialize all core stats
    for core in range(num_cores):
        write_miss_duration[core] = 0.0
        read_miss_duration[core] = 0.0
        write_hit_duration[core] = 0.0
        busy_cycles[core] = 0
        total_cycles[core] = 0
        computation_time[core] = 0.0
        execution_time[core] = 0.0
        num_l1_l1_messages[core] = 0
        l1_demand_hits[core] = 0  # Initialize L1 demand hits
        l1_demand_accesses[core] = 0  # Initialize L1 demand accesses
        valid_dumps[core] = 0  # Track valid dumps per core
        cores.append(core)  # Store core ID

    with open(file_path, "r") as f:
        for line in f:
            # Count simulation dumps
            if "---------- Begin Simulation Statistics ----------" in line:
                dump_count += 1

            # Regular expressions to match per-core statistics
            write_miss_match = re.match(r"system\.ruby\.l1_cntrl(\d+)\.L1Dcache\.totalWriteMissDuration\s+(-?[\d\.]+)", line)
            read_miss_match = re.match(r"system\.ruby\.l1_cntrl(\d+)\.L1Dcache\.totalReadMissDuration\s+(-?[\d\.]+)", line)
            write_hit_match = re.match(r"system\.ruby\.l1_cntrl(\d+)\.L1Dcache\.totalWriteHitDuration\s+(-?[\d\.]+)", line)
            busy_cycles_match = re.match(r"system\.cpu(\d+)\.exec_context\.thread_0\.numBusyCycles\s+(\d+)", line)
            total_cycles_match = re.match(r"system\.cpu(\d+)\.numCycles\s+(\d+)", line)
            clock_match = re.match(r"system\.clk_domain\.clock\s+([\d\.]+)", line)
            l1_l1_msg_match = re.match(r"system\.ruby\.l1_cntrl(\d+)\.L1Dcache\.num_l1_l1_messages\s+(\d+)", line)
            hop_count_match = re.match(r"system\.ruby\.network\.average_hops\s+([\d\.]+)", line)
            l1_hits_match = re.match(r"system\.ruby\.l1_cntrl(\d+)\.L1Dcache\.m_demand_hits\s+(\d+)", line)
            l1_accesses_match = re.match(r"system\.ruby\.l1_cntrl(\d+)\.L1Dcache\.m_demand_accesses\s+(\d+)", line)

            # Update values for each core
            if write_miss_match:
                core_id, value = int(write_miss_match.group(1)), float(write_miss_match.group(2))
                if value >= 0:
                    write_miss_duration[core_id] += value
                    valid_dumps[core_id] += 1

            elif read_miss_match:
                core_id, value = int(read_miss_match.group(1)), float(read_miss_match.group(2))
                if value >= 0:
                    read_miss_duration[core_id] += value
                    valid_dumps[core_id] += 1

            elif write_hit_match:
                core_id, value = int(write_hit_match.group(1)), float(write_hit_match.group(2))
                if value >= 0:
                    write_hit_duration[core_id] += value
                    valid_dumps[core_id] += 1

            elif busy_cycles_match:
                core_id, value = int(busy_cycles_match.group(1)), int(busy_cycles_match.group(2))
                busy_cycles[core_id] += value

            elif total_cycles_match:
                core_id, value = int(total_cycles_match.group(1)), int(total_cycles_match.group(2))
                total_cycles[core_id] += value

            elif clock_match:
                clock_speed = float(clock_match.group(1))  # Store system clock speed

            elif l1_l1_msg_match:
                core_id, value = int(l1_l1_msg_match.group(1)), int(l1_l1_msg_match.group(2))
                num_l1_l1_messages[core_id] += value

            elif hop_count_match:
                average_hop_count = float(hop_count_match.group(1))

            elif l1_hits_match:
                core_id, value = int(l1_hits_match.group(1)), int(l1_hits_match.group(2))
                l1_demand_hits[core_id] += value

            elif l1_accesses_match:
                core_id, value = int(l1_accesses_match.group(1)), int(l1_accesses_match.group(2))
                l1_demand_accesses[core_id] += value

    # Compute per-core averages and computation time
    with open(output_file, "w") as f_out:
        f_out.write("Core_ID Coherence_Time Computation_Time Execution_Time Coherence_Ratio L1-L1_Messages Avg_Hop_Count L1_Hit_Ratio\n")

        for core in range(num_cores):
            valid_dump_count = max(valid_dumps[core], 1)  # Prevent division by zero

            avg_write_miss_duration = write_miss_duration[core] / valid_dump_count
            avg_read_miss_duration = read_miss_duration[core] / valid_dump_count
            avg_write_hit_duration = write_hit_duration[core] / valid_dump_count

            # Compute Computation Time = busy_cycles * clock_speed
            computation_time[core] = busy_cycles[core] * clock_speed
            execution_time[core] = total_cycles[core] * clock_speed

            # Compute coherence time (sum of latencies)
            coherence_time = avg_write_hit_duration + avg_write_miss_duration + avg_read_miss_duration

            # Compute coherence ratio
            coherence_ratio = coherence_time / (execution_time[core]- computation_time[core]) if (execution_time[core] -computation_time[core]) > 0 else 0.0

            # Compute L1 hit ratio
            total_accesses = l1_demand_accesses[core]
            l1_hit_ratio = (l1_demand_hits[core] / total_accesses) if total_accesses > 0 else 0.0

            # Write data to the output file
            f_out.write(f"{core} {coherence_time:.4f} {computation_time[core]:.2f} {execution_time[core]:.2f} {coherence_ratio:.4f} {num_l1_l1_messages[core]} {average_hop_count:.4f} {l1_hit_ratio:.4f}\n")

            # Debug print to check values
            #print(f"Core {core}: Coherence Time={coherence_time:.4f}, Computation Time={computation_time[core]:.2f}, Coherence Ratio={coherence_ratio:.4f}, L1 Hit Ratio={l1_hit_ratio:.4f}")

    #print(f"Metrics successfully written to {output_file}")

    return cores, torch.tensor(
        [[coherence_time, computation_time[core], execution_time[core], coherence_ratio, num_l1_l1_messages[core], average_hop_count, l1_hit_ratio]
         for core in range(num_cores)], dtype=torch.float32)

"""
    # Compute per-core averages and computation time
    core_features = []
    for core in range(num_cores):
        if l1_cache_accesses[core] > 0:
            l1_cache_demand_hit = l1_cache_hits[core] / l1_cache_accesses[core]
        else:
            l1_cache_demand_hit = 0.0
            
        #if l2_cache_accesses[core] > 0:
            #l2_cache_demand_hit = l2_cache_hits[core] / l2_cache_accesses[core]
        #else:
            #l2_cache_demand_hit = 0.0

        valid_dump_count = max(valid_dumps[core], 1)  # Prevent division by zero

        avg_write_miss_duration = write_miss_duration[core] / valid_dump_count
        avg_read_miss_duration = read_miss_duration[core] / valid_dump_count
        avg_write_hit_duration = write_hit_duration[core] / valid_dump_count



        # Compute Computation Time = busy_cycles * clock_speed
        computation_time[core] = busy_cycles[core] * clock_speed
        execution_time[core] = total_cycles[core] * clock_speed
        
                # Compute CPU delay ratio (1 - CPU utilization)
        if clock_speed > 0:
            
            #if total_cycles > 0:
                #cpu_delay_ratio = avg_write_hit_duration /computation_time[core]
                #write_miss_ratio = avg_write_miss_duration /computation_time[core]
                #read_miss_ratio = avg_read_miss_duration/ computation_time[core]
            if computation_time[core] > 0:
                coherence_ratio = (avg_write_hit_duration + avg_write_miss_duration + avg_read_miss_duration) / computation_time[core]
            else:
                coherence_ratio = 0.0  # Avoid division by zero
            #else:
                #cpu_delay_ratio = 0.0
                #write_miss_ratio = 0.0
                #read_miss_ratio = 0.0
                #coherence_ratio =0.0
        else:
            #cpu_delay_ratio = 0.0
            #write_miss_ratio = 0.0
            #read_miss_ratio = 0.0
            coherence_ratio =0.0

        # Store features in a tensor
        core_features.append([
            l1_cache_demand_hit,
            #l2_cache_demand_hit, 
            #avg_write_miss_duration, 
            #avg_read_miss_duration, 
            #avg_write_hit_duration, 
            #cpu_delay_ratio,
            #read_miss_ratio,
            #write_miss_ratio,
            coherence_ratio,
            computation_time[core],
            execution_time[core],
            num_l1_l1_messages[core],
            average_hop_count
        ])
    # ? Fix: Explicitly return both `cores` and `core_features`
    return cores, torch.tensor(core_features, dtype=torch.float32)
"""
