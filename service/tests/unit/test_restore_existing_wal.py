import os,sqlite3,subprocess,sys
from types import SimpleNamespace
from cognitive_memory.cli import cmd_restore

def test_restore_replaces_existing_committed_wal(tmp_path):
    source=tmp_path/'backup.db'
    with sqlite3.connect(source) as c:
        c.execute('CREATE TABLE marker(value TEXT)')
        c.execute("INSERT INTO marker VALUES ('restored')")
    target=tmp_path/'bank/data/memory.db'
    target.parent.mkdir(parents=True)
    code="""import sqlite3,os,sys
c=sqlite3.connect(sys.argv[1])
c.execute('PRAGMA journal_mode=WAL')
c.execute('PRAGMA wal_autocheckpoint=0')
c.execute('CREATE TABLE marker(value TEXT)')
c.execute("INSERT INTO marker VALUES ('stale')")
c.commit()
os._exit(0)
"""
    subprocess.run([sys.executable,'-c',code,str(target)],check=True)
    assert target.with_name('memory.db-wal').exists()
    assert cmd_restore(SimpleNamespace(backup=str(source),data_dir=str(tmp_path/'bank'),force=False,force_running=False))==0
    with sqlite3.connect(target) as c:
        assert c.execute('SELECT value FROM marker').fetchone()[0]=='restored'
    saved=next(target.parent.glob('*.pre-restore-*.db'))
    with sqlite3.connect(saved) as c:
        assert c.execute('SELECT value FROM marker').fetchone()[0]=='stale'
