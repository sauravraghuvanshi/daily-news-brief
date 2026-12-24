"""The ten vote histories from the news test set. They use no model, so they run on every change."""

from evals.run import votes


def test_every_vote_history_teaches_the_right_thing():
    [(got, of, problems)] = votes().values()
    assert problems == [] and got == of == 10
