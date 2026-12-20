# OS Replay

An interactive simulator for three classic operating-systems topics: **CPU scheduling**, **memory allocation** and **page replacement**. You type your own processes, blocks or page references, press run, and the app draws the result and reports every number it can read off that result.

Nothing is stored: every answer is computed live from the data you enter, so a wrong input costs nothing to undo.

![CPU scheduling](screenshots/cpu-scheduling-results.png)

## What it does

| Section | Input | What you get |
| --- | --- | --- |
| **CPU scheduling** | Processes with arrival and burst times, plus a Round Robin quantum | Gantt bars for FCFS, SJF, SRTF and Round Robin on one time scale, and per-process start, finish, waiting, turnaround and response time with their averages |
| **Memory allocation** | Memory blocks and allocation requests | First-fit placement on the memory bar, the hole each request lands in, and a plain reason every time a request is refused (external fragmentation) |
| **Page replacement** | A reference string and 1 to 8 frames | FIFO and LRU side by side: the frames grid, hit or fault at every step, the page thrown out, the fault rate and the hit ratio |

Every rule lives in its own plain Python module that also runs on its own from the terminal, so the numbers can be checked without the interface:

```
python cpu_scheduler.py
python memory_demo.py
python page_replacement.py
```

The app never re-implements a rule: it calls the module for the decision and derives each number from the timeline that came back, so the table and the picture can never disagree.

## Running it

Needs a recent Streamlit. The app is written and tested on **1.65.0**, and it uses
`st.container(key=...)`, `st.data_editor` and `st.toggle`; the 1.23 this project used to name
predates two of those, so it could not run the app.

```bash
# from the project folder, first time only
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install streamlit pandas

.\.venv\Scripts\python.exe -m streamlit run app_v6.py
```

On macOS or Linux use `python3 -m venv .venv`, then `.venv/bin/python -m pip install streamlit pandas` and `.venv/bin/python -m streamlit run app_v6.py`.

The page opens at `http://localhost:8501`. The `.streamlit/config.toml` file next to the app carries the dark theme, so keep it in the same folder.

## Files

| File | Purpose |
| --- | --- |
| `app_v6.py` | The Streamlit app: sidebar, inputs, drawing, tables |
| `cpu_scheduler.py` | FCFS, SJF, SRTF and Round Robin; returns the timeline and the metrics |
| `memory_demo.py` | First-fit allocation and the rejection reasons |
| `page_replacement.py` | FIFO and LRU with the frames, faults and hit ratio |
| `.streamlit/config.toml` | Dark theme settings |
| `OS-Replay-Report.pdf` | The written report for the course |
| `OS-Replay-Deck.html` | The presentation, one self-contained HTML file (open it and use the arrow keys) |

![Memory allocation](screenshots/memory-allocation.png)

![Page replacement](screenshots/page-replacement.png)

## Sample data

The default sample is three processes: A (arrival 0, burst 8), B (arrival 1, burst 4), C (arrival 2, burst 1). Under SRTF the average waiting time is 2.00 against 5.67 for FCFS, and Round Robin with a quantum of 2 gives every process its first turn within two units of arriving, at the cost of a higher average wait. The sample shows the trade-off the metrics are there to measure.

## Authors

- Mohamed Omar Sayed (ID 240385)
- Youssef Adel Sayed (ID 240516)

Operating Systems course, Faculty of Computers and Artificial Intelligence, Beni-Suef University.
