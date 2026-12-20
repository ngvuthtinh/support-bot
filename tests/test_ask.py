import httpx
import pytest
from google.genai import errors

from ask import first_available


def overloaded():
    return errors.ServerError(503, {"error": {"message": "high demand"}})


def test_falls_back_to_the_next_model_when_one_is_overloaded():
    def generate(model):
        if model == "busy":
            raise overloaded()
        return "answer"

    assert first_available(["busy", "spare"], generate) == ("spare", "answer")


def test_raises_when_every_model_is_unavailable():
    def generate(model):
        raise overloaded()

    with pytest.raises(errors.ServerError):
        first_available(["a", "b"], generate)


def test_does_not_hide_a_bad_request():
    def generate(model):
        raise errors.ClientError(400, {"error": {"message": "bad key"}})

    with pytest.raises(errors.ClientError):
        first_available(["a", "b"], generate)


def test_falls_back_when_a_model_does_not_answer_in_time():
    def generate(model):
        if model == "slow":
            raise httpx.ReadTimeout("timed out")
        return "answer"

    assert first_available(["slow", "spare"], generate) == ("spare", "answer")
