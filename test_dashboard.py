import http.client
import json
import threading
import unittest

from gpu_sentinel import dashboard as ui
from gpu_sentinel import hardware as hw


class HardwareTests(unittest.TestCase):
    def test_cpu_first_sample(self):
        self.assertIsNone(hw.cpu_load(None, (3, 1)))

    def test_cpu_delta(self):
        self.assertEqual(hw.cpu_load((100, 20), (140, 30)), 75)

    def test_counter_reset(self):
        self.assertIsNone(hw.cpu_load((100, 20), (40, 5)))

    def test_devices(self):
        rows = hw.parse_cards(
            "0, RTX 5080, 123, 12, 4000, 16384, 45, 80.5, N/A\n"
            '1, "Graphics, B", 123, 2, 800, 8192, 60, N/A, 25'
        )
        self.assertEqual(len(rows), 2)
        self.assertIsNone(rows[0]["fan"])
        self.assertEqual(rows[1]["name"], "Graphics, B")
        self.assertEqual(rows[0]["power"], 80.5)

    def test_no_load(self):
        self.assertIsNone(hw.parse_cards("0,A,1,N/A,1,2,3,4,5")[0]["load"])

    def test_invalid(self):
        for raw in ["0,A,1,101,1,2,3,4,5", "0,A,1,2,3,2,4,5,6", "0,A"]:
            self.assertFalse(hw.parse_cards(raw))

    def test_windows_inventory(self):
        rows = hw.windows_inventory(
            dict(
                board=[
                    dict(Manufacturer="ASUS", Product="B850M-K", SerialNumber="hidden")
                ],
                ram=[dict(Capacity=16 * hw.GIB, ConfiguredClockSpeed=6000)],
                fallback=[dict(FriendlyName="SSD", Size=100 * hw.GIB)],
            )
        )
        self.assertIn(("Anakart", "ASUS B850M-K"), rows)
        self.assertNotIn("hidden", str(rows))
        self.assertIn("16.0 GiB", str(rows))
        self.assertIn("SSD", str(rows))

    def test_empty_inventory(self):
        self.assertEqual(hw.windows_inventory({}), [])

    def test_demo(self):
        self.assertTrue(ui.demo(1)["demo"])
        self.assertNotEqual(ui.demo(1), ui.demo(4))


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http, url = ui.server({"sample": ui.demo(1)})
        cls.key = url.split("#")[-1]
        cls.worker = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.worker.join()

    def get(self, path="/data", **headers):
        conn = http.client.HTTPConnection(*self.http.server_address, timeout=2)
        conn.request("GET", path, headers=headers)
        resp = conn.getresponse()
        result = resp.status, resp.read()
        conn.close()
        return result

    def test_local_only(self):
        self.assertEqual(self.http.server_address[0], "127.0.0.1")

    def test_valid(self):
        code, body = self.get(**{"X-Sentinel": self.key})
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(body)["sample"]["demo"])

    def test_missing_token(self):
        self.assertEqual(self.get()[0], 404)

    def test_unrelated_host(self):
        self.assertEqual(self.get(Host="example.org")[0], 403)

    def test_static(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertNotIn(self.key.encode(), body)
        self.assertEqual(self.get("/README.md")[0], 404)
