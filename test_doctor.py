import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from gpu_sentinel.__main__ import main
from gpu_sentinel.doctor import diagnose


class DoctorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_missing(self):
        out = io.StringIO()
        with patch('gpu_sentinel.doctor.shutil.which',return_value=None), redirect_stdout(out):
            self.assertEqual(main(['doctor','--directory',str(self.root)]),1)
        self.assertIn('NVIDIA_SMI_MISSING',json.loads(out.getvalue())['errors'])
        self.assertEqual(list(self.root.iterdir()),[])

    def test_clean(self):
        xml = '<root><driver_version>565.32</driver_version><gpu><temperature><gpu_temp>45 C</gpu_temp></temperature></gpu></root>'
        with patch('gpu_sentinel.doctor.shutil.which',return_value='smi'),patch(
            'gpu_sentinel.doctor.processes',return_value={'test'}),patch(
            'gpu_sentinel.hardware.query',side_effect=[xml,'5,1200,5000,45']):
            report=diagnose(directory=self.root)
        self.assertEqual(report['errors'],[])
        self.assertEqual(report['driver'],'565.32')
        self.assertEqual(report['xml_sensors'],1)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_privacy(self):
        secret = 'https://192.0.2.4/hooks/FAKE_SECRET'
        config = self.root/'user-data.json'
        config.write_text(json.dumps({'token':secret}))
        with patch('gpu_sentinel.doctor.shutil.which',return_value='smi'),patch(
            'gpu_sentinel.doctor.processes',side_effect=OSError(secret)),patch(
            'gpu_sentinel.hardware.query',side_effect=OSError(secret)):
            report=diagnose(config=config,directory=self.root/'missing')
        self.assertEqual(len(report['errors']),5)
        for forbidden in [str(self.root),'user-data','192.0.2.4','FAKE_SECRET']:
            self.assertNotIn(forbidden,json.dumps(report))

    def test_invalid_driver_and_configured_gpu(self):
        config=self.root/'settings.json'
        config.write_text('{"gpu":2}')
        xml='<root><driver_version>192.0.2.4</driver_version><gpu/></root>'
        with patch('gpu_sentinel.doctor.shutil.which',return_value='smi'),patch(
            'gpu_sentinel.hardware.query',side_effect=[xml,'N/A']):
            report=diagnose(config=config,directory=self.root)
        self.assertEqual(report['gpu_index'],2)
        self.assertIsNone(report['driver'])
        self.assertIn('TEMP_UNAVAILABLE',report['errors'])
        self.assertIn('GPU_CSV_UNAVAILABLE',report['errors'])
