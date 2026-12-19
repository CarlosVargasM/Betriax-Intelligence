"""Targeted official procurement queries, without bulk downloads."""
import os
import json
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen
from betriax_core import Evidence, normalize

class ChileCompraConnector:
    country = "CL"
    category = "procurement"
    name = "ChileCompra"
    base = "https://api.mercadopublico.cl/servicios/v1/Publico/"
    def __init__(self, supplier_ruts, ticket=None):
        self.supplier_ruts = {normalize(k):v for k,v in supplier_ruts.items()}
        self.ticket = ticket or os.environ.get("CHILECOMPRA_TICKET")
    def query(self, endpoint, **params):
        if not self.ticket:
            raise RuntimeError("ChileCompra ticket required")
        with urlopen(self.base + endpoint + "?" + urlencode(dict(params, ticket=self.ticket)), timeout=30) as response:
            return json.load(response)
    def search(self, entity):
        rut = self.supplier_ruts.get(normalize(entity))
        if not rut:
            raise ValueError("Verified supplier RUT required")
        suppliers = self.query("Empresas/BuscarProveedor", rutempresaproveedor=rut)
        for supplier in suppliers["ListaEmpresas"]:
            code = supplier["CodigoEmpresa"]
            for endpoint in ("licitaciones.json", "ordenesdecompra.json"):
                result = self.query(endpoint, CodigoProveedor=code)
                for row in result["Listado"]:
                    yield Evidence("CL", self.category, entity,
                        "https://www.mercadopublico.cl/", endpoint + ":" + str(row["Codigo"]),
                        {"supplier_rut":rut,"supplier_code":code,"record":row,"record_type":endpoint},
                        datetime.now(timezone.utc).isoformat())
