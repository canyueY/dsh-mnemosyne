import importlib.util
import json
from pathlib import Path

import pytest

from cognitive_memory.grounding.solver import LocalQwenSolver, parse_answer


def experiment_module():
    path = Path(__file__).resolve().parents[3] / "scripts/at61_experiment.py"
    spec = importlib.util.spec_from_file_location("at61_experiment", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_valid_structured_predictions_are_scored():
    assert parse_answer('{"answer":"conserved"}', "physics") == "conserved"
    assert parse_answer('```json\n{"grid":[[1,2],[3,4]]}\n```', "grid") == [[1, 2], [3, 4]]
    for text in ('{"passed":true}', '{"answer":[]}', '{"grid":[[true]]}', '{"grid":[[1],[1,2]]}', '{"grid":[[10]]}', "I passed"):
        assert parse_answer(text, "grid") is None
    assert parse_answer('{"answer":[]}', "physics") is None
    assert parse_answer('{"answer":"possible"}', "physics") is None


def test_solver_rejects_gold_in_request_before_inference():
    solver = object.__new__(LocalQwenSolver)
    with pytest.raises(ValueError, match="input-only"):
        solver.solve({"id": "x", "question": "test", "expected": "conserved"})


def test_generator_transform_oracle_has_known_exact_results():
    experiment = experiment_module()
    grid = [[1, 2, 0], [3, 4, 1]]
    palette = {0: 0, 1: 4, 2: 3, 3: 2, 4: 1}
    assert experiment.program(grid, "rotate90", palette) == [[2, 4], [1, 3], [4, 0]]
    assert experiment.program(grid, "flip_horizontal", palette) == [[0, 3, 4], [4, 1, 2]]
    assert experiment.program(grid, "transpose", palette) == [[4, 2], [3, 1], [0, 4]]


def test_evaluator_rejects_post_seal_prediction_changes(tmp_path, monkeypatch):
    experiment = experiment_module()
    out = tmp_path / "reports/reconstruction/20261128-at61"
    out.mkdir(parents=True)
    monkeypatch.setattr(experiment, "check_frozen", lambda _: {"gold_sha256": "not-gold"})
    (out / "predictions.seal.json").write_text(json.dumps({"sha256": "wrong"}))
    (out / "predictions.jsonl").write_text('{"id":"forged"}\n')
    with pytest.raises(ValueError, match="digest mismatch"):
        experiment.evaluate(tmp_path)


def test_independent_program_solver_abstains_on_undemonstrated_colors():
    path = Path(__file__).resolve().parents[3] / "scripts/at61_independent_check.py"
    spec = importlib.util.spec_from_file_location("at61_independent", path)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    question = json.dumps({"train": [{"input": [[1, 1]], "output": [[2, 2]]}],
                           "test": [{"input": [[3, 1]]}]})
    assert checker.infer_program(question)["prediction"] is None
    with pytest.raises(ValueError, match="input-only"):
        checker.solve({"id": "test", "expected": [[2]]})


def test_independent_grid_solver_uses_demonstrations_without_test_answers():
    path = Path(__file__).resolve().parents[3] / "scripts/at61_independent_check.py"
    spec = importlib.util.spec_from_file_location("at61_independent_grid", path)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    task = {"train": [{"input": [[1, 2, 3], [3, 2, 1]], "output": [[3, 2, 1], [1, 2, 3]]},
                      {"input": [[1, 1, 2], [3, 1, 2]], "output": [[2, 1, 1], [2, 1, 3]]}],
            "test": [{"input": [[1, 2, 2], [3, 1, 3]]}]}
    assert checker.infer_program(json.dumps(task))["prediction"] == [[2, 2, 1], [3, 1, 3]]
