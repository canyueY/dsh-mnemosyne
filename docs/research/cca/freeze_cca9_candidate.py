"""Freeze and smoke-test the exact local candidate without installing into an existing Node."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import json
import os
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
SERVICE=ROOT/"service"
PACKAGE=SERVICE/"src"/"cognitive_memory"
WHEELHOUSE=ROOT/"engineering"/"mnemosyne-foundation-closeout"/"release"/"wheelhouse"
BUILD_WHEELS=("setuptools-80.9.0-py3-none-any.whl","wheel-0.45.1-py3-none-any.whl")


def hash_path(path):
    return sha256(path.read_bytes()).hexdigest()


def source_inventory():
    return {p.relative_to(SERVICE/"src").as_posix():hash_path(p)
            for p in sorted(PACKAGE.rglob("*")) if p.is_file()
            and "__pycache__" not in p.parts and p.suffix not in (".pyc",".pyo")}


def run(output):
    inventory=source_inventory()
    source_status=subprocess.check_output(
        ["git","status","--porcelain=v1","--","service/src/cognitive_memory","service/pyproject.toml","service/README.md"],
        cwd=ROOT,text=True,encoding="utf-8").splitlines()
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(
        ("DSH_","MNEMOSYNE_","K1_","COLDSTART_","PIP_","NPM_CONFIG_","PYTHONPATH"))}
    with TemporaryDirectory(prefix="cca9-freeze-",dir=output.parent) as tmp:
        isolated=Path(tmp)
        env.update(LOCALAPPDATA=tmp,APPDATA=tmp,USERPROFILE=tmp,HOME=tmp,TEMP=tmp,TMP=tmp,
                   PYTHONDONTWRITEBYTECODE="1",PYTHONIOENCODING="utf-8",PIP_NO_INDEX="1",
                   PIP_DISABLE_PIP_VERSION_CHECK="1",PIP_CONFIG_FILE=os.devnull,SOURCE_DATE_EPOCH="1795824000")
        def command(args, *, cwd=isolated):
            return subprocess.run([sys.executable,*args],cwd=cwd,env=env,check=True,
                                  capture_output=True,text=True,encoding="utf-8",timeout=180).stdout

        tools=isolated/"tools"
        local=[str(WHEELHOUSE/f) for f in BUILD_WHEELS]
        command(["-m","pip","install","--no-index","--no-deps","--target",str(tools),*local])
        env["PYTHONPATH"]=str(tools)
        staged=isolated/"staged-service"
        for rel in ("pyproject.toml","README.md"):
            target=staged/rel
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(SERVICE/rel,target)
        for rel, expected in inventory.items():
            dest=staged/"src"/rel
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(SERVICE/"src"/rel,dest)
            assert hash_path(dest)==expected
        wheel_dir=isolated/"wheels"
        command(["-m","pip","wheel","--no-index","--no-deps","--no-build-isolation","--wheel-dir",str(wheel_dir),str(staged)])
        (wheel,)=wheel_dir.glob("*.whl")
        with ZipFile(wheel) as archive:
            actual={member:sha256(archive.read(member)).hexdigest() for member in archive.namelist()
                    if member.startswith("cognitive_memory/") and not member.endswith("/")}
        python_files={k:v for k,v in inventory.items() if k.endswith(".py")}
        assert python_files and all(actual.get(k)==v for k,v in python_files.items())
        assert all(actual[k]==inventory[k] for k in actual)
        assert "cognitive_memory/resources/shallow-memory.json" in actual
        install=isolated/"wheel-only-target"
        command(["-m","pip","install","--no-index","--no-deps","--target",str(install),str(wheel)])
        env["PYTHONPATH"]=str(install)
        drill_json=isolated/"wheel-drill.json"
        code="""
import pathlib, runpy, sys
from importlib import metadata
import cognitive_memory
assert pathlib.Path(cognitive_memory.__file__).resolve().is_relative_to(pathlib.Path(sys.argv[1]).resolve())
assert metadata.version('mnemosyne')=='2.0.0'
script,target=sys.argv[2:]
sys.argv=[script,target]
runpy.run_path(script,run_name='__main__')
"""
        command(["-B","-c",code,str(install),str(Path(__file__).with_name("rehearse_cca9.py")),str(drill_json)])
        installed=json.loads(drill_json.read_text(encoding="utf-8"))
        assert installed["backup"]["integrity"]=="ok" and installed["rollback"]["restored"]==3
        assert installed["reconcile"]["read_only_reconcile"] and installed["cutover_executed"] is False
        artifact_hash=hash_path(wheel)
        artifact=SERVICE/"dist"/"cca9-isolated"/artifact_hash[:12]/wheel.name
        artifact.parent.mkdir(parents=True,exist_ok=True)
        if artifact.is_file():
            assert hash_path(artifact)==artifact_hash
        else:
            shutil.copy2(wheel,artifact)
        assert hash_path(artifact)==artifact_hash
    assert source_inventory()==inventory
    frozen=dict(
        artifact=str(artifact.relative_to(ROOT).as_posix()),sha256=artifact_hash,bytes=artifact.stat().st_size,
        base_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        clean_release_source=not source_status, preexisting_source_changes=len(source_status),
        package_members=len(actual),omitted_nonpackaged_files=sorted(inventory.keys()-actual.keys()),
        package_member_sha256=actual,build_inputs_sha256={rel:hash_path(SERVICE/rel) for rel in ("pyproject.toml","README.md")},
        tools_sha256={f:hash_path(WHEELHOUSE/f) for f in BUILD_WHEELS},installed_wheel_drill=installed,
        automatic_production_deploy=False,
    )
    output.write_text(json.dumps(frozen,indent=2,sort_keys=True)+"\n",encoding="utf-8")


if __name__=="__main__":
    try:
        run(Path(sys.argv[1]).resolve())
    except subprocess.CalledProcessError as exc:
        print(exc.stdout,exc.stderr,file=sys.stderr)
        raise
