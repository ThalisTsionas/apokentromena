import random
from typing import List, Tuple

def run_experiments(titles: List[str], chord_entry_node, pastry_entry_node, pastry_network, N=100):
    """
    Τρέχει N random lookups και μετρά hops σε Chord και Pastry.
    titles: λίστα με movie titles από το base_df
    chord_entry_node: π.χ. n1
    pastry_entry_node: π.χ. pastry.get_node(id1)
    pastry_network: PastryNetwork object
    """

    chord_hops = []
    pastry_hops = []

    sampled_titles = random.sample(titles, N)

    for title in sampled_titles:

        # ----- Chord -----
        result_chord, hops_chord = chord_entry_node.lookup_key(title, count_hops=True)
        chord_hops.append(hops_chord)

        # ----- Pastry -----
        result_pastry, hops_pastry = pastry_entry_node.lookup_key(title, pastry_network, count_hops=True)
        pastry_hops.append(hops_pastry)

    # ---- summary ----
    def stats(arr: List[int]) -> Tuple[float, int, int]:
        return (sum(arr)/len(arr), min(arr), max(arr))

    chord_avg, chord_min, chord_max = stats(chord_hops)
    pastry_avg, pastry_min, pastry_max = stats(pastry_hops)

    print("\n================ EXPERIMENT RESULTS ================")
    print(f"Queries tested: {N}")

    print("\n--- Chord ---")
    print(f"Avg hops = {chord_avg:.3f}")
    print(f"Min hops = {chord_min}")
    print(f"Max hops = {chord_max}")

    print("\n--- Pastry ---")
    print(f"Avg hops = {pastry_avg:.3f}")
    print(f"Min hops = {pastry_min}")
    print(f"Max hops = {pastry_max}")

    print("====================================================")

    return {
        "chord": chord_hops,
        "pastry": pastry_hops
    }
