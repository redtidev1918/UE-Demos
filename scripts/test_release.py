"""Local rollback and Windows sharing checks in an isolated workspace."""
from functools import partial
import http.server
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch
import urllib.request

import site_package as pkg
from media_build import WORK, key, write
from serve import Site


def archive(content):
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        directory=Path(t)
        root=directory/"bundle"/"pages"
        root.mkdir(parents=True)
        (root/"index.html").write_text(content,"utf8")
        data=pkg.files(directory/"bundle")
        write(directory/"manifest.json",data)
        release=key(data)[:16]
        directory.rename(pkg.ARCHIVE/release)
        return release


def expect_failure(fn):
    try:
        fn()
    except (OSError,ValueError):
        return
    raise AssertionError("Unexpected success")


def test():
    pkg.ARCHIVE.mkdir(parents=True)
    a,b=archive("first"),archive("second")
    pkg.activate(a)
    handler=partial(Site,directory="dist/pages")
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as srv:
        t=threading.Thread(target=srv.serve_forever,daemon=True)
        t.start()
        def page():
            with urllib.request.urlopen(f"http://127.0.0.1:{srv.server_port}/") as response:
                return response.read()
        assert page()==b"first"
        if os.name=="nt":
            lock=pkg.DIST/"pages/index.html"
            import ctypes
            kernel=ctypes.windll.kernel32
            kernel.CreateFileW.restype=ctypes.c_void_p
            handle=kernel.CreateFileW(str(pkg.DIST.resolve()),0x80000000,1,None,3,0x02000000,None)
            assert handle not in (None,ctypes.c_void_p(-1).value)
            try:
                expect_failure(lambda:pkg.activate(b))
            finally:
                kernel.CloseHandle(ctypes.c_void_p(handle))
            assert page()==b"first"
            print("Windows locked directory protected")
        rename=Path.rename
        def interrupt(self,target):
            if target==pkg.DIST and self.name=="dist":
                raise PermissionError("simulated second rename failure")
            return rename(self,target)
        with patch.object(Path,"rename",interrupt):
            expect_failure(lambda:pkg.activate(b))
        assert page()==b"first"
        with patch.object(pkg,"duplicate",side_effect=OSError("simulated disk full")):
            expect_failure(lambda:pkg.activate(b))
        assert page()==b"first"
        pkg.DIST.rename(WORK/"switch-backup")
        pkg.recover()
        assert page()==b"first"
        pkg.activate(b)
        assert page()==b"second"
        pkg.activate(b)
        pkg.activate(a)
        assert page()==b"first"
        (pkg.DIST/"custom.txt").write_text("mine")
        expect_failure(lambda:pkg.activate(b))
        assert (pkg.DIST/"custom.txt").read_text()=="mine"
        srv.shutdown()
        t.join()
    print("Preview, rename failure, build failure, interruption, idempotence, rollback and user files OK")


if __name__=="__main__":
    cwd=Path.cwd()
    with tempfile.TemporaryDirectory(prefix="视频 test ") as t:
        try:
            os.chdir(t)
            test()
        finally:
            os.chdir(cwd)
