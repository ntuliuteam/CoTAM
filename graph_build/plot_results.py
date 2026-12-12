# plot_results.py
import matplotlib
matplotlib.use('Agg')  # Use a non-GUI backend
import matplotlib.pyplot as plt
import csv
import os
import matplotlib.font_manager as fm

# Set the font size to match the standard size in DATE paper
plt.rcParams.update({
    'font.size': 60,         # Default text size
    'axes.titlesize': 60,    # Title size
    'axes.labelsize': 60,    # X and Y label size
    'xtick.labelsize': 60,   # X-tick label size
    'ytick.labelsize': 60,   # Y-tick label size
    'legend.fontsize': 60,   # Legend font size
})



font_path = '/home/guochu/gem5/output/Times New Roman.ttf'  # Replace with the correct path
times_new_roman_font = fm.FontProperties(fname=font_path)

# Output paths
CSV_OUTPUT_PATH = "/home/guochu/gem5/output/task_mapping/Tables/vips/"
#os.makedirs(CSV_OUTPUT_PATH, exist_ok=True)
FIGURE_OUTPUT_PATH = "/home/guochu/gem5/output/task_mapping/Figures/vips/"
os.makedirs(FIGURE_OUTPUT_PATH, exist_ok=True)

def save_progress_to_csv(iteration_stats, CSV_OUTPUT_PATH):
    """
    Saves the progress of each iteration, ensuring numbers are formatted correctly.
    """
    os.makedirs(CSV_OUTPUT_PATH, exist_ok=True)  # Ensure directory exists

    # Define output file path
    output_path = os.path.join(CSV_OUTPUT_PATH, "task_mapping_progress.csv")
    
    # Define field names
    fieldnames = ["iteration", "execution_time", "penalty_score", "task_mapping", "iteration_time","icn_time"]

    with open(output_path, "w", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        
        for row in iteration_stats:
            # Convert tensor values to float and format them to 2 decimal places
            row["execution_time"] = round(float(row.get("execution_time", 0)), 2)
            row["penalty_score"] = round(float(row.get("penalty_score", 0)), 2)
            
            # Convert task mapping dictionary to a string for CSV storage
            row["task_mapping"] = str(row.get("task_mapping", {}))  
            
            writer.writerow(row)
    #print(f"? Task Mapping Results saved to {output_path}")

def plot_optimization_progress(iteration_stats, output_filename):
    """ Plots and saves the optimization progress across iterations. """
    iterations = [row["iteration"] for row in iteration_stats]
    execution_times = [row["execution_time"] for row in iteration_stats]
    penalty_scores = [row["penalty_score"] for row in iteration_stats]

    plt.figure(figsize=(35, 20))
    plt.plot(iterations, execution_times, marker='o', label="Execution Time",markersize=25, linewidth=10, color='#55A868')
    plt.plot(iterations, penalty_scores, marker='s', label="Penalty Score", linestyle="dashed",markersize=25, linewidth=10, color='#4C72B0')
    plt.xlabel("Iteration", fontsize=90)
    plt.ylabel("Value", fontsize=90)
    plt.title("Task Mapping Optimization Progress")
    # Move legend to the right
    plt.legend(loc='upper center', bbox_to_anchor=(0.5, 1.0), ncol=2, frameon=True, borderpad=1, fontsize=90)
    plt.grid()
    
    # Save the figure
    #os.makedirs(os.path.dirname(save_path), exist_ok=True)  # Ensure directory exists
    plt.savefig(os.path.join(FIGURE_OUTPUT_PATH, output_filename),dpi=300, bbox_inches="tight")
    #print(f"?? Figure saved to {save_path}")

    # Show the figure
    #plt.show()