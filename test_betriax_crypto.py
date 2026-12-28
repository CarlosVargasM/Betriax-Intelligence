import os
import unittest
from unittest.mock import patch
from betriax_crypto import (normalize_address, extract_addresses, parse_ofac_wallets,
    screen, HistoryProvider, Transfer, TRON_USDT, ETH_USDT, screen_request)

A, B, C, D = ["0x" + f"{i:040x}" for i in range(1, 5)]
T = TRON_USDT
def tx(sender, recipient, time, n=1):
    return Transfer("0x" + f"{n:064x}", sender, recipient, time, 1234567)
def tag(address, confirmed=True):
    return {"record_id": "99", "listed_name": "Synthetic", "listed_address": address, "network_confirmed": confirmed}
def sanctions_for(*addresses):
    return lambda: ({("ethereum", a): [tag(a)] for a in addresses}, {"status": "completed"})
class Provider:
    def __init__(self, rows, status="completed"):
        self.rows, self.status, self.calls = rows, status, []
    def history(self, chain, address):
        self.calls.append(address)
        return [t for t in self.rows if address in (t.sender, t.recipient)], self.status

class CryptoTests(unittest.TestCase):
    def test_normalize_and_extract(self):
        self.assertEqual(normalize_address(T), ("tron", T))
        self.assertEqual(normalize_address(ETH_USDT.upper().replace("0X","0x")), ("ethereum", ETH_USDT))
        self.assertEqual(len(extract_addresses(T+" "+A+" "+T)), 2)
        with self.assertRaises(ValueError): normalize_address(T[:-1]+"a")
        with self.assertRaises(ValueError): normalize_address(A, "tron")
    def test_exact_ofac_and_ambiguous(self):
        xml = f"""<sdnList><publshInformation><Record_Count>1</Record_Count></publshInformation>
        <sdnEntry><uid>99</uid><lastName>Test entity</lastName><idList>
        <id><idType>Digital Currency Address - ETH</idType><idNumber>{A}</idNumber></id>
        <id><idType>Digital Currency Address - USDT</idType><idNumber>{B}</idNumber></id>
        <id><idType>Digital Currency Address - TRX</idType><idNumber>{T}</idNumber></id>
        <id><idType>Passport</idType><idNumber>{C}</idNumber></id>
        <id><idType>Digital Currency Address - BNB</idType><idNumber>{D}</idNumber></id>
        </idList></sdnEntry></sdnList>""".encode()
        tags, _ = parse_ofac_wallets(xml)
        self.assertTrue(tags[("ethereum", A)][0]["network_confirmed"])
        self.assertFalse(tags[("ethereum", B)][0]["network_confirmed"])
        self.assertTrue(tags[("tron", T)][0]["network_confirmed"])
        self.assertNotIn(("ethereum", C), tags)
        self.assertNotIn(("ethereum", D), tags)
    def test_invalid_ofac(self):
        with self.assertRaises(ValueError): parse_ofac_wallets(b"<sdnList/>")
    def test_screen_only_exact(self):
        p=Provider([])
        result=screen(A, depth=0, provider=p, sanctions=sanctions_for(A))
        self.assertEqual(result["risk"], "exact_listed_address")
        self.assertEqual(p.calls, [])
        self.assertEqual(result["matches"][0]["direction"], "self")
    def test_incoming_outgoing_chronological(self):
        p=Provider([tx(A,B,100,1),tx(B,C,110,2),tx(D,A,200,3),tx(C,D,190,4)])
        result=screen(A, depth=2, provider=p, sanctions=sanctions_for(C))
        self.assertEqual(result["risk"], "review_exposure")
        self.assertEqual({m["direction"] for m in result["matches"]}, {"incoming","outgoing"})
        self.assertTrue(all(m["hops"]==2 for m in result["matches"]))
        self.assertEqual(result["transfers"][0]["amount_usdt"], "1.234567")
        self.assertEqual(len(p.calls),len(set(p.calls)))
    def test_not_chronological(self):
        result=screen(A,depth=2,provider=Provider([tx(A,B,100),tx(B,C,90,2)]),sanctions=sanctions_for(C))
        self.assertEqual(result["risk"],"no_match_within_scope")
    def test_inconclusive_source_error(self):
        result=screen(A,provider=Provider([], "source_unavailable"),sanctions=sanctions_for())
        self.assertEqual(result["risk"],"inconclusive")
    def test_inconclusive_ofac_error(self):
        def fail(): raise OSError()
        result=screen(A,provider=Provider([]),sanctions=fail)
        self.assertEqual(result["risk"],"inconclusive")
        self.assertEqual(result["sanctions"]["status"],"source_unavailable")
    def test_budget_declared(self):
        result=screen(A,depth=2,wallet_budget=1,provider=Provider([tx(A,B,100)]),sanctions=sanctions_for())
        self.assertEqual(result["coverage"]["status"],"partial")
        self.assertIn("wallet_budget",result["coverage"]["gaps"])
    def test_tron_pagination_and_filter(self):
        row={"type":"Transfer","token_info":{"address":T,"decimals":6},"from":T,"to":T,
             "transaction_id":"a"*64,"block_timestamp":1,"value":"1234567"}
        approval={**row,"type":"Approval"}
        responses=iter([{"success":True,"data":[row,approval],"meta":{"fingerprint":"next"}},
                        {"success":True,"data":[],"meta":{}}])
        p=HistoryProvider(fetch=lambda *args:next(responses))
        records,status=p.history("tron",T)
        self.assertEqual((len(records),status),(1,"completed"))
        self.assertEqual(records[0].units,1234567)
    def test_ethereum_missing_key(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(HistoryProvider().history("ethereum",A),([],"not_configured"))
    def test_bad_api_request(self):
        with self.assertRaises(ValueError): screen_request({"address":A,"depth":-1})
        with self.assertRaises(ValueError): screen_request({"address":A,"private_key":"not-a-real-key"})
if __name__=="__main__": unittest.main()
