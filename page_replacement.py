"""OS Replay - step 2: page replacement.

The idea in one line:
  memory holds only a few pages at a time, so when a page that is not there
  is needed, one of the pages that IS there has to go. The rule that chooses
  which one is what "page replacement" means.

Same input, three rules:
  FIFO    : First In, First Out - the page that has been in memory the longest
            is the one that goes. It does not matter whether it was used a
            moment ago or never.
  LRU     : Least Recently Used - the page that has not been used for the
            longest time is the one that goes. A page used a moment ago is the
            last one to be thrown out.
  OPT     : Optimal - the page that will not be needed for the longest time is
            the one that goes. It is allowed to look at the references still to
            come, which no real system can do, so it is the best possible
            result rather than a rule you could run.

Run it with:  python page_replacement.py

Edit FRAMES and REFERENCES below to try your own example. FRAMES is how many
page slots memory has; REFERENCES is the order in which the running program
asks for pages (page numbers can repeat).
"""

FRAMES = 3

# The lecture's reference string. With 3 frames it gives 15 faults for FIFO,
# 12 for LRU and 9 for OPT, which is the check the page runs against these
# numbers.
REFERENCES = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]


def fifo_victim(frames, loaded_at, last_used, now):
    """The page that has been in memory the longest.

    loaded_at says when each page in memory was brought in, so the smallest
    number is the oldest one. Being used does not move a page forward in a
    FIFO queue, which is exactly why FIFO can throw out a page that is still
    needed.
    """
    return min(frames, key=lambda page: loaded_at[page])


def lru_victim(frames, loaded_at, last_used, now):
    """The page that has not been used for the longest time.

    last_used is updated on every reference, hit or miss, so a page that is
    being used keeps saving itself.
    """
    return min(frames, key=lambda page: last_used[page])


def opt_victim_for(references):
    """Optimal: throw out the page that will not be needed for the longest time.

    This is the one rule that is allowed to read the future. It looks at the
    references that are still to come, works out the next moment each page in
    memory is asked for, and throws out the page whose next use is furthest
    away. A page that is never asked for again is the first to go.

    When two pages are never used again, the one that has been in memory
    longest goes, which keeps the choice stable instead of arbitrary.

    No real system can run this: the future order of page references is not
    known in advance. It is here as the best possible result, the floor that
    FIFO and LRU are measured against.
    """
    def victim(frames, loaded_at, last_used, now):
        def next_use(page):
            for index in range(now + 1, len(references)):
                if references[index] == page:
                    return index
            return len(references) + 1      # never used again

        return max(frames, key=lambda page: (next_use(page), -loaded_at[page]))

    return victim


def simulate(references, frame_count, victim):
    """Walk the references and return one step for each of them.

    A step says what the reference was, whether it was a hit, what memory
    looked like before and after, and which page was thrown out.

    The steps are worked out from the references and the rule only, so the
    page can draw them without repeating the rule itself.
    """
    if frame_count < 1:
        raise ValueError("memory needs at least one frame")

    frames = []          # the page in each slot, in slot order
    loaded_at = {}       # page -> the step number when it was brought in
    last_used = {}       # page -> the step number when it was last asked for
    steps = []

    for index, page in enumerate(references):
        before = list(frames)
        hit = page in frames
        evicted = None

        if hit:
            last_used[page] = index
        elif len(frames) < frame_count:
            frames.append(page)
            loaded_at[page] = index
            last_used[page] = index
        else:
            evicted = victim(frames, loaded_at, last_used, index)
            frames[frames.index(evicted)] = page
            del loaded_at[evicted]
            del last_used[evicted]
            loaded_at[page] = index
            last_used[page] = index

        steps.append(
            {
                "number": index + 1,
                "page": page,
                "hit": hit,
                "evicted": evicted,
                "before": before,
                "after": list(frames),
            }
        )

    return steps


def totals(steps):
    """Hits, faults and the fault rate for one run."""
    hits = sum(1 for step in steps if step["hit"])
    faults = len(steps) - hits
    return {
        "hits": hits,
        "faults": faults,
        "references": len(steps),
        "fault_rate": (faults / len(steps)) if steps else 0.0,
    }


def rules(references=None):
    """The rules, with the sentence that explains each one.

    OPT needs the reference string to look ahead, so it is only offered when
    the caller passes one.
    """
    found = [
        ("FIFO", "The page that has been in memory the longest goes.", fifo_victim),
        ("LRU", "The page that has not been used for the longest time goes.", lru_victim),
    ]
    if references is not None:
        found.append(
            (
                "Optimal (OPT)",
                "The page that will not be needed for the longest time goes: the best possible result.",
                opt_victim_for(references),
            )
        )
    return found


# The lecture's page replacement test case: this string on 3 frames must give
# 15 faults for FIFO, 12 for LRU and 9 for OPT. The page runs it and compares.
SPEC_CASE = {
    "references": [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1],
    "frames": 3,
    "expected": {"FIFO": 15, "LRU": 12, "Optimal (OPT)": 9},
}


def check_spec_case():
    """Run the lecture's case and compare each rule with its expected count."""
    rows = []
    for title, _sentence, victim in rules(SPEC_CASE["references"]):
        faults = totals(simulate(SPEC_CASE["references"], SPEC_CASE["frames"], victim))["faults"]
        wanted = SPEC_CASE["expected"][title]
        rows.append({"rule": title, "expected": wanted, "got": faults, "ok": faults == wanted})
    return rows


def report(title, references, frame_count, steps):
    print(title)
    print("  references: " + ", ".join(str(page) for page in references))
    print("  frames: {}".format(frame_count))
    for step in steps:
        result = "hit  " if step["hit"] else "FAULT"
        frames = " | ".join(str(page) for page in step["after"])
        frames += " | " * (frame_count - len(step["after"]))
        thrown = "" if step["evicted"] is None else "  (out: {})".format(step["evicted"])
        print("  {:>2}. page {:>2}  {}  [{}]{}".format(
            step["number"], step["page"], result, frames.rstrip(" |"), thrown))

    counted = totals(steps)
    print("  {} hits, {} faults, fault rate {:.2f}".format(
        counted["hits"], counted["faults"], counted["fault_rate"]))
    print()


def main():
    print("=== OS Replay - Page replacement ===")
    print("Memory holds {} page(s) at a time.".format(FRAMES))
    print()
    for title, sentence, victim in rules(REFERENCES):
        report("{} - {}".format(title, sentence), REFERENCES, FRAMES,
               simulate(REFERENCES, FRAMES, victim))

    print("=== The lecture's test case ===")
    for row in check_spec_case():
        print("  {}  {}: expected {} faults, got {}".format(
            "pass" if row["ok"] else "FAIL", row["rule"], row["expected"], row["got"]))
    print()


if __name__ == "__main__":
    main()
