from __future__ import annotations

from typing import Optional, Dict, List
from dataclasses import dataclass, field
import hashlib

from peer import Peer


# ----------------------------------------------------------------------
# ΒΟΗΘΗΤΙΚΕΣ ΣΥΝΑΡΤΗΣΕΙΣ
# ----------------------------------------------------------------------

def simple_hash_hex(key: str, m_digits: int = 4) -> int:
    """
    Hash με SHA-1, επιστρέφει ακέραιο στο [0, 16^m_digits - 1].
    Χρησιμοποιούμε τους πρώτους m hex digits.
    """
    h = hashlib.sha1(key.encode()).hexdigest()  # hex string 40 chars
    prefix = h[:m_digits]                       # π.χ. "1af3"
    return int(prefix, 16)


def common_prefix_length(a_hex: str, b_hex: str) -> int:
    """
    Μήκος κοινού prefix μεταξύ δύο hex strings.
    """
    n = min(len(a_hex), len(b_hex))
    for i in range(n):
        if a_hex[i] != b_hex[i]:
            return i
    return n


# ----------------------------------------------------------------------
# PastryNetwork: κρατά όλους τους nodes & χτίζει leaf sets + routing tables
# ----------------------------------------------------------------------

class PastryNetwork:
    """
    Global προσομοίωση Pastry overlay.
    Κρατάει:
        - base = 16 (hex)
        - m_digits = πόσα hex digits στο ID space
        - nodes: id -> PastryNode
    """

    def __init__(self, m_digits: int = 4, leaf_set_size: int = 4):
        self.base = 16
        self.m_digits = m_digits
        self.leaf_set_size = leaf_set_size
        self.nodes: Dict[int, PastryNode] = {}

    def add_node(self, node_id: int, peer: Optional[Peer] = None) -> "PastryNode":
        """
        Δημιουργεί νέο PastryNode με δοσμένο ID και προαιρετικό Peer.
        Μετά την προσθήκη, ξαναχτίζει leaf sets & routing tables.
        """
        if node_id in self.nodes:
            raise ValueError(f"Node id {node_id} already exists in Pastry network!")

        node = PastryNode(node_id=node_id,
                          peer=peer,
                          base=self.base,
                          m_digits=self.m_digits)
        self.nodes[node_id] = node

        # Χτίζουμε leaf set + routing για όλους
        self._rebuild_all()
        return node

    def _rebuild_all(self):
        """
        Απλή (αλλά καθαρή) λύση:
        κάθε φορά που αλλάζει το δίκτυο, ξαναχτίζουμε
        leaf sets + routing tables με βάση τα υπάρχοντα nodes.
        """
        sorted_ids = sorted(self.nodes.keys())
        for node_id, node in self.nodes.items():
            node.rebuild_leaf_set(sorted_ids, self.leaf_set_size)
        for node_id, node in self.nodes.items():
            node.rebuild_routing_table(self.nodes)

    def get_node(self, node_id: int) -> "PastryNode":
        return self.nodes[node_id]

    def all_nodes(self) -> List["PastryNode"]:
        return list(self.nodes.values())


# ----------------------------------------------------------------------
# PastryNode
# ----------------------------------------------------------------------

