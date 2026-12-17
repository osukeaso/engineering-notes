"""PHP 7 → 8 static review. Python >=3.10, no PHP execution, no file writes.
python php_compat_scan.py --test
python php_compat_scan.py [--json] [contact.php plugin.php ... | - | --sample]
Pass UTF-8 files (up to 2 MiB each), or pipe a snippet on stdin.
Only named calls and simple variable offsets. No flow, namespace resolution,
dynamic invocation or short open tags. Confirm every candidate on staging.
"""
import argparse
import bisect
import json
from pathlib import Path
import re
import sys
import unittest

SAMPLE = {
    'theme/functions.php': """<?php
// Navigation
$sort = create_function('$v', 'return trim($v);');
while ($item = each($links)) { render($item); }
$initial = $name{0};""",
    'plugins/events/events.php': """<?php
/*
Plugin Name: Events
Requires PHP: 7.4
*/
$total = count($events);
$title = mb_convert_encoding($title, 'HTML-ENTITIES', 'UTF-8');""",
    'contact.php': """<?php
$body = trim($body);
if (get_magic_quotes_gpc()) $body = stripslashes($body);
mail($to, $subject, $body, $headers);"""
}
RULES = {
    'create_function': ('修正', '無名関数へ移し、引数・戻り値と実行順を照合。'),
    'each': ('修正', 'foreach へ移し、内部ポインタと走査順を照合。'),
    'offset': ('修正', '角括弧へ変更し、先頭文字と空文字を確認。'),
    'get_magic_quotes_gpc': ('修正', '旧分岐を整理し、引用符の二重処理を確認。'),
    'get_magic_quotes_runtime': ('修正', '旧分岐を整理し、読込値と引用符を確認。'),
    'count': ('確認', '配列・Countable 以外は 8.0 で型エラー。空値を試験。'),
    'mb_convert_encoding': ('確認', '8.2 から非推奨。実体参照と日本語の往復を比較。'),
    'mail': ('試験', 'テスト受信箱で件名の文字コードとヘッダ境界を確認。'),
    'requires': ('試験', '最低版の宣言。移行先で有効化と主要画面を確認。')
}
OPEN = re.compile(r'<\?(?:php\b|=)', re.I | re.A)
TOKEN = re.compile(r"""(?P<end>\?>)|(?P<comment>/\*[\s\S]*?(?:\*/|\Z)|(?://|#(?!\[))[^\n]*?(?=\?>|\n|\Z))|(?P<quote>(['"\x60])(?:\\[\s\S]|(?!\4)[^\\])*(?:\4|\Z))|(?P<doc><<<[ \t]*['"]?([a-zA-Z_]\w*)['"]?[ \t]*\n[\s\S]*?(?:^[ \t]*\6\b|\Z))|(?P<word>[A-Za-z_\x80-\U0010ffff$][\w\x80-\U0010ffff]*)|->|::|\S""", re.M | re.A)
HEADER = re.compile(r'^[ \t/*#]*Requires PHP:\s*([0-9]+(?:\.[0-9]+)*)', re.M | re.I | re.A)


