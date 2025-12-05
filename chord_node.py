from __future__ import annotations
from typing import Optional
from peer import Peer
import hashlib


def simple_hash(key: str, m_bits: int = 8) -> int:
    """Μετατρέπει string title σε αριθμό στο Chord ring."""
    h = int(hashlib.sha1(key.encode()).hexdigest(), 16)
    return h % (2 ** m_bits)


def in_interval_open_closed(x: int, a: int, b: int, modulo: int) -> bool:
    """
    True αν x ∈ (a, b] στο κυκλικό διάστημα mod M.
    Χρησιμοποιείται για successor responsibility.
    """
    if a < b:
        return a < x <= b
    elif a > b:
        return x > a or x <= b
    else:
        # a == b σημαίνει ότι καλύπτουμε όλο το δαχτυλίδι.
        return True


class ChordNode:
    """
    Chord node χωρίς finger table (linear routing).
    Υποστηρίζει:
        - join()
        - find_successor()
        - insert_key()
        - lookup_key()
        - delete_key()
        - update_key()
    """

    def __init__(self, node_id: int, peer: Optional[Peer] = None, m_bits: int = 8):
        self.id: int = node_id
        self.peer: Optional[Peer] = peer
        self.m_bits = m_bits
        self.modulo = 2 ** m_bits

        self.successor: ChordNode = self
        self.predecessor: ChordNode = self

    # ----------------------------------------------------------------------
    # JOIN NETWORK
    # ----------------------------------------------------------------------
    def join(self, existing_node: Optional["ChordNode"] = None):
        """
        Αν είμαι ο πρώτος -> successor = self.
        Αλλιώς βρίσκω successor μέσω του existing_node.
        """
        if existing_node is None:
            self.successor = self
            self.predecessor = self
            return

        succ = existing_node.find_successor(self.id)
        pred = succ.predecessor

        # Σύνδεση στο δαχτυλίδι
        self.successor = succ
        self.predecessor = pred

        pred.successor = self
        succ.predecessor = self

    # ----------------------------------------------------------------------
    # ROUTING (linear)
    # ----------------------------------------------------------------------
    def find_successor(self, key_id: int, hops: Optional[list] = None) -> "ChordNode":
        """
        Επιστρέφει τον node που είναι responsible για το key_id.
        Hops: μετρητής για evaluation.
        """
        if hops is not None:
            hops.append(self.id)

        # Δαχτυλίδι με 1 node
        if self == self.successor:
            return self

        # Check if key belongs to successor
        if in_interval_open_closed(key_id, self.id, self.successor.id, self.modulo):
            return self.successor

        # Otherwise forward
        return self.successor.find_successor(key_id, hops)

    # ----------------------------------------------------------------------
    # DHT INSERT
    # ----------------------------------------------------------------------
    def insert_key(self, title: str, row):
        """Εισάγει μια ταινία στον successor του hash(title)."""
        key_id = simple_hash(title, self.m_bits)
        owner = self.find_successor(key_id)

        if owner.peer is None:
            raise RuntimeError(f"Node {owner.id} does not have a peer!")

        owner.peer.insert_movie(row)
        return owner.id

    # ----------------------------------------------------------------------
    # DHT LOOKUP
    # ----------------------------------------------------------------------
    def lookup_key(self, title: str, count_hops: bool = False):
        """
        Αναζήτηση ταινίας στο δίκτυο.
        count_hops=True -> επιστρέφει (movie_row, hops_count)
        """
        key_id = simple_hash(title, self.m_bits)
        hops = [] if count_hops else None

        owner = self.find_successor(key_id, hops)

        if owner.peer is None:
            return None if not count_hops else (None, len(hops))

        movie = owner.peer.lookup(title)

        if count_hops:
            return movie, len(hops)

        return movie

    # ----------------------------------------------------------------------
    # DHT DELETE
    # ----------------------------------------------------------------------
    def delete_key(self, title: str):
        key_id = simple_hash(title, self.m_bits)
        owner = self.find_successor(key_id)

        if owner.peer is None:
            return False

        return owner.peer.delete_movie(title)

    # ----------------------------------------------------------------------
    # DHT UPDATE
    # ----------------------------------------------------------------------
    def update_key(self, title: str, new_row):
        key_id = simple_hash(title, self.m_bits)
        owner = self.find_successor(key_id)

        if owner.peer is None:
            return False

        return owner.peer.update_movie(title, new_row)

    # ----------------------------------------------------------------------
    def __repr__(self):
        return f"<ChordNode id={self.id}>"
