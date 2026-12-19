
import json
from unittest.mock import Mock

import pytest
import requests

from src.etl import extract


SERIES_ID = "FXUSDCAD"


def sample_payload():
    return {
        "observations": [
            {
                "d": "2025-01-02",
                SERIES_ID: {"v": "1.40"},
            },
            {
                "d": "2025-01-03",
                SERIES_ID: {"v": "1.42"},
            },
        ]
    }


def mock_session(payload):
    response = Mock()

    response.json.return_value = payload
    response.url = (
        f"{extract.BASE_URL}/observations/"
        f"{SERIES_ID}/json"
    )

    session = Mock()
    session.get.return_value = response

    return session


def test_valid_payload():
    observations = extract.validate_payload(
        sample_payload(),
        SERIES_ID,
    )

    assert len(observations) == 2


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"observations": []},
        {"observations": "invalid"},
    ],
)
def test_invalid_payload(payload):
    with pytest.raises(ValueError):
        extract.validate_payload(
            payload,
            SERIES_ID,
        )


def test_missing_expected_series():
    payload = {
        "observations": [
            {
                "d": "2025-01-02",
                "WRONG_SERIES": {"v": "1.40"},
            }
        ]
    }

    with pytest.raises(
        ValueError,
        match="Expected series",
    ):
        extract.validate_payload(
            payload,
            SERIES_ID,
        )


def test_invalid_observation_structure():
    payload = {
        "observations": ["invalid"]
    }

    with pytest.raises(ValueError):
        extract.validate_payload(
            payload,
            SERIES_ID,
        )


def test_missing_observation_date():
    payload = {
        "observations": [
            {SERIES_ID: {"v": "1.40"}}
        ]
    }

    with pytest.raises(ValueError):
        extract.validate_payload(
            payload,
            SERIES_ID,
        )


def test_invalid_series_value():
    payload = {
        "observations": [
            {
                "d": "2025-01-02",
                SERIES_ID: "invalid",
            }
        ]
    }

    with pytest.raises(ValueError):
        extract.validate_payload(
            payload,
            SERIES_ID,
        )


def test_successful_extraction(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        extract,
        "RAW_DIR",
        tmp_path,
    )

    session = mock_session(
        sample_payload()
    )

    count = extract.extract_series(
        session,
        SERIES_ID,
    )

    output_file = (
        tmp_path / f"{SERIES_ID}.json"
    )

    payload = json.loads(
        output_file.read_text()
    )

    assert count == 2

    metadata = payload["extraction_metadata"]

    assert metadata["series_id"] == SERIES_ID
    assert metadata["record_count"] == 2
    assert metadata["source"] == "Bank of Canada"
    assert metadata["extracted_at"]

    session.get.assert_called_once_with(
        f"{extract.BASE_URL}/observations/"
        f"{SERIES_ID}/json",
        params={
            "start_date": extract.START_DATE
        },
        timeout=(10, 60),
    )

    assert not list(tmp_path.glob("*.tmp"))


def test_http_failure(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        extract,
        "RAW_DIR",
        tmp_path,
    )

    session = mock_session(
        sample_payload()
    )

    session.get.return_value.raise_for_status.side_effect = (
        requests.HTTPError("Service unavailable")
    )

    with pytest.raises(requests.HTTPError):
        extract.extract_series(
            session,
            SERIES_ID,
        )

    assert not list(tmp_path.glob("*.json"))


def test_invalid_json_response(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        extract,
        "RAW_DIR",
        tmp_path,
    )

    session = mock_session(None)

    session.get.return_value.json.side_effect = (
        ValueError("Invalid JSON")
    )

    with pytest.raises(
        ValueError,
        match="Invalid JSON response",
    ):
        extract.extract_series(
            session,
            SERIES_ID,
        )

    assert not list(tmp_path.glob("*.json"))


def test_failed_validation_preserves_existing_file(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        extract,
        "RAW_DIR",
        tmp_path,
    )

    output_file = (
        tmp_path / f"{SERIES_ID}.json"
    )

    output_file.write_text(
        '{"existing": true}'
    )

    session = mock_session(
        {"observations": []}
    )

    with pytest.raises(ValueError):
        extract.extract_series(
            session,
            SERIES_ID,
        )

    assert json.loads(
        output_file.read_text()
    ) == {"existing": True}


def test_failed_write_preserves_existing_file(
    tmp_path,
):
    output_file = tmp_path / "financial.json"

    output_file.write_text(
        '{"existing": true}'
    )

    with pytest.raises(ValueError):
        extract.save_payload(
            {"value": float("nan")},
            output_file,
        )

    assert json.loads(
        output_file.read_text()
    ) == {"existing": True}

    assert not list(tmp_path.glob("*.tmp"))


def test_unknown_series():
    session = Mock()

    with pytest.raises(
        ValueError,
        match="Unknown financial series",
    ):
        extract.extract_series(
            session,
            "UNKNOWN",
        )

    session.get.assert_not_called()


def test_pipeline_reports_failed_series(
    monkeypatch,
):
    session = Mock()
    session.__enter__ = Mock(
        return_value=session
    )
    session.__exit__ = Mock(
        return_value=False
    )

    monkeypatch.setattr(
        extract,
        "create_session",
        lambda: session,
    )

    def fake_extract(session, series_id):
        if series_id == SERIES_ID:
            raise RuntimeError(
                "Simulated API failure"
            )
        return 10

    monkeypatch.setattr(
        extract,
        "extract_series",
        fake_extract,
    )

    with pytest.raises(
        RuntimeError,
        match=SERIES_ID,
    ):
        extract.run_extraction()
