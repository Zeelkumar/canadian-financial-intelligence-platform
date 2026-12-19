from unittest.mock import MagicMock, Mock

import pytest

from src.etl import pipeline


@pytest.fixture
def stages(monkeypatch):

    calls = Mock()

    for name in [
        "run_extraction",
        "run_transformation",
        "load_data",
        "record_failed_run",
    ]:
        monkeypatch.setattr(
            pipeline,
            name,
            getattr(calls, name),
        )

    return calls


def test_successful_pipeline_order(stages):

    pipeline.run_pipeline()

    assert [
        call[0] for call in stages.mock_calls
    ] == [
        "run_extraction",
        "run_transformation",
        "load_data",
    ]

    stages.record_failed_run.assert_not_called()


@pytest.mark.parametrize(
    "failed_stage,expected_calls",
    [
        (
            "run_extraction",
            [
                "run_extraction",
                "record_failed_run",
            ],
        ),
        (
            "run_transformation",
            [
                "run_extraction",
                "run_transformation",
                "record_failed_run",
            ],
        ),
        (
            "load_data",
            [
                "run_extraction",
                "run_transformation",
                "load_data",
                "record_failed_run",
            ],
        ),
    ],
)
def test_pipeline_stage_failure(
    stages,
    failed_stage,
    expected_calls,
):

    getattr(
        stages,
        failed_stage,
    ).side_effect = RuntimeError(
        "Simulated pipeline failure"
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated pipeline failure",
    ):
        pipeline.run_pipeline()

    assert [
        call[0] for call in stages.mock_calls
    ] == expected_calls

    stages.record_failed_run.assert_called_once()


def test_audit_failure_preserves_original_error(stages):

    original_error = ValueError("Transformation failed")

    stages.run_transformation.side_effect = original_error

    stages.record_failed_run.side_effect = RuntimeError(
        "Audit database unavailable"
    )

    with pytest.raises(ValueError) as error:
        pipeline.run_pipeline()

    assert error.value is original_error

    stages.load_data.assert_not_called()


def test_failed_run_audit_insert(monkeypatch):

    engine = MagicMock()

    connection = (
        engine.begin.return_value
        .__enter__.return_value
    )

    monkeypatch.setattr(
        pipeline,
        "get_engine",
        lambda: engine,
    )

    pipeline.record_failed_run()

    connection.execute.assert_called_once()

    statement = str(
        connection.execute.call_args.args[0]
    )

    assert "financial.etl_runs" in statement
    assert "INSERT INTO" in statement
    assert "'FAILED'" in statement

    engine.dispose.assert_called_once()


def test_database_unavailable_during_audit(monkeypatch):

    def unavailable():
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        pipeline,
        "get_engine",
        unavailable,
    )

    # Failure auditing must not raise another exception.
    pipeline.record_failed_run()


def test_audit_cleanup_failure(monkeypatch):

    engine = MagicMock()

    engine.dispose.side_effect = RuntimeError(
        "Database cleanup failed"
    )

    monkeypatch.setattr(
        pipeline,
        "get_engine",
        lambda: engine,
    )

    pipeline.record_failed_run()

    engine.dispose.assert_called_once()
