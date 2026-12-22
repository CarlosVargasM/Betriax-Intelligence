import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from betriax_monitor import classify, run, publish, FORMAT, due, now

class MonitorTests(unittest.TestCase):
    def test_partial_without_evidence_not_clearance(self):
        self.assertEqual(classify({"status":"error","records":0,"detail":{"status":"partial_malformed_rows"}})["status"],"partial")
        self.assertEqual(classify({"status":"queried","records":0,"detail":{"status":"completed"}})["status"],"validated_bounded")
        self.assertEqual(classify({"status":"error","records":0,"detail":{"http_status":429}})["status"],"pending")
    @patch("betriax_monitor.probe",return_value={"status":"pending","records":0})
    def test_resume_does_not_repeat_bounded_validation(self,probe):
        result=run({"sunat":{"status":"validated_bounded","records":1}})
        self.assertEqual(set(result["next_automatic"]),{"sbs","gitlab","gdelt"})
        self.assertNotIn("sunat",[call.args[0] for call in probe.call_args_list])
    def test_large_partial_archive_cooldown(self):
        recent={"status":"partial","archive_traversed":True,"checked_at":now()}
        self.assertFalse(due("sunat",recent))
        self.assertTrue(due("sunat",recent,True))
        self.assertTrue(due("gdelt",recent))
    def test_publish_leased(self):
        with tempfile.TemporaryDirectory() as td,patch.dict("os.environ",{"GITHUB_REPOSITORY":"CarlosVargasM/Betriax-Intelligence","GITHUB_TOKEN":"fake"}):
            f=Path(td)/"r.json";f.write_text(json.dumps({"format":FORMAT}))
            from unittest.mock import Mock
            request=Mock(side_effect=[(200,{"sha":"old"}),(200,{})])
            publish(f,request)
            self.assertEqual(request.call_args.args[3]["sha"],"old")
            self.assertEqual(request.call_args.args[3]["branch"],"main")
