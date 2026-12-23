import io,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from betriax_refresh import refresh

def archive(value):
    f=io.BytesIO()
    with zipfile.ZipFile(f,"w") as z:z.writestr("data.csv",value)
    return f.getvalue()
class Response(io.BytesIO):
    def __init__(self,data,tag):
        super().__init__(data);self.headers={"ETag":tag}
class RefreshTests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as root:
            url="https://example.org/data.zip"
            def run(response):
                with patch("betriax_refresh.urlopen",side_effect=response if isinstance(response,Exception) else None,return_value=response) as mock:
                    result=refresh(root,"sample",url)
                    return result,mock.call_args.args[0]
            a,_=run(Response(archive("a"),"v1"))
            self.assertEqual(a["status"],"new_version")
            b,request=run(HTTPError(url,304,"unchanged",{},None))
            self.assertEqual(b["status"],"unchanged")
            self.assertEqual(request.get_header("If-none-match"),"v1")
            c,_=run(Response(archive("a"),"v2"))
            self.assertEqual(c["status"],"unchanged")
            d,_=run(Response(archive("b"),"v3"))
            self.assertEqual(d["status"],"new_version")
            self.assertNotEqual(a["sha256"],d["sha256"])
            self.assertTrue((Path(root)/"sample"/a["sha256"]).exists())
            e,_=run(Response(b"invalid","v4"))
            self.assertEqual(e["status"],"error")
            self.assertEqual(e["sha256"],d["sha256"])
            self.assertEqual(e["checked"],d["checked"])
if __name__=="__main__":unittest.main()
