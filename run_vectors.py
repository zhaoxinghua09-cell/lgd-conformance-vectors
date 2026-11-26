# -*- coding: utf-8 -*-
"""run_vectors.py — 第三方跑一致性向量集，不需要我们的台账。

用法：python run_vectors.py [vectors_v4.json]
判定：
  · 正向量（V-P00）十二门必须全 True
  · 负向量每门一条：对应门必须 False（顺带报出"连带变红"的门，作为信息不算失败）
退出码：0=全部符合预期；1=有向量不符；2=文件/检查器缺失
"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

H = pathlib.Path(__file__).resolve().parent
VEC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (H / "vectors_v5.json")
CHK = H / "standards_check_v5.py"


def run_one(v):
    td = pathlib.Path(tempfile.mkdtemp(prefix="vec_%s_" % v["id"]))
    try:
        (td / "expert").mkdir()
        for rel, body in v["files"].items():
            p = td / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            # 必须按字节写：Windows 下 write_text 会把 \n 换成 \r\n，
            # 同一段文字在两台机器上 sha256 就不同，"签字绑产物"会假失败。
            p.write_bytes(body.encode("utf-8"))
        led = td / "ledger.json"
        led.write_text(json.dumps({"rows": [v["row"]]}, ensure_ascii=False), encoding="utf-8")
        out = td / "res.json"
        subprocess.run([sys.executable, str(CHK), "--ledger", str(led), "--dir", str(td),
                        "--json", str(out)], cwd=str(H), capture_output=True)
        d = json.loads(out.read_text(encoding="utf-8"))
        row = d["rows"][0]
        return row["gates"], row.get("reasons") or []
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    if not VEC.is_file() or not CHK.is_file():
        print("缺文件：", VEC, CHK); return 2
    doc = json.loads(VEC.read_text(encoding="utf-8"))
    names = ["G%d" % i for i in range(1, 13)]
    fails = []
    print("%-8s %-6s %-9s %s" % ("向量", "门", "期望", "结果"))
    for v in doc["vectors"]:
        gates, _ = run_one(v)
        got = dict(zip(names, gates))
        if v["kind"] == "positive":
            ok = all(gates)
            print("%-8s %-6s %-9s %s" % (v["id"], "全部", "全过", "符合" if ok else "不符 %s" % [n for n, g in got.items() if not g]))
        else:
            tgt = v["gate"]
            ok = got[tgt] is False
            extra = [n for n, g in got.items() if g is False and n != tgt]
            print("%-8s %-6s %-9s %s" % (v["id"], tgt, "判红", ("符合" if ok else "不符") + ("（连带红: %s）" % extra if extra else "")))
        if not ok:
            fails.append(v["id"])
    print("\n%d 条向量，不符 %d 条" % (len(doc["vectors"]), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
