import sys, asyncio, certifi
certifi.where = lambda: "/root/.ccr/ca-bundle.crt"
import edge_tts
import edge_tts.communicate as c
try: c._SSL_CTX = __import__("ssl").create_default_context(cafile="/root/.ccr/ca-bundle.crt")
except Exception: pass
async def main(text, voice, rate, pitch, out):
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(out)
asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]))
