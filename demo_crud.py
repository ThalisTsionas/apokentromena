from data_prep import load_dataset, preprocess_dataset, build_base_pool
from pastry import PastryNetwork
from chord_node import ChordNode
from peer import Peer


def print_header(title):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)


def main():
    # -----------------------------------------------------
    # Load + preprocess
    # -----------------------------------------------------
    df_raw = load_dataset()
    df_processed = preprocess_dataset(df_raw)
    base_df = build_base_pool(df_processed)

    # pick one movie for CRUD demo
    sample_row = base_df.iloc[1000]
    title = sample_row["title"]
    print_header(f"CRUD DEMO FOR TITLE: {title}")

    # -----------------------------------------------------
    # Setup peers
    # -----------------------------------------------------
    peer1 = Peer(1, df=base_df.iloc[0:0])
    peer2 = Peer(2, df=base_df.iloc[0:0])
    peer3 = Peer(3, df=base_df.iloc[0:0])

    # -----------------------------------------------------
    # Setup Chord ring
    # -----------------------------------------------------
    n1 = ChordNode(10, peer1)
    n1.join(None)

    n2 = ChordNode(50, peer2)
    n2.join(n1)

    n3 = ChordNode(200, peer3)
    n3.join(n1)

    # -----------------------------------------------------
    # Setup Pastry
    # -----------------------------------------------------
    pastry = PastryNetwork(m_digits=4)
    p1 = pastry.add_node(0x1A3F, peer1)
    p2 = pastry.add_node(0x4B22, peer2)
    p3 = pastry.add_node(0x93F0, peer3)

    # =====================================================
    # 1. INSERT
    # =====================================================
    print_header("1) INSERT")
    owner_chord = n1.insert_key(title, sample_row)
    owner_pastry = p1.insert_key(title, sample_row, pastry)

    print(f"Chord owner node: {owner_chord}")
    print(f"Pastry owner node: {owner_pastry}")

    # =====================================================
    # 2. LOOKUP
    # =====================================================
    print_header("2) LOOKUP")

    movie_chord = n1.lookup_key(title)
    movie_pastry = p1.lookup_key(title, pastry)

    print("Chord lookup result:")
    print(movie_chord)

    print("\nPastry lookup result:")
    print(movie_pastry)

    # =====================================================
    # 3. UPDATE
    # =====================================================
    print_header("3) UPDATE")
    updated_row = movie_chord.copy()
    updated_row["adult"] = True   # modify an attribute

    ok_chord = n1.update_key(title, updated_row)
    ok_pastry = p1.update_key(title, updated_row, pastry)

    print("Chord update success:", ok_chord)
    print("Pastry update success:", ok_pastry)

    print("\nLookup after update:")
    print(p1.lookup_key(title, pastry))

    # =====================================================
    # 4. DELETE
    # =====================================================
    print_header("4) DELETE")
    del_chord = n1.delete_key(title)
    del_pastry = p1.delete_key(title, pastry)

    print("Chord delete success:", del_chord)
    print("Pastry delete success:", del_pastry)

    print("\nLookup after delete:")
    print(p1.lookup_key(title, pastry))


if __name__ == "__main__":
    main()
