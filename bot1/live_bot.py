"""Bot 1: H1 impulse pullback + M5 mini break of structure. Signal-only."""
from __future__ import annotations
import csv, json, os
from datetime import datetime, time as clock_time
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
BASE = "https://biquote.io/api/{symbol}/ohlc"
PAIRS = ["EURUSD","GBPUSD","USDJPY","USDCHF","USDCAD","AUDUSD","NZDUSD",
"EURGBP","EURJPY","EURCHF","EURAUD","EURCAD","EURNZD","GBPJPY","GBPCHF",
"GBPAUD","GBPCAD","GBPNZD","AUDJPY","AUDCHF","AUDCAD","AUDNZD",
"NZDJPY","NZDCHF","NZDCAD","CADJPY","CADCHF","CHFJPY"]
RR = 1.5
SESSION = requests.Session()
SESSION.headers.update({"User-Agent":"ForexBot1-H1Pullback-M5BOS/1.0"})
STATE_FILE, LOG_FILE = HERE/"state.json", HERE/"signals.csv"

def utc_now():
    return pd.Timestamp.now(tz="UTC")

def pip_size(pair):
    return 0.01 if pair.endswith("JPY") else 0.0001

def fetch_bars(pair, interval, limit=300):
    r = SESSION.get(BASE.format(symbol=pair), params={"interval":interval,"limit":limit}, timeout=20)
    r.raise_for_status()
    rows = []
    for b in r.json().get("bars") or []:
        if b.get("isOpen") is True:
            continue
        try:
            rows.append({"time":pd.to_datetime(b["openTime"],utc=True),"open":float(b["open"]),
                         "high":float(b["high"]),"low":float(b["low"]),"close":float(b["close"])})
        except (KeyError,TypeError,ValueError):
            continue
    if not rows:
        raise ValueError(f"No completed {interval} candles returned")
    f = pd.DataFrame(rows).set_index("time").sort_index()
    return f[~f.index.duplicated(keep="last")]

def check_freshness(f, minutes, max_age):
    age = (utc_now() - (f.index[-1] + pd.Timedelta(minutes=minutes))).total_seconds()/60
    if age < -1 or age > max_age:
        raise ValueError(f"Stale {minutes}m candles ({age:.1f}m old)")

def atr_series(f, period=14):
    pc = f.close.shift()
    tr = pd.concat([f.high-f.low,(f.high-pc).abs(),(f.low-pc).abs()],axis=1).max(axis=1)
    return tr.rolling(period).mean()