@dataclass
class PastryNode:
    """
    Pastry Node με:
        - node_id (ακέραιος ID)
        - peer (για local data / RTree)
        - base = 16
        - m_digits = μήκος hex ID (π.χ. 4)
        - leaf_set: λίστα από IDs κοντινών κόμβων
        - routing_table: λίστα από rows (prefix level) x base entries (IDs)
    """

    node_id: int
    peer: Optional[Peer] = None
    base: int = 16
    m_digits: int = 4

    leaf_set: List[int] = field(default_factory=list)
    routing_table: List[List[Optional[int]]] = field(default_factory=list)

    def __post_init__(self):
        # hex ID με μηδενικά μπροστά
        self.id_hex = f"{self.node_id:0{self.m_digits}x}"
        # αρχικοποίηση routing_table
        self.routing_table = [
            [None for _ in range(self.base)] for _ in range(self.m_digits)
        ]

    # ------------------------------------------------------------------
    # LEAF SET & ROUTING TABLE REBUILD
    # ------------------------------------------------------------------
    def rebuild_leaf_set(self, sorted_ids: List[int], leaf_set_size: int):
        """
        Χτίζει leaf set με βάση το global sorted list των node IDs.
        Leaf set = κοντινοί "γειτονικοί" κόμβοι (numeric distance).
        """
        if len(sorted_ids) <= 1:
            self.leaf_set = []
            return

        # Βρίσκουμε τη θέση μας
        idx = sorted_ids.index(self.node_id)
        L = leaf_set_size

        neighbors = []
        # κοιτάμε L/2 αριστερά και L/2 δεξιά (κυκλικά)
        half = L // 2

        n = len(sorted_ids)
        for i in range(1, half + 1):
            neighbors.append(sorted_ids[(idx - i) % n])
            neighbors.append(sorted_ids[(idx + i) % n])

        # αφαιρούμε duplicates + ταξινόμηση
        neighbors = sorted(set(neighbors))
        self.leaf_set = neighbors

    def rebuild_routing_table(self, nodes: Dict[int, "PastryNode"]):
        """
        Χτίζει το routing table του node με βάση όλους τους άλλους nodes.
        Για κάθε άλλον node:
          - βρίσκουμε το prefix length
          - συμπληρώνουμε entry στο αντίστοιχο row/column,
            αν δεν υπάρχει ήδη καλύτερος υποψήφιος.
        """
        # clear
        self.routing_table = [
            [None for _ in range(self.base)] for _ in range(self.m_digits)
        ]

        for other_id, other in nodes.items():
            if other_id == self.node_id:
                continue

            other_hex = other.id_hex
            pref_len = common_prefix_length(self.id_hex, other_hex)
            if pref_len >= self.m_digits:
                continue  # identical id in this simplified space (σπάνιο)

            col_digit = int(other_hex[pref_len], self.base)
            current = self.routing_table[pref_len][col_digit]

            if current is None:
                self.routing_table[pref_len][col_digit] = other_id
            else:
                # προαιρετικά: μπορούμε να κρατήσουμε αυτόν που είναι πιο κοντά
                # numeric distance
                if abs(other_id - self.node_id) < abs(current - self.node_id):
                    self.routing_table[pref_len][col_digit] = other_id

    # ------------------------------------------------------------------
    # ROUTING
    # ------------------------------------------------------------------
    def route(self, key_id: int, network: PastryNetwork, hops: Optional[List[int]] = None) -> "PastryNode":
        """
        Pastry routing (loop-safe):
          - leaf set routing όπου γίνεται
          - routing table (prefix-based) αν βοηθά
          - fallback σε πιο κοντινό γνωστό κόμβο
        Περιέχει έλεγχο για να μην μπαίνει σε άπειρο loop.
        """
        if hops is not None:
            hops.append(self.node_id)

        # Αν μόνος στο δίκτυο
        if len(network.nodes) == 1:
            return self

        def dist(a: int, b: int) -> int:
            return abs(a - b)

        current = self
        visited = set()

        # safety limit: max 20 βήματα routing
        for _ in range(20):
            visited.add(current.node_id)

            # 1) Leaf set routing στο current
            all_leaf = current.leaf_set + [current.node_id]
            min_leaf, max_leaf = min(all_leaf), max(all_leaf)

            if min_leaf <= key_id <= max_leaf:
                # διάλεξε τον πιο κοντινό node στο key_id
                best_id = min(all_leaf, key=lambda nid: dist(nid, key_id))
                return network.get_node(best_id)

            # 2) Routing table (prefix-based)
            key_hex = f"{key_id:0{current.m_digits}x}"
            pref_len = common_prefix_length(current.id_hex, key_hex)

            if pref_len < current.m_digits:
                col = int(key_hex[pref_len], current.base)
                next_id = current.routing_table[pref_len][col]

                if next_id is not None:
                    next_node = network.get_node(next_id)

                    # Αν έχουμε ξαναπάει εκεί -> loop, σταμάτα
                    if next_node.node_id in visited:
                        return current

                    # Αν δεν βελτιώνει την απόσταση -> σταμάτα
                    if dist(next_node.node_id, key_id) >= dist(current.node_id, key_id):
                        return current

                    current = next_node
                    if hops is not None:
                        hops.append(current.node_id)
                    continue

            # 3) Fallback: ψάξε ανάμεσα σε όλους τους γνωστούς κόμβους (leaf + routing)
            known_ids = set(current.leaf_set)
            for row in current.routing_table:
                for nid in row:
                    if nid is not None:
                        known_ids.add(nid)

            if not known_ids:
                return current

            best_id = min(known_ids, key=lambda nid: dist(nid, key_id))
            best_node = network.get_node(best_id)

            # αν ξαναπάμε σε ήδη visited ή δεν βελτιώνεται η απόσταση -> σταμάτα
            if best_node.node_id in visited:
                return current
            if dist(best_id, key_id) >= dist(current.node_id, key_id):
                return current

            current = best_node
            if hops is not None:
                hops.append(current.node_id)

        # αν ξεπεράσουμε τα 20 βήματα, απλά γυρνάμε τον καλύτερο που έχουμε
        return current

    # ------------------------------------------------------------------
    # DHT style operations (insert / lookup / delete / update)
    # ------------------------------------------------------------------
    def insert_key(self, title: str, row, network: PastryNetwork) -> int:
        """
        Εισάγει μια ταινία στο Pastry overlay.
        Χρησιμοποιούμε Pastry routing για να βρούμε τον responsible node
        (με βάση hash(title) σε hex space).
        """
        key_id = simple_hash_hex(title, self.m_digits)
        owner = self.route(key_id, network, hops=None)

        if owner.peer is None:
            raise RuntimeError(f"Pastry node {owner.node_id} has no peer!")

        owner.peer.insert_movie(row)
        return owner.node_id

    def lookup_key(self, title: str, network: PastryNetwork, count_hops: bool = False):
        key_id = simple_hash_hex(title, self.m_digits)
        hops_list: Optional[List[int]] = [] if count_hops else None

        owner = self.route(key_id, network, hops=hops_list)

        if owner.peer is None:
            return (None, len(hops_list) if hops_list is not None else 0) if count_hops else None

        movie = owner.peer.lookup(title)
        if count_hops:
            return movie, len(hops_list) if hops_list is not None else 0
        return movie

    def delete_key(self, title: str, network: PastryNetwork) -> bool:
        key_id = simple_hash_hex(title, self.m_digits)
        owner = self.route(key_id, network, hops=None)

        if owner.peer is None:
            return False
        return owner.peer.delete_movie(title)

    def update_key(self, title: str, new_row, network: PastryNetwork) -> bool:
        key_id = simple_hash_hex(title, self.m_digits)
        owner = self.route(key_id, network, hops=None)

        if owner.peer is None:
            return False
        return owner.peer.update_movie(title, new_row)

    # ------------------------------------------------------------------
    def __repr__(self):
        return f"<PastryNode id={self.node_id} hex={self.id_hex}>"
