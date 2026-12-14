import os
import numpy as np
import torch
import torch.nn as nn
from collections import defaultdict
import time
import random
import threading
import json

import networkx as nx

# ---------------------------------------------------------------------------
# Placeholders for your environment-specific scripts:
# ---------------------------------------------------------------------------
from extract_coherence_stats import parse_stats          # Should return {core_id -> core_features} or (cores, core_features)
from runner_vips_refined import ICN_env                               # Function that runs gem5 with a given rcS
from generate_vips_rcs_refined import generate_rcs               # Generates rcS script from task->core mapping
from plot_results import save_progress_to_csv, plot_optimization_progress
from extract_network_stats import parse_performance_stats, save_performance_to_csv

# ---------------------------------------------------------------------------
# Constants and Output Paths
# ---------------------------------------------------------------------------
#MAX_ITERATIONS = 35
MAX_ITERATIONS = 20
CONVERGENCE_THRESHOLD = 0.03

#parse_stats_path = "/data/guochu/gem5/3paper/16c/coherence-aware/add_NoC_metrcis/vips/stats.txt"
#CSV_OUTPUT_PATH = "/home/guochu/gem5/output/task_mapping/Tables/16c/coherence-aware/add_NoC_metrcis/vips"

#parse_stats_path = "/data/guochu/gem5/4paper/36c/vips/stats.txt"
#CSV_OUTPUT_PATH = "/home/guochu/gem5/output/graph_build/Tables/36c/vips"

parse_stats_path = "/data/guochu/gem5/5paper/16c/graph/vips/stats.txt"
CSV_OUTPUT_PATH = "/home/guochu/gem5/output/co_optimization/Tables/graph/16c/vips"
os.makedirs(CSV_OUTPUT_PATH, exist_ok=True)

#PERFORMANCE_OUTPUT_DIR = "/home/guochu/gem5/output/task_mapping/Tables/16c/coherence-aware/add_NoC_metrcis/vips"
#PERFORMANCE_OUTPUT_DIR = "/home/guochu/gem5/output/graph_build/Tables/36c/vips"
PERFORMANCE_OUTPUT_DIR = "/home/guochu/gem5/output/co_optimization/Tables/graph/16c/vips"
os.makedirs(PERFORMANCE_OUTPUT_DIR, exist_ok=True)

json_output_DIR = "/home/guochu/gem5/output/co_optimization/Tables/graph/16c/vips"
os.makedirs(json_output_DIR, exist_ok=True)

num_cores = 16
num_tasks = 36

# ---------------------------------------------------------------------------
# Optional: Self-Attention Model for Weights
# ---------------------------------------------------------------------------
class AttentionModule(nn.Module):
    def __init__(self, input_dim, output_dim=1):
        super().__init__()
        self.query = nn.Linear(input_dim, input_dim)
        self.key = nn.Linear(input_dim, input_dim)
        self.value = nn.Linear(input_dim, input_dim)
        self.softmax = nn.Softmax(dim=-1)
        self.fc = nn.Linear(input_dim, output_dim)

    def forward(self, x):
        Q = self.query(x)
        K = self.key(x)
        V = self.value(x)
        # Scaled dot-product attention
        scores = torch.matmul(Q, K.transpose(-2, -1)) / (x.shape[-1] ** 0.5)
        attn = self.softmax(scores)
        attended = torch.matmul(attn, V)
        # Average across cores (dim=0) and apply final linear + sigmoid
        return torch.sigmoid(self.fc(attended.mean(dim=0)))

def train_attention(core_features, output_dim=1):
    """
    Simple demonstration: tries to train the attention to produce ~0.5 for each output dimension.
    core_features: shape (num_cores, num_features)
    """
    import torch.optim as optim

    input_dim = core_features.shape[1]
    model = AttentionModule(input_dim, output_dim=output_dim)
    optimizer = optim.Adam(model.parameters(), lr=0.01)
    criterion = nn.MSELoss()

    for _ in range(100):
        optimizer.zero_grad()
        out_vals = model(core_features)           # shape: (output_dim,)
        target_vals = torch.ones_like(out_vals) * 0.5
        loss = criterion(out_vals, target_vals)
        loss.backward()
        optimizer.step()

    return out_vals.detach().numpy()

# ---------------------------------------------------------------------------
# Build Coherence-Aware Dependency Graph using actual task->core mapping

#Learned metric weights via softmax over variance (attention-like)

#Asymmetric (directional) dependencies
# ---------------------------------------------------------------------------

