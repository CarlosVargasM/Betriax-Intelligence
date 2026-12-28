"""USDT blockchain evidence screening. No keys, signing, transfers or identity inference."""
import hashlib
import json
import os
import re
import uuid
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from betriax_cache import downloaded_at
from betriax_sanctions import OFAC, fetch_cached, xml_root, val, names_join

TRON_USDT = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
ETH_USDT = "0xdac17f958d2ee523a2206206994597c13d831ec7"
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
TRON_API = "https://api.trongrid.io/v1/accounts/"
ETH_API = "https://api.etherscan.io/v2/api"
OFAC_URL = OFAC + "SDN.XML"


def checksum(data):
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()[:4]


def b58encode(data):
    n = int.from_bytes(data, "big")
    result = ""
    while n:
        n, rem = divmod(n, 58)
        result = B58[rem] + result
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + result


def normalize_address(address, chain=None):
    if not isinstance(address, str):
        raise ValueError("Dirección inválida")
    address = address.strip()
    if (chain in (None, "ethereum") and re.fullmatch(r"0x[0-9a-fA-F]{40}", address)):
        return "ethereum", address.lower()
    if chain in (None, "tron"):
        if re.fullmatch(r"(?:0x)?41[0-9a-fA-F]{40}", address):
            payload = bytes.fromhex(address.removeprefix("0x"))
            return "tron", b58encode(payload + checksum(payload))
        if re.fullmatch(r"T[1-9A-HJ-NP-Za-km-z]{33}", address):
            n = 0
            for char in address:
                n = n * 58 + B58.index(char)
            data = n.to_bytes(25, "big")
            if data[0] == 65 and data[-4:] == checksum(data[:-4]):
                return "tron", address
    raise ValueError("Dirección TRON/Ethereum inválida")


def extract_addresses(message):
    """Only public address candidates in analyst-supplied text; never collect user identities."""
    if not isinstance(message, str):
        raise ValueError("Texto inválido")
    addresses = set()
    for token in re.findall(r"(?<![A-Za-z0-9])(?:0x[0-9a-fA-F]{40}|T[1-9A-HJ-NP-Za-km-z]{33})(?![A-Za-z0-9])", message):
        try:
            addresses.add(normalize_address(token))
        except ValueError:
            continue
    return [{"chain": chain, "address": address} for chain, address in sorted(addresses)]


def parse_ofac_wallets(raw):
    root = xml_root(raw)
    nodes = root.findall("sdnEntry")
    if root.tag != "sdnList" or not nodes:
        raise ValueError("Lista SDN inválida")
    count = val(root, "publshInformation/Record_Count")
    if count and (not count.isdigit() or int(count) != len(nodes)):
        raise ValueError("Conteo SDN incorrecto")
    result = {}
    for node in nodes:
        for identifier in node.findall("./idList/id"):
            typ = val(identifier, "idType")
            if not typ.casefold().startswith("digital currency address"):
                continue
            raw_address = val(identifier, "idNumber")
            try:
                chain, address = normalize_address(raw_address)
            except ValueError:
                continue
            currency = typ.split("-", 1)[-1].strip().upper()
            # TRON Base58/hex establishes network. EVM 0x does not: require ETH/ERC20
            # for an Ethereum-confirmed designation; USDT-only uses address-format evidence.
            network_confirmed = chain == "tron" or currency in {"ETH", "ERC20", "USDT-ERC20"}
            if chain == "ethereum" and currency not in {"ETH", "ERC20", "USDT", "USDT-ERC20", "USDC"}:
                continue
            evidence = {"source": "OFAC SDN", "source_url": "https://sanctionslist.ofac.treas.gov/",
                        "record_id": val(node, "uid"), "listed_name": names_join(node, ("firstName", "lastName")),
                        "identifier_type": typ, "listed_address": raw_address,
                        "network_confirmed": network_confirmed,
                        "programs": [p.text.strip() for p in node.findall("./programList/program") if p.text]}
            result.setdefault((chain, address), []).append(evidence)
    return result, val(root, "publshInformation/Publish_Date")


def load_ofac():
    raw = fetch_cached(OFAC_URL)
    tags, published = parse_ofac_wallets(raw)
    if not tags:
        raise ValueError("Sin identificadores de redes compatibles en la lista SDN")
    return tags, {"status": "completed", "source_url": OFAC_URL, "published": published,
                  "downloaded_at": downloaded_at(OFAC_URL), "sha256": hashlib.sha256(raw).hexdigest(),
                  "wallets_indexed": len(tags)}


