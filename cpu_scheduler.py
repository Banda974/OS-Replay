"""OS Replay - step 1: CPU scheduling.

Same input, seven rules:
  FCFS      : First Come, First Served - the process that arrived first runs
              first, and it keeps the CPU until it is finished.
  SJF       : Shortest Job First, non-preemptive - among the processes already
              waiting, the one with the shortest burst runs next. A running
              process is never interrupted.
  SRTF      : Shortest Remaining Time First, preemptive - the same "shortest
              wins" idea, but asked again at every unit of time. If a process
              that has just arrived needs less time than the running one has
              left, it takes the CPU and the running one waits.
  RR        : Round Robin - no process is special. Each one gets at most
              `quantum` units of time in turn, then it goes to the back of the
              queue. Nobody waits for a long job to finish.
  Priority  : non-preemptive. Every process carries a priority number, and the
              SMALLEST number is the highest priority. When the CPU is free,
              the ready process with the best (smallest) number runs to the end.
  Priority (preemptive) : the same number, asked again at every unit of time.
              A new arrival with a better number than the running process takes
              the CPU at once, and the running process goes back into the queue
              with the time it has left.
  Priority + Round Robin : the best priority runs first, and processes that
              share a priority take turns with each other, each for at most
              `quantum` units.

A process is written (name, arrival, burst) or (name, arrival, burst, priority).
Priority is a whole number: the smaller it is, the more important the process.
A process with no priority is treated as priority 0.

Run it with:  python cpu_scheduler.py

Edit PROCESSES below to try your own example. Each line is
(name, arrival, burst, priority). Names must be unique.
"""

PROCESSES = [
    ("A", 0, 8, 3),   # name, arrival, burst, priority
    ("B", 1, 4, 1),
    ("C", 2, 1, 2),
]


# ---------------------------------------------------------------------------
# Reading the input
# ---------------------------------------------------------------------------


def as_jobs(processes):
    """Turn (name, arrival, burst[, priority]) tuples into working records.

    Every rule works on the same shape, so a rule never has to care how the
    caller wrote its processes. "order" is the position in the list the user
    typed: it is the last tie-break everywhere, so the same input always gives
    the same timeline.
    """
    jobs = []
    for order, process in enumerate(processes):
        name, arrival, burst = process[0], process[1], process[2]
        priority = process[3] if len(process) > 3 and process[3] is not None else 0
        jobs.append(
            {
                "name": name,
                "arrival": arrival,
                "burst": burst,
                "priority": priority,
                "order": order,
            }
        )
    return jobs


# ---------------------------------------------------------------------------
# The two engines: one picks a process and runs it to the end, the other picks
# again at every unit of time so a process can be interrupted.
# ---------------------------------------------------------------------------


def simulate(processes, pick):
    """Run the CPU and return a timeline of (name, start, end).

    name is None for an idle gap. pick(ready) chooses which process runs
    next from the ones that have already arrived. Whoever is picked runs to
    the end, so a process appears in exactly one piece.
    """
    waiting = as_jobs(processes)
    timeline = []
    time = 0

    while waiting:
        ready = [p for p in waiting if p["arrival"] <= time]

        # Idle time: nothing has arrived yet. The CPU stays free until the
        # next arrival instead of running a process that does not exist.
        if not ready:
            next_arrival = min(p["arrival"] for p in waiting)
            timeline.append((None, time, next_arrival))
            time = next_arrival
            continue

        process = pick(ready)
        waiting.remove(process)
        start = time
        end = start + process["burst"]
        timeline.append((process["name"], start, end))
        time = end

    return timeline


def add_piece(timeline, name, start, end):
    """Add one piece to a timeline, joining it to the piece before it.

    Joining matters when the same process runs on without a break: the page
    should show one block, not two blocks that look like a pause.
    """
    if timeline and timeline[-1][0] == name and timeline[-1][2] == start:
        previous = timeline[-1]
        timeline[-1] = (previous[0], previous[1], end)
    else:
        timeline.append((name, start, end))
    return timeline