"""
def build_coherence_dependency_graph(tasks, task_core_mapping, core_metrics,
                                     strong_thresh=0.75, weak_thresh=0.35):
    adjacency = defaultdict(set)

    def normalize_dict(d):
        max_val = max(d.values()) if d else 1
        return {k: v / max_val if max_val > 0 else 0 for k, v in d.items()}

    metrics = ["coherence_time", "execution_time", "coherence_ratio",
               "cache_hit_ratio", "num_l1_l1_messages", "computation_time"]

    metric_dicts = {m: {c: core_metrics[c][m] for c in core_metrics} for m in metrics}
    normalized = {m: normalize_dict(metric_dicts[m]) for m in metrics}

    variances = np.array([np.var(list(metric_dicts[m].values())) for m in metrics])
    softmax_weights = np.exp(variances - np.max(variances))
    softmax_weights /= np.sum(softmax_weights)
    metric_weights = dict(zip(metrics, softmax_weights))

    def directional_score(cA, cB):
        return sum(metric_weights[m] * normalized[m][cB] for m in metrics)

    for t_i in tasks:
        for t_j in tasks:
            if t_i == t_j:
                continue
            c_i, c_j = task_core_mapping[t_i], task_core_mapping[t_j]
            s_ij, s_ji = directional_score(c_i, c_j), directional_score(c_j, c_i)
            if s_ij > strong_thresh and s_ij > s_ji:
                adjacency[t_i].add(t_j)
            elif strong_thresh >= s_ij > weak_thresh and s_ij > s_ji:
                adjacency[t_i].add(t_j)

    G = nx.DiGraph()
    for src, dsts in adjacency.items():
        for dst in dsts:
            G.add_edge(src, dst)

    while not nx.is_directed_acyclic_graph(G):
        try:
            cycle = list(nx.find_cycle(G))
            u, v = cycle[0]
            G.remove_edge(u, v)
            adjacency[u].discard(v)
        except nx.NetworkXNoCycle:
            break

    return adjacency, metric_weights
"""
#######################this is the refined graph_build, as our ASP-DAC paper#############################
def build_coherence_dependency_graph(tasks, task_core_mapping, core_metrics,
                                     task_busy_times, coherence_times, json_output_DIR,
                                     strong_thresh=0.75, weak_thresh=0.35):

    def normalize_dict(d):
        max_val = max(d.values()) if d else 1
        return {k: v / max_val if max_val > 0 else 0 for k, v in d.items()}

    metrics = ["coherence_time", "execution_time", "coherence_ratio",
               "cache_hit_ratio", "num_l1_l1_messages", "computation_time"]

    metric_dicts = {m: {c: core_metrics[c][m] for c in core_metrics} for m in metrics}
    normalized = {m: normalize_dict(metric_dicts[m]) for m in metrics}

    variances = np.array([np.var(list(metric_dicts[m].values())) for m in metrics])
    softmax_weights = np.exp(variances - np.max(variances))
    softmax_weights /= np.sum(softmax_weights)
    metric_weights = dict(zip(metrics, softmax_weights))

    def directional_score(cA, cB):
        return sum(metric_weights[m] * normalized[m][cB] for m in metrics)

    G = nx.DiGraph()

    # Add node attributes: busy_time and hit_ratio
    for t in tasks:
        core = task_core_mapping[t]
        busy_time = task_busy_times.get(t, 0)
        hit_ratio = core_metrics[core].get("cache_hit_ratio", 0.0)
        G.add_node(t, busy_time=busy_time, hit_ratio=hit_ratio)

    # Add edges with weight, coherence_time, num_l1_l1_messages
    for t_i in tasks:
        for t_j in tasks:
            if t_i == t_j:
                continue
            c_i, c_j = task_core_mapping[t_i], task_core_mapping[t_j]
            s_ij, s_ji = directional_score(c_i, c_j), directional_score(c_j, c_i)

            if s_ij > s_ji and s_ij > weak_thresh:
                coherence_time = coherence_times.get((c_i, c_j), 0)
                num_l1_l1 = core_metrics[c_i].get("num_l1_l1_messages", 0)
                G.add_edge(t_i, t_j, weight=s_ij, coherence_time=coherence_time, num_l1_l1_messages=num_l1_l1)

    # Remove cycles to ensure it's a DAG
    while not nx.is_directed_acyclic_graph(G):
        try:
            cycle = list(nx.find_cycle(G))
            u, v = cycle[0]
            G.remove_edge(u, v)
        except nx.NetworkXNoCycle:
            break

    # Export final graph
    json_output_path = os.path.join(json_output_DIR, "task_graph.json")
    export_graph_to_json(G, json_output_path)

    return G


def export_graph_to_json(G, filename):
    graph_dict = {
        "nodes": [
            {
                "id": n,
                "busy_time": G.nodes[n].get("busy_time", 0),
                "hit_ratio": G.nodes[n].get("hit_ratio", 0.0)
            }
            for n in G.nodes
        ],
        "edges": [
            {
                "source": u,
                "target": v,
                "weight": G[u][v].get("weight", 0),
                "coherence_time": G[u][v].get("coherence_time", 0),
                "num_l1_l1_messages": G[u][v].get("num_l1_l1_messages", 0)
            }
            for u, v in G.edges
        ]
    }

    with open(filename, "w") as f:
        json.dump(graph_dict, f, indent=4)
