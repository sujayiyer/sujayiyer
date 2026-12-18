<a href="https://github.com/sujayiyer"><img src="profile.svg" width="100%" alt="sujay@github: AI and data engineering, automotive nerd, based in Germany. Live GitHub stats, updated daily."/></a>

AI and data engineering, with an automotive streak. I like the unglamorous half of machine learning: getting sensor data clean, checked and shaped before a model ever sees it, and keeping LLMs on a short leash so they can't quietly make things up. Based in Germany; on weekends, usually somewhere up a mountain.

### Data pipelines

- **[av-sensor-data-pipeline](https://github.com/sujayiyer/av-sensor-data-pipeline)**: Raw nuScenes LiDAR files → bronze → silver → gold, with data-quality checks at every layer. Catches missing point clouds, impossible boxes and train/val leakage before they reach a perception model. dbt, Dagster, MinIO, Streamlit.
- **[power-prices-etl](https://github.com/sujayiyer/power-prices-etl)** · **[trade-anomaly-stream](https://github.com/sujayiyer/trade-anomaly-stream)**: Currently on the lift. ETL for power prices, and anomaly detection on a stream of trades.

### AI, kept honest

- **[agentic-data-cleaner](https://github.com/sujayiyer/agentic-data-cleaner)**: Five small agents clean a messy CSV. Python does all the data work; the LLM only sees column statistics and picks one action per column from a fixed whitelist. If it's unavailable or answers nonsense, a rules-based strategist takes over and the report says so.
- **[rag-for-iso26262](https://github.com/sujayiyer/rag-for-iso26262)**: Ask questions about your own PDFs (I point it at functional-safety standards) with local RAG: sentence-transformers, ChromaDB and Ollama. Fully local, no API keys, answers come with sources.

### Engineering × ML

- **[surrogate-model-for-fem-simulations](https://github.com/sujayiyer/surrogate-model-for-fem-simulations)**: A PyTorch reduced-order model that stands in for an expensive FEM/CFD solver: Latin Hypercube sampling, millisecond predictions instead of solver runs, parity plots to prove it.
- **[sensor-cleaner](https://github.com/sujayiyer/sensor-cleaner)**: Notebook experiments in cleaning raw sensor signals.

### Off the keyboard

<img src="elevation.svg" width="100%" alt="The last 12 months of GitHub contributions drawn as a mountain range, with snow on the busiest weeks and a flag on the summit."/>

<sub>My last 12 months on GitHub, drawn as a mountain range: one ridge point per week, snow on the busiest weeks, a flag on the summit. <i>Weekends offline</i> counts the weekends with zero commits, which are mostly the ones spent on a trail.</sub>

---

<sub>Mostly Python and SQL. Card and chart are rebuilt every night by <a href=".github/workflows/profile.yml">a GitHub Action</a> from <a href="profile.json">profile.json</a>.</sub>
