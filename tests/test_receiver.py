import tempfile,unittest,json,threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from filcast_core import Store
from receiver import make_handler

class ReceiverTests(unittest.TestCase):
    def test_http_contract(self):
        with tempfile.TemporaryDirectory() as temp:
            s=Store(Path(temp)/"test.db")
            s.register("TEST","PENGGUNA")
            try: server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(s))
            except OSError as e: self.fail(f"Could not start loopback receiver: {e}")
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            base="http://127.0.0.1:"+str(server.server_port)
            data={"cartridge_id":"TEST","session_id":"D1","timestamp":"2026-12-21T08:00:00+07:00","pump_on":True,"p1_kpa":37,"p2_kpa":12,"q_lpm":5.2}
            def post(body,token=""):
                req=Request(base+"/api/v1/records",data=json.dumps(body).encode(),
                            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
                try:
                    with urlopen(req,timeout=5) as r:return r.status,json.loads(r.read())
                except HTTPError as e:return e.code,json.loads(e.read())
            try:
                with urlopen(base+"/health",timeout=5) as r: self.assertEqual(json.loads(r.read())["status"],"ok")
                self.assertEqual(post(data)[0],401)
                self.assertEqual(post(data,s.token())[0],201)
                self.assertEqual(post(data,s.token())[0],200)
                self.assertEqual(post(dict(data,q_lpm=3),s.token())[0],409)
                self.assertEqual(post(dict(data,timestamp="2026-12-21T08:01:00+07:00",q_lpm=-2),s.token())[0],400)
                self.assertEqual(post(dict(data,cartridge_id="MISSING"),s.token())[0],400)
                data.pop("timestamp")
                data.update(pump_on=False,p1_kpa=12,p2_kpa=12,q_lpm=0)
                self.assertEqual(post(data,s.token())[0],201)
                self.assertEqual(len(s.editor_snapshot("TEST")[0]),2)
            finally:
                server.shutdown();server.server_close();thread.join(timeout=5)

if __name__=="__main__":unittest.main()
