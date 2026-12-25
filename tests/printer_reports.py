"""Reports of printers as they send them, for the tests of the printer functions, and a printer that keeps what it is sent.

h2c() is the idle state of a real H2C (firmware 01.03), a1() that of an A1 without the newer protocol, both without serials.
"""
import copy

from helper import mock_printer, tray

SERIAL = {"A1": "039TEST", "H2C": "31BTEST", "P1S": "01PTEST", "X1 Carbon": "00MTEST"}


def slot(i, fid="GFA00", **k) -> dict:
    return tray(i, tray_info_idx=fid, cali_idx=-1, nozzle_temp_min="190", nozzle_temp_max="230", **k)


def a1(**k) -> dict:
    return {"gcode_state": "IDLE", "print_error": 0, "hms": [], "flag3": 1794702, "home_flag": 1 << 10 | 1 << 18 | 1 << 17 | 1 << 29 | 1 << 28,
            "nozzle_type": "stainless_steel", "nozzle_diameter": "0.4", "cali_version": 3, "job_id": "0", "subtask_id": "0", "s_obj": [],
            "ams": {"ams": [{"id": "0", "info": "2", "tray": [slot(i) for i in range(4)]}], "tray_exist_bits": "f", "tray_now": "255",
                    "insert_flag": True, "power_on_flag": False}, **k}


def h2c(**k) -> dict:
    noz = lambda i, d=0.4, t="HS01": {"id": i, "type": t, "diameter": d, "stat": 0, "wear": 0, "tm": 0, "fila_id": "", "color_m": [], "sn": f"N{i}"}
    return {"gcode_state": "FINISH", "print_error": 0, "hms": [], "job_id": "0", "cfg": "C0281FDA9B", "fun": "14027FF18FFF9CB7", "fun2": "10002013FF",
            "aux": "22101004", "stat": "640258000", "home_flag": -1067098728, "cali_version": 0, "ver": "20008", "xcam": {"cfg": 1797559},
            "nozzle_type": "HS01-0.4", "nozzle_diameter": "0.4", "ams_status": 2048, "ams_rfid_status": 0,
            "ams": {"ams": [{"id": "0", "info": "11002E03", "tray": [slot(i, "GFG03", state=11) for i in range(4)]}], "insert_flag": True,
                    "power_on_flag": True, "cali_id": 255, "cali_stat": 0, "tray_exist_bits": "f", "tray_now": "255"},
            "vir_slot": [{"id": "254", "cali_idx": -1}, {"id": "255", "cali_idx": -1}],
            "device": {"extruder": {"info": [{"id": 0, "info": 1545, "stat": 2048, "filam_bak": [], "temp": 25}, {"id": 1, "info": 1048, "stat": 0, "filam_bak": [], "temp": 25}],
                                    "state": 32770},
                       "nozzle": {"info": [noz(0), noz(1), noz(16, 0.2, "HS00"), noz(17, 0.6), noz(18), noz(19, 0.4, "HS00"), noz(20)],
                                  "exist": 2031619, "src_id": 21, "tar_id": 21, "state": 0},
                       "holder": {"info": 1, "pos": 3, "stat": 0, "job": 0, "step": [0]},
                       "fila_switch": {"in": [-1, -1], "out": [0, 0], "info": 0, "stat": 0}},
            "upgrade_state": {"status": "IDLE", "new_version_state": 0, "dis_state": 0}, "err": "0", **k}


def printer(model: str, raw: dict):
    """The printer t and the list of what it is sent (without the running number)."""
    t, sent = mock_printer("p1", {"print": copy.deepcopy(raw)}), []
    t._serial = SERIAL[model]

    def request(payload, wait=4, shown=None):
        sent.append(copy.deepcopy(payload))
        return {"ok": True, "reason": ""}
    t.request = request
    return t, sent