def find_h1_pullback(h1):
    """
    Require a strong H1 displacement, its last opposing origin candle,
    a genuine retest of that candle's full range, and a separate H1
    rejection candle. Shallow fib-only retracements are never sufficient.
    """
    if len(h1) < 30:
        return None
    atr = atr_series(h1)
    last = len(h1) - 1

    for i in range(last - 2, max(5, last - 10), -1):
        impulse, a = h1.iloc[i], atr.iloc[i]
        if pd.isna(a) or a <= 0:
            continue
        prior = h1.iloc[i-5:i]
        span = float(impulse.high - impulse.low)
        body = abs(float(impulse.close - impulse.open))
        if span <= 0:
            continue

        bull = (impulse.close > impulse.open and body >= a
                and (impulse.close-impulse.low)/span >= 0.75
                and impulse.close > prior.high.max())
        bear = (impulse.close < impulse.open and body >= a
                and (impulse.high-impulse.close)/span >= 0.75
                and impulse.close < prior.low.min())
        if not bull and not bear:
            continue

        # The origin is the last opposing candle immediately before the
        # displacement, searched over the five completed candles preceding it.
        if bear:
            opposing = prior[prior.close > prior.open]
        else:
            opposing = prior[prior.close < prior.open]
        if opposing.empty:
            continue
        origin = opposing.iloc[-1]
        zone_low, zone_high = float(origin.low), float(origin.high)
        if zone_high <= zone_low:
            continue

        later = h1.iloc[i+1:last+1]
        # At least two completed pullback candles plus a distinct rejection.
        if len(later) < 3 or len(later) > 6:
            return None
        pull, reject = later.iloc[:-1], later.iloc[-1]

        if bear:
            # Price must rally back into the actual last bullish origin candle.
            rising = ((pull.close > pull.open).sum() >= 2
                      and pull.high.max() >= zone_low
                      and pull.low.min() <= zone_high
                      and pull.high.iloc[-1] >= pull.high.iloc[-2])
            rejection = (reject.close < reject.open
                         and reject.close < pull.low.iloc[-1]
                         and reject.close > impulse.low)
            invalid = (later.close > origin.high).any()
            if rising and rejection and not invalid:
                return {"side":"SELL", "impulse_time":h1.index[i].isoformat(),
                        "pullback_time":later.index[-1].isoformat(),
                        "zone_low":zone_low, "zone_high":zone_high,
                        "origin_time":opposing.index[-1].isoformat()}
            continue

        # BUY mirror: pullback falls into the last bearish origin candle.
        falling = ((pull.close < pull.open).sum() >= 2
                   and pull.low.min() <= zone_high
                   and pull.high.max() >= zone_low
                   and pull.low.iloc[-1] <= pull.low.iloc[-2])
        rejection = (reject.close > reject.open
                     and reject.close > pull.high.iloc[-1]
                     and reject.close < impulse.high)
        invalid = (later.close < origin.low).any()
        if falling and rejection and not invalid:
            return {"side":"BUY", "impulse_time":h1.index[i].isoformat(),
                    "pullback_time":later.index[-1].isoformat(),
                    "zone_low":zone_low, "zone_high":zone_high,
                    "origin_time":opposing.index[-1].isoformat()}
    return None

def confirmed_pivots(f, side, lookback=36):
    found=[]
    for i in range(max(2,len(f)-lookback),len(f)-2):
        q,left,right=f.iloc[i],f.iloc[i-2:i],f.iloc[i+1:i+3]
        if side=="HIGH" and q.high>left.high.max() and q.high>right.high.max():
            found.append(float(q.high))
        if side=="LOW" and q.low<left.low.min() and q.low<right.low.min():
            found.append(float(q.low))
    return list(reversed(found))

def find_m5_bos(m5, side):
    """Find a recent completed M5 break; setup only, not an entry."""
    if len(m5)<20: return None
    history=m5.iloc[:-1]
    pivots=confirmed_pivots(history.iloc[:-1],"HIGH" if side=="BUY" else "LOW")
    for j in range(len(history)-1, max(1,len(history)-7), -1):
        cur,prev=history.iloc[j],history.iloc[j-1]
        for level in pivots:
            if side=="BUY" and prev.close<=level and cur.close>level and cur.close>cur.open:
                return {"level":float(level),"bos_close":float(cur.close),"bos_time":history.index[j].isoformat()}
            if side=="SELL" and prev.close>=level and cur.close<level and cur.close<cur.open:
                return {"level":float(level),"bos_close":float(cur.close),"bos_time":history.index[j].isoformat()}
    return None

def find_m5_retest_entry(m5, side, pair):
    """Only enter after a later M5 candle retests the broken swing and rejects it."""
    if len(m5)<22: return None
    atr=float(atr_series(m5).iloc[-1])
    if pd.isna(atr) or atr<=0: return None
    bos=find_m5_bos(m5,side)
    if not bos: return None
    candle=m5.iloc[-1]; level=bos["level"]
    tolerance=max(0.10*atr,pip_size(pair))
    if side=="SELL":
        valid=candle.high>=level-tolerance and candle.close<candle.open and candle.close<level
    else:
        valid=candle.low<=level+tolerance and candle.close>candle.open and candle.close>level
    if not valid: return None
    return {**bos,"entry":float(candle.close),"entry_time":m5.index[-1].isoformat()}

def m5_bos_after_h1_confirmation(bos, pullback_time):
    """Require the M5 break to occur after the completed H1 pullback/rejection."""
    confirmed_at = pd.Timestamp(pullback_time) + pd.Timedelta(hours=1)
    return pd.Timestamp(bos["bos_time"]) >= confirmed_at


