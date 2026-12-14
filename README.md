# CoTAM (Coherence-Aware Task Graph Modeling) 

A runtime-driven task graph modeling framework that leverages cache coherence behavior to automatically infer implicit dependencies between tasks in realistic multicore applications. By integrating runtime coherence profiling, metric weighting, and dependency scoring, CoTAM generates coherence-aware task graphs that capture both explicit and implicit task interactions. These graphs provide a foundation for downstream system-level optimizations, particularly coherence-aware task mapping and scheduling.

<div align="center">
  <img src="docs/construction_1.jpg" alt="workflow" width="600"/>
</div>

#How to use it
-------------------------------------------------------------------------------------------------------------

CoTAM is implemented and executed within the gem5 environment. Therefore, the entire graph_build directory must be placed under gem5/configs/ before execution.

To run CoTAM, navigate to the graph_build directory and execute:

python co_refined_graph_vips.py

The script can then be executed directly within the gem5 environment.

If you want CoTAM to collect both cache-coherence information and network information, CCTA must be installed and configured in advance.

CCTA is a gem5-based tool for capturing and analyzing cache-coherence traffic. Please refer to the https://github.com/ntuliuteam/CCTA  for installation instructions and setup details.


#Results
-------------------------------------------------------------------------------------------------------------

Please refer to the paper.



#Project Information
-------------------------------------------------------------------------------------------------------------

Copyright (c) HP-NTU Digital Manufacturing Corporate Lab, Nanyang Technological University, Singapore.

If you find our model helps your research, please consider citing it: 

Guochu Xiong, Xiangzhong Luo, and Weichen Liu. 2026. Coherence-Aware Task Graph Modeling for Realistic Application. In Proceedings of the International Symposium on Formal Methods and Models for System Design (MEMOCODE '25). Association for Computing Machinery, New York, NY, USA, 28–37. https://doi.org/10.1145/3742875.3754678

Contributors: Guochu Xiong, Xiangzhong Luo and Weichen Liu.

If you have any comments, questions, or suggestions please create an issue on github or contact us via email.

Guochu Xiong<guochu001 [AT] e [DOT] ntu [DOT] edu [DOT] sg>
