import io, wave, random, unittest
from journal_audio import physical, attenuate, voice_sample, samples
class AudioTests(unittest.TestCase):
 def test_physical(self):
  for event in ('open','close','write','erase'):
   with wave.open(io.BytesIO(physical(event,12,random.Random(1)))) as w:
    self.assertEqual(w.getsampwidth(),2); self.assertGreater(w.getnframes(),0)
 def test_mute(self):
  with wave.open(io.BytesIO(attenuate(physical('write',12),0))) as w:
   self.assertFalse(any(w.readframes(w.getnframes())))
 def test_missing(self): self.assertIsNone(voice_sample('/nonexistent'))