def build_signal(pair,m5,h1):
    setup=find_h1_pullback(h1)
    if not setup: return None
    pullback_close=pd.Timestamp(setup["pullback_time"])+pd.Timedelta(hours=1)
    if m5.index[-1]<pullback_close: return None
    bos=find_m5_retest_entry(m5,setup["side"],pair)
    if not bos or not m5_bos_after_h1_confirmation(bos, setup["pullback_time"]): return None
    atr=float(atr_series(m5).iloc[-1])
    if pd.isna(atr) or atr<=0 or abs(bos["bos_close"]-bos["level"])>atr: return None
    stopdata=structural_stop(m5,setup["side"],bos["entry"],pair,atr)
    if not stopdata: return None
    sl,tp,risk,pivot=stopdata
    return {"pair":pair,"side":setup["side"],"entry":bos["entry"],"sl":sl,"tp":tp,
            "risk_pips":risk/pip_size(pair),"bos_level":bos["level"],"bos_close":bos["bos_close"],
            "bos_candle_time":bos["bos_time"],"pivot":pivot,"impulse_time":setup["impulse_time"],
            "pullback_time":setup["pullback_time"],"origin_time":setup["origin_time"],
            "zone_low":setup["zone_low"],"zone_high":setup["zone_high"],"candle_time":bos["entry_time"]}

def structural_stop(m5, side, entry, pair, atr):
    pivots=confirmed_pivots(m5.iloc[:-1],"LOW" if side=="BUY" else "HIGH")
    candidates=[p for p in pivots if (p<entry if side=="BUY" else p>entry)]
    w=m5.iloc[-13:-1]
    pivot=candidates[0] if candidates else float(w.low.min() if side=="BUY" else w.high.max())
    buffer=max(0.15*atr,2*pip_size(pair))
    stop=pivot-buffer if side=="BUY" else pivot+buffer
    risk=entry-stop if side=="BUY" else stop-entry
    if risk<=0 or risk<0.25*atr or risk>4.0*atr:
        return None
    target=entry+1.5*risk if side=="BUY" else entry-1.5*risk
    return stop,target,risk,pivot

def live_quote(pair):
    r=SESSION.get(f"https://biquote.io/api/{pair}",params={"allowStale":"false"},timeout=15)
    r.raise_for_status()
    q=r.json(); mid=float(q.get("mid") or 0); age=float(q.get("quoteAgeSeconds",999999))
    stamp=pd.to_datetime(q.get("timestamp"),utc=True,errors="coerce")
    if mid<=0 or pd.isna(stamp) or age>120 or q.get("stale") is True:
        raise ValueError("Live quote missing or stale")
    return mid,stamp,age

def load_state():
    if not STATE_FILE.exists():
        return {"last_signal_by_pair":{},"last_scan_utc":None}
    d=json.loads(STATE_FILE.read_text()); d.setdefault("last_signal_by_pair",{})
    return d

def save_state(d):
    t=STATE_FILE.with_suffix(".tmp"); t.write_text(json.dumps(d,indent=2)); t.replace(STATE_FILE)

def append_signal(s):
    fields=["signal_time_utc","pair","direction","entry","stop_loss","take_profit","risk_pips",
            "rr","h1_impulse_time","h1_pullback_time","m5_bos_level","source"]
    with LOG_FILE.open("a",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields)
        if f.tell()==0: w.writeheader()
        w.writerow({"signal_time_utc":s["candle_time"],"pair":s["pair"],"direction":s["side"],
          "entry":round(s["entry"],6),"stop_loss":round(s["sl"],6),"take_profit":round(s["tp"],6),
          "risk_pips":round(s["risk_pips"],1),"rr":1.5,"h1_impulse_time":s["impulse_time"],
          "h1_pullback_time":s["pullback_time"],"m5_bos_level":round(s["bos_level"],6),
          "source":"BiQuote public OHLC/live quote; not broker verified"})

