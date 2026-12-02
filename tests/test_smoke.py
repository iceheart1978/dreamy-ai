import dreamy


def test_live_trading_disabled_by_default():
    assert dreamy.LIVE_TRADING_ENABLED is False
