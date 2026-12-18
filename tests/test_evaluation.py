from evaluation.evaluate import compare_expected, evaluate, ROOT


def test_declared_and_unknown_ground_truth():
    assert compare_expected({"a", "b"}, ["a", "c"])["missed"] == ["c"]
    assert compare_expected({"a", "b"}, ["a", "c"])["unexpected"] == ["b"]
    assert compare_expected({"a"}, None)["unexpected"] is None


def test_fixture_evaluation(tmp_path):
    results = evaluate(ROOT / "evaluation/targets.json", tmp_path)
    assert len(results) == 2
    assert all(not r["missed"] and not r["unexpected"] for r in results)
    assert all(r["requests"] > 0 for r in results)
    assert results[0]["found"] == ["ownership", "schema_mismatch"]
    assert results[1]["found"] == []
