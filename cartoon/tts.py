"""Edge TTS helper: python3 tts.py TEXT VOICE RATE PITCH OUT.mp3"""
import sys, os, asyncio
BUNDLE = "/root/.ccr/ca-bundle.crt"   # agent proxy CA (only present in Claude sessions)
if os.path.exists(BUNDLE):
    import certifi
    certifi.where = lambda: BUNDLE
import edge_tts

async def main(text, voice, rate, pitch, out):
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(out)

asyncio.run(main(*sys.argv[1:6]))
