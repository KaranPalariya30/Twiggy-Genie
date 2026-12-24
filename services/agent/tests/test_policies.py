from genie_agent.policies import TurnPolicy


def test_cannot_place_in_the_same_turn_as_the_preview() -> None:
    policy = TurnPolicy()
    policy.record("preview_order", succeeded=True)

    assert policy.blocked("place_order")
    assert policy.blocked("view_cart") is None
    assert TurnPolicy().blocked("place_order") is None  # next turn
