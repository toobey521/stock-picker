#!/usr/bin/env python3
"""更新A股K线数据 - 多线程版"""
import sys, os, json, time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.request

DATA_FILE = r'C:\Users\Administrator\Desktop\趋势选股\A股_v17数据.js'
WORKERS = 10  # 并发线程数
MIN_CANDLES = 60

def parse_existing():
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        js = f.read()
    arrays = {}
    for name in ['_d0', '_d1', '_d2', '_d3']:
        start = js.find(f'var {name}=[')
        end = js.find('];', start) + 1
        arr_str = js[start+len(f'var {name}='):end]
        arrays[name] = json.loads(arr_str)
    all_stocks = arrays['_d0'] + arrays['_d1'] + arrays['_d2'] + arrays['_d3']
    return arrays, all_stocks, js

def fetch_kline(code):
    prefix = 'sh' if code.startswith('6') else 'sz'
    url = f'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={prefix}{code}&scale=240&ma=no&datalen=120'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        resp = urllib.request.urlopen(req, timeout=15)
        raw = resp.read().decode('gbk')
        data = json.loads(raw)
        if not data or not isinstance(data, list):
            return code, None
        closes = []
        volumes = []
        for item in data:
            try:
                closes.append(int(round(float(item['close']) * 100)))
                volumes.append(int(float(item['volume'])))
            except:
                continue
        if len(closes) < MIN_CANDLES:
            return code, None
        return code, {'c': closes, 'v': volumes, 'kd': data[-1]['day']}
    except Exception as e:
        return code, None

def main():
    t0 = time.time()
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 读取现有数据...")
    arrays, all_stocks, _ = parse_existing()
    total = len(all_stocks)
    print(f"共{total}只股票，启动{WORKERS}线程")

    # 扁平化股票列表
    flat = []
    for name in ['_d0', '_d1', '_d2', '_d3']:
        flat.extend(arrays[name])

    updated = 0
    failed = 0

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {executor.submit(fetch_kline, s['code']): i for i, s in enumerate(flat)}
        for i, future in enumerate(as_completed(futures)):
            code, kline = future.result()
            idx = futures[future]
            if kline:
                flat[idx]['c'] = kline['c']
                flat[idx]['v'] = kline['v']
                flat[idx]['kd'] = kline['kd']
                flat[idx].pop('raw_features', None)
                flat[idx].pop('latest_price', None)
                flat[idx].pop('latest_date', None)
                updated += 1
            else:
                failed += 1

            if (i + 1) % 500 == 0:
                elapsed = time.time() - t0
                print(f"  [{datetime.now().strftime('%H:%M:%S')}] {i+1}/{total} 成功={updated} 失败={failed} ({elapsed:.0f}s)")

    elapsed = time.time() - t0
    print(f"\n抓取完成: 成功={updated} 失败={failed} 耗时={elapsed:.0f}s")

    # 重新分割回4组
    counts = [len(arrays['_d0']), len(arrays['_d1']), len(arrays['_d2']), len(arrays['_d3'])]
    def fmt_arr(arr):
        return json.dumps(arr, ensure_ascii=False, separators=(',', ':'))

    parts = []
    pos = 0
    for idx, name in enumerate(['_d0', '_d1', '_d2', '_d3']):
        chunk = flat[pos:pos+counts[idx]]
        parts.append(f"var {name}={fmt_arr(chunk)};")
        pos += counts[idx]
    parts.append("var allStocks=_d0.concat(_d1,_d2,_d3);")

    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts))

    new_size = os.path.getsize(DATA_FILE)
    print(f"data.js 写入完成: {new_size:,} bytes")
    print(f"最新数据日期: {flat[0]['kd']}")

if __name__ == '__main__':
    main()
