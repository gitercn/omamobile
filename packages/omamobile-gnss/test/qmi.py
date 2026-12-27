#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""omamobile-gnss-qmi without a modem: the node file, the FIFO and what is
said about a fix. gi is imported only when a session starts, so none here."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
path = Path(__file__).resolve().parent.parent / "lib" / "omamobile-gnss-qmi"
loader = importlib.machinery.SourceFileLoader("gnss_qmi", str(path))
qmi = importlib.util.module_from_spec(importlib.util.spec_from_loader("gnss_qmi", loader))
loader.exec_module(qmi)

# 0,0 is no real place; the fields after the fix quality are what matters
FIX = "$GPGGA,120000.00,0000.000000,N,00000.000000,E,1,07,0.9,1.0,M,0.0,M,,*00"
NO_FIX = "$GPGGA,,,,,,0,,,,,,,,*66"


def refused(call, *errors):
    try:
        call()
    except errors:
        return True
    return False


with tempfile.TemporaryDirectory(prefix="gnss-qmi-") as directory:
    d = Path(directory)
    node = d / "node"
    node.write_text("3\n")
    assert qmi.read_node(node) == 3
    for bad in ("", "0", "65536", "-1", "3 4", "x", "²"):
        node.write_text(bad, encoding="utf-8")
        assert refused(lambda: qmi.read_node(node), ValueError), f"node {bad!r} accepted"
    assert refused(lambda: qmi.read_node(d / "none"), OSError)

    assert qmi.fix_satellites(FIX) == 7
    for other in (NO_FIX, "$GPRMC,120000.00,A,,,,,,,,,,A*00", "$GPGGA", "", "$GPGSV,1,1,00*79"):
        assert qmi.fix_satellites(other) is None, other

    (d / "file").touch()
    assert refused(lambda: qmi.open_fifo(str(d / "file")), OSError), "wrote to a regular file"
    fifo = str(d / "run" / "nmea_out")
    fd = qmi.open_fifo(fifo)
    os.close(qmi.open_fifo(fifo))  # a FIFO left by the last session is used again
    assert os.stat(fifo).st_mode & 0o777 == 0o600

    said = io.StringIO()
    with contextlib.redirect_stderr(said):
        out = qmi.Output(fd)
        for sentence in ("garbage", NO_FIX + "\r\n\0", FIX, FIX):
            out.write(sentence)
        assert os.read(fd, 4096).decode() == "".join(s + "\r\n" for s in (NO_FIX, FIX, FIX))
        for _ in range(5000):  # nobody reads: sentences are dropped, nothing blocks
            out.write(FIX)
    assert out.sentences < 5000
    assert said.getvalue().count("first fix") == 1 and "7 satellites" in said.getvalue()
    assert "0000.000000" not in said.getvalue(), "a coordinate in the log"
    os.close(fd)
print("ok - the modem source: node file, FIFO, and no coordinate in the log")