def send_telegram(message):
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID Actions secret")
    r=SESSION.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
       json={"chat_id":CHAT_ID,"text":message,"disable_web_page_preview":True},timeout=20)
    r.raise_for_status()
    if not r.json().get("ok"):
        raise RuntimeError("Telegram did not confirm delivery")

def in_london_session(now=None):
    """True only on weekdays from 08:00 inclusive to 16:00 exclusive in London time."""
    now = now or datetime.now(ZoneInfo("Europe/London"))
    return now.weekday() < 5 and clock_time(8, 0) <= now.timetz().replace(tzinfo=None) < clock_time(16, 0)


def validate_telegram():
    """Fail visibly before scanning if the Telegram token or destination is unusable."""
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID Actions secret")
    me = SESSION.get(f"https://api.telegram.org/bot{TOKEN}/getMe", timeout=15)
    me.raise_for_status()
    if not me.json().get("ok"):
        raise RuntimeError("Telegram bot token validation failed")
    chat = SESSION.get(f"https://api.telegram.org/bot{TOKEN}/getChat",
                       params={"chat_id": CHAT_ID}, timeout=15)
    chat.raise_for_status()
    if not chat.json().get("ok"):
        raise RuntimeError("Telegram chat validation failed")


class SignalRejected(Exception):
    """A valid setup was filtered out by a final confirmation check."""


def scan():
    if not in_london_session():
        print("Bot 1 idle: outside London weekday session (08:00–16:00 Europe/London).", flush=True)
        return
    if (HERE/"STOP").exists():
        print("BOT 1 paused: STOP file exists"); return
    validate_telegram()
    state=load_state(); sent=errors=0
    for pair in PAIRS:
        try:
            m5,h1=fetch_bars(pair,"5m",300),fetch_bars(pair,"1h",200)
            check_freshness(m5,5,8); check_freshness(h1,60,75)
            s=build_signal(pair,m5,h1)
            if not s or state["last_signal_by_pair"].get(pair)==s["candle_time"]:
                continue
            mid,qt,age=live_quote(pair)
            close_time=pd.Timestamp(s["candle_time"])+pd.Timedelta(minutes=5)
            if qt<close_time:
                raise SignalRejected("live quote predates M5 signal close")
            atr=float(atr_series(m5).iloc[-1])
            if abs(mid-s["entry"])>0.20*atr:
                raise SignalRejected("price moved too far from confirmed M5 close")
            msg=(f"🚨 BOT 1 — {s['side']} {pair}\nEntry: {s['entry']:.6f}\n"
                 f"Stop loss: {s['sl']:.6f}\nTake profit: {s['tp']:.6f}\n"
                 f"Risk: {s['risk_pips']:.1f} pips | R:R 1:1.5\n"
                 f"H1 origin zone retested: {s['zone_low']:.6f} to {s['zone_high']:.6f}\n"
                 f"Origin candle: {s['origin_time']}\n"
                 f"M5 BOS swing level: {s['bos_level']:.6f}\n"
                 f"M5 BOS candle close: {s['bos_close']:.6f} ({s['bos_candle_time']})\n"
                 f"M5 retest/rejection entry candle: {s['candle_time']}\n"
                 f"Signal candle: {s['candle_time']}\nLive quote: {mid:.6f} ({age:.0f}s old)\n"
                 "Signal only. BiQuote prices are public-feed estimates, not broker-verified.")
            send_telegram(msg)
            state["last_signal_by_pair"][pair]=s["candle_time"]; sent+=1
            append_signal(s)
            print(f"{pair}: {s['side']} alert delivered",flush=True)
        except SignalRejected as e:
            print(f"{pair}: signal rejected by final live-price check: {e}",flush=True)
        except Exception as e:
            errors+=1; print(f"{pair}: {type(e).__name__}: {e}",flush=True)
    state["last_scan_utc"]=utc_now().isoformat(); save_state(state)
    print(f"Bot 1 scan complete: pairs={len(PAIRS)}, alerts={sent}, errors={errors}",flush=True)
    if errors:
        raise RuntimeError(f"{errors}/{len(PAIRS)} pair scans failed; inspect the per-pair errors above")

if __name__=="__main__":
    scan()
