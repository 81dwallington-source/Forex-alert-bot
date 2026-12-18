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
    rows=make_rows(1.108)
    rows.append([1.102,1.104,1.100,1.101])  # later retest candle; BOS is now the prior close
    f=frame(rows)
    result=find_m5_bos(f,"BUY")
    assert result is not None and result["bos_close"]>result["level"]

def test_no_bos_if_latest_candle_does_not_close_above_swing():
    f=frame(make_rows(1.104))
    assert find_m5_bos(f,"BUY") is None


def h1_pullback_frame(pullback_rows, side="SELL"):
    rows = [[1.1000,1.1010,1.0990,1.1000] for _ in range(38)]
    if side == "SELL":
        # Last bullish origin candle, then bearish displacement candle.
        rows.append([1.1000,1.1010,1.0995,1.1008])
        rows.append([1.1000,1.1002,1.0960,1.0962])
    else:
        # Last bearish origin candle, then bullish displacement candle.
        rows.append([1.1000,1.1010,1.0995,1.0997])
        rows.append([1.1000,1.1042,1.0998,1.1040])
    rows.extend(pullback_rows)
    idx = pd.date_range("2026-01-01T00:00:00Z", periods=len(rows), freq="1h")
    return pd.DataFrame(rows,index=idx,columns=["open","high","low","close"],dtype=float)


def test_h1_pullback_requires_retest_of_last_bullish_origin_candle():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0978,1.1000,1.0977,1.0998],
        [1.0998,1.1008,1.0997,1.1005],
        [1.1005,1.1006,1.0985,1.0988],
    ])
    result = find_h1_pullback(f)
    assert result is not None
    assert result["side"] == "SELL"
    assert result["zone_low"] == 1.0995
    assert result["zone_high"] == 1.1010
    assert result["origin_time"] == f.index[38].isoformat()


def test_h1_single_countertrend_candle_is_not_a_pullback():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([[1.0965,1.0985,1.0964,1.0982]])
    assert find_h1_pullback(f) is None


def test_h1_wick_touch_without_two_candle_rally_is_rejected():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0980,1.0996,1.0964,1.0970],
        [1.0970,1.0972,1.0965,1.0968],
        [1.0968,1.0970,1.0960,1.0962],
    ])
    assert find_h1_pullback(f) is None


def test_h1_shallow_pullback_is_rejected_outside_origin_zone():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.0965,1.0978,1.0964,1.0976],
        [1.0976,1.0984,1.0975,1.0982],
        [1.0981,1.0983,1.0970,1.0974],
    ])
    assert find_h1_pullback(f) is None


def test_h1_buy_requires_retest_of_last_bearish_origin_candle():
    from live_bot import find_h1_pullback
    f = h1_pullback_frame([
        [1.1038,1.1040,1.1002,1.1005],
        [1.1005,1.1008,1.0997,1.1000],
        [1.1000,1.1020,1.0999,1.1015],
    ], side="BUY")
    result = find_h1_pullback(f)
    assert result is not None
    assert result["side"] == "BUY"
    assert result["zone_low"] == 1.0995
    assert result["zone_high"] == 1.1010
    assert result["origin_time"] == f.index[38].isoformat()


def test_london_session_gate_is_weekday_0800_to_1600_and_dst_aware():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from live_bot import in_london_session

    london = ZoneInfo("Europe/London")
    assert in_london_session(datetime(2026, 12, 18, 8, 0, tzinfo=london))
    assert in_london_session(datetime(2026, 12, 18, 15, 59, tzinfo=london))
    assert not in_london_session(datetime(2026, 12, 18, 7, 59, tzinfo=london))
    assert not in_london_session(datetime(2026, 12, 18, 16, 0, tzinfo=london))
    assert not in_london_session(datetime(2026, 12, 19, 10, 0, tzinfo=london))
    assert in_london_session(datetime(2026, 7, 20, 8, 0, tzinfo=london))


def test_m5_bos_must_happen_after_h1_pullback_confirmation():
    from live_bot import m5_bos_after_h1_confirmation

    pullback_time = "2026-12-18T09:00:00+00:00"
    assert m5_bos_after_h1_confirmation(
        {"bos_time": "2026-12-18T10:00:00+00:00"}, pullback_time
    )
    assert not m5_bos_after_h1_confirmation(
        {"bos_time": "2026-12-18T09:55:00+00:00"}, pullback_time
    )


def test_bot1_pair_universe_has_28_unique_pairs():
    from live_bot import PAIRS
    assert len(PAIRS) == 28
    assert len(set(PAIRS)) == 28
