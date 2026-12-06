from dronedash.ingest import __main__ as ingest


def test_step_waits_for_required_tables(monkeypatch):
    loaded: set[str] = {"boundary"}
    ran: list[str] = []

    def load(table):
        return lambda: (ran.append(table), loaded.add(table))

    monkeypatch.setattr(ingest, "_empty", lambda *tables: lambda: any(t not in loaded for t in tables))
    monkeypatch.setattr(
        ingest,
        "BOOTSTRAP",
        [
            ingest.Step("buildings", lambda: 1 / 0, lambda: "buildings" not in loaded),
            ingest.Step("population", load("demand_cells"), lambda: "demand_cells" not in loaded, requires=("buildings",)),
            ingest.Step("roads", load("road_edges"), lambda: "road_edges" not in loaded, requires=("boundary",)),
        ],
    )

    assert ingest.bootstrap() == ["buildings", "population"]
    assert ran == ["road_edges"]
