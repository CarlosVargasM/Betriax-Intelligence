import io
import json
import os
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from betriax_cloud import application
from betriax_web import make_server

A="0x"+"1"*40
REPORT={"report_id":"synthetic", "risk":"inconclusive"}
class ApiTests(unittest.TestCase):
    def call(self,path,method="GET",payload=None):
        data=json.dumps(payload).encode() if payload is not None else b""
        status=[]
        result=application({"PATH_INFO":path,"REQUEST_METHOD":method,"CONTENT_LENGTH":str(len(data)),
            "wsgi.input":io.BytesIO(data)},lambda s,h:status.append(s))
        return status[0],b"".join(result)
    @patch("betriax_cloud.screen_request",return_value=REPORT)
    def test_cloud_route(self,screen):
        with patch.dict(os.environ,{},clear=True):
            status,result=self.call("/api/crypto/screen","POST",{"address":A})
        self.assertEqual(status,"200 OK")
        self.assertEqual(json.loads(result)["storage"],"not_configured")
        screen.assert_called_once_with({"address":A})
    @patch("betriax_cloud.screen_request",return_value=REPORT)
    def test_cloud_auth(self,screen):
        with patch.dict(os.environ,{"K_SERVICE":"betriax"},clear=True):
            self.assertEqual(self.call("/api/crypto/screen","POST",{"address":A})[0],"403 Forbidden")
        screen.assert_not_called()
    def test_invalid_address(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(self.call("/api/crypto/screen","POST",{"address":"invalid"})[0],"400 Bad Request")
    def test_page(self):
        status,content=self.call("/crypto.html")
        self.assertEqual(status,"200 OK")
        self.assertIn(b"CRYPTO INTELLIGENCE",content)
        self.assertIn(b'<a id="cryptoNav" href="./crypto.html"', self.call("/")[1])
    @patch("betriax_web.screen_request",return_value=REPORT)
    def test_local_http_route(self,screen):
        with make_server(0) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                base=f"http://127.0.0.1:{server.server_port}"
                with urlopen(base+"/crypto.html",timeout=5) as response:
                    self.assertEqual(response.status,200)
                req=Request(base+"/api/crypto/screen",data=json.dumps({"address":A}).encode(),
                            headers={"Content-Type":"application/json"},method="POST")
                with urlopen(req,timeout=5) as response:
                    self.assertEqual(json.load(response),REPORT)
            finally:
                server.shutdown()
                thread.join(timeout=5)
        screen.assert_called_once_with({"address":A})
if __name__=="__main__":unittest.main()
