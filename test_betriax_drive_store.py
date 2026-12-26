import json
import unittest
from betriax_drive_store import save

REPORT = "7f1d3a52-6c1f-4f0e-9d0a-2b8f4f6f3a11"


class Answer:
    def __init__(self, content=b"", data=None):
        self.content, self.data = content, data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class Drive:
    """Stores the uploaded part as the real service does."""
    def __init__(self, damage=b""):
        self.damage = damage

    def post(self, url, params, headers, data, timeout):
        boundary = headers["Content-Type"].split("boundary=")[1].encode()
        _, metadata, content, _ = data.split(b"--" + boundary)
        self.metadata = json.loads(metadata.split(b"\r\n\r\n", 1)[1])
        self.content = content.split(b"\r\n\r\n", 1)[1][:-2] + self.damage
        return Answer(data={"id": "file"})

    def get(self, url, params, timeout):
        return Answer(self.content)


class DriveStoreTests(unittest.TestCase):
    def test_saved_and_read_back(self):
        drive = Drive()
        self.assertEqual(save('{"entity":"Ficción ñ"}'.encode(), REPORT, "folder", drive), "file")
        self.assertEqual(drive.metadata, {"name": REPORT + ".json", "parents": ["folder"], "mimeType": "application/json"})

    def test_different_content_is_an_error(self):
        with self.assertRaises(RuntimeError):
            save(b"{}", REPORT, "folder", Drive(b" "))

    def test_invalid_reference(self):
        with self.assertRaises(ValueError):
            save(b"{}", "../otro", "folder", Drive())


if __name__ == "__main__":
    unittest.main()
