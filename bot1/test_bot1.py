import pandas as pd
from live_bot import find_m5_bos, pip_size

def frame(rows):
    idx=pd.date_range("2026-01-01T00:00:00Z",periods=len(rows),freq="5min")
    return pd.DataFrame(rows,index=idx,columns=["open","high","low","close"],dtype=float)

def make_rows(last_high):
    highs=[1.099]*12+[1.105,1.103,1.101,1.102,1.104,1.103,1.104,last_high]
    return [[h-0.002,h,h-0.004,h-0.001] for h in highs]

def test_pip_size():
    assert pip_size("EURUSD")==0.0001
    assert pip_size("USDJPY")==0.01

def test_m5_bos_requires_close_through_confirmed_swing():
    f=frame(make_rows(1.108))
    result=find_m5_bos(f,"BUY")
    assert result is not None and result["close"]>result["level"]

def test_no_bos_if_latest_candle_does_not_close_above_swing():
    f=frame(make_rows(1.104))
    assert find_m5_bos(f,"BUY") is None


def h1_pullback_frame(pullback_rows):
    rows = [[1.1000,1.1010,1.0990,1.1000] for _ in range(38)]
    # Strong bearish impulse closes below the preceding five-bar low.
    rows.append([1.1000,1.1002,1.0960,1.0962])
    rows.extend(pullback_rows)
    idx = pd.date_range("2026-01-01T00:00:00Z", periods=len(rows), freq="1h")
    return pd.DataFrame(rows,index=idx,columns=["open","high","low","close"],dtype=float)


def test_h1_pullback_requires_two_candle_rally_and_separate_rejection():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0978,1.0990,1.0977,1.0988],
        [1.0988,1.0992,1.0980,1.0990],
        [1.0990,1.0991,1.0975,1.0978],
    ])
    result = find_h1_pullback(f)
    assert result is not None
    assert result["side"] == "SELL"
    assert result["pullback_time"] == f.index[-1].isoformat()


def test_h1_single_countertrend_candle_is_not_a_pullback():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0965,1.0985,1.0964,1.0982],
    ])
    assert find_h1_pullback(f) is None


def test_h1_wick_touch_without_two_candle_rally_is_rejected():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0980,1.0985,1.0964,1.0970],
        [1.0970,1.0972,1.0965,1.0968],
        [1.0968,1.0970,1.0960,1.0962],
    ])
    assert find_h1_pullback(f) is None


def test_h1_shallow_pullback_is_rejected_even_with_two_rising_candles():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0965,1.0978,1.0964,1.0976],
        [1.0976,1.0984,1.0975,1.0982],
        [1.0981,1.0983,1.0970,1.0974],
    ])
    assert find_h1_pullback(f) is None
