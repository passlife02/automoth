"""Browser interaction checks for docs/automoth.html (no third-party packages).

Injects a JS assertion suite into a temporary copy of the generated workbench,
runs headless Chrome/Chromium with --dump-dom, and reports PASS/FAIL lines.
Set CHROME=/path/to/chrome when browser auto-detection fails.

Usage: python scripts/browser_check.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "automoth.html"


def find_chrome() -> str:
    override = os.environ.get("CHROME")
    if override:
        return override
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    raise SystemExit("Chrome/Chromium not found; set CHROME=/path/to/chrome")


TEST_JS = r"""
<script>
(function () {
  'use strict';
  var lines = [], failures = [], asyncLines = [], asyncFailures = [];
  function ok(cond, label) { (cond ? lines : failures).push((cond ? 'PASS ' : 'FAIL ') + label); }
  function aok(cond, label) { (cond ? asyncLines : asyncFailures).push((cond ? 'PASS ' : 'FAIL ') + label); }
  function txt(el) { return el ? el.textContent.replace(/\s+/g, ' ').trim() : ''; }
  function press(key, target) {
    (target || document.body).dispatchEvent(new KeyboardEvent('keydown', { key: key, bubbles: true, cancelable: true }));
  }
  function setInput(value) {
    var input = document.getElementById('inputText');
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
  }
  var tab = function (name) { return document.querySelector('.tab[data-machine="' + name + '"]'); };
  var stage = function () { return document.getElementById('stage'); };
  var activeNodes = function () { return Array.prototype.map.call(stage().querySelectorAll('.node.is-active'), function (n) { return txt(n.querySelector('.node-label')); }).join(','); };
  var nodeCount = function () { return stage().querySelectorAll('.node').length; };
  var edgeCount = function () { return stage().querySelectorAll('.edge').length; };
  var hotEdges = function () { return stage().querySelectorAll('.edge.is-active').length; };
  var verdictState = function () { return document.getElementById('verdict').dataset.state; };
  var verdictText = function () { return txt(document.getElementById('verdictText')); };
  var tiles = function (cls) { return stageTiles(cls).length; };
  function stageTiles(cls) { return document.querySelectorAll('#tape .tile.' + cls); }

  try {
    // ---- initial NFA screen
    ok(document.title.indexOf('automoth') !== -1, 'title branded');
    ok(txt(document.getElementById('patternText')) === '(a|b)*abb', 'pattern shown');
    ok(nodeCount() === 14, 'NFA has 14 nodes (got ' + nodeCount() + ')');
    ok(activeNodes() === '0,1,2,4,6,8', 'NFA initial closure active (got ' + activeNodes() + ')');
    ok(tab('nfa').getAttribute('aria-selected') === 'true', 'NFA tab initially selected');
    ok(verdictState() === 'run' && verdictText() === '读带中 · 0 / 4', 'initial verdict reading 0/4');
    ok(tiles('here') === 1 && txt(stageTiles('here')[0]) === 'a', 'first tape tile is current');
    ok(tiles('done') === 0 && tiles('todo') === 3, 'tape has 4 tiles');
    ok(hotEdges() === 0, 'no hot edge before first char');
    ok(document.querySelectorAll('#journalList .journal-row').length === 5, 'journal has 5 rows');
    ok(document.querySelectorAll('#journalList .journal-row[aria-current="step"]').length === 1, 'one current journal row');
    ok(document.querySelectorAll('#ledgerBody tr').length === 16, 'ledger has 16 transitions');
    ok(document.getElementById('btnBack').disabled && document.getElementById('btnReset').disabled, 'back/reset disabled at start');
    ok(!document.getElementById('btnNext').disabled && !document.getElementById('btnPlay').disabled, 'next/play enabled');

    // ---- step through NFA
    document.getElementById('btnNext').click();
    ok(activeNodes() === '1,2,3,4,5,6,8,9,10', 'NFA after a active set (got ' + activeNodes() + ')');
    ok(hotEdges() === 2, 'two NFA edges fire on first a (got ' + hotEdges() + ')');
    ok(verdictState() === 'run' && verdictText() === '读带中 · 1 / 4', 'verdict after 1 step');
    ok(tiles('done') === 1 && txt(stageTiles('done')[0]) === 'a', 'first tile marked done');
    ok(txt(stageTiles('here')[0]) === 'a', 'second tile current');
    ok(txt(document.getElementById('nowState')).indexOf('已读 1 / 4') !== -1, 'now-state line updates');
    ok(document.getElementById('nowState').textContent.indexOf('{1, 2, 3, 4, 5, 6, 8, 9, 10}') !== -1, 'now-state shows NFA set');
    ok(document.querySelectorAll('#ledgerBody tr.is-active').length === 2, 'ledger highlights two rows');
    ok(document.querySelectorAll('#journalList .journal-row[aria-current="step"]')[0].dataset.step === '1', 'journal follows step');
    ok(document.getElementById('progressCount').textContent === '已读 1 / 4', 'progress label');
    ok(document.getElementById('railFill').style.width === '25%', 'rail 25%');

    // ---- jump to end: accepted
    document.getElementById('btnEnd').click();
    ok(verdictState() === 'accept' && verdictText().indexOf('接受') !== -1, 'end verdict accepts');
    ok(tiles('done') === 4 && tiles('here') === 0 && tiles('todo') === 0, 'all tiles consumed at end');
    ok(activeNodes() === '1,2,3,4,6,7,8,13', 'NFA final active set (got ' + activeNodes() + ')');
    ok(hotEdges() === 2, 'two NFA edges fire on final b (got ' + hotEdges() + ')');
    ok(document.getElementById('btnNext').disabled && document.getElementById('btnEnd').disabled, 'next/end disabled at end');
    ok(document.querySelectorAll('#journalList .journal-row[aria-current="step"]')[0].dataset.step === '4', 'journal at step 4');
    ok(document.querySelector('#journalList .j-verdict.ok') !== null, 'accepted badge in journal');

    // ---- switch to DFA at the same tape position
    tab('dfa').click();
    ok(nodeCount() === 6, 'DFA has 6 nodes');
    ok(edgeCount() === 16, 'DFA groups 16 edges (got ' + edgeCount() + ')');
    ok(activeNodes() === 'D5', 'DFA active D5 at end (got ' + activeNodes() + ')');
    ok(hotEdges() === 1, 'DFA one hot edge');
    ok(verdictState() === 'accept', 'DFA still accepts');
    ok(tab('dfa').getAttribute('aria-selected') === 'true' && tab('nfa').getAttribute('aria-selected') === 'false', 'tab selection moves');
    ok(document.querySelectorAll('#ledgerBody tr').length === 16, 'DFA ledger 16 rows');
    ok(txt(document.querySelector('#ledgerBody tr.is-active .read-chip')) === 'b', 'DFA active ledger row labels b');
    ok(document.getElementById('nowState').textContent.indexOf('D5') !== -1, 'now-state shows D5');

    // ---- keyboard step back
    press('ArrowLeft');
    ok(verdictState() === 'run' && verdictText() === '读带中 · 3 / 4', 'ArrowLeft steps back on DFA');
    ok(activeNodes() === 'D4', 'DFA at D4 after one back (got ' + activeNodes() + ')');
    ok(hotEdges() === 1, 'hot edge follows back-step');

    // ---- minimal DFA shares tape index
    tab('min').click();
    ok(nodeCount() === 5, 'minimal DFA has 5 nodes');
    ok(activeNodes() === 'M3', 'minimal DFA at M3 at index 3 (got ' + activeNodes() + ')');
    ok(verdictState() === 'run', 'minimal reading at index 3');
    document.getElementById('btnNext').click();
    ok(activeNodes() === 'M4', 'minimal accepts at M4');
    ok(verdictState() === 'accept', 'minimal accept verdict');

    // ---- reset and speed cycle
    document.getElementById('btnReset').click();
    ok(activeNodes() === 'M0' && verdictState() === 'run', 'reset to M0 start');
    ok(tiles('done') === 0 && tiles('here') === 1, 'tiles reset');
    var speed = document.getElementById('btnSpeed');
    speed.click(); ok(speed.textContent === '2×', 'speed 1×→2×');
    speed.click(); ok(speed.textContent === '0.5×', 'speed 2×→0.5×');
    speed.click(); ok(speed.textContent === '1×', 'speed 0.5×→1×');

    // ---- change input, step to rejection
    setInput('ab');
    ok(tiles('done') === 0 && tiles('here') === 1 && tiles('todo') === 1, 'new input resets tape');
    document.getElementById('btnEnd').click();
    ok(verdictState() === 'reject' && verdictText().indexOf('拒绝') !== -1, 'ab rejected');
    ok(activeNodes() === 'M3', 'minimal on ab at M3 (got ' + activeNodes() + ')');
    ok(document.querySelector('#journalList .j-verdict.no') !== null, 'rejected badge in journal');
    ok(document.querySelectorAll('#journalList .journal-row').length === 3, 'journal now 3 rows');

    // ---- space glyph + empty string
    setInput(' ');
    ok(txt(stageTiles('here')[0]) === '␣', 'space rendered as open-box glyph');
    setInput('');
    ok(document.querySelector('#tape .tape-empty') !== null, 'empty input shows epsilon placeholder');
    ok(document.getElementById('btnPlay').disabled, 'play disabled for empty input');
    ok(verdictState() === 'reject', 'empty string rejected by a(b|...)? (for minimal DFA)');
    ok(document.querySelectorAll('#journalList .journal-row').length === 1, 'empty journal has one row');

    // ---- tabs keyboard navigation (empty tape still fine)
    tab('min').focus();
    press('ArrowLeft', tab('min'));
    ok(tab('dfa').getAttribute('aria-selected') === 'true', 'ArrowLeft on tab selects previous');
    ok(document.activeElement === tab('dfa'), 'focus follows tab selection');
    ok(nodeCount() === 6, 'DFA rendered after tab keyboard move');
    tab('nfa').click();

    // ---- long input truncation
    setInput(new Array(301).join('a'));
    ok(document.getElementById('inputText').value.length === 256, 'input truncated to 256 chars');
    ok(document.querySelectorAll('#tape .tile').length === 256, '256 tiles rendered');

    // ---- space glyph is verified; restore programme and test pause/play state
    setInput('abb');
    document.getElementById('btnReset').click();
    document.getElementById('btnPlay').click();
    ok(document.getElementById('playLabel').textContent === '暂停', 'play switches to pause label');
    ok(document.getElementById('btnPlay').getAttribute('aria-pressed') === 'true', 'play aria-pressed true');
    document.getElementById('btnPlay').click();
    ok(document.getElementById('playLabel').textContent === '播放', 'second click pauses');
    ok(verdictState() === 'run' && tiles('done') === 0, 'pause leaves tape at start');

    // ---- asynchronous playback: let real/virtual time run to completion
    document.getElementById('btnPlay').click();
    setTimeout(function () {
      aok(verdictState() === 'accept', 'autoplay finishes accepted (state=' + verdictState() + ')');
      aok(tiles('done') === 3 && tiles('here') === 0, 'autoplay consumed all tiles (done=' + tiles('done') + ')');
      aok(document.getElementById('playLabel').textContent === '播放', 'autoplay resets button label');
      aok(document.getElementById('btnPlay').getAttribute('aria-pressed') === 'false', 'autoplay aria-pressed false');
      aok(document.getElementById('btnNext').disabled, 'next disabled after autoplay');
      var pre = document.createElement('pre');
      pre.id = 'browser-test-async';
      pre.textContent = asyncLines.concat(asyncFailures).join('\n');
      document.body.appendChild(pre);
    }, 3600);
  } catch (err) {
    failures.push('EXCEPTION ' + (err && err.stack ? err.stack : err));
  }

  var pre = document.createElement('pre');
  pre.id = 'browser-test-report';
  pre.textContent = lines.concat(failures).join('\n');
  document.body.appendChild(pre);
})();
</script>
"""



def main() -> int:
    if not PAGE.exists():
        raise SystemExit("docs/automoth.html is missing; regenerate the demo first")
    chrome = find_chrome()
    html = PAGE.read_text(encoding="utf-8")
    if "</body>" not in html:
        raise SystemExit("no </body> in page")
    test_page = html.replace("</body>", TEST_JS + "\n</body>", 1)

    with tempfile.TemporaryDirectory(prefix="automoth-browser-") as tmp:
        tmpdir = Path(tmp)
        out = tmpdir / "workbench-test.html"
        out.write_text(test_page, encoding="utf-8")
        cmd = [
            chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--no-default-browser-check",
            "--window-size=1440,1000", "--force-device-scale-factor=1",
            "--virtual-time-budget=7000", f"--user-data-dir={tmpdir / 'chrome-profile'}",
            "--dump-dom", out.as_uri(),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=110)
        except subprocess.TimeoutExpired:
            print("browser check timed out after 110s")
            return 1
        dom = proc.stdout.decode("utf-8", errors="replace")
        reports = re.findall(r'<pre id="browser-test-(?:report|async)">(.*?)</pre>', dom, re.S)

    if not reports:
        print("NO REPORT FOUND; dump length:", len(dom))
        print(dom[-1500:])
        print(proc.stderr.decode("utf-8", errors="replace")[-1500:])
        return 1
    text = "\n".join(r.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&") for r in reports)
    print(text)
    failed = [ln for ln in text.splitlines() if ln.startswith("FAIL") or ln.startswith("EXCEPTION")]
    passed = sum(1 for ln in text.splitlines() if ln.startswith("PASS"))
    print(f"\nchecks passed: {passed}, failed: {len(failed)}")
    return 1 if failed or passed == 0 or len(reports) < 2 else 0


if __name__ == "__main__":
    sys.exit(main())
