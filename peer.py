from __future__ import annotations
import pandas as pd
from r_tree import RTree


class Peer:
    """
    Ένας peer κρατάει:
        - ένα peer_id
        - τοπικό DataFrame με movies
        - έναν R-tree index (popularity, vote_average)
    Υποστηρίζει:
        - insert_movie
        - delete_movie
        - update_movie
        - lookup(title)
    """

    def __init__(self, peer_id: int, df: pd.DataFrame):
        self.peer_id = peer_id
        self.df = df.reset_index(drop=True)

        # Φτιάχνουμε τον RTree index
        self.index = RTree(max_entries=16)
        self._build_index()

    # ----------------------------------------------------
    # BUILD TREE ON INITIAL DATA
    # ----------------------------------------------------
    def _build_index(self):
        """Χτίζει το αρχικό R-tree πάνω στα δεδομένα."""
        for idx, row in self.df.iterrows():
            pop = float(row["popularity"])
            vote = float(row["vote_average"])
            bbox = (pop, vote, pop, vote)
            self.index.insert(idx, bbox)

    # ----------------------------------------------------
    # LOOKUP
    # ----------------------------------------------------
    def lookup(self, title: str):
        """Return the row of the movie with the exact title (local search)."""
        match = self.df[self.df["title"] == title]
        if match.empty:
            return None
        return match.iloc[0]

    # ----------------------------------------------------
    # INSERT
    # ----------------------------------------------------
    def insert_movie(self, row: pd.Series):
        """
        Inserts a movie locally and updates R-tree.
        row: μια pd.Series με όλα τα Movie fields.
        """
        idx = len(self.df)
        self.df.loc[idx] = row

        pop = float(row["popularity"])
        vote = float(row["vote_average"])
        bbox = (pop, vote, pop, vote)

        self.index.insert(idx, bbox)
        return True

    # ----------------------------------------------------
    # DELETE
    # ----------------------------------------------------
    def delete_movie(self, title: str):
        """
        Διαγράφει μια ταινία local (και αναδημιουργεί index).
        Απλό, καθαρό, ασφαλές.
        """
        match = self.df[self.df["title"] == title]
        if match.empty:
            return False

        drop_idx = match.index[0]
        self.df = self.df.drop(index=drop_idx).reset_index(drop=True)

        # Μετά από διαγραφή, ξαναφτιάχνουμε index
        self.index = RTree(max_entries=16)
        self._build_index()

        return True

    # ----------------------------------------------------
    # UPDATE
    # ----------------------------------------------------
    def update_movie(self, title: str, new_row: pd.Series):
        """
        Αντικαθιστά μια τοπική ταινία με νέα στοιχεία.
        """
        match = self.df[self.df["title"] == title]
        if match.empty:
            return False

        idx = match.index[0]
        self.df.loc[idx] = new_row

        # Rebuild index (μικρό κόστος, αλλά ασφαλές)
        self.index = RTree(max_entries=16)
        self._build_index()

        return True

    # ----------------------------------------------------
    def __repr__(self):
        return f"<Peer id={self.peer_id} size={len(self.df)}>"
