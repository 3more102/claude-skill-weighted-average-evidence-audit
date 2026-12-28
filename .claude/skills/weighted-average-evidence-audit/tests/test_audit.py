import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit.py"
spec = importlib.util.spec_from_file_location("audit", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def reduce(n, d):
    g = math.gcd(n, d)
    return n // g, d // g


def ratio_text(pair):
    return str(pair[0]) if pair[1] == 1 else f"{pair[0]}/{pair[1]}"


def integer_oracle(rows, places):
    # Independent integer common-denominator and divmod oracle:
    den_products = math.prod(vd * wd for _, vd, _, wd in rows)
    den_weights = math.prod(wd for _, _, _, wd in rows)
    numerator = sum(vn * wn * (den_products // (vd * wd)) for vn, vd, wn, wd in rows)
    weights = sum(wn * (den_weights // wd) for _, _, wn, wd in rows)
    s = reduce(numerator, den_products)
    w = reduce(weights, den_weights)
    n, d = numerator * den_weights * 10**places, den_products * weights
    q, remainder = divmod(abs(n), d)
    if 2 * remainder > d or (2 * remainder == d and q % 2):
        q += 1
    digits = str(q).zfill(places + 1)
    fixed = digits[:-places] + "." + digits[-places:] if places else digits
    if n < 0 and q != 0:
        fixed = "-" + fixed
    return {"weighted_sum": ratio_text(s), "weight_sum": ratio_text(w), "rounded_average": fixed}


def example():
    return json.loads((ROOT / "examples/pass.json").read_text())


class TestAudit(unittest.TestCase):
    def run_raw(self, raw):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "evidence.json"
            p.write_bytes(raw)
            proc = subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, check=False)
            self.assertEqual(p.read_bytes(), raw)
            self.assertEqual(list(Path(td).iterdir()), [p])
            self.assertEqual(proc.stderr, b"")
            return proc.returncode, json.loads(proc.stdout), proc.stdout

    def test_examples_and_replay(self):
        for name, code, status in [("pass",0,"PASS"),("review",3,"REVIEW"),("fail",1,"FAIL")]:
            raw = (ROOT / f"examples/{name}.json").read_bytes()
            first = self.run_raw(raw)
            self.assertEqual(first, self.run_raw(raw))
            self.assertEqual((first[0], first[1]["status"]), (code, status))

    def test_random_integer_oracle(self):
        rng = random.Random(78542)
        for i in range(600):
            rows = [(rng.randint(-1000,1000),rng.randint(1,13),rng.randint(0,100),rng.randint(1,13))
                    for _ in range(rng.randint(1,7))]
            if not any(r[2] for r in rows):
                vn, vd, _, wd = rows[0]
                rows[0] = vn, vd, 1, wd
            places = i % 13
            claims = integer_oracle(rows, places)
            doc = {"schema_version":1,"decimal_places":places,
                   "items":[{"id":f"i{k}","value":f"{vn}/{vd}","weight":f"{wn}/{wd}"}
                            for k,(vn,vd,wn,wd) in enumerate(rows)],"claims":claims}
            out = audit.audit(doc)
            self.assertEqual(out["status"],"PASS", doc)
            self.assertEqual({k:v["expected"] for k,v in out["checks"].items()},claims)
            # Precise mismatch, each field and absence combinations.
            for field in claims:
                changed = copy.deepcopy(doc)
                changed["claims"].pop(field)
                self.assertEqual(audit.audit(changed)["status"],"REVIEW")
                wrong = "1" if claims[field] == "0" else "0"
                if field == "rounded_average" and places:
                    wrong = ("1" if claims[field] == "0."+"0"*places else "0")+"."+"0"*places
                changed["claims"][field] = wrong
                self.assertEqual(audit.audit(changed)["status"],"FAIL")

    def test_ties_and_canonical_zero(self):
        for value, places, fixed in [("2.25",1,"2.2"),("2.35",1,"2.4"),("-2.25",1,"-2.2"),
                                     ("-2.35",1,"-2.4"),("-0.005",2,"0.00"),
                                     ("0.015",2,"0.02"),("5/2",0,"2"),("-7/2",0,"-4")]:
            d = {"schema_version":1,"decimal_places":places,"items":[{"id":"a","value":value,"weight":"1"}],
                 "claims":{"weighted_sum":value,"weight_sum":"1","rounded_average":fixed}}
            self.assertEqual(audit.audit(d)["status"],"PASS")

    def test_invalid_cli_and_limit(self):
        variants = [b'{"schema_version":1,"schema_version":1}',b'{"x":NaN}',b'\xff',
                    b'['*3000+b']'*3000,b' '*65537,b'{"a":1}']
        modifications = [
            ("schema_version",True),("decimal_places",False),("decimal_places",13),
            ("items",[]),("items",[{"id":"a","value":"1","weight":"0"}]),
            ("items",[{"id":"a","value":"1","weight":"-1"}]),
            ("items",[{"id":"a","value":1,"weight":"1"}]),
            ("items",[{"id":"a","value":"1/0","weight":"1"}]),
            ("items",[{"id":"a","value":"01","weight":"1"}]),
            ("items",[{"id":"a","value":"1e0","weight":"1"}]),
            ("items",[{"id":"a","value":"1","weight":"1"},{"id":"a","value":"1","weight":"1"}]),
            ("items",[{"id":"a","value":"1"}]),("items",[{"id":"a","value":"1","weight":"1","extra":0}]),
            ("items",[{"id":"é","value":"1","weight":"1"}]),
            ("items",[{"id":"a","value":"9"*65,"weight":"1"}]),
            ("items",[{"id":str(i),"value":"1","weight":"1"} for i in range(257)]),
            ("claims",{"unknown":"2"}),("claims",{"rounded_average":"0.580"}),
            ("claims",{"rounded_average":"0.5"}),("claims",{"weighted_sum":1.0}),
            ("claims",{"weight_sum":" 2"})]
        for k,v in modifications:
            d = example()
            d[k] = v
            variants.append(json.dumps(d).encode())
        for raw in variants:
            code, result, _ = self.run_raw(raw)
            self.assertEqual(code,2,raw[:200])
            self.assertEqual(result["status"],"INVALID")

    def test_mismatch_beats_absent(self):
        d = example()
        d["claims"] = {"weight_sum":"3"}
        self.assertEqual(audit.audit(d)["status"],"FAIL")

    def test_exact_equivalent_claims(self):
        d = example()
        d["claims"]["weighted_sum"] = "14/12"
        d["claims"]["weight_sum"] = "2.0"
        self.assertEqual(audit.audit(d)["status"],"PASS")

    def test_claim_larger_than_item_limit(self):
        v1 = int("9" * 64)
        v2 = int("8" * 64)
        rows = [(v1,1,v2,1),(1,10**63+7,1,1)]
        claims = integer_oracle(rows, 7)
        self.assertGreater(len(claims["weighted_sum"]),64)
        d = {"schema_version":1,"decimal_places":7,
             "items":[{"id":f"i{k}","value":f"{vn}/{vd}","weight":f"{wn}/{wd}"}
                      for k,(vn,vd,wn,wd) in enumerate(rows)],"claims":claims}
        self.assertEqual(self.run_raw(json.dumps(d).encode())[0],0)

    @unittest.skipUnless(os.name == "posix", "POSIX special file controls")
    def test_reject_special_file_inputs(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p/"real").write_text(json.dumps(example()))
            (p/"link").symlink_to(p/"real")
            os.mkfifo(p/"fifo")
            for path in [p,p/"link",p/"fifo"]:
                proc = subprocess.run([sys.executable,str(SCRIPT),str(path)],capture_output=True,timeout=2)
                self.assertEqual(proc.returncode,2)
                self.assertEqual(json.loads(proc.stdout)["status"],"INVALID")

    def test_large_bounded_intermediates(self):
        # Distinct denominators lead to exact output bigger than the default
        # 4300 decimal-digit conversion cap. Test the actual CLI.
        base = 10**62
        rows = [(1,base+2*i+1, 1,base+2*i+513) for i in range(256)]
        d = {"schema_version":1,"decimal_places":12,
             "items":[{"id":f"i{k}","value":f"{vn}/{vd}","weight":f"{wn}/{wd}"}
                      for k,(vn,vd,wn,wd) in enumerate(rows)],"claims":{}}
        raw = json.dumps(d).encode()
        code, result, _ = self.run_raw(raw)
        self.assertEqual(code,3)
        self.assertEqual(result["status"],"REVIEW")
        self.assertGreater(len(result["checks"]["weighted_sum"]["expected"]),4300)
        self.assertEqual(result["checks"]["rounded_average"]["expected"],"0.000000000000")


if __name__ == "__main__":
    unittest.main()
