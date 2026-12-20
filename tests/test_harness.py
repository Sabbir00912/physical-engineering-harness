import sys; sys.path.insert(0, ".")
from harness import Harness, Task, beam_reactions, ohm, torque

def test_beam():
    r = beam_reactions(6, 10000); assert r["R_left_N"] == r["R_right_N"] == 5000
    assert r["M_max_Nm"] == 15000
def test_ohm():
    r = ohm(voltage_v=12, resistance_ohm=4); assert r["I_A"] == 3 and r["P_W"] == 36
def test_torque():
    assert abs(torque(1000, 1000)["torque_Nm"] - 9.549) < 0.01
def test_run_verified(tmp_path=None):
    out = Harness("artifacts").run(Task("t1","electrical","12V 4ohm",
        {"tools":["ohm"],"ohm":{"voltage_v":12,"resistance_ohm":4}}))
    assert out["verified"] and out["results"]["ohm"]["I_A"] == 3
def test_bad_domain():
    try: Task("x","cooking","hi").validate(); assert False
    except AssertionError: pass