def simulate_preemptive(processes, pick, track_waiting=False):
    """Run the CPU one unit of time at a time, so a process can be interrupted.

    Returns the same shape as simulate(): a timeline of (name, start, end),
    with name None for an idle gap. The difference is that the same process
    can appear in several pieces, because it can be paused and resumed.

    pick(ready) is asked again at every unit of time, not once per process.
    Each candidate carries "left" (the time it still needs) as well as
    "burst", "arrival", "priority" and "order", so a pick function can compare
    what is left, or how long a process has been waiting.

    track_waiting=True keeps "waited" up to date on every candidate: the total
    units of time it has spent ready without running. The number only goes up,
    so a process that has been passed over keeps the priority it has earned;
    the aging rule reads it, and nothing else does.
    """
    jobs = as_jobs(processes)
    for job in jobs:
        job["left"] = job["burst"]
        job["waited"] = 0
    timeline = []
    time = 0

    while any(job["left"] > 0 for job in jobs):
        ready = [job for job in jobs if job["arrival"] <= time and job["left"] > 0]

        if not ready:
            # Nothing has arrived yet: the CPU stays free for this unit.
            name = None
        else:
            job = pick(ready)
            job["left"] -= 1
            name = job["name"]
            if track_waiting:
                for other in ready:
                    if other is not job:
                        other["waited"] += 1

        # Join this unit onto the piece before it when it is the same process
        # running on, so the timeline reads as blocks and not as single ticks.
        add_piece(timeline, name, time, time + 1)
        time += 1

    return timeline


def simulate_round_robin(processes, quantum):
    """Run the CPU with Round Robin and return the same timeline shape.

    Every process gets at most `quantum` units of time in one turn. When the
    turn ends - because the quantum ran out or because the process finished -
    the CPU goes to the process at the front of the queue, and a process that
    still needs time goes to the back of it.

    Two rules keep the order honest:
      - a process that arrives during a turn joins the queue before the
        process that just used up its quantum is put back in it;
      - when nothing else is waiting, the running process simply keeps the
        CPU, so those turns are drawn as one block and not as several.
    """
    if quantum < 1:
        raise ValueError("the quantum must be at least 1")

    jobs = as_jobs(processes)
    for job in jobs:
        job["left"] = job["burst"]
    by_name = {job["name"]: job for job in jobs}
    order_of_arrival = sorted(jobs, key=lambda job: (job["arrival"], job["order"]))
    queue = []
    queued = 0
    timeline = []
    time = 0

    while any(job["left"] > 0 for job in jobs):
        while queued < len(order_of_arrival) and order_of_arrival[queued]["arrival"] <= time:
            queue.append(order_of_arrival[queued]["name"])
            queued += 1

        if not queue:
            # Nothing has arrived yet: the CPU is free until the next arrival.
            next_arrival = order_of_arrival[queued]["arrival"]
            add_piece(timeline, None, time, next_arrival)
            time = next_arrival
            continue

        name = queue.pop(0)
        job = by_name[name]
        run_for = min(quantum, job["left"])
        add_piece(timeline, name, time, time + run_for)
        job["left"] -= run_for
        time += run_for

        # Arrivals during the turn line up first; then the process that still
        # needs time goes to the back of the queue.
        while queued < len(order_of_arrival) and order_of_arrival[queued]["arrival"] <= time:
            queue.append(order_of_arrival[queued]["name"])
            queued += 1
        if job["left"] > 0:
            queue.append(name)

    return timeline


