from qkd import run_bb84

def test_clean_channel_gives_matching_keys():
    r = run_bb84()
    assert r.secure and r.qber == 0 and r.alice_key == r.bob_key

def test_eavesdropper_is_detected():
    r = run_bb84(eavesdrop=True)
    assert not r.secure and r.qber > 0.11 and r.alice_key is None
