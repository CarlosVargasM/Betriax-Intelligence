# Betriax Crypto Intelligence

Primera integración: consulta de direcciones públicas, USDT TRC20/ERC20, historial confirmado, coincidencia exacta de dirección OFAC SDN, rutas transaccionales cronológicas entrantes/salientes con evidencia por hash. No se infiere identidad, propiedad común ni coincidencia de las mismas unidades monetarias a través de intermediarios.

## Uso
- En el motor local o Cloud Run, acceder a `/crypto.html` desde la navegación principal.
- `POST /api/crypto/screen`: JSON `{"address":"<dirección pública>","chain":"tron","depth":2}`. También `ethereum` o null para detección de formato. `depth:0` solo contrasta dirección OFAC.
- Se conserva la autenticación Cloud Run y el almacenamiento Drive de informes existente. No se ejecutan consultas mediante GitHub Actions. No se contratan servicios.
- TronGrid: `TRONGRID_API_KEY` opcional según cuota del proveedor. Ethereum: `ETHERSCAN_API_KEY` (obligatoria por proveedor; puede configurarse con plan gratuito según sus condiciones). Si no está configurado o falla, se declara explícitamente.
- Presupuestos operativos de consulta configurables: `BETRIAX_CRYPTO_DEPTH`, `BETRIAX_CRYPTO_WALLETS`, `BETRIAX_CRYPTO_PAGES` (por defecto 2, 25 y 5). No limitan el período histórico; al alcanzarse se declara cobertura parcial. Los proveedores devuelven páginas y aplican límites externos.
- La fuente OFAC usa el caché y descarga existentes de Betriax, conserva fecha/hash de la lista y no confunde error con no coincidencia. Las coincidencias EVM con identificador de red ambiguo llevan a revisión, no a identidad confirmada.
- Los importes se expresan como valores decimales exactos de USDT por evento observado. No se suman en una métrica de exposición: una misma transferencia puede aparecer en varias rutas, y algunas fuentes no entregan índice de evento; el grafo deduplica registros idénticos.

## Fuentes y próximos adaptadores
- [OFAC lista SDN (identificadores de moneda digital)](https://ofac.treasury.gov/faqs/594)
- [TronGrid TRC20](https://developers.tron.network/docs/get-trc20-transaction-history)
- [Etherscan API](https://docs.etherscan.io/endpoint-overview)
- [CryptTrace](https://github.com/bobslayerX/crypttrace), referencia funcional (MIT), no se ha copiado código.
- [GraphSense](https://graphsense.org/documentation), referencia para TagPacks y un proveedor de historial alternativo. Su infraestructura/etiquetas no están conectadas en esta fase.
- [Telethon](https://codeberg.org/Lonami/Telethon): extracción de direcciones en texto autorizado a desarrollar como conector posterior. La función local `extract_addresses` acepta texto proporcionado por el analista, sin autenticarse en plataformas ni recopilar perfiles.
- OpenSanctions: el motor de personas/empresas sigue intacto. Incorporar datos de wallets requiere un adaptador de su esquema específico y comprobar licencias.
- No se dispone todavía de clustering fiable para TRON/Ethereum, balances, trazabilidad entre cadenas, datos propietarios Elliptic/TRM/Chainalysis ni atribución amplia de exchanges. No se presenta la primera integración como equivalente a esos servicios.
- Antes de habilitar producción, comprobar conectividad real de OFAC, TronGrid y Etherscan con el entorno de despliegue y evaluar cobertura/latencia en muestras documentadas.