def simulate_priority_round_robin(processes, quantum):
    """Highest priority first; processes of the same priority take turns.

    This is the two rules stacked. The queue is kept in arrival order, and at
    every unit of time the app takes the best priority present and, inside that
    priority, whoever has been in the queue longest. So a priority 1 process
    always beats a priority 2 one, and two priority 1 processes share the CPU
    round robin between themselves.

    A turn ends when the quantum runs out, and then that process goes to the
    back of its own queue. A better priority arriving does not wait for the
    quantum to end: it takes the CPU at once, exactly like the preemptive
    priority rule.
    """
    if quantum < 1:
        raise ValueError("the quantum must be at least 1")

    jobs = as_jobs(processes)
    for job in jobs:
        job["left"] = job["burst"]
    by_name = {job["name"]: job for job in jobs}
    order_of_arrival = sorted(jobs, key=lambda job: (job["arrival"], job["order"]))
    queue = []
    queued = 0
    timeline = []
    time = 0
    running = None
    used = 0

    while any(job["left"] > 0 for job in jobs):
        while queued < len(order_of_arrival) and order_of_arrival[queued]["arrival"] <= time:
            queue.append(order_of_arrival[queued]["name"])
            queued += 1

        ready = [name for name in queue if by_name[name]["left"] > 0]
        if not ready:
            # Nothing has arrived yet: the CPU is free until the next arrival.
            next_arrival = order_of_arrival[queued]["arrival"]
            add_piece(timeline, None, time, next_arrival)
            time = next_arrival
            running = None
            used = 0
            continue

        best = min(by_name[name]["priority"] for name in ready)
        name = next(n for n in ready if by_name[n]["priority"] == best)
        if name != running:
            # A different process gets the CPU: its turn starts from zero.
            running = name
            used = 0

        job = by_name[name]
        job["left"] -= 1
        used += 1
        add_piece(timeline, name, time, time + 1)
        time += 1

        # Arrivals during this unit join the queue before a process that has
        # just used up its quantum goes to the back of it.
        while queued < len(order_of_arrival) and order_of_arrival[queued]["arrival"] <= time:
            queue.append(order_of_arrival[queued]["name"])
            queued += 1

        if job["left"] == 0:
            queue.remove(name)
            running = None
            used = 0
        elif used >= quantum:
            queue.remove(name)
            queue.append(name)
            running = None
            used = 0

    return timeline


# ---------------------------------------------------------------------------
# The seven choices
# ---------------------------------------------------------------------------


def fcfs_pick(ready):
    # Earliest arrival wins. If two arrived at the same time, the one
    # listed first in PROCESSES wins.
    return min(ready, key=lambda p: (p["arrival"], p["order"]))


def sjf_pick(ready):
    # Shortest burst wins. If two are equally short, the one that arrived
    # earlier wins; if that is also a tie, the one listed first wins.
    # Only processes that already arrived are candidates, which is what
    # makes this non-preemptive SJF.
    return min(ready, key=lambda p: (p["burst"], p["arrival"], p["order"]))


def srtf_pick(ready):
    # Shortest time left wins, not shortest burst: that is the only
    # difference from sjf_pick, and it is what makes the rule preemptive.
    # Ties go to the earlier arrival, then to the one listed first.
    return min(ready, key=lambda p: (p["left"], p["arrival"], p["order"]))


def priority_pick(ready):
    # The SMALLEST number is the highest priority. Ties go to the earlier
    # arrival, then to the one listed first.
    #
    # The same function serves both priority rules. Non-preemptive asks it
    # once, when the CPU becomes free, so the answer runs to the end.
    # Preemptive asks it every unit of time, so a better number that has just
    # arrived wins immediately. On an equal number the process already running
    # keeps the CPU, because it arrived earlier, so nothing is interrupted for
    # nothing.
    return min(ready, key=lambda p: (p["priority"], p["arrival"], p["order"]))


