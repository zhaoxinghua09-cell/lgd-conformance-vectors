# -*- coding: utf-8 -*-
"""verify_from_spec.py — 只按 SPEC.md 写的第二份实现（用于检验"规范是否够用"）。

它不调用 standards_check_v5.py，也不 import 它；判据全部照 SPEC.md 的文字重写。
所以它能回答的是：**规范本身是否足以让另一个人写出同样的判定**——而不是"门对不对"。
同一作者写的第二份实现，不等于独立实现，这一点必须写在结论里。

用法：python verify_from_spec.py
"""
import hashlib
import json
import pathlib
import re
import shutil
import sys
import tempfile
import datetime

H = pathlib.Path(__file__).resolve().parent
VEC = H / "vectors_v5.json"

OWNER = ("zhaoxinghua09-cell", "LGD-Eval", "stevenzhao07")
REL_OK = ("none", "unrelated", "no-relation")
REL_FROM = datetime.date(2026, 11, 27)

def _as_date(blob):
    digs = "".join(ch for ch in str(blob) if ch.isdigit())
    if len(digs) < 8:
        return None
    try:
        return datetime.date(int(digs[0:4]), int(digs[4:6]), int(digs[6:8]))
    except Exception:
        return None


def is_new_item(rec):
    """SPEC 第 7 款：新件 = 件名日期或记录日期 >= 2026-11-27（取较晚者，防改名规避）。"""
    for field in ("id", "created_at", "created", "date"):
        d = _as_date(rec.get(field, ""))
        if d is not None and d >= REL_FROM:
            return True
    return False
DISAD = ("不如", "落后", "0 分", "缺口", "实况", "不遮掩")
FIND = ("FAIL", "failed", "FAILED", "overstatement", "不可验", "部分", "partly",
        "不成立", "不正确", "缺口", "失败")
NEED_SEQ = ("调研", "红队", "外人实跑", "外部AI", "可视化", "引用直达")
URL = re.compile(r"https?://[^\s)<>\"'\]\u3000]+")


def slot(rec, k):
    v = (rec.get("gates") or {}).get(k) or {}
    return {"verdict": v} if isinstance(v, str) else v


def den(rec, k):
    s = slot(rec, k)
    d, c = s.get("denominator"), s.get("checked")
    return isinstance(d, int) and not isinstance(d, bool) and d > 0 and c == d


def verdict(rec, k):
    return slot(rec, k).get("verdict")


def rd(base, rel):
    p = base / rel if rel else None
    return p.read_text(encoding="utf-8", errors="replace") if p and p.is_file() else ""


def rj(base, rel):
    try:
        p = base / rel if rel else None
        return json.loads(p.read_text(encoding="utf-8")) if p and p.is_file() else None
    except Exception:
        return None


def vendor(m):
    s = (m or "").strip()
    if not s:
        return ""
    head = re.split(r"[\s(]", s)[0].lower()
    return head.split("/", 1)[0] if "/" in head else head


def recent(txt, days=60):
    ds = re.findall(r"20\d\d-\d\d-\d\d", txt)
    if not ds:
        return False
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(max(ds))).days <= days
    except Exception:
        return False


