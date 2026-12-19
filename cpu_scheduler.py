"""OS Replay - step 1: CPU scheduling.

Same input, three rules:
  FCFS : First Come, First Served - the process that arrived first runs first.
  SJF  : Shortest Job First, non-preemptive - among the processes already
         waiting, the one with the shortest burst runs next. A running
         process is never interrupted.
  SRTF : Shortest Remaining Time First, preemptive - the same "shortest wins"
         idea, but asked again at every unit of time. If a process that has
         just arrived needs less time than the running one has left, it takes
         the CPU and the running one waits. This is the preemptive version
         of SJF, and the running process can end up in several pieces.
  RR   : Round Robin - no process is special. Each one gets at most `quantum`
         units of time in turn, then it goes to the back of the queue and the
         next one runs. Nobody waits for a long job to finish.

Run it with:  python cpu_scheduler.py

Edit PROCESSES below to try your own example. Each line is
(name, arrival time, burst time). Names must be unique.
"""

PROCESSES = [
    ("A", 0, 8),   # name, arrival, burst
    ("B", 1, 4),
    ("C", 2, 1),
]


def simulate(processes, pick):
    """Run the CPU and return a timeline of (name, start, end).

    name is None for an idle gap. pick(ready) chooses which process runs
    next from the ones that have already arrived. Whoever is picked runs to
    the end, so a process appears in exactly one piece.
    """
    waiting = [
        {"name": name, "arrival": arrival, "burst": burst, "order": i}
        for i, (name, arrival, burst) in enumerate(processes)
    ]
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


def simulate_preemptive(processes, pick):
    """Run the CPU one unit of time at a time, so a process can be interrupted.

    Returns the same shape as simulate(): a timeline of (name, start, end),
    with name None for an idle gap. The difference is that the same process
    can appear in several pieces, because it can be paused and resumed.

    pick(ready) is asked again at every unit of time, not once per process.
    Each candidate carries "left" (the time it still needs) as well as
    "burst", "arrival" and "order", so a pick function can compare what is
    left instead of what was asked for at the start.
    """
    jobs = [
        {"name": name, "arrival": arrival, "burst": burst, "left": burst, "order": i}
        for i, (name, arrival, burst) in enumerate(processes)
    ]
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

    jobs = [
        {"name": name, "arrival": arrival, "burst": burst, "left": burst, "order": i}
        for i, (name, arrival, burst) in enumerate(processes)
    ]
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
    for name, arrival, burst in processes:
        pieces = [(start, end) for n, start, end in timeline if n == name]
        start = min(s for s, _end in pieces)
        finish = max(end for _start, end in pieces)
        turnaround = finish - arrival
        rows.append(
            {
                "name": name,
                "arrival": arrival,
                "burst": burst,
                "start": start,
                "finish": finish,
                "wait": turnaround - burst,
                "turnaround": turnaround,
                "response": start - arrival,
            }
        )
    return rows


def report(title, processes, timeline):
    print(title)

    cells = []
    for name, start, end in timeline:
        cells.append(f"{name or 'idle'} [{start}-{end}]")
    print("  CPU: " + "   ".join(cells))

    rows = metrics(processes, timeline)
    print("  {:<6}{:>8}{:>7}{:>7}{:>8}{:>6}{:>12}{:>10}".format(
        "name", "arrival", "burst", "start", "finish", "wait", "turnaround", "response"))
    for r in rows:
        print("  {:<6}{:>8}{:>7}{:>7}{:>8}{:>6}{:>12}{:>10}".format(
            r["name"], r["arrival"], r["burst"], r["start"], r["finish"],
            r["wait"], r["turnaround"], r["response"]))

    count = len(rows)
    print("  average wait {:.2f}, average turnaround {:.2f}, average response {:.2f}".format(
        sum(r["wait"] for r in rows) / count,
        sum(r["turnaround"] for r in rows) / count,
        sum(r["response"] for r in rows) / count,
    ))
    print()


def main():
    print("Input (name, arrival, burst):")
    for name, arrival, burst in PROCESSES:
        print(f"  {name} arrives at {arrival}, needs {burst}")
    print()

    report("FCFS", PROCESSES, simulate(PROCESSES, fcfs_pick))
    report("SJF (non-preemptive)", PROCESSES, simulate(PROCESSES, sjf_pick))
    report("SRTF (preemptive)", PROCESSES, simulate_preemptive(PROCESSES, srtf_pick))
    report("Round Robin (quantum 2)", PROCESSES, simulate_round_robin(PROCESSES, 2))


if __name__ == "__main__":
    main()