def aging_pick(step=1):
    """A preemptive priority pick that lets a waiting process improve.

    Every `step` units of time a process has spent waiting, its effective
    priority number drops by one, and it keeps that improvement: the count is
    never reset. A process that is passed over therefore becomes, step by
    step, too important to pass over, and the one that has waited longest is
    the first to get in.

    Needs simulate_preemptive(..., track_waiting=True), which is what keeps
    the "waited" count the rule reads.
    """
    if step < 1:
        raise ValueError("aging must improve the priority at least every unit of time")

    def pick(ready):
        return min(
            ready,
            key=lambda p: (p["priority"] - p.get("waited", 0) // step, p["arrival"], p["order"]),
        )

    return pick


# ---------------------------------------------------------------------------
# The numbers read off a timeline
# ---------------------------------------------------------------------------


def metrics(processes, timeline):
    """Start, finish, waiting, turnaround and response for every process.

    All of them come from the timeline, so they cannot disagree with the bar
    drawn from that same timeline:
      start      = the first moment the process is on the CPU
      finish     = the last moment it leaves the CPU
      waiting    = turnaround - burst (time spent ready but not running)
      turnaround = finish - arrival
      response   = start - arrival

    Waiting is worked out as turnaround - burst rather than start - arrival
    because a preemptive rule can pause a process after it has started: the
    two ways agree only when a process runs in one piece.
    """
    rows = []
    for job in as_jobs(processes):
        name, arrival, burst = job["name"], job["arrival"], job["burst"]
        pieces = [(start, end) for n, start, end in timeline if n == name]
        start = min(s for s, _end in pieces)
        finish = max(end for _start, end in pieces)
        turnaround = finish - arrival
        rows.append(
            {
                "name": name,
                "arrival": arrival,
                "burst": burst,
                "priority": job["priority"],
                "start": start,
                "finish": finish,
                "wait": turnaround - burst,
                "turnaround": turnaround,
                "response": start - arrival,
            }
        )
    return rows


def running_at(timeline, moment):
    """The process on the CPU during the unit of time that starts at `moment`."""
    for name, start, end in timeline:
        if start <= moment < end:
            return name
    return None


def remaining_at(timeline, name, moment):
    """How much CPU time `name` still needs at `moment`, according to this timeline."""
    return sum(end - max(start, moment) for n, start, end in timeline if n == name and end > moment)


def context_switches(timeline):
    """How many times the CPU changes hands between two processes.

    A change from one process to another counts once. A gap when nothing is
    ready does not count by itself, and a process that comes back after such a
    gap is not a switch either: it is the same process resuming. Two pieces of
    the same process separated by another process are one switch each way, and
    that is exactly what a preemptive rule costs.
    """
    switches = 0
    last = None
    for name, _start, _end in timeline:
        if name is None:
            continue
        if last is not None and name != last:
            switches += 1
        last = name
    return switches


def busy_and_span(processes, timeline):
    """(busy units, span) for one run.

    The span runs from the first arrival to the last finish, so a gap at the
    start or the end is not counted against the CPU. The busy time is every
    moment a process was actually running.
    """
    if not timeline:
        return 0, 0
    first_arrival = min(job["arrival"] for job in as_jobs(processes))
    last_finish = max(end for _name, _start, end in timeline)
    span = last_finish - first_arrival
    busy = sum(end - start for name, start, end in timeline if name is not None)
    return busy, span


def cpu_utilization(processes, timeline):
    """The share of the span the CPU was running something: 0.0 to 1.0."""
    busy, span = busy_and_span(processes, timeline)
    return (busy / span) if span > 0 else 0.0


def throughput(processes, timeline):
    """Processes finished per unit of time, over the same span."""
    _busy, span = busy_and_span(processes, timeline)
    return (len(processes) / span) if span > 0 else 0.0


def average(rows, key):
    """The mean of one column, or 0.0 when there is nothing to average."""
    return (sum(row[key] for row in rows) / len(rows)) if rows else 0.0


def criteria(processes, timeline):
    """Everything the scheduling-criteria panel shows, for one rule on one input."""
    rows = metrics(processes, timeline)
    busy, span = busy_and_span(processes, timeline)
    return {
        "cpu_utilization": cpu_utilization(processes, timeline),
        "busy": busy,
        "span": span,
        "throughput": throughput(processes, timeline),
        "avg_turnaround": average(rows, "turnaround"),
        "avg_wait": average(rows, "wait"),
        "avg_response": average(rows, "response"),
        "context_switches": context_switches(timeline),
    }


def remaining_table(processes, timeline):
    """One row per unit of time: who runs, and what every process has left.

    This is the "Remaining" column of the lecture, kept honest by reading the
    numbers off the same timeline the bar is drawn from. A preemption shows up
    as a change in "running" while the process that lost the CPU still has a
    number bigger than zero in its own column.

    "remaining" is what is left AFTER the unit of time in that row has run, so
    the last row of a process always ends at 0.
    """
    jobs = as_jobs(processes)
    names = [job["name"] for job in jobs]
    end = max((piece[2] for piece in timeline), default=0)
    rows = []
    for moment in range(end):
        rows.append(
            {
                "moment": moment,
                "running": running_at(timeline, moment),
                "remaining": {name: remaining_at(timeline, name, moment + 1) for name in names},
            }
        )
    return rows


# ---------------------------------------------------------------------------
# Every rule on one input, and the lecture's own cases
# ---------------------------------------------------------------------------


def rule_runs(processes, quantum):
    """Run every rule on the same processes: [(title, timeline), ...]."""
    return [
        ("FCFS", simulate(processes, fcfs_pick)),
        ("SJF (non-preemptive)", simulate(processes, sjf_pick)),
        ("SRTF (preemptive)", simulate_preemptive(processes, srtf_pick)),
        (f"Round Robin (q={quantum})", simulate_round_robin(processes, quantum)),
        ("Priority (non-preemptive)", simulate(processes, priority_pick)),
        ("Priority (preemptive)", simulate_preemptive(processes, priority_pick)),
        (f"Priority + Round Robin (q={quantum})", simulate_priority_round_robin(processes, quantum)),
    ]


# The lecture's cases, with the answers the lecture gives for them. The page
# runs each case and compares what it gets with these numbers, so "done" means
# the app reproduces the lecture, not that the code exists.
#
# Key for "expected": FCFS, SJF, SRTF, RR, PRIORITY, PRIORITY_PREEMPTIVE,
# PRIORITY_RR. A case only states the rules it is about.
TEST_CASES = [
    {
        "id": "convoy-long-first",
        "title": "Convoy effect - the long job goes first",
        "note": (
            "P1 (24), P2 (3) and P3 (3) all arrive at time 0 and are listed in that order, so FCFS "
            "runs the 24-unit job first and the two short jobs queue behind it: average waiting time 17."
        ),
        "processes": [("P1", 0, 24, 3), ("P2", 0, 3, 1), ("P3", 0, 3, 2)],
        "quantum": 4,
        "expected": {
            "FCFS": {"wait": 17.0, "turnaround": 27.0},
            "SJF": {"wait": 3.0, "turnaround": 13.0},
            "SRTF": {"wait": 3.0, "turnaround": 13.0},
            "PRIORITY": {"wait": 3.0, "turnaround": 13.0},
            "PRIORITY_PREEMPTIVE": {"wait": 3.0, "turnaround": 13.0},
            "PRIORITY_RR": {"wait": 3.0, "turnaround": 13.0},
            "RR": {"wait": 5.67, "turnaround": 15.67},
        },
    },
    {
        "id": "convoy-short-first",
        "title": "Convoy effect - the short jobs go first",
        "note": (
            "The same three processes, listed P2, P3, P1, all arriving at time 0. FCFS now runs the "
            "short jobs first and the average waiting time falls from 17 to 3. The convoy effect is "
            "gone and nothing about the processes changed, only the order they were served in."
        ),
        "processes": [("P2", 0, 3, 1), ("P3", 0, 3, 2), ("P1", 0, 24, 3)],
        "quantum": 4,
        "expected": {
            "FCFS": {"wait": 3.0, "turnaround": 13.0},
            "SJF": {"wait": 3.0, "turnaround": 13.0},
            "RR": {"wait": 3.0, "turnaround": 13.0},
        },
    },
    {
        "id": "srtf-classic",
        "title": "SRTF - four processes, two preemptions",
        "note": (
            "P1 (0, 8), P2 (1, 4), P3 (2, 9), P4 (3, 5). P2 is shorter than what P1 has left, so it "
            "takes the CPU at time 1; P4 then beats P1's remaining time at time 5. Average waiting "
            "time 6.50 against 7.75 for non-preemptive SJF."
        ),
        "processes": [("P1", 0, 8, 4), ("P2", 1, 4, 1), ("P3", 2, 9, 2), ("P4", 3, 5, 3)],
        "quantum": 4,
        "expected": {
            "SJF": {"wait": 7.75, "turnaround": 14.25},
            "SRTF": {"wait": 6.5, "turnaround": 13.0},
        },
    },
    {
        "id": "priority-five",
        "title": "Priority, non-preemptive - five processes",
        "note": (
            "The five processes of the lecture, all arriving at time 0, with priorities 3, 1, 4, 5 and "
            "2. The smallest number is the highest priority, so the order is P2, P5, P1, P3, P4: "
            "average waiting time 8.20."
        ),
        "processes": [
            ("P1", 0, 10, 3),
            ("P2", 0, 1, 1),
            ("P3", 0, 2, 4),
            ("P4", 0, 1, 5),
            ("P5", 0, 5, 2),
        ],
        "quantum": 2,
        "expected": {
            "PRIORITY": {"wait": 8.2, "turnaround": 12.0},
        },
    },
    {
        "id": "priority-preemptive",
        "title": "Priority, preemptive - the same five processes arriving one by one",
        "note": (
            "The same five processes, now arriving at 0, 1, 2, 3 and 4. P1 starts at once, but P2 takes "
            "the CPU the moment it arrives and P5 does the same at time 4, so P1 runs in three pieces: "
            "average waiting time 7.00, against 9.00 for the non-preemptive rule on the same arrivals."
        ),
        "processes": [
            ("P1", 0, 10, 3),
            ("P2", 1, 1, 1),
            ("P3", 2, 2, 4),
            ("P4", 3, 1, 5),
            ("P5", 4, 5, 2),
        ],
        "quantum": 2,
        "expected": {
            "PRIORITY": {"wait": 9.0, "turnaround": 12.8},
            "PRIORITY_PREEMPTIVE": {"wait": 7.0, "turnaround": 10.8},
        },
    },
    {
        "id": "priority-round-robin",
        "title": "Priority with Round Robin - equal priorities take turns",
        "note": (
            "P1 and P2 share priority 1, P3 is priority 2, and the quantum is 2. P1 and P2 take turns "
            "while P3 waits, and P3 runs only when the better priority is finished: average waiting "
            "time 4.67."
        ),
        "processes": [("P1", 0, 4, 1), ("P2", 0, 4, 1), ("P3", 0, 2, 2)],
        "quantum": 2,
        "expected": {
            "PRIORITY_RR": {"wait": 4.67, "turnaround": 8.0},
        },
    },
]

CASE_KEYS = [
    ("FCFS", "FCFS"),
    ("SJF", "SJF (non-preemptive)"),
    ("SRTF", "SRTF (preemptive)"),
    ("RR", "Round Robin"),
    ("PRIORITY", "Priority (non-preemptive)"),
    ("PRIORITY_PREEMPTIVE", "Priority (preemptive)"),
    ("PRIORITY_RR", "Priority + Round Robin"),
]


def case_runs(case):
    """Every rule run on one test case: {short key: {timeline, rows, criteria}}."""
    runs = {}
    for short, title in CASE_KEYS:
        if short in ("FCFS", "SJF"):
            pick = fcfs_pick if short == "FCFS" else sjf_pick
            timeline = simulate(case["processes"], pick)
        elif short == "SRTF":
            timeline = simulate_preemptive(case["processes"], srtf_pick)
        elif short == "RR":
            timeline = simulate_round_robin(case["processes"], case["quantum"])
        elif short == "PRIORITY":
            timeline = simulate(case["processes"], priority_pick)
        elif short == "PRIORITY_PREEMPTIVE":
            timeline = simulate_preemptive(case["processes"], priority_pick)
        else:
            timeline = simulate_priority_round_robin(case["processes"], case["quantum"])
        runs[short] = {
            "title": title,
            "timeline": timeline,
            "rows": metrics(case["processes"], timeline),
            "criteria": criteria(case["processes"], timeline),
        }
    return runs


def check_cases():
    """Run every lecture case and compare it with the answer the lecture gives.

    Returns one row per case, per rule the case states an answer for, and per
    measure: {case, rule, measure, expected, got, ok}. The page draws pass or
    fail from "ok", so a rule that drifts away from the lecture is visible
    instead of assumed.
    """
    results = []
    for case in TEST_CASES:
        runs = case_runs(case)
        for short, wanted in case["expected"].items():
            run = runs[short]
            for measure, label in (("wait", "average waiting"), ("turnaround", "average turnaround")):
                if measure not in wanted:
                    continue
                got = average(run["rows"], measure)
                results.append(
                    {
                        "case": case["title"],
                        "rule": run["title"],
                        "measure": label,
                        "expected": wanted[measure],
                        "got": got,
                        "ok": round(got, 2) == round(wanted[measure], 2),
                    }
                )
    return results


# ---------------------------------------------------------------------------
# Starvation and aging
# ---------------------------------------------------------------------------

# One low-priority process and ten better ones arriving behind it. This is the
# shape that starves a low priority process: there is always something more
# important to run.
STARVATION_PROCESSES = [("LOW", 1, 3, 5)] + [(f"P{i}", 2 * (i - 1), 2, 1) for i in range(1, 11)]


def starvation_demo(step=2):
    """The same processes twice: without aging, then with it.

    Without aging the low-priority process waits for every better process to
    finish, and nothing stops new ones from keeping it there. With aging its
    priority number drops by one for every `step` units it has waited, so it
    eventually becomes too important to pass over and it runs.

    Returns {without, with_aging}, each with the timeline, the rows, the
    criteria and the moment the low-priority process first reached the CPU.
    """
    low = STARVATION_PROCESSES[0][0]

    def summary(timeline, aged):
        rows = metrics(STARVATION_PROCESSES, timeline)
        low_row = next(row for row in rows if row["name"] == low)
        return {
            "aged": aged,
            "timeline": timeline,
            "rows": rows,
            "criteria": criteria(STARVATION_PROCESSES, timeline),
            "first_run": low_row["start"],
            "low_wait": low_row["wait"],
        }

    without = simulate_preemptive(STARVATION_PROCESSES, priority_pick)
    with_aging = simulate_preemptive(STARVATION_PROCESSES, aging_pick(step), track_waiting=True)
    return {
        "step": step,
        "without": summary(without, False),
        "with_aging": summary(with_aging, True),
    }


# ---------------------------------------------------------------------------
# The terminal version
# ---------------------------------------------------------------------------


def report(title, processes, timeline, quantum=None):
    print(title)

    cells = []
    for name, start, end in timeline:
        cells.append(f"{name or 'idle'} [{start}-{end}]")
    print("  CPU: " + "   ".join(cells))

    rows = metrics(processes, timeline)
    print("  {:<6}{:>8}{:>7}{:>9}{:>7}{:>8}{:>6}{:>12}{:>10}".format(
        "name", "arrival", "burst", "priority", "start", "finish", "wait", "turnaround", "response"))
    for r in rows:
        print("  {:<6}{:>8}{:>7}{:>9}{:>7}{:>8}{:>6}{:>12}{:>10}".format(
            r["name"], r["arrival"], r["burst"], r["priority"], r["start"], r["finish"],
            r["wait"], r["turnaround"], r["response"]))

    counted = criteria(processes, timeline)
    print("  average wait {:.2f}, average turnaround {:.2f}, average response {:.2f}".format(
        counted["avg_wait"], counted["avg_turnaround"], counted["avg_response"]))
    print("  CPU utilization {:.0%} ({} of {} units busy), throughput {:.2f} processes per unit, "
          "{} context switch(es)".format(
              counted["cpu_utilization"], counted["busy"], counted["span"],
              counted["throughput"], counted["context_switches"]))
    print()


def main():
    print("Input (name, arrival, burst, priority):")
    for job in as_jobs(PROCESSES):
        print(f"  {job['name']} arrives at {job['arrival']}, needs {job['burst']}, "
              f"priority {job['priority']}")
    print()

    quantum = 2
    for title, timeline in rule_runs(PROCESSES, quantum):
        report(title, PROCESSES, timeline, quantum)

    print("=== The lecture's cases ===")
    for row in check_cases():
        mark = "pass" if row["ok"] else "FAIL"
        print(f"  {mark}  {row['case']}: {row['rule']}, {row['measure']} "
              f"expected {row['expected']:.2f}, got {row['got']:.2f}")
    print()

    print("=== Starvation and aging ===")
    demo = starvation_demo()
    print(f"  without aging, {demo['without']['rows'][0]['name']} first runs at "
          f"{demo['without']['first_run']} and waits {demo['without']['low_wait']}")
    print(f"  with aging (priority improves every {demo['step']} units of waiting), it first runs at "
          f"{demo['with_aging']['first_run']} and waits {demo['with_aging']['low_wait']}")
    print()


if __name__ == "__main__":
    main()