def judge(rec, base):
    base = pathlib.Path(base)
    out = {}

    out["G1"] = (verdict(rec, "S1") == "PASS" and den(rec, "S1")
                 and (verdict(rec, "S10") == "PASS"
                      or (verdict(rec, "S10") == "EXEMPT-BY-L3" and rec.get("l3_authorization")))
                 and verdict(rec, "S11") in ("PASS", "EXEMPT-BY-L3"))

    out["G2"] = verdict(rec, "S2") == "PASS" and den(rec, "S2") and bool(rec.get("authorization"))

    t3 = rd(base, slot(rec, "S3").get("evidence") or "")
    lines_with_disad = sum(1 for ln in t3.splitlines() if any(w in ln for w in DISAD))
    out["G3"] = bool(verdict(rec, "S3") == "PASS" and den(rec, "S3") and t3
                     and lines_with_disad >= 2 and "最好" in t3
                     and len(set(URL.findall(t3))) >= 8 and recent(t3))

    j4 = rj(base, slot(rec, "S4").get("evidence") or "")
    b4 = (j4 or {}).get("S4") if isinstance(j4, dict) else None
    if not isinstance(b4, dict) and isinstance(j4, dict):
        b4 = (j4.get("gates") or {}).get("S4") if isinstance(j4.get("gates"), dict) else j4
    b4 = b4 or {}
    c = b4.get("attacks", b4.get("cases"))
    h = b4.get("hits_fixed", b4.get("hits"))
    f_ = b4.get("fixed")
    def nz(v):
        if isinstance(v, bool) or not isinstance(v, (int, list)):
            return 0
        return v if isinstance(v, int) else len(v)
    out["G4"] = bool(verdict(rec, "S4") == "PASS" and den(rec, "S4") and j4
                     and nz(c) >= 3 and nz(h) >= 1 and nz(f_) >= 1)

    t9 = rd(base, slot(rec, "S9").get("evidence") or "")
    # SPEC v5：三类字段分开扫。commands/results/repo 等是"被测对象是谁"，豁免；
    # 身份字段与托管字段出现 owner 账号才算自证。
    ID_F = ("relationship", "relationship_source", "runner", "runner_name",
            "runner_account", "reviewer", "self_description", "identity")
    HOST_F = ("recomputation_source", "receipt_url", "report_url", "archive_url",
              "hosted_at", "evidence_url")
    _hit = lambda x: any(o.lower() in x.lower() for o in OWNER)
    no_owner = not _hit(t9)          # legacy 模式：全文扫
    g5 = bool(verdict(rec, "S5") == "PASS" and den(rec, "S5")
              and verdict(rec, "S9") == "PASS" and den(rec, "S9") and t9 and no_owner)
    is_new = is_new_item(rec)
    if g5 and is_new:
        d9 = None
        if (slot(rec, "S9").get("evidence") or "").lower().endswith(".json"):
            try:
                d9 = json.loads(t9)
            except Exception:
                d9 = None
        if isinstance(d9, dict):
            ident = json.dumps({k: d9.get(k) for k in ID_F if k in d9}, ensure_ascii=False)
            host = json.dumps({k: d9.get(k) for k in HOST_F if k in d9}, ensure_ascii=False)
            rcs = str(d9.get("recomputation_source") or "")
            g5 = bool(
                not _hit(ident) and not _hit(host)
                and d9.get("relationship") in REL_OK
                and str(d9.get("relationship_source") or "").startswith("http")
                and rcs.startswith("http") and not _hit(rcs)
            )
        else:
            g5 = False
    out["G5"] = g5

    b6 = rd(base, slot(rec, "S6").get("evidence") or "")
    j6 = rj(base, slot(rec, "S6").get("evidence") or "")
    b6 = b6 + (json.dumps(j6, ensure_ascii=False) if j6 else "")
    out["G6"] = bool(verdict(rec, "S6") == "PASS" and den(rec, "S6")
                     and vendor(rec.get("S6_model")) != vendor(rec.get("S1_model"))
                     and b6 and any(w in b6 for w in FIND))

    g7 = verdict(rec, "S7") == "PASS" and den(rec, "S7")
    j7 = rj(base, slot(rec, "S7").get("evidence") or "")
    if isinstance(j7, dict) and (j7.get("rows") or j7.get("links")):
        rows = j7.get("rows") or j7.get("links")
        bad = 0
        for x in rows:
            if str(x.get("verdict", "")).upper() != "PASS":
                bad += 1; continue
            st = x.get("status", x.get("http_status", x.get("html_status")))
            if st is not None and str(st) not in ("200", "None"):
                bad += 1; continue
            if not (x.get("checked_at") or x.get("at") or j7.get("checked_at") or j7.get("at")):
                bad += 1; continue
            if (x.get("content_matched") if "content_matched" in x else x.get("matched", x.get("marker_found"))) is not True:
                bad += 1; continue
            if "#" in str(x.get("url", "")) and x.get("anchor_ok") is not True:
                bad += 1; continue
        if j7.get("doc"):
            dp = base / j7["doc"]
            if dp.is_file():
                durls = {u.split("#")[0] for u in URL.findall(dp.read_text(encoding="utf-8", errors="replace"))}
                jurls = {str(x.get("url")).split("#")[0] for x in rows if x.get("url")}
                if durls - jurls:
                    g7 = False
            else:
                g7 = False
        g7 = bool(g7 and bad == 0)
    else:
        g7 = False
    out["G7"] = g7

    vp = base / rec["viz"] if rec.get("viz") else None
    if vp and vp.is_file():
        html = vp.read_text(encoding="utf-8", errors="replace")
        ext = (len(re.findall(r"src\s*=", html)) + html.count("<img")
               + len(re.findall(r'href\s*=\s*"http', html)) + len(re.findall(r"url\(http", html)))
        svg = html.count("<svg")
        ari = len(re.findall(r"aria-label\s*=", html))
        has_title = bool(re.search(r"<title>[^<]+</title>", html))
        has_src = bool(re.search(r"数据来源|数据源|生成时间|generated", html))
        out["G8"] = bool(verdict(rec, "S8") == "PASS" and ext == 0 and svg >= 3
                         and has_title and ari >= svg and has_src)
    else:
        out["G8"] = bool(verdict(rec, "S8") == "N/A" and (rec.get("na_reasons") or {}).get("S8"))

    ex = rj(base, "external_%s.json" % rec.get("id", ""))
    if isinstance(ex, dict):
        steps, rc0 = ex.get("steps"), ex.get("steps_rc0")
        ok9 = bool(ex.get("anonymous") and isinstance(steps, int) and not isinstance(steps, bool)
                   and steps > 0 and rc0 == steps and (ex.get("checked_at") or ex.get("at")))
        if str(rec.get("type")) == "repo":
            ok9 = ok9 and bool(ex.get("commit")) and bool(ex.get("clone_source")) \
                and bool(ex.get("runner")) and ex.get("runner_collaborator") is False
        out["G9"] = ok9
    else:
        out["G9"] = str(rec.get("type")) == "email"

    # SPEC v5：universe 只绑物料域（S7）；其余各门只要求分母>0 且写明 scope。
    u = rec.get("universe")
    ok10 = isinstance(u, int) and not isinstance(u, bool) and u > 0
    for k in ("S5", "S6", "S7", "S9"):
        g_k = slot(rec, k)
        d = g_k.get("denominator")
        ok10 = ok10 and isinstance(d, int) and not isinstance(d, bool) and d > 0
        sc = str(g_k.get("scope") or g_k.get("note") or "").strip()
        ok10 = ok10 and len(sc) >= 6
    d7 = slot(rec, "S7").get("denominator")
    ok10 = ok10 and isinstance(d7, int) and not isinstance(d7, bool) and d7 == u
    j7 = rj(base, slot(rec, "S7").get("evidence") or "")
    if isinstance(j7, dict):
        for key in ("items", "rows"):
            if isinstance(j7.get(key), list):
                ok10 = ok10 and len(j7[key]) == d7
                break
    ud = rec.get("universe_domains")
    id_new = is_new_item(rec)
    if id_new and not (isinstance(ud, dict) and ud):
        ok10 = False
    if isinstance(ud, dict) and ud:
        for k, v in ud.items():
            if k not in ("S5", "S6", "S7", "S9"):
                continue
            d = slot(rec, k).get("denominator")
            if not (isinstance(v, int) and not isinstance(v, bool) and v > 0):
                ok10 = False
            elif not (isinstance(d, int) and d == v):
                ok10 = False
    out["G10"] = bool(ok10)

    j11 = rj(base, "expert" / ("%s.json" % str(rec.get("id", "")))) if False else rj(base, "expert/%s.json" % rec.get("id", ""))
    j11 = j11 or {}
    seq = {str(x).strip() for x in (j11.get("sequence") or []) if str(x).strip()}
    arts = j11.get("artifacts") or {}
    mism = 0
    if isinstance(arts, dict):
        for rel, want in arts.items():
            fp = base / rel
            if not fp.is_file():
                mism += 1; continue
            if hashlib.sha256(fp.read_bytes()).hexdigest()[:16] != str(want)[:16]:
                mism += 1
    out["G11"] = bool(j11 and j11.get("reviewer") and j11.get("independent") is True
                      and all(s in seq for s in NEED_SEQ)
                      and re.match(r"20\d\d-\d\d-\d\d", str(j11.get("signed_at") or ""))
                      and arts and mism == 0)

    if str(rec.get("type")) != "repo":
        out["G12"] = True
    else:
        ex12 = rj(base, "external_%s.json" % rec.get("id", "")) or {}
        cmds = ex12.get("commands")
        at = str(ex12.get("checked_at") or ex12.get("at") or "")
        try:
            fresh = (datetime.date.today() - datetime.date.fromisoformat(at[:10])).days <= 30
        except Exception:
            fresh = False
        out["G12"] = bool(isinstance(cmds, list) and len([c for c in cmds if str(c).strip()]) >= 1
                          and fresh and ex12.get("commit") and ex12.get("clone_source")
                          and ex12.get("runner_collaborator") is False)
    return out