# ---------------------------------------------------------------------------
# Example Dependency-Aware Mapping
# ---------------------------------------------------------------------------    
"""
def heuristic_task_mapping(
    tasks,
    task_core_mapping,
    core_metrics,
    communication_graph,  # adjacency dict: task -> set of communicating tasks
    max_tasks_per_core=3
):
    
    #Heuristic task remapping based on communication graph, avoiding overload and favoring locality.

    #:param tasks: list of task IDs
    #:param task_core_mapping: dict { task -> core }
    #:param core_metrics: dict { core_id -> metrics }
    #:param communication_graph: dict { task_id -> set of neighboring tasks }
    #:param max_tasks_per_core: maximum tasks per core
    #:return: updated mapping, total_exec_time, total_penalty

    core_loads = defaultdict(int)
    for t in task_core_mapping:
        core = task_core_mapping[t]
        core_loads[core] += 1

    # Sort by how communication-heavy each task is
    tasks_sorted = sorted(tasks, key=lambda x: len(communication_graph.get(x, [])), reverse=True)

    for t in tasks_sorted:
        current_core = task_core_mapping[t]
        best_core = current_core
        best_score = float('inf')

        # Try the cores of neighbors as candidates
        neighbor_cores = [task_core_mapping.get(n) for n in communication_graph.get(t, [])]
        candidate_cores = set(neighbor_cores + [current_core])

        for c in candidate_cores:
            if c is None or core_loads[c] >= max_tasks_per_core:
                continue
            # Heuristic score based on exec time, hop, and current load
            exec_cost = core_metrics[c]["execution_time"]
            hop_cost = core_metrics[c]["average_hop_count"]
            score = exec_cost + hop_cost + 0.1 * core_loads[c]

            if score < best_score:
                best_score = score
                best_core = c

        # Move task if found better core
        if best_core != current_core:
            core_loads[current_core] -= 1
            core_loads[best_core] += 1
            task_core_mapping[t] = best_core

    # Evaluate results
    final_core_task_count = defaultdict(int)
    for t in tasks:
        final_core_task_count[task_core_mapping[t]] += 1

    total_exec_time = 0.0
    total_penalty = 0.0
    for c in final_core_task_count:
        count = final_core_task_count[c]
        total_exec_time += core_metrics[c]["execution_time"] * count
        total_penalty += core_metrics[c]["average_hop_count"] * count

    return task_core_mapping, total_exec_time, total_penalty
"""


def run_task_and_assign_core(task_id, dependencies, completed, lock, core_loads, max_tasks_per_core, task_core_mapping, num_cores):
    while True:
        with lock:
            if all(dep in completed for dep in dependencies):
                break
        time.sleep(0.01)

    with lock:
        eligible_cores = [c for c in range(num_cores) if core_loads[c] < max_tasks_per_core]
        if not eligible_cores:
            eligible_cores = list(range(num_cores))
        chosen_core = min(eligible_cores, key=lambda c: core_loads[c])
        task_core_mapping[task_id] = chosen_core
        core_loads[chosen_core] += 1
        completed.add(task_id)

def run_dependency_graph(communication_graph, num_cores, max_tasks_per_core=3):
    completed = set()
    lock = threading.Lock()
    threads = []
    core_loads = defaultdict(int)
    task_core_mapping = {}

    all_tasks = set(communication_graph.keys()) | {t for deps in communication_graph.values() for t in deps}

    for task_id in all_tasks:
        deps = communication_graph.get(task_id, set())
        t = threading.Thread(
            target=run_task_and_assign_core,
            args=(task_id, deps, completed, lock, core_loads, max_tasks_per_core, task_core_mapping, num_cores)
        )
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    return task_core_mapping

# -----------------------------------------------------------------------------
# Core Metrics Loader
# -----------------------------------------------------------------------------
def build_core_metrics_dict(cores_parsed, core_features):
    core_metrics = {}
    for i, c in enumerate(cores_parsed):
        row = core_features[i]
        core_metrics[c] = {
            "coherence_time":     float(row[0]),
            "computation_time":   float(row[1]),
            "execution_time":     float(row[2]),
            "coherence_ratio":    float(row[3]),
            "num_l1_l1_messages": float(row[4]),
            "average_hop_count":  float(row[5]),
            "cache_hit_ratio":    float(row[6])
        }
    return core_metrics

