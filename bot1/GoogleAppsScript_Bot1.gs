/**
 * BOT 1 — H1 pullback + M5 mini break of structure
 * Google Apps Script edition. Signal-only; never places trades.
 *
 * Script Properties required:
 * TELEGRAM_BOT_TOKEN
 * TELEGRAM_CHAT_ID
 *
 * Run installBot1Trigger() once to install the five-minute trigger.
 * Run testBot1Telegram() once to verify Telegram delivery.
 */

const BOT1_PAIRS = [
  "EURUSD","GBPUSD","USDJPY","USDCHF","USDCAD","AUDUSD","NZDUSD",
  "EURGBP","EURJPY","EURCHF","EURAUD","EURCAD","EURNZD","GBPJPY","GBPCHF",
  "GBPAUD","GBPCAD","GBPNZD","AUDJPY","AUDCHF","AUDCAD","AUDNZD",
  "NZDJPY","NZDCHF","NZDCAD","CADJPY","CADCHF","CHFJPY"
];
const BOT1_RR = 1.5;
const BOT1_CACHE = CacheService.getScriptCache();
const BOT1_PROPS = PropertiesService.getScriptProperties();

function installBot1Trigger() {
  ScriptApp.getProjectTriggers().forEach(t => {
    if (t.getHandlerFunction() === "runBot1") ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger("runBot1").timeBased().everyMinutes(5).create();
  Logger.log("Bot 1 five-minute trigger installed.");
}

function removeBot1Trigger() {
  ScriptApp.getProjectTriggers().forEach(t => {
    if (t.getHandlerFunction() === "runBot1") ScriptApp.deleteTrigger(t);
  });
}

function testBot1Telegram() {
  sendBot1Telegram("✅ BOT 1 TEST — Telegram connection confirmed. No trade signal.");
  Logger.log("Telegram accepted the test message.");
}

function isBot1LondonSession() {
  const day = Number(Utilities.formatDate(new Date(), "Europe/London", "u"));
  const clock = Utilities.formatDate(new Date(), "Europe/London", "HH:mm");
  return day >= 1 && day <= 5 && clock >= "08:00" && clock < "16:00";
}

function runBot1() {
  if (!isBot1LondonSession()) {
    Logger.log("Bot 1 idle: outside London weekday session (08:00–16:00 Europe/London).");
    return;
  }
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) {
    Logger.log("Previous Bot 1 scan still running; this trigger skipped.");
    return;
  }
  try {
    const state = loadBot1State();
    const now = Date.now();
    const h1 = getH1Bars(now);
    const m5 = getM5Bars();
    let alerts = 0, errors = 0;

    BOT1_PAIRS.forEach(pair => {
      try {
        const a = m5[pair], b = h1[pair];
        if (!a || !b) throw new Error("Missing candle data");
        checkFreshness(a, 5, 8);
        checkFreshness(b, 60, 75);
        const signal = buildBot1Signal(pair, a, b);
        if (!signal || state.last[pair] === signal.candleTime) return;

        const quote = getLiveQuote(pair);
        const closeTime = new Date(signal.candleTime).getTime() + 5 * 60000;
        if (quote.timestamp < closeTime) throw new Error("Live quote predates M5 signal close");
        const atr = atrSeries(a).slice(-1)[0];
        if (!atr || Math.abs(quote.mid - signal.entry) > 0.20 * atr)
          throw new Error("Price moved too far from confirmed M5 close");

        const digits = pair.endsWith("JPY") ? 3 : 5;
        const msg =
          "🚨 BOT 1 — " + signal.side + " " + pair + "\n" +
          "Entry: " + signal.entry.toFixed(digits) + "\n" +
          "Stop loss: " + signal.sl.toFixed(digits) + "\n" +
          "Take profit: " + signal.tp.toFixed(digits) + "\n" +
          "Risk: " + signal.riskPips.toFixed(1) + " pips | R:R 1:1.5\n" +
          "H1 impulse + pullback confirmed\n" +
          "M5 mini BOS close: " + signal.bosLevel.toFixed(digits) + "\n" +
          "Signal candle: " + new Date(signal.candleTime).toISOString() + "\n" +
          "Live quote: " + quote.mid.toFixed(digits) + "\n" +
          "Signal only. BiQuote public prices are not broker-verified.";
        sendBot1Telegram(msg);
        state.last[pair] = signal.candleTime;
        alerts++;
        Logger.log(pair + " " + signal.side + " Telegram alert delivered.");
      } catch (e) {
        errors++;
        Logger.log(pair + ": " + e.message);
      }
    });

    state.lastScan = new Date().toISOString();
    BOT1_PROPS.setProperty("BOT1_STATE", JSON.stringify(state));
    Logger.log("Bot 1 scan complete: pairs=" + BOT1_PAIRS.length +
               ", alerts=" + alerts + ", errors=" + errors);
  } finally {
    lock.releaseLock();
  }
}

function loadBot1State() {
  try {
    const s = JSON.parse(BOT1_PROPS.getProperty("BOT1_STATE") || "{}");
    if (!s.last) s.last = {};
    return s;
  } catch (e) {
    return {last: {}, lastScan: null};
  }
}

function getM5Bars() {
  const requests = BOT1_PAIRS.map(pair => ({
    url: "https://biquote.io/api/" + pair + "/ohlc?interval=5m&limit=300",
    muteHttpExceptions: true,
    headers: {"User-Agent": "ForexBot1-H1Pullback-M5BOS/1.0"}
  }));
  const responses = UrlFetchApp.fetchAll(requests);
  const out = {};
  responses.forEach((r, i) => {
    if (r.getResponseCode() < 200 || r.getResponseCode() >= 300)
      throw new Error(BOT1_PAIRS[i] + " M5 HTTP " + r.getResponseCode());
    out[BOT1_PAIRS[i]] = parseBars(r.getContentText());
  });
  return out;
}

function getH1Bars(now) {
  const out = {}, missing = [];
  BOT1_PAIRS.forEach(pair => {
    const cached = BOT1_CACHE.get("BOT1_H1_" + pair);
    if (cached) out[pair] = JSON.parse(cached);
    else missing.push(pair);
  });
  if (missing.length) {
    const requests = missing.map(pair => ({
      url: "https://biquote.io/api/" + pair + "/ohlc?interval=1h&limit=200",
      muteHttpExceptions: true,
      headers: {"User-Agent": "ForexBot1-H1Pullback-M5BOS/1.0"}
    }));
    const responses = UrlFetchApp.fetchAll(requests);
    responses.forEach((r, i) => {
      const pair = missing[i];
      if (r.getResponseCode() < 200 || r.getResponseCode() >= 300)
        throw new Error(pair + " H1 HTTP " + r.getResponseCode());
      const bars = parseBars(r.getContentText());
      out[pair] = bars;
      const packed = JSON.stringify(bars);
      if (packed.length < 95000) BOT1_CACHE.put("BOT1_H1_" + pair, packed, 3300);
    });
  }
  return out;
}

function parseBars(body) {
  const json = JSON.parse(body);
  const raw = json.bars || [];
  const rows = [];
  raw.forEach(x => {
    if (x.isOpen === true) return;
    const time = parseTime(x.openTime);
    const o = Number(x.open), h = Number(x.high), l = Number(x.low), c = Number(x.close);
    if (isFinite(time) && isFinite(o) && isFinite(h) && isFinite(l) && isFinite(c))
      rows.push({time: time, open: o, high: h, low: l, close: c});
  });
  rows.sort((x,y) => x.time-y.time);
  const unique = [];
  rows.forEach(x => {
    if (!unique.length || unique[unique.length-1].time !== x.time) unique.push(x);
    else unique[unique.length-1] = x;
  });
  if (!unique.length) throw new Error("No completed candles returned");
  return unique;
}

function parseTime(v) {
  if (typeof v === "number") return v < 1e12 ? v * 1000 : v;
  const n = Date.parse(v);
  return isNaN(n) ? NaN : n;
}

function checkFreshness(bars, minutes, maxAge) {
  const age = (Date.now() - (bars[bars.length-1].time + minutes*60000))/60000;
  if (age < -1 || age > maxAge) throw new Error("Stale " + minutes + "m candles (" + age.toFixed(1) + "m old)");
}

function atrSeries(bars, period) {
  period = period || 14;
  const tr = [];
  for (let i=0; i<bars.length; i++) {
    const prev = i ? bars[i-1].close : bars[i].close;
    tr.push(Math.max(bars[i].high-bars[i].low,
      Math.abs(bars[i].high-prev), Math.abs(bars[i].low-prev)));
  }
  const out = [];
  for (let i=0; i<tr.length; i++) {
    if (i+1 < period) out.push(null);
    else out.push(tr.slice(i+1-period,i+1).reduce((a,b)=>a+b,0)/period);
  }
  return out;
}

function findH1Pullback(h1) {
  if (h1.length < 30) return null;
  const atr = atrSeries(h1,14), last = h1.length-1;
  for (let i=last-1; i>Math.max(4,last-10); i--) {
    const row=h1[i], a=atr[i];
    if (!a || a<=0) continue;
    const prior=h1.slice(i-5,i);
    const span=row.high-row.low, body=Math.abs(row.close-row.open);
    if (span<=0) continue;
    const bull=row.close>row.open && body>=a &&
      (row.close-row.low)/span>=0.75 && row.close>Math.max.apply(null,prior.map(x=>x.high));
    const bear=row.close<row.open && body>=a &&
      (row.high-row.close)/span>=0.75 && row.close<Math.min.apply(null,prior.map(x=>x.low));
    if (!bull && !bear) continue;
    const later=h1.slice(i+1,last+1);
    if (!later.length || later.length>6) return null;
    const move=span;
    if (bull) {
      const zl=row.high-0.705*move, zh=row.high-0.382*move;
      const touched=later.some(x=>x.low<=zh && x.high>=zl);
      const invalid=later.some(x=>x.close<row.low);
      if (touched && !invalid) return {side:"BUY",impulseTime:row.time,zoneLow:zl,zoneHigh:zh};
      return null;
    }
    const zl=row.low+0.382*move, zh=row.low+0.705*move;
    const touched=later.some(x=>x.high>=zl && x.low<=zh);
    const invalid=later.some(x=>x.close>row.high);
    if (touched && !invalid) return {side:"SELL",impulseTime:row.time,zoneLow:zl,zoneHigh:zh};
    return null;
  }
  return null;
}

function confirmedPivots(bars, side, lookback) {
  const found=[], start=Math.max(2,bars.length-(lookback||36));
  for (let i=start; i<bars.length-2; i++) {
    const q=bars[i], left=bars.slice(i-2,i), right=bars.slice(i+1,i+3);
    if (side==="HIGH" && q.high>Math.max.apply(null,left.map(x=>x.high)) &&
        q.high>Math.max.apply(null,right.map(x=>x.high))) found.push(q.high);
    if (side==="LOW" && q.low<Math.min.apply(null,left.map(x=>x.low)) &&
        q.low<Math.min.apply(null,right.map(x=>x.low))) found.push(q.low);
  }
  return found.reverse();
}

function findM5BOS(m5, side) {
  if (m5.length<20) return null;
  const cur=m5[m5.length-1], prev=m5[m5.length-2];
  const pivots=confirmedPivots(m5.slice(0,-1),side==="BUY"?"HIGH":"LOW",36);
  for (let i=0;i<pivots.length;i++) {
    const level=pivots[i];
    if (side==="BUY" && prev.close<=level && cur.close>level && cur.close>cur.open)
      return {level:level,close:cur.close,candleTime:cur.time};
    if (side==="SELL" && prev.close>=level && cur.close<level && cur.close<cur.open)
      return {level:level,close:cur.close,candleTime:cur.time};
  }
  return null;
}

function pipSize(pair) { return pair.endsWith("JPY") ? 0.01 : 0.0001; }

function structuralStop(m5, side, entry, pair, atr) {
  const pivots=confirmedPivots(m5.slice(0,-1),side==="BUY"?"LOW":"HIGH",36);
  const candidates=pivots.filter(p=>side==="BUY"?p<entry:p>entry);
  const w=m5.slice(-13,-1);
  const fallback=side==="BUY"?Math.min.apply(null,w.map(x=>x.low)):Math.max.apply(null,w.map(x=>x.high));
  const pivot=candidates.length?candidates[0]:fallback;
  const buffer=Math.max(0.15*atr,2*pipSize(pair));
  const stop=side==="BUY"?pivot-buffer:pivot+buffer;
  const risk=side==="BUY"?entry-stop:stop-entry;
  if (risk<=0 || risk<0.25*atr || risk>4*atr) return null;
  return {sl:stop,tp:side==="BUY"?entry+1.5*risk:entry-1.5*risk,risk:risk,pivot:pivot};
}

function buildBot1Signal(pair,m5,h1) {
  const setup=findH1Pullback(h1);
  if (!setup) return null;
  if (m5[m5.length-1].time < h1[h1.length-1].time+60*60000) return null;
  const bos=findM5BOS(m5,setup.side);
  if (!bos) return null;
  const atr=atrSeries(m5,14).slice(-1)[0];
  if (!atr || Math.abs(bos.close-bos.level)>atr) return null;
  const stop=structuralStop(m5,setup.side,bos.close,pair,atr);
  if (!stop) return null;
  return {pair:pair,side:setup.side,entry:bos.close,sl:stop.sl,tp:stop.tp,
    riskPips:stop.risk/pipSize(pair),bosLevel:bos.level,candleTime:bos.candleTime};
}

function getLiveQuote(pair) {
  const r=UrlFetchApp.fetch("https://biquote.io/api/"+pair+"?allowStale=false",
    {muteHttpExceptions:true,headers:{"User-Agent":"ForexBot1-H1Pullback-M5BOS/1.0"}});
  if (r.getResponseCode()<200 || r.getResponseCode()>=300)
    throw new Error("Live quote HTTP "+r.getResponseCode());
  const q=JSON.parse(r.getContentText()), mid=Number(q.mid), age=Number(q.quoteAgeSeconds);
  const stamp=parseTime(q.timestamp);
  if (!(mid>0) || !isFinite(stamp) || !isFinite(age) || age>120 || q.stale===true)
    throw new Error("Live quote missing or stale");
  return {mid:mid,timestamp:stamp};
}

function sendBot1Telegram(message) {
  const token=(BOT1_PROPS.getProperty("TELEGRAM_BOT_TOKEN")||"").trim();
  const chat=(BOT1_PROPS.getProperty("TELEGRAM_CHAT_ID")||"").trim();
  if (!token || !chat) throw new Error("Add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in Script Properties");
  const r=UrlFetchApp.fetch("https://api.telegram.org/bot"+token+"/sendMessage", {
    method:"post",contentType:"application/json",
    payload:JSON.stringify({chat_id:chat,text:message,disable_web_page_preview:true}),
    muteHttpExceptions:true
  });
  const result=JSON.parse(r.getContentText());
  if (r.getResponseCode()<200 || r.getResponseCode()>=300 || !result.ok)
    throw new Error("Telegram did not confirm delivery: "+r.getContentText());
}