def scan(name, source):
    text = source.replace('\r\n', '\n').replace('\r', '\n')
    starts = [0] + [m.end() for m in re.finditer('\n', text)]
    rows, tokens = [], []

    def emit(i, key, label):
        severity, check = RULES[key]
        rows.append(dict(file=name, line=bisect.bisect_right(starts, i),
                         rule=key, label=label, severity=severity, check=check))

    plugin = False
    version = None
    pos = 0
    tagged = bool(OPEN.search(text))
    while pos < len(text):
        if tagged:
            start = OPEN.search(text, pos)
            if not start:
                break
            pos = start.end()
        for m in TOKEN.finditer(text, pos):
            if m['end']:
                pos = m.end()
                tokens.append((';', pos))
                break
            if m['comment']:
                if m.start() < 8192:
                    block = m[0][:8192-m.start()]
                    plugin |= bool(re.search(r'^[ \t/*#]*Plugin Name:', block, re.M | re.I))
                    h = HEADER.search(block)
                    if h and not version:
                        version = m.start()+h.start(), 'Requires PHP '+h[1]
                continue
            tokens.append((m[0], m.start()))
        else:
            break
        if not tagged:
            break
    if version and plugin:
        emit(version[0], 'requires', version[1])
    keys = [t.lower() for t, _ in tokens]
    for i, (s, at) in enumerate(tokens):
        key = keys[i]
        nxt = keys[i+1:i+3]
        if s.startswith('$') and len(s) > 1 and nxt[:1] == ['{'] and '}' in keys[i+2:i+16]:
            emit(at, 'offset', s+'{…}')
        if key not in RULES or key in ('offset','requires') or nxt[:1] != ['(']:
            continue
        prev = keys[i-1] if i else ''
        if prev in ('->', '::', 'function', 'new') or prev == '&' and i>1 and keys[i-2]=='function':
            continue
        if prev == '\\' and i>1 and re.match(r'^\w',keys[i-2]) and keys[i-2] not in ('return','echo','yield'):
            continue
        if key == 'count' and nxt[1:] in (['['], ['array']):
            continue
        label = key+'()'
        if key == 'mb_convert_encoding':
            depth, arg, found = 0, 1, False
            for tok in keys[i+2:i+258]:
                if tok == ';' or (tok == ')' and not depth):
                    break
                if tok in ('(', '['):
                    depth += 1
                elif tok in (')', ']'):
                    depth -= 1
                elif not depth and tok == ',':
                    arg += 1
                elif arg in (2, 3) and tok in ('"html-entities"', "'html-entities'"):
                    found = True
                    break
            if not found:
                continue
            label = 'HTML-ENTITIES'
        emit(at, key, label)
    return sorted(rows, key=lambda r:r['line'])


class Checks(unittest.TestCase):
    def test_sample(self):
        self.assertEqual([[x['line'] for x in scan(n, v)] for n,v in SAMPLE.items()], [[3,4,5],[4,6,7],[3,4]])

    def test_cases(self):
        cases = [
            ('// each($x)\n# mail()\n/* count() */\n"each()";', []),
            ('<p>mail()</p><?php EACH ($v); ?>count($x)<?= count($y) ?>', ['each','count']),
            ('function &each(){} $s->each(); A::each(); $mail(); F\\each();', []),
            ('count([]); count(array()); count(null);', ['count']),
            ('mb_convert_encoding("HTML-ENTITIES","UTF-8");', []),
            ('mb_convert_encoding(trim($x),\n "html-entities");', ['mb_convert_encoding']),
            ('get_magic_quotes_runtime(); get_magic_quotes_gpc();', ['get_magic_quotes_runtime','get_magic_quotes_gpc']),
            ('$v = <<<TXT\nmail($v);\nTXT;\nmail($x);', ['mail']),
            ('// Requires PHP: 7.4', []),
            ('<?php // text ?>mail()', []),
            ("'foo\\'count($x)'; \\count($a);", ['count']),
            ('$a{0}; $a[0];', ['offset'])]
        for src, expected in cases:
            with self.subTest(src=src):
                self.assertEqual([x['rule'] for x in scan('f',src)],expected)

    def test_crlf(self):
        self.assertEqual(scan('f','/*\r\n*/\r\n mail($x);')[0]['line'],3)


def main():
    if not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('paths',nargs='*')
    for flag in ('test','sample','json'):
        p.add_argument('--'+flag,action='store_true')
    args=p.parse_args()
    if args.test:
        unittest.main(argv=[sys.argv[0]],verbosity=2)
    if args.sample == bool(args.paths):
        p.error('Select --sample or input files / stdin (-).')
    rows=[]
    try:
        for path in SAMPLE if args.sample else dict.fromkeys(args.paths):
            if args.sample:
                text=SAMPLE[path]
            else:
                if path=='-':
                    b=sys.stdin.buffer.read(2097153)
                else:
                    f=Path(path)
                    if not f.is_file() or f.is_symlink():
                        p.error('Regular files only: '+path)
                    with f.open('rb') as stream:
                        b=stream.read(2097153)
                if len(b)>2097152 or b'\0' in b:
                    p.error('Oversize or binary file: '+path)
                text=b.decode('utf-8-sig')
            rows.extend(scan(path,text))
    except (UnicodeError,OSError) as exc:
        p.error(str(exc))
    if args.json:
        print(json.dumps(rows,ensure_ascii=False,indent=2))
    else:
        for r in rows:
            print('{file}:{line}  {severity}  {label}  {check}'.format(**r))
        print('静的な確認候補 %d 件。動作保証なし。'%len(rows))


if __name__=='__main__':
    main()
