import os

from src.config import load_config, PROJECT_ROOT


def test_defaults_present_when_no_file(tmp_path):
    cfg = load_config(tmp_path / "missing.yaml")
    assert cfg["worksheet_name"] == "Applications"
    assert cfg["lookback_days"] == 2


def test_user_values_override_defaults(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text('sheet_id: "ABC123"\nworksheet_name: "Jobs"\n', encoding="utf-8")
    cfg = load_config(path)
    assert cfg["sheet_id"] == "ABC123"
    assert cfg["worksheet_name"] == "Jobs"


def test_paths_resolved_to_absolute_under_project_root(tmp_path):
    cfg = load_config(tmp_path / "missing.yaml")
    assert os.path.isabs(cfg["xlsx_path"])
    assert str(PROJECT_ROOT) in cfg["xlsx_path"]
    assert cfg["xlsx_path"].endswith("applications.xlsx")
