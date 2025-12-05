from data_prep import (
    load_dataset,
    preprocess_dataset,
    build_base_pool,
)

from peer import Peer
from pastry import PastryNetwork
from chord_node import ChordNode
from experiments import run_experiments


def main():

    # -----------------------------------------------------
    # 1. LOAD + PREPROCESS DATA
    # -----------------------------------------------------
    df_raw = load_dataset()
    df_processed = preprocess_dataset(df_raw)
    base_df = build_base_pool(df_processed)

    print("[INFO] Dataset ready.")
    print("[INFO] Base pool size:", len(base_df))

    # -----------------------------------------------------
    # 2. CREATE PEERS (κάθε Pastry/Chord node έχει ένα peer)
    # -----------------------------------------------------
    peer1 = Peer(peer_id=1, df=base_df.iloc[0:0])
    peer2 = Peer(peer_id=2, df=base_df.iloc[0:0])
    peer3 = Peer(peer_id=3, df=base_df.iloc[0:0])

    # -----------------------------------------------------
    # 3. CREATE CHORD RING (3 nodes)
    # -----------------------------------------------------
    n1_chord = ChordNode(10, peer=peer1)
    n1_chord.join(None)

    n2_chord = ChordNode(50, peer=peer2)
    n2_chord.join(n1_chord)

    n3_chord = ChordNode(200, peer=peer3)
    n3_chord.join(n1_chord)

    chord_nodes = [n1_chord, n2_chord, n3_chord]

    print("[INFO] Chord ring initialized with nodes:",
          [node.id for node in chord_nodes])

    # -----------------------------------------------------
    # 4. CREATE PASTRY NETWORK (3 nodes)
    # -----------------------------------------------------
    pastry = PastryNetwork(m_digits=4, leaf_set_size=4)

    n1_pastry = pastry.add_node(0x1A3F, peer=peer1)
    n2_pastry = pastry.add_node(0x4B22, peer=peer2)
    n3_pastry = pastry.add_node(0x93F0, peer=peer3)

    print("[INFO] Pastry ring initialized with nodes:",
          [hex(n.node_id) for n in pastry.all_nodes()])

    # -----------------------------------------------------
    # 5. INSERT MOVIES INTO BOTH DHTs
    # -----------------------------------------------------
    print("\n[INFO] Distributing movies into the Chord & Pastry DHTs...")

    for idx, row in base_df.iterrows():
        title = row["title"]

        # --- Chord insertion ---
        n1_chord.insert_key(title, row)

        # --- Pastry insertion ---
        n1_pastry.insert_key(title, row, pastry)

        if idx % 50000 == 0 and idx > 0:
            print(f"  Inserted {idx} movies...")

    # -----------------------------------------------------
    # 6. PRINT LOAD PER PEER
    # -----------------------------------------------------
    print("\n[INFO] Final movie distribution:")
    for p in [peer1, peer2, peer3]:
        print(f"  Peer {p.peer_id}: {len(p.df)} movies")

    # -----------------------------------------------------
    # 7. RUN EXPERIMENTS (100 LOOKUPS)
    # -----------------------------------------------------
    titles = list(base_df["title"].unique())

    results = run_experiments(
        titles=titles,
        chord_entry_node=n1_chord,
        pastry_entry_node=n1_pastry,
        pastry_network=pastry,
        N=100,
    )


if __name__ == "__main__":
    main()