@dataclass(frozen=True)
class Transfer:
    transaction: str
    sender: str
    recipient: str
    timestamp_ms: int
    units: int
    event_index: str = ""

    def serialize(self, chain):
        base = "https://tronscan.org/#/transaction/" if chain == "tron" else "https://etherscan.io/tx/"
        return {**asdict(self), "units": str(self.units), "amount_usdt": str(Decimal(self.units) / Decimal(10**6)),
                "source_url": base + self.transaction}


def get_json(url, headers=None):
    with urlopen(Request(url, headers={"Accept": "application/json", **(headers or {})}), timeout=20) as response:
        return json.load(response)


def parse_transfer(row, chain):
    if chain == "tron":
        if row.get("type") != "Transfer":
            return None
        token = row["token_info"]
        if normalize_address(token["address"], chain)[1] != TRON_USDT or int(token["decimals"]) != 6:
            return None
        txid, timestamp = row["transaction_id"], int(row["block_timestamp"])
        event_index = str(row.get("event_index", ""))
    else:
        if normalize_address(row["contractAddress"], chain)[1] != ETH_USDT or int(row["tokenDecimal"]) != 6:
            return None
        txid, timestamp = row["hash"], int(row["timeStamp"]) * 1000
        if int(row.get("confirmations", 0)) < 1:
            return None
        event_index = str(row.get("logIndex", ""))
    pattern = r"[0-9a-fA-F]{64}" if chain == "tron" else r"0x[0-9a-fA-F]{64}"
    if not re.fullmatch(pattern, txid):
        raise ValueError("Hash inválido")
    units = int(row["value"])
    if units <= 0:
        return None
    return Transfer(txid.lower(), normalize_address(row["from"], chain)[1],
                    normalize_address(row["to"], chain)[1], timestamp, units, event_index)


class HistoryProvider:
    def __init__(self, fetch=get_json, pages=5):
        self.fetch, self.pages = fetch, pages

    def history(self, chain, address):
        records, seen_cursors, invalid_rows = [], set(), 0
        for page in range(1, self.pages + 1):
            try:
                if chain == "tron":
                    query = {"only_confirmed": "true", "contract_address": TRON_USDT, "limit": 200}
                    if seen_cursors:
                        query["fingerprint"] = cursor
                    key = os.environ.get("TRONGRID_API_KEY")
                    data = self.fetch(TRON_API + address + "/transactions/trc20?" + urlencode(query),
                                      {"TRON-PRO-API-KEY": key} if key else {})
                    if data.get("success") is not True or not isinstance(data.get("data"), list):
                        raise ValueError("Respuesta TronGrid inválida")
                    rows, cursor = data["data"], data.get("meta", {}).get("fingerprint")
                else:
                    key = os.environ.get("ETHERSCAN_API_KEY")
                    if not key:
                        return records, "not_configured"
                    query = {"chainid": 1, "module": "account", "action": "tokentx", "address": address,
                             "contractaddress": ETH_USDT, "page": page, "offset": 100, "sort": "desc", "apikey": key}
                    data = self.fetch(ETH_API + "?" + urlencode(query), {})
                    rows = data.get("result")
                    if not isinstance(rows, list) or (data.get("status") != "1" and
                            (rows or data.get("message") != "No transactions found")):
                        raise ValueError("Respuesta Etherscan inválida")
                    cursor = str(page) if len(rows) == 100 else None
                for row in rows:
                    try:
                        transfer = parse_transfer(row, chain)
                        if transfer and address in (transfer.sender, transfer.recipient):
                            records.append(transfer)
                    except (ValueError, KeyError, TypeError):
                        invalid_rows += 1
                if not cursor:
                    return records, "partial_invalid_rows" if invalid_rows else "completed"
                if cursor in seen_cursors:
                    return records, "partial_repeated_cursor"
                seen_cursors.add(cursor)
            except Exception:
                return records, "partial_source_error" if records else "source_unavailable"
        return records, "partial_page_budget"