def line_ending_report(base, rec):
    """SPEC §2：区分 BYTES_MISMATCH_LINE_ENDINGS 与普通不一致。"""
    j11 = rj(base, "expert/%s.json" % rec.get("id", "")) or {}
    for rel, want in (j11.get("artifacts") or {}).items():
        fp = base / rel
        if not fp.is_file():
            continue
        raw = fp.read_bytes()
        if hashlib.sha256(raw).hexdigest()[:16] == str(want)[:16]:
            return "BYTES_MATCH"
        if hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()[:16] == str(want)[:16]:
            return "BYTES_MISMATCH_LINE_ENDINGS"
        return "BYTES_MISMATCH"
    return "NO_ARTIFACT"


def force_utf8():
    """Windows 控制台默认 cp1252/cp936，打印中文会 UnicodeEncodeError。

    本脚本要在陌生人的 Windows 上直接跑得动，所以自己把输出流换成 UTF-8。
    """
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main():
    force_utf8()
    doc = json.loads(VEC.read_text(encoding="utf-8"))
    names = ["G%d" % i for i in range(1, 13)]
    bad, rows = [], []
    for v in doc["vectors"]:
        td = pathlib.Path(tempfile.mkdtemp(prefix="spec2_"))
        try:
            for rel, body in v["files"].items():
                p = td / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(body.encode("utf-8"))
            got = judge(v["row"], td)
            le = line_ending_report(td, v["row"])
            if v["kind"] == "positive":
                ok = all(got.values())
                res = "符合" if ok else "不符 %s" % [n for n in names if not got[n]]
            else:
                ok = got[v["gate"]] is False
                extra = [n for n in names if not got[n] and n != v["gate"]]
                res = ("符合" if ok else "不符") + ("（连带红: %s）" % extra if extra else "")
            rows.append((v["id"], v.get("gate") or "全部", res, le))
            if not ok:
                bad.append(v["id"])
        finally:
            shutil.rmtree(td, ignore_errors=True)
    print("%-8s %-6s %-26s %s" % ("向量", "门", "第二实现结果", "字节"))
    for r in rows:
        print("%-8s %-6s %-26s %s" % r)
    print("\n%d 条向量，与声明不符 %d 条" % (len(rows), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
