import pandas as pd

from scripts.import_dataset_panels import FAULT_CLASSES, select_dataset_cases


def test_selects_reproducible_unique_observations_from_each_test_class(tmp_path):
    rows = []
    for split in ("train", "test"):
        for fault_class in FAULT_CLASSES:
            for index in range(3):
                rows.append({
                    "timestamp": f"2026-01-01 00:{index:02d}:00",
                    "voltage": 10 + index,
                    "current": 2 + index,
                    "power": 20 + index,
                    "temperature": 35 + index,
                    "irradiance": 500 + index,
                    "rated_power": 100,
                    "fault_class": fault_class,
                    "split": split,
                })
    dataset_path = tmp_path / "dataset.csv"
    pd.DataFrame(rows).to_csv(dataset_path, index=False)

    selected = select_dataset_cases(dataset_path)
    selected_again = select_dataset_cases(dataset_path)

    assert len(selected) == 10
    assert [row["timestamp"] for row in selected] == [row["timestamp"] for row in selected_again]
    assert {row["split"] for row in selected} == {"test"}
    assert {fault_class: sum(row["fault_class"] == fault_class for row in selected)
            for fault_class in FAULT_CLASSES} == {fault_class: 2 for fault_class in FAULT_CLASSES}
