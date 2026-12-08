from main import blend


def test_blend_caps_general_when_typed_exist():
    typed = [(f"t{i}", 0.5) for i in range(10)]
    general = [(f"g{i}", 0.9) for i in range(10)]
    out = blend(typed, general, k=8)
    assert len(out) == 8
    assert sum(1 for x, _ in out if x.startswith("g")) == 2


def test_blend_fills_with_general_when_few_typed():
    out = blend([("t0", 0.5)], [(f"g{i}", 0.9) for i in range(10)], k=8)
    assert len(out) == 8 and sum(1 for x, _ in out if x.startswith("t")) == 1


def test_blend_fills_with_typed_when_few_general():
    out = blend([(f"t{i}", 0.5) for i in range(10)], [("g0", 0.9)], k=8)
    assert len(out) == 8 and sum(1 for x, _ in out if x.startswith("g")) == 1


def test_blend_sorted_by_score():
    out = blend([("t0", 0.2), ("t1", 0.6)], [("g0", 0.4)], k=8)
    assert [x for x, _ in out] == ["t1", "g0", "t0"]
