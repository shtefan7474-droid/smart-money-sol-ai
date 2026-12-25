import json
import time
from datetime import datetime, timezone
import ccxt

def collect():
    errors = []
    for name in ('binanceusdm', 'bybit', 'okx'):
        try:
            exchange = getattr(ccxt, name)({'enableRateLimit': True, 'timeout': 15000, 'options': {'defaultType': 'swap'}})
            exchange.load_markets()
            result = {}
            for asset in ('SOL', 'BTC'):
                symbol = asset + '/USDT:USDT'
                market = exchange.market(symbol)
                if not market.get('swap') or not market.get('linear'):
                    raise ValueError('Not a linear perpetual')
                frames = {}
                for tf in ('15m', '30m', '1h', '4h', '1d'):
                    step = exchange.parse_timeframe(tf) * 1000
                    rows = exchange.fetch_ohlcv(symbol, tf, limit=200)
                    now = int(time.time()*1000)
                    closed = sorted({r[0]:r for r in rows if r[0]+step <= now}.values())
                    if len(closed)<100 or now-(closed[-1][0]+step)>step+120000:
                        raise ValueError(f'Stale or incomplete {asset} {tf}')
                    if any(b[0]-a[0]!=step for a,b in zip(closed,closed[1:])):
                        raise ValueError(f'Gaps {asset} {tf}')
                    frames[tf] = closed
                groups = {}
                for r in frames['15m']:
                    groups.setdefault(r[0]//2700000*2700000, []).append(r)
                frames['45m'] = [[t, g[0][1], max(r[2] for r in g), min(r[3] for r in g), g[-1][4], sum(r[5] for r in g)] for t,g in sorted(groups.items()) if len(g)==3 and [r[0] for r in g]==[t,t+900000,t+1800000]]
                result[asset] = frames
            return {'exchange':name,'timestamp':datetime.now(timezone.utc).isoformat(),'candles':result,'signal':'WAIT','reason':'SMC strategy not yet validated'}
        except Exception as exc:
            errors.append({'exchange':name,'error':str(exc)})
    return {'signal':'WAIT','reason':'Данные запаздывают или неполны — нового сигнала нет','errors':errors}

if __name__ == '__main__':
    print(json.dumps(collect(), ensure_ascii=False))
