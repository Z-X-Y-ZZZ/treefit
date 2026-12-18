"""Compare installed RC1 and RC2 on synthetic Git names without a checkout."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

CASES = {
    "exact-console-names": (["CONIN$", "CONOUT$"], 0, 1),
    "extension-and-mixed-case": (["cOnIn$.txt", "CONOUT$.tar.gz", "conout$ .notes"], 0, 1),
    "ordinary-lookalikes": (["CONIN$-notes.txt", "CONOUT.txt", "CONIN$$", ".CONOUT$", "pre-CONOUT$"], 0, 0),
    "classic-devices": (["AUX.txt", "COM¹.txt"], 1, 1),
    "existing-case-collision": (["Readme.md", "README.md"], 1, 1),
    "existing-colon-rejection": (["CONIN$:data"], 1, 1),
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("rc1", type=Path, help="installed Treefit 0.2.0rc1 executable")
    p.add_argument("rc2", type=Path, help="installed Treefit 0.2.0rc2 executable")
    args = p.parse_args()
    exe=(args.rc1.resolve(strict=True), args.rc2.resolve(strict=True))
    versions=[subprocess.check_output([str(x),"--version"],text=True).strip() for x in exe]
    assert versions == ["treefit 0.2.0rc1","treefit 0.2.0rc2"], versions
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        def git(*args, data=None):
            return subprocess.run(["git", "-C", str(repo), *args], input=data,
                                  capture_output=True, check=True).stdout.strip()
        git("init", "--bare", "--quiet", "--object-format=sha1")
        blob=git("hash-object", "-w", "--stdin", data=b"synthetic filename validation\n")
        report={}
        for label, (names, wanted_old, wanted_new) in CASES.items():
            raw=b"".join(b"100644 blob "+blob+b"\t"+name.encode("utf-8")+b"\0" for name in names)
            oid=git("mktree","-z",data=raw).decode()
            statuses=[]
            for command, wanted in zip(exe,(wanted_old,wanted_new)):
                done=subprocess.run([str(command),"--repo",str(repo),"--rev",oid,"--format","json"],
                                    capture_output=True,text=True,check=False)
                assert done.returncode==wanted, (label,done.stdout,done.stderr)
                output=json.loads(done.stdout)
                statuses.append({"exit":done.returncode,"findings":output["findings"],"policy":output["policy"]})
            if wanted_old==wanted_new:
                assert statuses[0]["findings"]==statuses[1]["findings"],label
            else:
                assert {row["paths"][0] for row in statuses[1]["findings"]}==set(names),label
                assert all(row["code"]=="windows_device_name" for row in statuses[1]["findings"])
            report[label]=statuses
    print(json.dumps({"versions":versions,"comparison":report,"native_windows_test":False},indent=2))


if __name__=="__main__":
    main()
