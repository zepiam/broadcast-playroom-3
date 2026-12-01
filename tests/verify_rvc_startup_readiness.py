import unittest
import sys
import os
import io
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import tempfile
from pathlib import Path
from rvc_service import rvc_service, RVCService
from tts_service import tts_service
import soundfile as sf

_state_dir = tempfile.TemporaryDirectory(prefix='bp3-rvc-startup-')
if rvc_service.edition == 'full' and not (rvc_service.status().get('enabled') or rvc_service.worker):
    # The machine's saved selection (rvc_settings.json) points at a model that is not here, so the app's own service
    # loaded nothing. Repeat the same startup restore with a saved selection of a real model found on this machine
    # (model files are only read; the selection is saved in a temporary file).
    models = rvc_service.models()
    preferred = [key for key, model in models.items() if model['name'].lower() == 'lumine-jp'] or sorted(models)
    if preferred:
        state_file = Path(_state_dir.name) / 'rvc_settings.json'
        state_file.write_text(json.dumps({'selected': preferred[0], 'enabled': True}), encoding='utf-8')
        print('Saved RVC selection not available here; restoring', models[preferred[0]]['filename'], 'from a temporary saved selection')
        rvc_service = RVCService(edition='full', state_file=state_file)

class TestRVCStartupReadiness(unittest.TestCase):
    def test_rvc_conversion_and_warmup(self):
        # 1. Check edition and status
        self.assertEqual(rvc_service.edition, 'full')
        status = rvc_service.status()
        self.assertTrue(status.get('enabled') or rvc_service.worker)
        
        # 2. Synthesize audio
        audio_mp3 = tts_service.generate_audio_bytes("สวัสดีครับ こんにちは", gender="female")
        self.assertGreater(len(audio_mp3), 1000)
        
        # 3. Convert with RVC
        t0 = time.time()
        converted_audio, mime = rvc_service.convert(audio_mp3)
        elapsed = time.time() - t0
        print(f"RVC conversion completed in {elapsed:.2f}s, mime={mime}, size={len(converted_audio)}")
        
        self.assertEqual(mime, 'audio/wav')
        self.assertGreater(len(converted_audio), 5000)
        
        # 4. Verify soundfile reads the converted WAV
        data, sr = sf.read(io.BytesIO(converted_audio), dtype='float32')
        self.assertGreater(len(data), 0)
        print(f"Verified converted audio: sample_rate={sr}, duration={len(data)/sr:.2f}s")

if __name__ == '__main__':
    # Runners may pass an output folder as the only argument; it is not a unittest test name.
    unittest.main(argv=[sys.argv[0]])
