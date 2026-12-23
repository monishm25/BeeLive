"""Regression checks using a local fake ESP32-CAM."""
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from app import create_app
from config import Config
from services.camera_status import CameraStatus, camera_urls

class FakeCamera(BaseHTTPRequestHandler):
    online = True
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({'status': 'online' if self.online else 'offline'}).encode())
    def log_message(self, *_args):
        pass

class DashboardFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), FakeCamera)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.origin = 'http://127.0.0.1:' + str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        FakeCamera.online = True
        class TestConfig(Config):
            TESTING = True
            MONGO_ENABLED = MQTT_ENABLED = SIMULATOR_ENABLED = False
            PREDICTION_DB_PATH = ':memory:'
        with patch.dict(os.environ, {'CAMERA_STATUS_URL': '', 'CAMERA_STREAM_URL': ''}):
            self.app = create_app(TestConfig, False, False, False)
        self.camera = self.app.extensions['camera_status']
        self.camera.path = Path(self.temp.name) / 'camera.json'
        self.client = self.app.test_client()
    def tearDown(self):
        self.app.extensions['prediction_store']._conn.close()
        self.temp.cleanup()
    def test_weight_history_and_http_status(self):
        for w in (0, 909.29):
            response = self.client.post('/api/telemetry', json={
                'source': 'device', 'device_id': 'esp32-s3-beelive-01',
                'benchWeightGrams': w, 'weight': None, 'weightCalibrated': False,
                'innerTemperature': 27, 'innerHumidity': 68,
                'outerTemperature': 27, 'outerHumidity': 69,
            })
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json['data']['benchWeightGrams'], w)
            self.assertIsNone(response.json['data']['weight'])
        history = self.client.get('/api/telemetry/history?limit=5').json['data']
        self.assertEqual([r['benchWeightGrams'] for r in history], [0, 909.29])
        states = self.client.get('/api/components').json['data']
        self.assertEqual(states['http'], 'connected')
        self.assertEqual(states['hx711'], 'connected')
        self.assertEqual(states['mqtt'], 'disabled')
    def test_camera_save_shared_status_persistence_and_offline(self):
        response = self.client.post('/api/camera/config', json={'stream_url': self.origin+'/stream'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['data']['status'], 'connected')
        self.assertEqual(self.client.get('/api/components').json['data']['esp32Cam'], 'connected')
        restored = CameraStatus(self.camera.path)
        self.assertEqual(restored.status()['status'], 'connected')
        FakeCamera.online = False
        self.assertEqual(self.camera.status(force=True)['status'], 'disconnected')
    def test_wrong_ip_can_be_replaced(self):
        self.camera.configure('http://127.0.0.1:1/stream')
        self.assertEqual(self.camera.status()['status'], 'disconnected')
        response = self.client.post('/api/camera/config', json={'stream_url': self.origin+'/stream'})
        self.assertEqual(response.json['data']['status'], 'connected')
    def test_invalid_urls(self):
        for url in ('', 'file:///etc/passwd', 'http://user:pass@localhost/stream', 123):
            response = self.client.post('/api/camera/config', json={'stream_url': url})
            self.assertEqual(response.status_code, 400)
    def test_split_ports(self):
        self.assertEqual(camera_urls('http://192.168.1.10:81/stream')[1],
                         'http://192.168.1.10/api/status')
    def test_disconnected_without_telemetry(self):
        states = self.client.get('/api/components').json['data']
        self.assertEqual(states['http'], 'disconnected')
        self.assertEqual(states['esp32'], 'disconnected')
        self.assertEqual(states['esp32Cam'], 'unknown')
