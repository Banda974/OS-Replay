"""
memory_demo.py - OS Replay, first small Memory example.

The idea in one line:
  a process needs ONE continuous piece of memory, not several small pieces
  added together. So free space can be "enough" on paper and still useless.

This file uses "first-fit" as an EXAMPLE policy (not a claim about the
course syllabus): scan the memory from the start and take the first free
hole that is big enough.

Nothing is installed, nothing is imported. Just run it.

How to change the example:
  - edit MEMORY to change the blocks (sizes are in the same unit, e.g. KB)
  - edit REQUESTS to change who asks for how much
  Keep the code below unchanged; it reads those two lists.

Not included yet (next steps): releasing memory when a process ends,
and joining two neighbouring free holes back into one bigger hole.
"""

# ---------------------------------------------------------------------------
# EDIT ME: the memory at the start.
#   free = True  -> this block is an empty hole
#   free = False -> this block is already occupied by something
# The order of the list is the order in memory (first item = address 0).
# ---------------------------------------------------------------------------
MEMORY = [
    {"name": "OS",      "size": 4, "free": False},
    {"name": "",        "size": 6, "free": True},   # hole 1
    {"name": "app-A",   "size": 3, "free": False},  # keeps hole 1 and hole 2 apart
    {"name": "",        "size": 4, "free": True},   # hole 2
    {"name": "drivers", "size": 2, "free": False},
]

# Who asks for memory, in order: (process name, units needed)
REQUESTS = [
    ("P1", 8),   # too big for every single hole -> should fail
    ("P2", 5),   # fits in the first hole of 6   -> should succeed
    ("P3", 4),   # fits exactly in the second hole of 4 -> should succeed
]
# ---------------------------------------------------------------------------


def units(n):
    """Small helper so messages read '1 unit' and '2 units'."""
    return "unit" if n == 1 else "units"


def show_memory(memory, title):
    """Print the memory block by block, with addresses and a small bar."""
    print(title)
    address = 0
    for block in memory:
        end = address + block["size"]
        if block["free"]:
            label = "(free)"
            bar = "." * block["size"]
        else:
            label = block["name"]
            bar = "#" * block["size"]
        print("  {:<6} {:<9} {:>2} {:<5} {}".format(
            "{}-{}".format(address, end), label, block["size"], units(block["size"]), bar))
        address = end

    holes = [block["size"] for block in memory if block["free"]]
    print("  total {} units, free {} {} in {} {}: {}".format(
        address, sum(holes), units(sum(holes)), len(holes),
        "hole" if len(holes) == 1 else "holes", holes))
    print()


def find_hole(memory, size):
    """Return the index of the first free block that can hold `size`.

    This is what makes the policy "first-fit": we stop at the first hole
    that is big enough, even if a later hole would fit more tightly.
    Returns None when no single hole is big enough.
    """
    for index, block in enumerate(memory):
        if block["free"] and block["size"] >= size:
            return index
    return None


def allocate(memory, name, size):
    """Try to place one process. Return True if it got memory.

    Important: the memory is only changed AFTER we know the request can be
    served, so a failed request leaves the layout exactly as it was.
    """
    if size <= 0:
        print("  {} asks for {} {}: ignored, a request must be bigger than 0.".format(name, size, units(size)))
        return False

    index = find_hole(memory, size)
    if index is None:
        print("  {} asks for {} {}: FAILED - no single free hole is that big.".format(name, size, units(size)))
        print("  Memory is unchanged.")
        return False

    # Work out where the hole starts, only for the message.
    start = sum(block["size"] for block in memory[:index])

    # The process takes the START of the hole, the rest of the hole stays free.
    hole = memory[index]
    hole["size"] = hole["size"] - size
    memory.insert(index, {"name": name, "size": size, "free": False})

    print("  {} asks for {} {}: OK - placed at {}-{}.".format(name, size, units(size), start, start + size))

    if hole["size"] == 0:
        # Exact fit: the hole is used up completely, so remove the empty block
        # instead of leaving a 0-unit block behind.
        memory.pop(index + 1)
        print("  The hole was exactly the right size, so it is gone.")
    else:
        print("  The hole still has {} {} free.".format(hole["size"], units(hole["size"])))
    return True


def main():
    print("=== OS Replay - Memory demo: contiguous allocation (first-fit example) ===")
    print()
    print("A process must sit in ONE continuous piece of memory.")
    print("Small pieces in different places cannot be added together for it.")
    print()

    memory = [dict(block) for block in MEMORY]   # copy, so the original list stays clean
    show_memory(memory, "Memory at the start:")

    succeeded = 0
    for name, size in REQUESTS:
        print("--- {} needs {} {} ---".format(name, size, units(size)))
        if allocate(memory, name, size):
            succeeded += 1
        show_memory(memory, "Memory now:")

    print("=== Summary ===")
    print("Requests: {} total, {} placed, {} rejected.".format(
        len(REQUESTS), succeeded, len(REQUESTS) - succeeded))
    holes = [block["size"] for block in memory if block["free"]]
    print("Free space at the end: {} {} in {} {}: {}".format(
        sum(holes), units(sum(holes)), len(holes),
        "hole" if len(holes) == 1 else "holes", holes))
    print()
    print("The rejected request is the lesson: free space that is split into")
    print("small holes can be useless for one big process. That is called")
    print("external fragmentation.")


if __name__ == "__main__":
    main()
