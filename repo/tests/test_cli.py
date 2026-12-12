import json

from scheduler.cli import main


def test_basic_and_pro_cli_modes(tmp_path):
    source = tmp_path / "input.json"
    basic_out = tmp_path / "basic.json"
    pro_out = tmp_path / "pro.json"
    source.write_text(json.dumps({
        "schema_version": "1.0",
        "teams": ["A", "B", "C", "D"],
        "legs": 1,
    }), encoding="utf-8")

    assert main(["--basic", "--input", str(source), "--output", str(basic_out), "--time-limit", "10"]) == 0
    basic = json.loads(basic_out.read_text(encoding="utf-8"))
    assert basic["status"] == "FEASIBLE"
    assert max(m["round"] for m in basic["matches"]) == 3

    assert main(["--pro", "--input", str(source), "--output", str(pro_out), "--time-limit", "10"]) == 0
    pro = json.loads(pro_out.read_text(encoding="utf-8"))
    assert pro["status"] == "FEASIBLE"
    assert max(m["round"] for m in pro["matches"]) == 6
    assert len(pro["matches"]) == 12