def screen(address, chain=None, *, depth=2, wallet_budget=25, pages=5, provider=None, sanctions=load_ofac):
    """Trace chronological paths in both directions; paths are not proof that the same funds moved."""
    chain, address = normalize_address(address, chain)
    if any(type(i) is not int or i < minimum for i, minimum in ((depth, 0), (wallet_budget, 1), (pages, 1))):
        raise ValueError("Parámetros de cobertura inválidos")
    provider = provider or HistoryProvider(pages=pages)
    try:
        tags, sanctions_status = sanctions()
    except Exception:
        tags, sanctions_status = {}, {"status": "source_unavailable", "source_url": OFAC_URL}
    cache, transfers, matches, gaps = {}, set(), [], set()
    nodes = {address}
    detected = set()
    for direction in ("outgoing", "incoming"):
        start = (address, 0, -1 if direction == "outgoing" else float("inf"), (), (address,))
        queue = deque([start])
        best_time = {}
        while queue:
            wallet, hops, bound, path, visited = queue.popleft()
            marker = (wallet, hops)
            prior = best_time.get(marker)
            if prior is not None and (bound >= prior if direction == "outgoing" else bound <= prior):
                continue
            best_time[marker] = bound
            for tag in tags.get((chain, wallet), []):
                key = (wallet, tag["record_id"], direction, hops)
                if key not in detected and (hops or direction == "outgoing"):
                    detected.add(key)
                    matches.append({"address": wallet, "hops": hops, "direction": direction if hops else "self",
                                    "path": [t.serialize(chain) for t in path], "evidence": tag})
            if hops >= depth:
                continue
            if wallet not in cache:
                if len(cache) >= wallet_budget:
                    gaps.add("wallet_budget")
                    continue
                cache[wallet] = provider.history(chain, wallet)
            rows, status = cache[wallet]
            if status != "completed":
                gaps.add(status)
            for row in rows:
                if direction == "outgoing":
                    if row.sender != wallet or row.timestamp_ms < bound:
                        continue
                    other = row.recipient
                else:
                    if row.recipient != wallet or row.timestamp_ms > bound:
                        continue
                    other = row.sender
                if other in visited:
                    continue
                nodes.add(other)
                transfers.add(row)
                queue.append((other, hops+1, row.timestamp_ms, (*path, row), (*visited, other)))
    if any(m["hops"] == 0 and m["evidence"]["network_confirmed"] for m in matches):
        risk = "exact_listed_address"
    elif matches:
        risk = "review_exposure"
    elif gaps or sanctions_status["status"] != "completed":
        risk = "inconclusive"
    else:
        risk = "no_match_within_scope"
    return {"report_id": str(uuid.uuid4()), "module": "crypto", "chain": chain, "address": address, "asset": "USDT",
            "generated_at": datetime.now(timezone.utc).isoformat(), "risk": risk, "sanctions": sanctions_status,
            "coverage": {"status": "partial" if gaps or sanctions_status["status"] != "completed" else "completed_within_scope",
                         "requested_hops": depth, "wallet_budget": wallet_budget, "pages_per_wallet": pages,
                         "queried_wallets": len(cache), "history_status": {w: v[1] for w, v in cache.items()}, "gaps": sorted(gaps)},
            "matches": sorted(matches, key=lambda m: (m["hops"], m["address"], m["direction"])),
            "nodes": sorted(nodes), "transfers": [r.serialize(chain) for r in sorted(transfers, key=lambda t: (t.timestamp_ms, t.transaction, t.event_index, t.sender, t.recipient, t.units))],
            "limitations": ["Las rutas son asociaciones transaccionales; no atribuyen identidad ni demuestran el flujo de las mismas unidades.",
                            "El análisis se limita a USDT en la red seleccionada y a las direcciones publicadas en OFAC SDN.",
                            "No se infiere propiedad común ni se rastrea dentro de exchanges, puentes u otras redes."]}


def screen_request(data):
    if not isinstance(data, dict) or set(data) - {"address", "chain", "depth"}:
        raise ValueError("Solicitud inválida")
    return screen(data.get("address"), data.get("chain"), depth=data.get("depth", int(os.environ.get("BETRIAX_CRYPTO_DEPTH", "2"))),
                  wallet_budget=int(os.environ.get("BETRIAX_CRYPTO_WALLETS", "25")),
                  pages=int(os.environ.get("BETRIAX_CRYPTO_PAGES", "5")))
