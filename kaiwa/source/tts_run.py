# 用 edge-tts（ja-JP-NanamiNeural，0.9 倍速）錄製所有音檔到 site/aud/
import asyncio, json, os, certifi
certifi.where = lambda: '/root/.ccr/ca-bundle.crt'  # 走代理憑證
import edge_tts

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'site/aud')
os.makedirs(OUT, exist_ok=True)
items = json.load(open(os.path.join(BASE, 'tts.json'), encoding='utf-8'))

async def one(aid, text, sem):
    path = os.path.join(OUT, aid + '.mp3')
    async with sem:
        for k in range(5):
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                return True
            try:
                await edge_tts.Communicate(text, 'ja-JP-NanamiNeural', rate='-10%').save(path)
            except Exception:
                await asyncio.sleep(2 + k * 3)
        return os.path.exists(path) and os.path.getsize(path) > 1000

async def main():
    sem = asyncio.Semaphore(6)
    res = await asyncio.gather(*[one(a, t, sem) for a, t in items])
    miss = [items[i][0] for i, ok in enumerate(res) if not ok]
    print('DONE', len(items) - len(miss), '/', len(items), 'missing:', miss[:20])

asyncio.run(main())
