"""Daily update for Money Radar: official NBM rates + bank USD board rates.
Keeps the old values when a source does not answer, so the site never breaks."""
import json, re, datetime, urllib.request, xml.etree.ElementTree as ET

PAGE = "index.html"
UA = {"User-Agent": "MoneyRadarBot/1.0 (+https://github.com/nicolaebalaban9-ux/money-radar)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


html = open(PAGE, encoding="utf-8").read()
m = re.search(r"/\*LIVE\*/const LIVE=(\{.*?\});/\*END\*/", html, re.S)
live = json.loads(m.group(1))
today = datetime.date.today()

# 1. official NBM rates (XML, public)
try:
    xml = get(f"https://www.bnm.md/en/official_exchange_rates?get_xml=1&date={today:%d.%m.%Y}")
    root = ET.fromstring(xml)
    vals = {v.findtext("CharCode"): float(v.findtext("Value").replace(",", ".")) / float(v.findtext("Nominal") or 1)
            for v in root.iter("Valute")}
    if vals.get("EUR") and vals.get("USD"):
        live["eur"], live["usd"] = round(vals["EUR"], 4), round(vals["USD"], 4)
        d = root.get("Date")  # dd.mm.yyyy
        live["date"] = datetime.datetime.strptime(d, "%d.%m.%Y").date().isoformat() if d else today.isoformat()
        print("NBM ok", live["eur"], live["usd"], live["date"])
except Exception as e:
    print("NBM failed, keeping old rates:", e)

# 2. bank USD board rates (AllRatesToday public JSON API)
NAMES = {"maib": "maib", "micb": "Moldindconbank", "otpmd": "OTP Bank", "victoriabank": "Victoriabank",
         "fincombank": "FinComBank", "procreditmd": "ProCredit Bank", "eurocreditbank": "EuroCreditBank"}
try:
    data = json.loads(get("https://allratestoday.com/api/v1/bank-rates/md?ccy=USD"))
    rows = data.get("banks") or data.get("data") or data
    fx = []
    for r in rows if isinstance(rows, list) else []:
        code = (r.get("code") or r.get("bank") or "").lower()
        buy, sell = r.get("buy"), r.get("sell")
        if isinstance(r.get("rates"), dict):
            buy = buy or r["rates"].get("buy"); sell = sell or r["rates"].get("sell")
        when = str(r.get("updated") or r.get("date") or r.get("updated_at") or "")[:10]
        if code in NAMES and buy and sell and 10 < float(buy) < 40:
            dd = when[8:10] + "." + when[5:7] if len(when) == 10 else today.strftime("%d.%m")
            fx.append({"b": NAMES[code], "buy": round(float(buy), 2), "sell": round(float(sell), 2), "d": dd})
    if len(fx) >= 4:
        live["fx"] = fx
        print("banks ok", len(fx))
    else:
        print("banks: unexpected answer, keeping old rates")
except Exception as e:
    print("banks failed, keeping old rates:", e)

new = "/*LIVE*/const LIVE=" + json.dumps(live, ensure_ascii=False, separators=(",", ":")) + ";/*END*/"
html = html[:m.start()] + new + html[m.end():]
open(PAGE, "w", encoding="utf-8").write(html)
