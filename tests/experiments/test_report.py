from experiments import report


def test_report_table_has_one_row_per_model_and_keeps_own_rows():
    table = report.load()
    assert set(table) == set(report.AUTOMATA)
    for automaton, by_n in table.items():
        assert sorted(by_n) == list(report.HORIZONS)
        for models in by_n.values():
            assert set(models) == {"copy", "majority", "cnn"}
            assert all(r["automaton"] == automaton for r in models.values())
    lines = report.markdown_table(table).splitlines()
    assert len(lines) == 2 + 6 * 7


def test_report_chart_is_plain_svg():
    svg = report.svg(report.load())
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert svg.count("<polyline") == 12  # CNN and baseline, six panels
    assert svg.isascii()


def test_changed_cell_scores():
    import numpy as np

    from experiments.evaluate_cnn import scores

    x = np.array([[[0, 0, 1, 1]], [[1, 1, 1, 1]]], dtype=np.uint8)
    y = np.array([[[0, 1, 1, 0]], [[1, 1, 1, 1]]], dtype=np.uint8)
    pred = np.array([[[0, 1, 1, 1]], [[1, 1, 1, 1]]], dtype=np.uint8)
    s = scores(x, y, pred)
    assert s["pairs"] == 2
    assert s["cell_accuracy"] == 0.875 and s["grid_exact"] == 0.5
    assert s["changed_share"] == 0.25 and s["changed_cell_accuracy"] == 0.5
    assert scores(y, y, y)["changed_cell_accuracy"] is None
