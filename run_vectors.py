# -*- coding: utf-8 -*-
"""run_vectors.py — 第三方跑一致性向量集，不需要我们的台账。

用法：python run_vectors.py [vectors_v5.json]
  不带参数时，取本目录里版本号最高的 vectors_v*.json，并配同版本号的
  standards_check_v*.py 作为被测判器（v5 配 v5，不会拿 v5 的向量去打 v4 的判器）。

判定：
  · 正向量（V-P00）十二门必须全 True
  · 负向量每门一条：对应门必须 False（顺带报出"连带变红"的门，作为信息不算失败）
退出码：0=全部符合预期；1=有向量不符；2=文件/检查器缺失
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

H = pathlib.Path(__file__).resolve().parent


def force_utf8():
    """Windows 控制台默认 cp1252/cp936，打印中文会 UnicodeEncodeError。

    本脚本要在陌生人的 Windows 上直接跑得动，所以自己把输出流换成 UTF-8，
    不指望调用方记得设 PYTHONIOENCODING。
    """
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def pick_default():
    """选向量与判器：同版本号配对，优先版本号大的。"""
    cands = sorted(H.glob("vectors_v*.json"),
                   key=lambda p: int(re.search(r"v(\d+)", p.name).group(1))
                   if re.search(r"v(\d+)", p.name) else 0)
    if not cands:
        return None, None
    vec = cands[-1]
    m = re.search(r"vectors_v(\d+)\.json", vec.name)
    chk = H / ("standards_check_v%s.py" % m.group(1)) if m else None
    if chk is None or not chk.is_file():
        # 配不上就退回目录里版本号最高的判器，并在输出里如实标明
        chks = sorted(H.glob("standards_check_v*.py"),
                      key=lambda p: int(re.search(r"v(\d+)", p.name).group(1))
                      if re.search(r"v(\d+)", p.name) else 0)
        chk = chks[-1] if chks else None
    return vec, chk


def run_one(v, chk):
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
        led.write_bytes(json.dumps({"rows": [v["row"]]}, ensure_ascii=False).encode("utf-8"))
        out = td / "res.json"
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        subprocess.run([sys.executable, str(chk), "--ledger", str(led), "--dir", str(td),
                        "--json", str(out)], cwd=str(H), capture_output=True, env=env)
        d = json.loads(out.read_text(encoding="utf-8"))
        row = d["rows"][0]
        return row["gates"], row.get("reasons") or []
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    force_utf8()
    if len(sys.argv) > 1:
        VEC, CHK = pathlib.Path(sys.argv[1]), None
        m = re.search(r"vectors_v(\d+)\.json", VEC.name)
        CHK = H / ("standards_check_v%s.py" % m.group(1)) if m else None
    else:
        VEC, CHK = pick_default()
    if VEC is None or not VEC.is_file() or CHK is None or not CHK.is_file():
        print("缺文件：", VEC, CHK)
        return 2
    print("向量集: %s    判器: %s" % (VEC.name, CHK.name))
    doc = json.loads(VEC.read_text(encoding="utf-8"))
    names = ["G%d" % i for i in range(1, 13)]
    fails = []
    print("%-8s %-6s %-9s %s" % ("向量", "门", "期望", "结果"))
    for v in doc["vectors"]:
        gates, _ = run_one(v, CHK)
        got = dict(zip(names, gates))
        if v["kind"] == "positive":
            ok = all(gates)
            print("%-8s %-6s %-9s %s" % (v["id"], "全部", "全过",
                                         "符合" if ok else "不符 %s" % [n for n, g in got.items() if not g]))
        else:
            tgt = v["gate"]
            ok = got[tgt] is False
            extra = [n for n, g in got.items() if g is False and n != tgt]
            print("%-8s %-6s %-9s %s" % (v["id"], tgt, "判红",
                                         ("符合" if ok else "不符")
                                         + ("（连带红: %s）" % extra if extra else "")))
        if not ok:
            fails.append(v["id"])
    print("\n%d 条向量，不符 %d 条" % (len(doc["vectors"]), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