# -----------------------------------------------------------------------------
# Main Optimization Loop
# -----------------------------------------------------------------------------
def main():
    tasks = list(range(num_tasks))
    iteration_stats = []
    previous_total_execution_time = None
    previous_penalty_score = None

    #json_output_DIR = "/home/guochu/gem5/output/co_optimization/Tables/16c/vips"
    #os.makedirs(json_output_DIR, exist_ok=True)

    task_core_mapping = {t: random.randint(0, num_cores - 1) for t in tasks}

    for iteration in range(MAX_ITERATIONS + 1):
        print(f"Iteration {iteration}...")
        iteration_start = time.time()

        if iteration == 0:
            optimized_rcs_path = generate_rcs(num_tasks, num_cores, task_core_mapping, iteration)
            ICN_env(optimized_rcs_path)
            cores_parsed, core_features = parse_stats(parse_stats_path, num_cores=num_cores)
            core_metrics = build_core_metrics_dict(cores_parsed, core_features)

            dummy_core_features = torch.rand(num_cores, 8)
            learned_p_same_core = train_attention(dummy_core_features, output_dim=1)[0]
            learned_weights = train_attention(dummy_core_features, output_dim=6)

            performance_data = parse_performance_stats(parse_stats_path, num_cores=num_cores)
            save_performance_to_csv(iteration, performance_data, PERFORMANCE_OUTPUT_DIR)

        else:
            ICN_env(optimized_rcs_path)
            cores_parsed, core_features = parse_stats(parse_stats_path, num_cores=num_cores)
            core_metrics = build_core_metrics_dict(cores_parsed, core_features)

            dummy_core_features = torch.rand(num_cores, 8)
            learned_p_same_core = train_attention(dummy_core_features, output_dim=1)[0]
            learned_weights = train_attention(dummy_core_features, output_dim=6)

            performance_data = parse_performance_stats(parse_stats_path, num_cores=num_cores)
            save_performance_to_csv(iteration, performance_data, PERFORMANCE_OUTPUT_DIR)

        # === Extract inputs for task graph ===
        task_busy_times = {
            t: core_metrics[task_core_mapping[t]]["computation_time"]
            for t in tasks
        }

        coherence_times = {}
        for t_i in tasks:
            for t_j in tasks:
                if t_i == t_j: continue
                c_i = task_core_mapping[t_i]
                c_j = task_core_mapping[t_j]
                coherence_times[(c_i, c_j)] = core_metrics[c_i].get("coherence_time", 0)

        # === Generate task graph (no JSON write yet) ===
        G = build_coherence_dependency_graph(
            tasks, task_core_mapping, core_metrics,
            task_busy_times, coherence_times,json_output_DIR
        )

        communication_graph = nx.to_dict_of_lists(G)
        task_core_mapping = run_dependency_graph(communication_graph, num_cores)

        # === Generate next rcS script ===
        optimized_rcs_path = generate_rcs(num_tasks, num_cores, task_core_mapping, iteration + 1)

        # === Evaluation ===
        final_core_task_count = defaultdict(int)
        for t in tasks:
            if t in task_core_mapping:
                final_core_task_count[task_core_mapping[t]] += 1
            else:
                print(f"Warning: Task {t} missing in task_core_mapping!")

        total_exec_time = 0.0
        total_penalty = 0.0
        for c in final_core_task_count:
            count = final_core_task_count[c]
            total_exec_time += core_metrics[c]["execution_time"] * count
            total_penalty += core_metrics[c]["average_hop_count"] * count

        iteration_end = time.time()
        iteration_time = iteration_end - iteration_start

        iteration_stats.append({
            "iteration": iteration,
            "iteration_time": iteration_time
        })
        save_progress_to_csv(iteration_stats, CSV_OUTPUT_PATH)

        if previous_total_execution_time is not None:
            if abs(previous_total_execution_time - total_exec_time) < CONVERGENCE_THRESHOLD and \
               abs(previous_penalty_score - total_penalty) < CONVERGENCE_THRESHOLD:
                print(f"Converged at iteration {iteration}")
                break

        previous_total_execution_time = total_exec_time
        previous_penalty_score = total_penalty

    # === Save final task graph JSON ===
    final_json_path = os.path.join(json_output_DIR, "vips_task_graph.json")
    export_graph_to_json(G, final_json_path)
    print(f"? Final task graph saved to: {final_json_path}")


    # Finally plot
    #parse_stats(parse_stats_path, num_cores, output_file="/home/guochu/gem5/output/task_mapping/Tables/16c/coherence-aware/add_NoC_metrcis/vips/coherence_metrics.txt")
    #parse_stats(parse_stats_path, num_cores, output_file="/home/guochu/gem5/output/graph_build/Tables/36c/vips/coherence_metrics.txt")
    parse_stats(parse_stats_path, num_cores, output_file="/home/guochu/gem5/output/co_optimization/Tables/graph/16c/vips/coherence_metrics.txt")
    #plot_optimization_progress(iteration_stats, 'task_mapping_progress.jpg')

if __name__ == "__main__":
    main()

