import tempfile
import unittest
from pathlib import Path
from betriax_registry_import import RegistryExportConnector
from betriax_core import Engine

class RegistryTests(unittest.TestCase):
    def test_import(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.csv"
            path.write_text("name,id\nEmpresa de prueba,TEST-1\nOtra empresa,TEST-2\n", encoding="utf-8")
            connector = RegistryExportConnector("CL", "Registro de Empresas y Sociedades", path, "name", "id")
            result = Engine([connector]).investigate("EMPRESA DE PRUEBA", "CL")
            self.assertEqual(len(result["evidence"]), 1)
            self.assertEqual(result["evidence"][0]["record_id"], "TEST-1")
    def test_missing_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.csv"
            path.write_text("other\nvalue\n", encoding="utf-8")
            connector = RegistryExportConnector("CL", "Registro de Empresas y Sociedades", path, "name", "id")
            self.assertEqual(Engine([connector]).investigate("Test", "CL")["coverage"][0]["status"], "error")
