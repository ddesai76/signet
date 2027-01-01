#!/usr/bin/env python3

# regress.py:     SIGNET REGRESSION: THE BOOK'S EXAMPLES, END TO END
# AUTHOR:         DANIEL DESAI
# UPDATED:        2027-01-01
# VERSION:        27.1.0.1
#
# Runs the book's examples against a signet.py (and the tools beside it); blocks.json holds the book's code boxes.
# python3 regress.py <repo dir> [<signet binary>]   (binary given: every run uses it instead of signet.py)
import json, os, re, shutil, subprocess, sys, tempfile
if os.name == 'nt' and not sys.flags.utf8_mode:   # this harness reads and writes UTF-8; Signet runs with Windows' defaults
    sys.exit(subprocess.call([sys.executable, '-X', 'utf8'] + sys.argv))
REL = os.path.abspath(sys.argv[1]); SIG = REL + '/signet.py'
BIN = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
HERE = os.path.dirname(os.path.abspath(__file__))
b = json.load(open(os.path.join(HERE, 'blocks.json')))
q = lambda t: t.replace('‘', "'").replace('’', "'")
results = []
UTF8 = dict(os.environ, PYTHONUTF8='1')   # the book's sys2dot.py prints →: on Windows it needs UTF-8 mode (the default from Python 3.15)
def folder(*idx, extra=()):
    d = tempfile.mkdtemp(prefix='reg_'); shutil.copy(SIG, d)
    for i in idx: open(f"{d}/{b[i]['label']}", 'w').write(q(b[i]['text']) + '\n')
    for name, text in extra: open(f'{d}/{name}', 'w').write(text)
    return d
def sh(d, cmd, timeout=900, stdin=None, env=None):
    if BIN: cmd = cmd.replace('python3 signet.py', f'"{BIN}"')   # quoted: the path may hold spaces (C:\Program Files)
    r = subprocess.run(cmd, cwd=d, shell=True, capture_output=True, text=True, timeout=timeout, input=stdin, env=env)
    return r.returncode, r.stdout, r.stderr
def check(name, cond, detail=''):
    results.append((name, bool(cond), detail)); print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'\n     {detail[:600]}'))
def lines(s): return [l for l in s.splitlines() if l.strip() and not l.startswith('signet: building')]

# Ch1: hello, world in Signet and C++
d = folder(3, 4, 5)
rc, o, e = sh(d, 'python3 signet.py hello.sg --check'); check('ch1 hello.sg --check', rc == 0 and 'hello.sg: ok' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py messenger.sg'); check('ch1 messenger.sg -> Hello, world!', rc == 0 and lines(o) == ['Hello, world!'], o + e)
open(d + '/e.sg', 'w').write("echo('Hello, world!')\n")
rc, o, e = sh(d, 'python3 signet.py e.sg'); check('ch1 echo', lines(o) == ['line 1: \'Hello, world!\' = "Hello, world!"'], o + e)
open(d + '/l.sg', 'w').write('let v = listen(float::, "Supply voltage?")\necho(v * 2)\n')
rc, o, e = sh(d, 'python3 signet.py l.sg', stdin='12\n'); check('ch1 listen', 'line 2: v * 2 = 24' in o, o + e)

# Ch2: watts from volts and amps (Python module, C++ display)
d = folder(17, 18, 19, 20)
rc, o, e = sh(d, 'python3 signet.py wiring.sg --param volts=12 --param amps=0.3'); check('ch2 wiring.sg -> 3.6', rc == 0 and lines(o)[-1:] == ['3.6'], o + e)
open(d + '/s.sg', 'w').write('run(source)\necho(source.k1!)\n')
rc, o, e = sh(d, 'python3 signet.py s.sg'); check('ch2 source.sg as a module -> 123.4', rc == 0 and 'source.k1! = 123.4' in o, o + e)

# Ch8: multiply in every language with a toolchain here
for lab, idx in (('multiply.py', 85), ('multiply.sg', 88), ('multiply.c', 91), ('multiply.cpp', 92), ('multiply.rs', 98),
                 ('multiply.jl', 86), ('multiply.a68', 87), ('multiply.adb', 94), ('multiply.f90', 96)):
    tool = {'jl': 'julia', 'a68': 'a68g', 'adb': 'gnatmake', 'f90': 'gfortran'}.get(lab.split('.')[1])
    if tool and not shutil.which(tool):
        results.append((f'ch8 {lab}', None, f'{tool} not installed')); print(f'SKIP ch8 {lab} ({tool} not installed)'); continue
    d = folder(idx, extra=[('w.sg', 'connect(12.0, multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\necho(multiply.watts!)\n')])
    rc, o, e = sh(d, 'python3 signet.py w.sg'); check(f'ch8 {lab} -> 6.0', rc == 0 and 'multiply.watts! = 6' in o, o + e)

# Ch9: cruise control, Python car and C++ controller
d = folder(99, 100, 101)
rc, o, e = sh(d, 'python3 signet.py cruise.sg --param v0=25', timeout=1800)
out = lines(o); check('ch9 cruise.sg --param v0=25 runs 240 steps', rc == 0 and len(out) >= 240, (o[-400:] + e[-400:]))

# Ch7: saturate.sg and excess.sg as Signet modules (wave.jl replaced by a Python series)
wave = '# signet: out series::wave\nfrom signet import signals\nimport math\nsignals.wave = signals.series([math.sin(k / 5) for k in range(64)], domain="time", start=0.0, step=0.1)\n'
d = folder(78, 79, extra=[('wave.py', wave), ('w.sg', 'run(wave)\nconnect(wave.wave!, saturate.s1)\nconnect(0.5, saturate.limit)\nrun(saturate)\nconnect(wave.wave!, excess.s1)\nconnect(0.5, excess.limit)\nrun(excess)\necho(max(saturate.s2!), max(excess.s2!))\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg'); check('ch7 saturate.sg and excess.sg', rc == 0 and '= 0.5, ' in o, o + e)

# Ch10: the TVAC example with Rust stand-ins for tvac.rs and performance_test.rs
TVAC_RS = '// signet: in float::setpoint, out temperature\nuse signet::{get_f64, Stream};\nuse std::{thread, time::Duration};\nfn main() {\n    let sp = get_f64("setpoint");\n    let mut temp: Stream<f64> = Stream::new("temperature", "time", 1024);\n    let (mut t, mut x): (f64, f64) = (0.0, 20.0);\n    let step: f64 = if sp > x { 4.0 } else { -4.0 };\n    while (sp - x).abs() > step.abs() {\n        temp.write(t, x); t += 60.0; x += step;\n        thread::sleep(Duration::from_millis(20));\n    }\n    for _ in 0..20 {\n        temp.write(t, sp); t += 60.0;\n        thread::sleep(Duration::from_millis(20));\n    }\n}\n'
PERF_RS = '// signet: in float::temperature, out bool::report\nuse signet::{get_f64, put};\nfn main() {\n    let t = get_f64("temperature");\n    put("report", &(-45.0..=65.0).contains(&t), "bool");\n}\n'
d = folder(extra=[('tvac.rs', TVAC_RS), ('performance_test.rs', PERF_RS)])
open(d + '/run.sg', 'w').write(q(b[102]['text']).replace('delay(13500)', 'delay(1)') + '\n')
rc, o, e = sh(d, 'python3 signet.py run.sg', timeout=1200)
nm = lambda l: re.sub(r'made by [\w-]+:', 'made by F:', re.sub(r'\d{4}-\d\d-\d\dT[\d:]+Z', 'T', l.strip()))
want = [nm(l.replace('→', '').replace('.sig', '!')) for l in q(b[103]['text']).splitlines()]
got = [nm(l) for l in lines(o) if 'lineage' in l or l.startswith('  ')]
check('ch10 TVAC run + lineage (book output, names shown with !)', rc == 0 and got == want, '\n'.join(got) + '\nWANT\n' + '\n'.join(want) + e)
rc, o, e = sh(d, 'python3 signet.py --lineage performance_test.report!'); check('ch10 ./signet --lineage performance_test.report!', rc == 0, o + e)

# Ch16: the race, Python generator and Signet/Python competitors
d = folder(110, 111, 112, extra=[('launch.sg', 'run(generator)\n')])
rc, o, e = sh(d, 'python3 signet.py launch.sg'); check('ch16 launch.sg', rc == 0 and os.path.exists(d + '/generator.x.sig'), o + e)
rc, o1, e = sh(d, 'python3 signet.py speedcheck.sg'); rc2, o2, e2 = sh(d, 'python3 speedcheck.py')
s1 = re.findall(r'[\d.]+(?:e-?\d+)?$', lines(o1)[-1]) if lines(o1) else []; s2 = lines(o2)[-1:] 
check('ch16 Signet std matches NumPy std', s1 and s2 and abs(float(s1[0]) - float(s2[0])) < 1e-12, o1 + e + o2 + e2)

# Ch17: reentry wiring parses
d = folder(116); rc, o, e = sh(d, 'python3 signet.py reentry.sg --check')
check('ch17 reentry.sg wiring parses (modules not in the book)', 'line' in e and 'no module atmosphere' in e or rc == 0, o + e)

# App E: connections -> sys2dot -> dot; visualizer.py
# sys2dot.py as the book prints it (block 128), plus the closing line the book omits (erratum, 2nd edition)
d = folder(17, 18, 19, 20, extra=[('sys2dot.py', q(b[128]['text']) + '\nprint("}")\n')]); shutil.copy(REL + '/visualizer.py', d)
rc, o, e = sh(d, 'python3 signet.py wiring.sg --connections | python3 sys2dot.py | dot -Tsvg -o system_1.svg', env=UTF8)
check('appE --connections | sys2dot.py | dot', rc == 0 and os.path.getsize(d + '/system_1.svg') > 500, o + e)
sh(d, 'python3 signet.py wiring.sg --param volts=12 --param amps=0.3')
rc, o, e = sh(d, 'python3 visualizer.py wiring.sg -o v.svg'); check('appE visualizer.py (signet.py beside it)', rc == 0 and '<svg' in open(d + '/v.svg').read(), o + e)
d2 = folder(99, 100, 101); shutil.copy(REL + '/visualizer.py', d2)
rc, o, e = sh(d2, 'python3 visualizer.py cruise.sg --label controller=1:controller --label car=2:car -o c.svg'); check('appE visualizer.py on cruise.sg (stepped loop)', rc == 0 and 'stepped' in open(d2 + '/c.svg').read(), o + e)

# Helpers: export, and build signet.rs as the book shows
d = folder()
rc, o, e = sh(d, 'python3 signet.py --export-helpers include')
check('helpers exported', rc == 0 and os.path.exists(d + '/include/signet.rs') and os.path.exists(d + '/include/signet.hpp'), o + e)
if shutil.which('rustc'):
    rc, o, e = sh(d, 'rustc --edition 2021 -O --crate-type rlib --crate-name signet include/signet.rs -o include/libsignet.rlib')
    check('signet.rs builds as an rlib', rc == 0, e)
rc, o, e = sh(d, 'g++ -O2 -std=c++17 -fsyntax-only -x c++ include/signet.hpp'); check('signet.hpp compiles', rc == 0, e)
rc, o, e = sh(d, 'gcc -O2 -std=c11 -fsyntax-only -x c include/signet.h'); check('signet.h compiles', rc == 0, e)

# CLI behaviour the book prints
d = folder(3, 4, 5); sh(d, 'python3 signet.py messenger.sg')
rc, o, e = sh(d, 'python3 signet.py --lineage hello.message!'); check('--lineage accepts name!', rc == 0 and 'stamp ok' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py --lineage hello.message.sig'); check('--lineage accepts name.sig', rc == 0 and o.startswith('hello.message! ='), o + e)
rc, o, e = sh(d, 'python3 signet.py --lineage nope!'); check('--lineage missing -> exit 1', rc == 1, o + e)
ver = re.search(r'^VERSION = "(.*?)"', open(SIG).read(), re.M).group(1)
rc, o, e = sh(d, 'python3 signet.py --version'); check(f'--version {ver}', ver in o + e, o + e)

# ======== 26.b.0.1.7 additions: not in the book ========
def run_sg(code, *args):
    d = folder(); open(d + '/t.sg', 'w').write(code)
    return sh(d, 'python3 signet.py t.sg ' + ' '.join(args))

# elseif
code = "for k = 0:4\n  if k == 0 then\n    echo('zero')\n  elseif k == 1 then\n    echo('one')\n  elseif k < 4\n    echo('two or three')\n  else\n    echo('four')\n  end if\nnext k\n"
rc, o, e = run_sg(code); check('0.1.7 elseif chain with else', rc == 0 and [l.split(' = ')[-1] for l in lines(o)] == ['"zero"', '"one"', '"two or three"', '"two or three"', '"four"'], o + e)
rc, o, e = run_sg("let x = 2\nif x == 1 then\n  echo(1)\nelseif x == 2 then\n  echo(2)\nend if\n"); check('0.1.7 elseif without else', rc == 0 and lines(o) == ['line 5: 2 = 2'], o + e)
rc, o, e = run_sg("let x = 1\nelseif x == 1 then\nend if\n", '--check'); check('0.1.7 elseif without if', rc != 0 and 'line 2: elseif without if' in o + e, o + e)
rc, o, e = run_sg("let x = 1\nif x == 1 then\nelse\nelseif x == 2 then\nend if\n", '--check'); check('0.1.7 elseif after else', rc != 0 and 'line 4: elseif without if' in o + e, o + e)
rc, o, e = run_sg("let x = 1\nif x == 1 then\nelseif x == 2 then\n", '--check'); check('0.1.7 open elseif chain reported at its if', rc != 0 and 'line 2: if without end if' in o + e, o + e)

# base
rc, o, e = run_sg("echo(base(255, 10, 16), base('FF', 16, 10), base(hex::FF, 16, 2), base(bits::8::00000101, 2, 10), base(1010, 2, 10), base(-255, 10, 16), base('zz', 36, 10))\n")
check('0.1.7 base', rc == 0 and o.strip().endswith('= "FF", 255, "11111111", 5, 10, "-FF", 1295'), o + e)
for code, msg in (('base(19, 8, 10)', "19 isn't a number in base 8"), ('base(1.5, 10, 16)', 'base takes an integer'),
                  ('base(5, 10, 37)', 'bases from 2 to 36'), ('base(5, 10)', 'base takes 3 values')):
    rc, o, e = run_sg(f'echo({code})\n'); check(f'0.1.7 {code} stops: {msg}', rc != 0 and msg in o + e, o + e)
rc, o, e = run_sg('let base = 2\n'); check('0.1.7 base is still a built-in name', rc != 0 and "base is built in and can't be a variable" in o + e, o + e)

# quaternion and hypercomplex
rc, o, e = run_sg("let i = (0, 1, 0, 0)\nlet j = (0, 0, 1, 0)\nlet k = (0, 0, 0, 1)\necho(i * j, j * i, i * j * k, (1, 2, 3, 4) * (1 + 2im))\n")
check('0.1.7 quaternion products', rc == 0 and o.strip().endswith('= (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0, -1.0), (-1.0, 0.0, 0.0, 0.0), (-3.0, 4.0, 11.0, -2.0)'), o + e)
rc, o, e = run_sg("let q = (1, 2, 3, 4)\necho(abs(q), conj(q), Re(q), Im(q), q ** 2, versor((0, 3, 0, 4)))\n")
check('0.1.7 quaternion abs, conj, Re, Im, power, versor', rc == 0 and o.strip().endswith('= 5.477225575051661, (1.0, -2.0, -3.0, -4.0), 1.0, [2.0, 3.0, 4.0], (-28.0, 4.0, 6.0, 8.0), (0.0, 0.6, 0.0, 0.8)'), o + e)
rc, o, e = run_sg("let a = quat2ang(ang2quat(0.3, -0.2, 0.1))\necho(abs(a[0] - 0.3) < 1e-12, abs(a[1] + 0.2) < 1e-12, abs(a[2] - 0.1) < 1e-12)\n"
                  "echo(ang2quat(1.5707963267948966, 0, 0))\necho(quat2ang(ang2quat(0.7, 1.5707963267948966, 0.3)))\n")
check('0.1.7 ang2quat / quat2ang (ZYX, radians; gimbal lock folds X into Z)', rc == 0 and 'true, true, true' in o and '(0.7071067811865476, 0.0, 0.0, 0.70710678118654' in o
      and re.search(r'= \[0\.(4|39999999999999\d*|40000000000000\d*), 1\.5707963267948966, 0\.0\]', o), o + e)
rc, o, e = run_sg("let v = [(1, 2, 3, 4), (0, 1, 0, 0)]\necho(sum(v), mean(v), length(v), v[1], v .* 2)\nlet hypercomplex::h = 3\nh = 1 + 2im\nh = (1, 0, 0, 0)\necho(h)\n")
check('0.1.7 vector::quaternion and hypercomplex', rc == 0 and '= (1.0, 3.0, 3.0, 4.0), (0.5, 1.5, 1.5, 2.0), 2, (0.0, 1.0, 0.0, 0.0), [(2.0, 4.0, 6.0, 8.0), (0.0, 2.0, 0.0, 0.0)]' in o and 'h = (1.0, 0.0, 0.0, 0.0)' in o, o + e)
for code, msg in (('(1, 2, 3, 4) < (1, 2, 3, 4)', "can't order quaternions"), ('sin((1, 2, 3, 4))', 'sin needs a real or complex number'),
                  ('(1, 2, 3)', 'a quaternion is written (w, x, y, z)'), ('quat2ang(1.0)', 'quat2ang needs a quaternion'),
                  ('versor((0, 0, 0, 0))', "isn't zero"), ('(1, 2, 3, 4) / (0, 0, 0, 0)', 'division by zero')):
    rc, o, e = run_sg(f'echo({code})\n'); check(f'0.1.7 {code} stops: {msg}', rc != 0 and msg in o + e, o + e)
rc, o, e = run_sg('let quaternion::q = 3\n'); check('0.1.7 quaternion:: does not promote, as complex:: does not', rc != 0 and 'expected quaternion, got int' in o + e, o + e)
rc, o, e = run_sg('let num::n = (1, 0, 0, 0)\n'); check('0.1.7 num stays real or complex', rc != 0 and 'expected num, got quaternion' in o + e, o + e)

# quaternion Signals through a module in every language with a toolchain here
QPORTS = 'signet: in quaternion::q, in vector::quaternion::v, in series::quaternion::s, in hypercomplex::h, out quaternion::r, out vector::quaternion::rv, out series::quaternion::rs'
QMODS = {
 'py': (None, f'# {QPORTS}\nfrom signet import signals, Quaternion\nq, v, s, h = signals.q, signals.v, signals.s, signals.h\n'
        'signals.r = Quaternion(q.w * 2, q.x, q.y, q.z)\nsignals.rv = v\ns.values[0] = Quaternion(9, *s.values[0][1:])\nsignals.rs = signals.series(s.values, domain=s.domain, x=s.x)\n'),
 'jl': ('julia', f'# {QPORTS}\nusing Signet: signals, series\nusing Quaternions\nq, v, s = signals.q, signals.v, signals.s\n'
        'signals.r = Quaternion(2 * q.s, q.v1, q.v2, q.v3)\nsignals.rv = v\nvals = copy(s.values)\nvals[1] = Quaternion(9.0, vals[1].v1, vals[1].v2, vals[1].v3)\n'
        'signals.rs = series(vals; domain=s.domain, x=s.x)\n'),
 'c': ('gcc', f'// {QPORTS}\n#include <signet.h>\nint main(void) {{\n    signet_quaternion q = signet_get_quaternion("q");\n    signet_quaternions v = signet_get_quaternions("v");\n'
       '    signet_qseries s = signet_get_qseries("s");\n    q.w *= 2;\n    signet_put_quaternion("r", q, NULL);\n    signet_put_quaternions("rv", v.v, v.n, NULL);\n'
       '    s.values[0].w = 9;\n    signet_put_qseries("rs", s, NULL);\n    return 0;\n}\n'),
 'cpp': ('g++', f'// {QPORTS}\n#include <signet.hpp>\nint main() {{\n    auto q = signet::in<signet::Quaternion>("q");\n    auto s = signet::in<signet::QuaternionSeries>("s");\n'
         '    q.w *= 2;\n    signet::out("r", q);\n    signet::out("rv", signet::in<std::vector<signet::Quaternion>>("v"));\n    s.values[0].w = 9;\n    signet::out("rs", s);\n}\n'),
 'rs': ('rustc', f'// {QPORTS}\nfn main() {{\n    let mut q = signet::get_quaternion("q");\n    let mut s = signet::get_quaternion_series("s");\n    q.w *= 2.0;\n'
        '    signet::put("r", &q, "");\n    signet::put("rv", &signet::get_vec_quaternion("v"), "");\n    s.values[0].w = 9.0;\n    signet::put("rs", &s, "");\n}\n'),
 'adb': ('gnatmake', f'--  {QPORTS}\nwith Signet;\nprocedure M is\n   Q : Signet.Quaternion := Signet.Get_Quaternion ("q");\n   S : Signet.Quaternion_Series := Signet.Get_Quaternion_Series ("s");\n'
         'begin\n   Q.W := Q.W * 2.0;\n   Signet.Put ("r", Q);\n   Signet.Put ("rv", Signet.Get_Quaternions ("v"));\n   S.Values (1).W := 9.0;\n   Signet.Put ("rs", S);\nend M;\n'),
 'f90': ('gfortran', f'! {QPORTS}\nprogram m\n  use signet\n  implicit none\n  type(signet_quaternion) :: q\n  type(signet_quaternion), allocatable :: v(:)\n  type(signet_qseries) :: s\n'
         "  call signet_get('q', q)\n  call signet_get('v', v)\n  call signet_get('s', s)\n  q%w = q%w * 2\n  call signet_put('r', q)\n  call signet_put('rv', v)\n"
         "  s%values(1)%w = 9\n  call signet_put('rs', s)\nend program m\n"),
 'hs': ('ghc', f'-- {QPORTS}\nimport Signet\nmain :: IO ()\nmain = do\n  q <- getQuaternion "q"\n  v <- getQuaternions "v"\n  s <- getQuaternionSeries "s"\n'
        '  put "r" q { qw = 2 * qw q } ""\n  put "rv" v ""\n  put "rs" s { seriesValues = case seriesValues s of (a : rest) -> a { qw = 9 } : rest; [] -> [] } ""\n'),
 'a68': ('a68g', f'# {QPORTS} #\nBEGIN\n   SIGNETQUAT q := signet get quaternion ("q");\n   SIGNETQSERIES s := signet get qseries ("s");\n   w OF q := w OF q * 2;\n'
         '   signet put quaternion ("r", q, "");\n   signet put quaternions ("rv", signet get quaternions ("v"), "");\n   w OF (values OF s)[1] := 9;\n   signet put qseries ("rs", s, "")\nEND\n'),
}
QMK = '# signet: out series::quaternion::s\nfrom signet import signals, Quaternion\nsignals.s = signals.series([Quaternion(1, 0, 0, 0), Quaternion(0, 1, 2, 3)], domain="time", start=0.0, step=0.5)\n'
QW = 'run(mk)\nconnect((1, 2, 3, 4), m.q)\nconnect([(1, 0, 0, 0), (0, 1, 0, 0)], m.v)\nconnect(mk.s!, m.s)\nconnect(1 + 2im, m.h)\nrun(m)\necho(m.r!, m.rv!, m.rs!)\n'
QWANT = ('= (2.0, 2.0, 3.0, 4.0), [(1.0, 0.0, 0.0, 0.0), (0.0, 1.0, 0.0, 0.0)], ',
         {"domain": "time", "x": [0.0, 0.5], "values": {"w": [9.0, 0.0], "x": [0.0, 1.0], "y": [0.0, 2.0], "z": [0.0, 3.0]}})
def qgot(o):                       # (echoed r! and rv!, rs! as parsed JSON: key order differs by language)
    t = o.strip().splitlines()[-1] if o.strip() else ''
    k = t.find('= ('); j = t.find('{', k)
    try:
        return t[k:j], json.loads(t[j:])
    except ValueError:
        return t, None
for ext, (tool, src) in QMODS.items():
    if tool and not shutil.which(tool):
        results.append((f'0.1.7 quaternion Signals in m.{ext}', None, f'{tool} not installed')); print(f'SKIP 0.1.7 quaternion Signals in m.{ext} ({tool} not installed)'); continue
    d = folder(extra=[(f'm.{ext}', src), ('mk.py', QMK), ('w.sg', QW)])
    rc, o, e = sh(d, 'python3 signet.py w.sg'); check(f'0.1.7 quaternion Signals in m.{ext}', rc == 0 and qgot(o) == QWANT, o + e)

# Haskell modules
if shutil.which('ghc'):
    mul = '-- signet: in float::volts, in float::amps, out float::watts\nimport Signet\n\nmain :: IO ()\nmain = do\n  v <- getFloat "volts"\n  i <- getFloat "amps"\n  put "watts" (v * i) ""\n'
    d = folder(extra=[('multiply.hs', mul), ('w.sg', 'connect(12.0, multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\necho(multiply.watts!)\n')])
    rc, o, e = sh(d, 'python3 signet.py w.sg'); check('0.1.7 multiply.hs -> 6.0', rc == 0 and 'multiply.watts! = 6' in o, o + e)
    rc, o, e = sh(d, 'python3 signet.py w.sg'); check('0.1.7 multiply.hs is built once', rc == 0 and 'building' not in e, o + e)
    open(d + '/b.sg', 'w').write("connect('x', multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\n")
    rc, o, e = sh(d, 'python3 signet.py b.sg'); check('0.1.7 multiply.hs refuses text where it wants a number', rc != 0 and 'takes float, got text' in o + e, o + e)
    alls = ('-- signet: in int::n, in bool::b, in text::t, in vector::float::v, in vector::int::vi, in vector::text::vt, in complex::z, in vector::complex::vz, '
            'in series::s, out int::n2, out text::t2, out vector::float::v2, out vector::complex::vz2, out series::s2, out bool::b2, out vector::text::vt2\n'
            'import Signet\n\nmain :: IO ()\nmain = do\n  n <- getInt "n"\n  b <- getBool "b"\n  t <- getText "t"\n  v <- getFloats "v"\n  vi <- getInts "vi"\n'
            '  vt <- getTexts "vt"\n  z <- getComplex "z"\n  vz <- getComplexes "vz"\n  s <- getSeries "s"\n  put "n2" (n + sum vi) ""\n  put "t2" (t ++ " \\"q\\"") ""\n'
            '  put "v2" (map (* 2) v) ""\n  put "vz2" (map (* z) vz) ""\n  put "s2" s { seriesValues = map negate (seriesValues s) } ""\n  put "b2" (not b) ""\n  put "vt2" (reverse vt) ""\n')
    wave = '# signet: out series::wave\nfrom signet import signals\nsignals.wave = signals.series([0.5, 1.5, None], domain="time", start=0.0, step=0.1)\n'
    wire = ("run(wave)\nconnect(3, all.n)\nconnect(true, all.b)\nconnect('héllo wörld', all.t)\nconnect([1.5, 2.5], all.v)\nconnect([1, 2, 3], all.vi)\n"
            "connect(['a b', 'c'], all.vt)\nconnect(1 + 2im, all.z)\nconnect([1im, 2 + 0im], all.vz)\nconnect(wave.wave!, all.s)\nrun(all)\n"
            "echo(all.n2!, all.t2!, all.v2!, all.vz2!, all.b2!, all.vt2!)\necho(all.s2!)\n")
    d = folder(extra=[('all.hs', alls), ('wave.py', wave), ('w.sg', wire)])
    rc, o, e = sh(d, 'python3 signet.py w.sg')
    check('0.1.7 Haskell helper: int, bool, text, vectors, complex, series', rc == 0 and
          '= 9, "héllo wörld \\"q\\"", [3.0, 5.0], [-2.0 + 1.0i, 2.0 + 4.0i], false, ["c", "a b"]' in o and '"values": [-0.5, -1.5, null]' in o, o + e)
else:
    results.append(('0.1.7 Haskell modules', None, 'ghc not installed')); print('SKIP 0.1.7 Haskell modules (ghc not installed)')

# PyPI: 26.b.0.1.N is published as 26.0bN0; a stable A.B.C.D as itself, trailing zeros dropped (27.1.0.0 is 27.1)
pp = os.path.join(REL, 'pyproject.toml')
if os.path.exists(pp):
    ver = open(os.path.join(REL, 'VERSION'), encoding='utf-8').read().strip()
    m = re.fullmatch(r'26\.b\.0\.1\.(\d+)(?:\.([1-9]\d*))?', ver)               # 0.1.N is bN0, 0.1.N.M is b(N*10+M)
    got = re.search(r'^version = "([^"]+)"', open(pp, encoding='utf-8').read(), re.M)
    want = f'26.0b{int(m.group(1)) * 10 + int(m.group(2) or 0)}' if m else \
        re.sub(r'(\.0)+$', '', ver) if re.fullmatch(r'\d+\.\d+\.\d+\.\d+', ver) else None
    if want and '.' not in want:
        want += '.0'
    m = m or want
    check(f'pyproject.toml version matches VERSION {ver}', bool(m and got) and got.group(1) == want,
          got.group(1) if got else 'no version line')
    sv = re.search(r'^VERSION = "(.*?)"', open(SIG, encoding='utf-8').read(), re.M)
    check(f'signet.py VERSION matches VERSION {ver}', bool(sv) and sv.group(1) == ver, sv.group(1) if sv else 'no VERSION line')

# ======== 26.b.0.1.7.5 additions: not in the book ========
# --graph is what the book's sys2dot.py (with its closing line) makes of --connections
book_dot = q(b[128]['text']) + '\nprint("}")\n'
for blocks, wiring, args in (((17, 18, 19, 20), 'wiring.sg', ''), ((99, 100, 101), 'cruise.sg', ' --param v0=25')):
    d = folder(*blocks, extra=[('sys2dot.py', book_dot)])
    rc1, o1, e1 = sh(d, f'python3 signet.py {wiring}{args} --connections | python3 sys2dot.py', env=UTF8)
    rc2, o2, e2 = sh(d, f'python3 signet.py {wiring}{args} --graph')
    check(f'0.1.7.5 --graph on {wiring} matches sys2dot.py', rc1 == 0 and rc2 == 0 and o1 == o2 and o2.startswith('digraph'), o2 + e1 + e2)
    if shutil.which('dot'):
        rc, o, e = sh(d, f'python3 signet.py {wiring}{args} --graph | dot -Tsvg -o g.svg')
        check(f'0.1.7.5 --graph on {wiring} | dot', rc == 0 and os.path.getsize(d + '/g.svg') > 500, e)
d = folder(extra=[('m.py', '# signet: in text::t\n'), ('w.sg', 'connect(\'say "hi"\', m.t)\nrun(m)\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg --graph' + (' | dot -Tsvg -o q.svg' if shutil.which('dot') else ''))
check('0.1.7.5 --graph escapes a quote in a constant', rc == 0, o + e)

# ======== 26.b.0.1.7.7 additions: not in the book ========
# The REPL: signet with no file reads entries from stdin; a bare expression prints its value (0.1.7.9)
mul = q(b[85]['text']) + '\n'
d = folder(extra=[('multiply.py', mul)])
sess = ('let v = [1, 2, 3]\nsum(v) * 2\nfunction f(x)\n  return x + 1\nend function\nf(4)\n'
        'connect(12.0, multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\nmultiply.watts!\necho(f(4))\n')
rc, o, e = sh(d, 'python3 signet.py', stdin=sess)
check('0.1.7.9 REPL prints bare expressions\' values, echo() as in files; keeps names, functions and connections',
      rc == 0 and lines(o) == ['12', '5', '6.0', 'line 11: f(4) = 5'] and not e, o + e)
rc, o, e = sh(d, 'python3 signet.py', stdin='let a = 1\nnosuch + 1\nlet b = 1 / 0\na + 1\n:vars\n:clear\na\n')
check('0.1.7.7 REPL goes on past errors, :vars, :clear, exit 1',
      rc == 1 and 'line 2: unknown name nosuch' in e and 'line 3: division by zero' in e and '2' in lines(o)
      and 'a: int = 1' in o and 'b:' not in o and 'line 1: unknown name a' in e, o + e)
rc, o, e = sh(d, 'python3 signet.py', stdin='for k = 0:1\n  echo(k)\nnext\n\nif 1 == 1 then\n')
check('0.1.7.7 REPL: a blank line or the end shows what an open block lacks',
      rc == 1 and 'line 3: expected the loop variable' in e and 'line 4: if without end if' in e, o + e)
for book, blocks in ((5, (3, 4, 5)), (20, (17, 18, 19, 20))):   # the book's code typed in prints what the file prints
    d = folder(*blocks)
    lab = b[book]['label']
    rc1, o1, e1 = sh(d, f'python3 signet.py {lab} --param volts=12 --param amps=0.3')
    rc2, o2, e2 = sh(d, 'python3 signet.py --param volts=12 --param amps=0.3', stdin=open(d + '/' + lab).read())
    check(f'0.1.7.7 REPL runs {lab} as the file does', rc1 == rc2 == 0 and lines(o1) == lines(o2), o1 + e1 + o2 + e2)

# ======== 26.b.0.1.7.9 additions: not in the book ========
# The banner: logotype from 80 columns, one line in a narrower terminal, none with -q (a terminal is needed: not on Windows)
if os.name != 'nt':
    import pty, select, struct, fcntl, termios, time
    def tty_repl(cols, *args):
        cmd = ([BIN] if BIN else [sys.executable, SIG]) + list(args)
        pid, fd = pty.fork()
        if pid == 0:
            os.environ.update({'TERM': 'xterm-256color', 'COLORTERM': 'truecolor'})
            for k in ('NO_COLOR', 'COLUMNS', 'LINES'): os.environ.pop(k, None)
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', 40, cols, 0, 0))   # before exec: the REPL reads it at once
            os.execvp(cmd[0], cmd)
        out, sent, end = b'', False, time.time() + 20
        while time.time() < end:
            r, _, _ = select.select([fd], [], [], 0.2)
            if r:
                try: out += os.read(fd, 4096)
                except OSError: break
            if not sent and b'signet>' in out:
                os.write(fd, b'1 + 1\r\x04'); sent = True
        os.waitpid(pid, 0)
        return out.decode(errors='replace').replace('\x01', '').replace('\x02', '')   # readline's markers: libedit may pass them on
    # libedit (macOS Pythons) gets a plain prompt; asked in a child, as GNU readline sets COLUMNS and LINES where it loads
    LIBEDIT = subprocess.run([sys.executable, '-c', "import readline; print(getattr(readline, 'backend', '') == 'editline' or 'libedit' in (readline.__doc__ or ''))"],
                             capture_output=True, text=True).stdout.strip() == 'True'
    o = tty_repl(80)
    for part, ok in (('amber logotype', '\x1b[38;2;255;176;0m   _____' in o),
                     ('documentation link', '     signet-lang.org/documentation' in o),
                     ('version and date', f'Version {ver} (' in o),
                     ('amber prompt', '\x1b[1m\x1b[38;2;255;176;0msignet>' in o or LIBEDIT and '\r\nsignet> ' in o),
                     ('1 + 1 -> 2', '\r\n2\r\n' in o)):
        check(f'0.1.7.9 banner: {part}', ok, repr(o)[-600:] if part in ('amber prompt', '1 + 1 -> 2') else repr(o))   # check keeps 600 chars
    o = tty_repl(70)
    check('0.1.7.9 banner: one line in a narrow terminal', f'Signet {ver} (' in o and '_____' not in o, o)
    o = tty_repl(120, '-q')
    check('0.1.7.9 -q: no banner', 'Documentation' not in o and f'Signet {ver}' not in o and 'signet>' in o, o)

# ======== 26.b.0.1.8 additions: not in the book ========
# Run-time type checks: each input against its port, by declared type, else by value (a num that is real fits float)
TM = ('# signet: in float::x, in vector::int::v, in series::time::s, in hypercomplex::h = 0, in raw, out float::y\n'
      'from signet import signals\nsignals.y = signals.x\n')
TMK = ('# signet: out series::f, out series::t\nfrom signet import signals\n'
       'signals.f = signals.series([1.0], domain="frequency", start=0.0, step=1.0)\n'
       'signals.t = signals.series([1.0], domain="time", start=0.0, step=1.0)\n')
TW = ["run(mk)", "let num::a = 2.5", "let w = [1.5, 2]", "connect(a, m.x)", "connect([1, 2], m.v)", "connect(mk.t!, m.s)",
      "connect((1, 2, 3, 4), m.h)", "connect('anything', m.raw)", "run(m)", "echo(m.y!)"]
def typed_run(changes, *args):
    w = list(TW)
    for k, text in changes.items():
        w[k - 1] = text
    d = folder(extra=[('m.py', TM), ('mk.py', TMK), ('w.sg', '\n'.join(w) + '\n')])
    return sh(d, 'python3 signet.py w.sg ' + ' '.join(args))
rc, o, e = typed_run({}); check('0.1.8 inputs that fit their ports run (num 2.5 into float, int vector, time series, quaternion, untyped)', rc == 0 and 'line 10: m.y! = 2.5' in o, o + e)
for changes, args, msg in (({2: 'let num::a = 1 + 2i'}, (), 'line 9: m.x takes float, got complex (from line 2: a)'),
                           ({6: 'connect(mk.f!, m.s)'}, (), 'line 9: m.s takes series::time, got series::frequency::float (from mk.f!)'),
                           ({5: 'connect(w, m.v)'}, (), 'line 9: m.v takes vector::int, got vector::float'),
                           ({4: 'connect($x, m.x)'}, ('--param', 'x=abc'), 'line 9: m.x takes float, got text (from $x)')):
    rc, o, e = typed_run(changes, *args); check(f'0.1.8 stops before the run: {msg}', rc != 0 and msg in e and 'm.y!' not in o, o + e)

# --toolchains
rc, o, e = sh(folder(), 'python3 signet.py --toolchains')
langs = [l.split()[0] for l in o.splitlines() if l.strip()]
check('0.1.8 --toolchains lists the module languages; Python with its version (0.1.9.7: and Assembly)', rc == 0 and langs[:2] == ['Python', 'Julia'] and len(langs) == 11
      and re.match(r'Python +3\.\d+', o), o + e)

# ======== 26.b.0.1.8.3 additions: not in the book (the hooks Skeira uses) ========
# FolderHost's module table: a listed module runs from its argv, checked against the listed ports, stamped with its file
DRIVE = ('import os, sys, time, signet\n'
         'impl = os.path.join("impl", "m.py")\n'
         'host = signet.FolderHost({}, modules={"m": {"argv": [sys.executable, impl], "file": impl,\n'
         '                                            "ports": signet.read_ports(open(impl).read())}})\n'
         'code = open(sys.argv[1]).read()\n'
         'errs = signet.check_wiring(code, host.module_ports, os.path.isfile)\n'
         'if errs: sys.exit("\\n".join(errs))\n'
         'seq = signet.Sequence(code, None, host, now=time.monotonic())\n'
         'st = seq.step(time.monotonic())\n'
         'while st.state == "waiting":\n'
         '    time.sleep(0.05); st = seq.step(time.monotonic())\n'
         'print(st.state, st.reason)\n')
IMPL = '# signet: in float::x, out float::y\nfrom signet import signals\nsignals.y = signals.x * 2\n'
d = folder(extra=[('drive.py', DRIVE), ('ok.sg', 'connect(2.5, m.x)\nrun(m)\necho(m.y!)\n'),
                  ('port.sg', 'connect(2.5, m.nope)\nrun(m)\n'), ('type.sg', "let a = 'x'\nconnect(a, m.x)\nrun(m)\n")])
os.mkdir(d + '/impl'); open(d + '/impl/m.py', 'w').write(IMPL)
rc, o, e = sh(d, f'"{sys.executable}" drive.py ok.sg')
check('0.1.8.3 FolderHost modules: a listed module runs from its argv (not in the folder)', rc == 0 and 'm.y! = 5.0' in o and o.strip().endswith('finished'), o + e)
rc, o, e = sh(d, 'python3 signet.py --lineage m.y!')
check('0.1.8.3 FolderHost modules: the run is stamped with the listed file', rc == 0 and 'stamp ok' in o and 'm.py' in o, o + e)
rc, o, e = sh(d, f'"{sys.executable}" drive.py port.sg')
check('0.1.8.3 FolderHost modules: wiring is checked against the listed ports', rc != 0 and 'm has no input nope' in o + e, o + e)
rc, o, e = sh(d, f'"{sys.executable}" drive.py type.sg')
check('0.1.8.3 FolderHost modules: inputs are type-checked against the listed ports', 'm.x takes float, got text' in o + e, o + e)

# build_module(portable=True): the compiler's runtime linked in (Linux)
if sys.platform.startswith('linux') and shutil.which('ldd'):
    for lab, idx, lib in (('multiply.cpp', 92, 'libstdc++'), ('multiply.f90', 96, 'libgfortran')):
        if not shutil.which('g++' if lab.endswith('cpp') else 'gfortran'):
            continue
        d = folder(idx)
        rc, o, e = sh(d, f'"{sys.executable}" -c "import signet; print(signet.build_module(\'{lab}\', portable=True)[0])"')
        exe = o.strip().splitlines()[-1] if o.strip() else ''
        dyn = subprocess.run(['ldd', exe], capture_output=True, text=True).stdout if exe else ''
        check(f'0.1.8.3 build_module portable: {lab} without {lib} or libgcc_s', rc == 0 and '.portable-' in exe and lib not in dyn and 'libgcc_s' not in dyn, o + e + dyn)

# The Julia helper as a package (julia/Signet), for PackageCompiler
d = folder()
rc, o, e = sh(d, 'python3 signet.py --export-helpers include')
proj = os.path.join(d, 'include', 'julia', 'Signet')
same = rc == 0 and open(os.path.join(proj, 'src', 'Signet.jl')).read() == open(os.path.join(d, 'include', 'Signet.jl')).read()
check('0.1.8.3 --export-helpers writes julia/Signet (Project.toml, src/Signet.jl as Signet.jl)', same and 'name = "Signet"' in open(os.path.join(proj, 'Project.toml')).read(), o + e)
if shutil.which('julia'):
    rc, o, e = sh(d, 'julia -e "using Pkg; Pkg.activate(mktempdir(); io=devnull); Pkg.develop(path=ARGS[1]; io=devnull); using Signet; print(pathof(Signet))" '
                  + '"' + proj.replace('\\', '/') + '"', timeout=900)
    check('0.1.8.3 julia/Signet loads as a package (Pkg.develop; using Signet)', rc == 0 and 'Signet.jl' in o, o + e)
else:
    results.append(('0.1.8.3 julia/Signet loads as a package', None, 'julia not installed')); print('SKIP 0.1.8.3 julia/Signet loads as a package (julia not installed)')

# ======== 26.b.0.1.8.6 additions: not in the book (celerity and window, for Skeira) ========
TIME = ('import os, sys, json, signet\n'
        'ports = lambda m: signet.read_ports(open(m + ".py").read()) if os.path.exists(m + ".py") else None\n'
        'print(json.dumps(signet.timing(open(sys.argv[1]).read(), ports), sort_keys=True))\n')
FAST = '# signet: celerity 100, window 3, in vector::float::v, out float::y\nfrom signet import signals\nsignals.y = sum(signals.v)\n'
d = folder(extra=[('time.py', TIME), ('fast.py', FAST), ('slow.py', '# signet: in float::x, out float::y\nfrom signet import signals\nsignals.y = signals.x\n'),
                  ('t.sg', 'celerity(1000)\ncelerity(slow, 50)\nconnect([1.0, 2.0], fast.v)\nrun(fast)\nconnect(fast.y!, slow.x)\nrun(slow)\necho(slow.y!)\n'),
                  ('u.sg', 'connect([1.0], fast.v)\nrun(fast)\nrun(slow)\n'),
                  ('big.sg', 'connect([1.0, 2.0, 3.0, 4.0], fast.v)\nrun(fast)\n'),
                  ('name.sg', 'let celerity = 3\necho(celerity)\n')])
rc, o, e = sh(d, f'"{sys.executable}" time.py t.sg')
check('0.1.8.6 timing(): the System\'s celerity, a module\'s own, one set in the wiring (0.1.9: and its warp)',
      rc == 0 and json.loads(o) == {'modules': {'fast': 100.0, 'slow': 50.0}, 'system': 1000.0, 'warp': {'slow': 20.0}}, o + e)
rc, o, e = sh(d, f'"{sys.executable}" time.py u.sg')
check('0.1.8.6 timing(): without celerity(...), a module without one is untimed',
      rc == 0 and json.loads(o) == {'modules': {'fast': 100.0, 'slow': None}, 'system': None, 'warp': {}}, o + e)
rc, o, e = sh(d, 'python3 signet.py t.sg')
check('0.1.8.6 a System with celerity runs as before', rc == 0 and 'slow.y! = 3.0' in o, o + e)
rc, o, e = sh(d, f'"{sys.executable}" -c "import signet; print(signet.read_ports(open(\'fast.py\').read()))"')
check('0.1.8.6 read_ports: celerity and window keys', rc == 0 and "'celerity': 100.0" in o and "'window': 3" in o, o + e)
rc, o, e = sh(d, 'python3 signet.py big.sg')
check('0.1.8.6 window: an input longer than its window stops the run', rc != 0 and 'fast.v holds at most 3 samples, got 4' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py name.sg')
check('0.1.9.7 celerity is a reserved word (a name until 0.1.9.6)', rc != 0 and 'line 1: celerity is a reserved word: choose another name' in o + e, o + e)
for code, msg in (('celerity(0)', 'line 1: celerity takes a number above 0'),
                  ('celerity(10)\ncelerity(20)', 'line 2: the celerity is already set on line 1'),
                  ('if true then\ncelerity(10)\nend if', 'line 2: celerity can only be set at the top, not inside an if'),
                  ('celerity(g, 5)\nrun(fast)', "line 1: celerity(g, ...): g isn't connected or run here")):
    open(os.path.join(d, 'bad.sg'), 'w').write(code + '\n')
    rc, o, e = sh(d, 'python3 signet.py bad.sg --check')
    check(f'0.1.8.6 stops: {msg}', rc != 0 and msg in o + e, o + e)
for head, msg in (('celerity 0', 'celerity takes a number above 0'), ('window 1.5', 'window takes a whole number above 0'),
                  ('window 4, window 8', 'window is declared twice')):
    rc, o, e = sh(d, f'"{sys.executable}" -c "import signet; signet.read_ports(\'# signet: {head}, out float::y\')"')
    check(f'0.1.8.6 read_ports refuses: {msg}', rc != 0 and msg in e, o + e)

# ======== 26.b.0.1.9 additions: not in the book (signet.AST, for Skeira) ========
rc, o, e = sh(d, f'"{sys.executable}" -c "import signet; print(signet.API, signet.AST)"')
check('0.1.9 signet.AST is 1 (API stays 2)', rc == 0 and o.split() == ['2', '1'], o + e)

# ======== 26.b.0.1.9 additions: not in the book (melt, sync, and celerity taking effect) ========
SENSOR = ('# signet: celerity 100, out series::volts\nimport json\n'
          'json.dump({"value": {"domain": "time", "start": 0.0, "step": 0.01, "values": [1.0, 2.0, 3.0]}}, open("sensor.volts.sig", "w"))\n')
LOGGER = '# signet: celerity 50, in series::v, out float::step\nfrom signet import signals\nsignals.step = signals.v.step\n'
d = folder(extra=[('sensor.py', SENSOR), ('logger.py', LOGGER),
                  ('s.sg', 'run(sensor)\nsync(sensor.volts!)\nconnect(sensor.volts!, logger.v)\nrun(logger)\necho(logger.step!)\n'),
                  ('w.sg', 'run(sensor)\nconnect(sensor.volts!, logger.v)\nrun(logger)\necho(logger.step!)\n'),
                  ('o.sg', 'celerity(sensor, 50)\nrun(sensor)\nconnect(sensor.volts!, logger.v)\nrun(logger)\necho(logger.step!)\n'),
                  ('long.py', '# signet: out series::y\nimport json\njson.dump({"value": {"domain": "time", "start": 0.0, "step": 1.0, "values": [1.0] * 1500}}, open("long.y.sig", "w"))\n'),
                  ('m.sg', 'run(sensor)\nlet s = melt(sensor.volts!)\necho($sample(s), @sample(s), freeze(s))\n'),
                  ('big.sg', 'run(long)\nlet s = melt(long.y!)\necho(@sample(s), length(freeze(s)))\n')])
rc, o, e = sh(d, 'python3 signet.py s.sg')
check('0.1.9 sync warps the domain axis by the ratio of celerities', rc == 0 and 'logger.step! = 0.02' in o and 'warning' not in e, o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg')
check('0.1.9 different celerities without sync: a warning naming the line, values as written',
      rc == 0 and 'logger.step! = 0.01' in o and 'line 2: warning: sensor.volts! goes from sensor (100) to logger (50) without sync' in e, o + e)
rc, o, e = sh(d, 'python3 signet.py o.sg')
check('0.1.9 celerity(module, n) warps what the module writes', rc == 0 and 'logger.step! = 0.02' in o and 'warning' not in e
      and json.load(open(d + '/sensor.volts.sig'))['value']['step'] == 0.02, o + e)
rc, o, e = sh(d, 'python3 signet.py m.sg')
check('0.1.9 melt: a series as an ended stream, for sample and freeze',
      rc == 0 and '= 3.0, 0.02, {"domain": "time", "x": [0.0, 0.01, 0.02], "values": [1.0, 2.0, 3.0]}' in o.replace('0.010', '0.01'), o + e)
melted = [n for n in os.listdir(d) if n.startswith('melt.')]
rc2, o2, e2 = sh(d, f'"{sys.executable}" -c "import signet; v = signet.read_sig(\'{melted[0] if melted else "none"}\'); print(v[\'type\'], v[\'value\'][\'ended\'])"')
check('0.1.9 melt writes a stamped stream Signal', rc2 == 0 and o2.split() == ['stream::time::float', 'True'], o2 + e2)
rc, o, e = sh(d, 'python3 signet.py big.sg')
check('0.1.9 melt keeps the last 1,024 samples', rc == 0 and o.strip().endswith('= 1499.0, 1024'), o + e)
for code, msg in (('sync(sensor.volts!)\nrun(logger)', 'line 1: sync(sensor.volts!) must come just before a connect or route of sensor.volts!'),
                  ('sync(3)', "line 1: sync takes a module's Signal"),
                  ('let x = melt(1, 2)', 'line 1: melt takes one series, got 2')):
    open(os.path.join(d, 'bad.sg'), 'w').write(code + '\n')
    rc, o, e = sh(d, 'python3 signet.py bad.sg --check')
    check(f'0.1.9 stops: {msg}', rc != 0 and msg in o + e, o + e)
for code, msg in (('let x = melt(3)', 'line 1: melt needs a series, got int'),
                  ('run(long)\nsync(long.y!)\nconnect(long.y!, logger.v)', 'line 3: sync: long has no celerity')):
    open(os.path.join(d, 'bad.sg'), 'w').write(code + '\n')
    rc, o, e = sh(d, 'python3 signet.py bad.sg')
    check(f'0.1.9 stops: {msg}', rc != 0 and msg in o + e, o + e)

# ======== 26.b.0.1.9 additions, continued: not in the book (SIGNET_CELERITY, JSON.jl, and hooks for Skeira) ========
CEL = '# signet: out float::c\nimport signet\nfrom signet import signals\nsignals.c = signet.celerity() or -1.0\n'
d = folder(extra=[('a.py', CEL), ('own.py', CEL.replace('out float::c', 'celerity 25, out float::c')),
                  ('n.sg', 'run(a)\necho(a.c!)\n'),
                  ('y.sg', 'celerity(1000)\ncelerity(a, 50)\nrun(a)\nrun(own)\necho(a.c!, own.c!)\n'),
                  ('z.sg', 'celerity(1000)\nrun(own)\nrun(a)\necho(a.c!, own.c!)\n')])
rc, o, e = sh(d, 'python3 signet.py n.sg')
check('0.1.9 SIGNET_CELERITY: unset when nothing sets a celerity (signet.celerity() is None)', rc == 0 and 'a.c! = -1.0' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py y.sg')
check('0.1.9 SIGNET_CELERITY: celerity(module, n), else the module\'s own', rc == 0 and 'a.c!, own.c! = 50.0, 25.0' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py z.sg')
check('0.1.9 SIGNET_CELERITY: the System\'s for a module without one', rc == 0 and 'a.c!, own.c! = 1000.0, 25.0' in o, o + e)
if shutil.which('g++'):
    open(os.path.join(d, 'b.cpp'), 'w').write('// signet: out float::c\n#include <signet.hpp>\nint main() { signet::out("c", signet::celerity()); }\n')
    open(os.path.join(d, 'cx.sg'), 'w').write('celerity(40)\nrun(b)\necho(b.c!)\n')
    rc, o, e = sh(d, 'python3 signet.py cx.sg')
    check('0.1.9 signet::celerity() in C++', rc == 0 and 'b.c! = 40' in o, o + e)
d = folder(extra=[('sensor.py', SENSOR), ('logger.py', LOGGER),
                  ('s.sg', 'run(sensor)\nsync(sensor.volts!)\nconnect(sensor.volts!, logger.v)\nrun(logger)\n'),
                  ('w.sg', 'run(sensor)\nconnect(sensor.volts!, logger.v)\nrun(logger)\n')])
rc, o, e = sh(d, 'python3 signet.py s.sg --connections')
rows = json.loads(o) if rc == 0 else []
check('0.1.9 connections(): "sync" is true for a synced connect', rows and rows[0]['sync'] is True, o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg --connections')
rows = json.loads(o) if rc == 0 else []
check('0.1.9 connections(): "sync" is false otherwise', rows and rows[0]['sync'] is False, o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg --check')
check('0.1.9 --check gives the celerity warning on stderr and is still ok',
      rc == 0 and o.strip() == 'w.sg: ok' and 'line 2: warning: sensor.volts! goes from sensor (100) to logger (50) without sync' in e, o + e)
rc, o, e = sh(d, 'python3 signet.py s.sg --check')
check('0.1.9 --check: no warning with sync', rc == 0 and o.strip() == 's.sg: ok' and 'warning' not in e, o + e)
rc, o, e = sh(d, 'python3 signet.py --export-helpers include')
check('0.1.9 julia/Signet depends on JSON (JSON.jl)', rc == 0 and 'JSON = "682c06a0-de6a-54ab-a142-c8b1cf79cde6"'
      in open(os.path.join(d, 'include', 'julia', 'Signet', 'Project.toml')).read(), o + e)
if shutil.which('julia'):
    d = folder(86, extra=[('w.sg', 'celerity(30)\nconnect(12.0, multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\necho(multiply.watts!)\n'),
                          ('c.jl', '# signet: out float::c\nusing Signet: signals\nimport Signet\nsignals.c = Signet.celerity()\n'),
                          ('cj.sg', 'celerity(30)\nrun(c)\necho(c.c!)\n')])
    for lib in ('JSON', 'JSON3'):
        rc, o, e = sh(d, 'python3 signet.py w.sg', env={**os.environ, 'SIGNET_JULIA_JSON': lib})
        check(f'0.1.9 Julia helper with {lib}: multiply.jl -> 6.0', rc == 0 and 'multiply.watts! = 6' in o, o + e)
    rc, o, e = sh(d, 'python3 signet.py cj.sg')
    check('0.1.9 Signet.celerity() in Julia', rc == 0 and 'c.c! = 30' in o, o + e)
else:
    results.append(('0.1.9 Julia helper with JSON and JSON3', None, 'julia not installed')); print('SKIP 0.1.9 Julia helper with JSON and JSON3 (julia not installed)')

# ======== 26.b.0.1.9.4 additions: not in the book's first edition (tessar) ========
TSRC = ('# signet: out a, out b, out c, out d\nfrom signet import signals\n'
        'signals.a = signals.series([0.0, 1.0, 3.0, 2.0], domain="distance", x=[10, 20, 30, 40])\n'
        'signals.b = signals.series([1.0, 2.0, None], domain="azimuth", x=[-10, 0, 10])\n'
        'signals.c = signals.series([1.0, 1.0], domain="altitude", x=[-2, 2])\n'
        'signals.d = signals.series([0.5, 4.0], domain="doppler", x=[-5, 5])\n')
TCELLS = '[[[[2.0 if (i, j, k, l) == (1, 2, 0, 1) else None for l in range(5)] for k in range(2)] for j in range(4)] for i in range(3)]'
TAXES = ('[("distance", [10, 20, 30], "m"), ("azimuth", [-3, -1, 1, 3], "deg"), ("altitude", [-1, 1], "deg"), '
         '("doppler", [-20, -10, 0, 10, 20], "m/s")]')
TPERC = f'# signet: celerity 100, out tessar::float::t\nfrom signet import signals\nsignals.t = signals.tessar({TCELLS}, {TAXES})\n'
TUSE = ('# signet: celerity 50, in tessar::float::t, out float::d0, out text::names\nfrom signet import signals, Tessar\n'
        't = signals.t\nassert isinstance(t, Tessar) and t.shape == (3, 4, 2, 5)\n'
        'signals.d0 = t.coords("distance")[0]\nsignals.names = ",".join(t.names)\n')
d = folder(extra=[('src.py', TSRC), ('perc.py', TPERC), ('use.py', TUSE),
                  ('small.py', TUSE.replace('celerity 50, in', 'window 2, in')),
                  ('f.sg', 'run(src)\nlet t = series2tess(src.a!, src.b!, src.c!, src.d!)\n'
                           'echo(peak(t, "distance"), peak(t, "doppler"), peak(t, 1))\n'
                           'echo(support(t, "distance"), support(t, "azimuth"))\necho(tess2series(t, "distance"))\n'
                           'echo(tess2series(t, "azimuth", [30, 2, 5]))\n'),
                  ('v.sg', 'run(src)\nlet t = series2tess(src.a!, src.b!, src.c!, src.d!)\n'
                           'let vector::vector::vector::vector::float:: v = t\nlet tessar::float:: u = v\n'
                           'echo(peak(u, "axis0"), peak(v, 0))\n'),
                  ('x.sg', 'run(src)\necho(peak(series2tess(src.a!, src.b!, src.c!, src.d!), "speed"))\n'),
                  ('dup.sg', 'run(src)\necho(peak(series2tess(src.a!, src.b!, src.c!, src.c!), 0))\n'),
                  ('p.sg', 'run(perc)\nlet t = perc.t!\necho(peak(t, "distance"), support(t, "doppler"))\n'
                           'connect(t, use.t)\nrun(use)\necho(use.d0!, use.names!)\n'),
                  ('s.sg', 'run(perc)\nsync(perc.t!)\nconnect(perc.t!, use.t)\nrun(use)\necho(use.d0!)\n'),
                  ('n.sg', 'run(perc)\nconnect(perc.t!, small.t)\nrun(small)\n')])
rc, o, e = sh(d, 'python3 signet.py f.sg')
check('0.1.9.4 series2tess, peak, support, tess2series (profile and line)', rc == 0
      and '= 30.0, 5.0, 0.0' in o and '= [5.0, 45.0], [-15.0, 5.0]' in o
      and '{"domain": "distance", "x": [10.0, 20.0, 30.0, 40.0], "values": [0.0, 8.0, 24.0, 16.0]}' in o
      and '{"domain": "azimuth", "x": [-10.0, 0.0, 10.0], "values": [12.0, 24.0, null]}' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py v.sg')
check('0.1.9.4 a tessar is a 4-D vector, and a 4-D vector a tessar (axes axis0 to axis3)', rc == 0 and '= 2.0, 2.0' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py x.sg')
check('0.1.9.4 peak: an unknown axis names the axes', 'no axis "speed"; this tessar has distance, azimuth, altitude, doppler' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py dup.sg')
check('0.1.9.4 series2tess needs four different domains', 'series2tess needs four different domains' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py p.sg')
check('0.1.9.4 Tessar in Python: written, read by Signet, connected to a module', rc == 0 and '= 20.0, [-15.0, -5.0]' in o
      and 'use.d0!, use.names! = 10.0, "distance,azimuth,altitude,doppler"' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py s.sg')
check('0.1.9.4 sync warps a tessar\'s domain axis (its first)', rc == 0 and 'use.d0! = 20.0' in o and 'warning' not in e, o + e)
rc, o, e = sh(d, 'python3 signet.py n.sg')
check('0.1.9.4 window counts a tessar\'s domain axis', rc != 0 and 'small.t holds at most 2 samples, got 3' in o + e, o + e)
for code, msg in (('echo(peak([1, 2], 0))', 'peak: this vector has one axis, index'),   # a vector has peak from 0.1.9.9
                  ('echo(tess2series(1))', 'line 1: tess2series takes 2 or 3 values, got 1'),
                  ('echo(series2tess(1, 2, 3))', 'line 1: series2tess takes 4 values, got 3'),
                  ('echo(series2tess(1, 2, 3, 4))', 'series2tess takes four float or complex series, got int')):
    rc, o, e = run_sg(code + '\n')
    check(f'0.1.9.4 error: {msg}', msg in o + e, o + e)
TPE = ('# signet: out tessar::float::t, out tessar::float::e\nfrom signet import signals\n'
       'cells = [[[[2.0 if (i, j, k, l) in ((1, 2, 0, 1), (2, 3, 0, 1)) else None for l in range(5)] for k in range(2)] for j in range(4)] for i in range(3)]\n'
       f'signals.t = signals.tessar(cells, {TAXES})\nsignals.e = signals.tessar([[[[None] * 5] * 2] * 4] * 3, {TAXES})\n')
d = folder(extra=[('pe.py', TPE),
                  ('b.sg', 'run(pe)\nlet b = support(pe.t!)\necho(size(b), b[0, 0], b[0, 1], b[1, 0], b[1, 1], b[3, 0], b[3, 1])\n'
                           'let vector::vector::vector::vector::float:: v = pe.t!\necho(size(v), v[1, 2, 0, 1], v[2, 3, 0, 1], v[0, 0, 0, 0])\n'),
                  ('g.sg', 'run(pe)\nlet s = signature(pe.t!)\necho(size(vector::vector::vector::vector::float:: s), support(s, "distance"), peak(s, "doppler"))\n'
                           'echo(tess2series(s, "distance"))\n'),
                  ('e.sg', 'run(pe)\nlet e = pe.e!\necho(signature(e), support(e, 0), peak(e, 0))\n')])
rc, o, e = sh(d, 'python3 signet.py b.sg')
check('0.1.9.4 support(t): a 4 x 2 matrix, row k axis k\'s [lo, hi] to the cell edges', rc == 0 and '= [4, 2], 15.0, 35.0, 0.0, 4.0, -15.0, -5.0' in o, o + e)
check('0.1.9.4 a tessar as a 4-D vector: cell (i, j, k, l) is v[i, j, k, l]', rc == 0 and '= [3, 4, 2, 5], 2.0, 2.0, null' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py g.sg')
check('0.1.9.4 signature(t): the occupied cells cropped to their bounding hypercuboid, coordinates kept', rc == 0
      and '= [2, 2, 1, 1], [15.0, 35.0], -10.0' in o and '{"domain": "distance", "x": [20.0, 30.0], "values": [2.0, 2.0]}' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py e.sg')
check('0.1.9.4 an empty tessar: signature, support and peak are null', rc == 0 and '= null, [null, null], null' in o, o + e)
for code, msg in (('echo(support(1, 2, 3))', 'line 1: support takes 1 or 2 values, got 3'),
                  ('echo(signature(1))', 'signature takes a matrix, tensor or tessar, or a 2-D to 4-D vector, got int')):
    rc, o, e = run_sg(code + '\n')
    check(f'0.1.9.4 error: {msg}', msg in o + e, o + e)
# ======== 26.b.0.1.9.5 additions: not in the book's first edition (tessar regions) ========
TREG = ('# signet: out tessar::float::t\nfrom signet import signals\n'
        'cells = [[[[2.0 if (i, j, k, l) in ((1, 2, 0, 1), (2, 3, 0, 1)) else None for l in range(5)] for k in range(2)] for j in range(4)] for i in range(3)]\n'
        f'signals.t = signals.tessar(cells, {TAXES}, {{"T12345": [(1, 2, 0, 1)], "T777": [(2, 3, 0, 1)]}})\n')
TREAD = ('# signet: in tessar::float::t, out text::ids\nfrom signet import signals\nt = signals.t\n'
         'signals.ids = ",".join(f"{k}:{v[0]}" for k, v in t.regions.items())\n')
TBAD = ('# signet: out t\nimport json\nax = [{"name": n, "coords": [0.0]} for n in ("distance", "azimuth", "altitude", "doppler")]\n'
        'json.dump({"value": {"axes": ax, "values": [[[[None]]]], "regions": [{"id": "T1", "cells": [[0, 0, 0, 0]]}]}}, open("bad.t.sig", "w"))\n')
d = folder(extra=[('reg.py', TREG), ('rd.py', TREAD), ('bad.py', TBAD),
                  ('r.sg', 'run(reg)\nlet t = reg.t!\necho(regions(t))\n'
                           'echo(support(region(t, "T12345"), "distance"), support(region(t, "T777"), "distance"))\n'
                           'let s = signature(t)\necho(regions(s), support(region(s, "T777"), "distance"))\n'
                           'connect(t, rd.t)\nrun(rd)\necho(rd.ids!)\n'),
                  ('u.sg', 'run(reg)\necho(region(reg.t!, "T9"))\n'),
                  ('b.sg', 'run(bad)\necho(regions(bad.t!))\n')])
rc, o, e = sh(d, 'python3 signet.py r.sg')
check('0.1.9.5 regions: IDs, one region at a time, kept by signature, read in Python', rc == 0 and '= ["T12345", "T777"]' in o
      and '= [15.0, 25.0], [25.0, 35.0]' in o and '= ["T12345", "T777"], [25.0, 35.0]' in o
      and 'rd.ids! = "T12345:(1, 2, 0, 1),T777:(2, 3, 0, 1)"' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py u.sg')
check('0.1.9.5 region: an unknown ID names the regions', 'region: no region "T9"; this tessar has T12345, T777' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py b.sg')
check('0.1.9.5 a region on an empty cell: not a tessar', rc != 0 and 'regions takes a matrix, tensor or tessar, or a 2-D to 4-D vector' in o + e, o + e)

# ======== 26.b.0.1.9.6 additions: not in the book's first edition (signet::Tessar in C++) ========
TCPP = ('// signet: in tessar::float::t, out text::report\n#include <signet.hpp>\n#include <cstdio>\n'
        'int main() {\n    const auto t = signet::in<signet::Tessar>("t");\n    const auto r = t.region("T777");\n    char b[300];\n'
        '    std::snprintf(b, sizeof b, "%s %s|%g %g|%g %g|%g %g|%g|%g %g", t.regions().at(0).c_str(), t.regions().at(1).c_str(),\n'
        '                  t.support("distance")[0], t.support("distance")[1], t.support("azimuth")[0], t.support("azimuth")[1],\n'
        '                  r.support("distance")[0], r.support("distance")[1], t.peak("doppler"), t.at(1, 2, 0, 1), t.at(0, 0, 0, 0));\n'
        '    signet::out("report", std::string(b));\n}\n')
if shutil.which('g++'):
    d = folder(extra=[('reg.py', TREG), ('tcpp.cpp', TCPP),
                      ('c.sg', 'run(reg)\nconnect(reg.t!, tcpp.t)\nrun(tcpp)\necho(tcpp.report!)\n'
                               'echo(support(reg.t!, "azimuth"), support(region(reg.t!, "T777"), "distance"), peak(reg.t!, "doppler"))\n')])
    rc, o, e = sh(d, 'python3 signet.py c.sg', timeout=300)
    check('0.1.9.6 signet::Tessar in C++ (C++23): regions, support, region, peak and at agree with Signet', rc == 0
          and 'tcpp.report! = "T12345 T777|15 35|0 4|25 35|-10|2 nan"' in o and '= [0.0, 4.0], [25.0, 35.0], -10.0' in o, o + e)
    BW = ('# signet: out float::done\nfrom signet import signals\n' + TREG.split('\n', 2)[2].replace('signals.t = ', 'signals.bridge("t.live", ')
          .rstrip('\n') + ')\nsignals.done = 1.0\n')
    BR = ('// signet: in float::go, out text::report\n#include <signet.hpp>\n#include <cstdio>\nint main() {\n    signet::Tessar t;\n'
          '    bool ok = signet::bridge("t.live", t), no = signet::bridge("none.live", t);\n    char b[200];\n'
          '    std::snprintf(b, sizeof b, "%d %d %s|%g %g", ok, no, t.regions().at(1).c_str(), t.support("distance")[0], t.support("distance")[1]);\n'
          '    signet::out("report", std::string(b));\n}\n')
    d = folder(extra=[('bw.py', BW), ('br.cpp', BR), ('b.sg', 'run(bw)\nconnect(bw.done!, br.go)\nrun(br)\necho(br.report!)\n')])
    rc, o, e = sh(d, 'python3 signet.py b.sg', timeout=300)
    check('0.1.9.6 bridge: a tessar rewritten by one module, read by another in C++', rc == 0 and 'br.report! = "1 0 T777|15 35"' in o, o + e)
else:
    results.append(('0.1.9.6 signet::Tessar in C++', None, 'g++ not installed')); print('SKIP 0.1.9.6 signet::Tessar in C++ (g++ not installed)')
# The D4 lattice: a tessar whose occupied cells all have one index-sum parity (a checkerboard), for hyperdiamond
D4CELLS = '[[[[float(i + j + k + l) if (i + j + k + l) % 2 == 0 and i >= 1 else None for l in range(4)] for k in range(2)] for j in range(3)] for i in range(3)]'
D4AXES = '[("distance", [10, 20, 30], "m"), ("azimuth", [-1, 0, 1], "deg"), ("altitude", [-1, 1], "deg"), ("doppler", [-2, -1, 1, 2], "m/s")]'
D4W = (f'# signet: celerity 100, out tessar::float::t\nfrom signet import signals\n'
       f'signals.t = signals.tessar({D4CELLS}, {D4AXES}, {{"T1": [(1, 1, 0, 0), (2, 0, 0, 0)]}}, lattice={{"type": "D4", "parity": 0}})\n')
D4R = ('# signet: celerity 50, in tessar::float::t, out text::lat\nfrom signet import signals\nt = signals.t\n'
       'signals.lat = f"{t.lattice[\'type\']} {t.lattice[\'parity\']} {t.shape} {t.coords(0)[0]} {sorted(t.regions[\'T1\'])}"\n')
D4BAD = ('# signet: out t\nimport json\nax = [{"name": n, "coords": [0.0, 1.0]} for n in ("distance", "azimuth", "altitude", "doppler")]\n'
         'v = [[[[None, None], [None, None]], [[None, None], [None, None]]], [[[1.0, None], [None, None]], [[None, None], [None, None]]]]\n'
         'json.dump({"value": {"axes": ax, "values": v, "lattice": {"type": "D4", "parity": 0}}}, open("bad.t.sig", "w"))\n')
D4PY = ('# signet: out float::ok\nfrom signet import signals\nv = [[[[1.0 if i == 1 else None for l in range(1)] for k in range(1)] for j in range(1)] for i in range(2)]\n'
        'ax = [("a", [0, 1]), ("b", [0]), ("c", [0]), ("d", [0])]\n'
        'try:\n    signals.tessar(v, ax, lattice={"type": "D4", "parity": 0})\nexcept ValueError as e:\n    print(e)\nsignals.ok = 1.0\n')
d = folder(extra=[('dw.py', D4W), ('dr.py', D4R), ('bad.py', D4BAD), ('dpy.py', D4PY),
                  ('a.sg', 'run(dw)\nlet t = dw.t!\necho(regions(t), support(t, "distance"), peak(t, "doppler"))\n'
                           'connect(t, dr.t)\nrun(dr)\necho(dr.lat!)\n'
                           'connect(signature(t), dr.t)\nrun(dr)\necho(dr.lat!)\n'
                           'connect(region(t, "T1"), dr.t)\nrun(dr)\necho(dr.lat!)\n'
                           'sync(dw.t!)\nconnect(dw.t!, dr.t)\nrun(dr)\necho(dr.lat!)\n'),
                  ('b.sg', 'run(bad)\necho(regions(bad.t!))\n'),
                  ('p.sg', 'run(dpy)\n')])
rc, o, e = sh(d, 'python3 signet.py a.sg')
check('0.1.9.6 a D4 tessar through connect, signature (an odd crop flips the parity), region, peak, support and sync', rc == 0
      and '= ["T1"], [15.0, 35.0], 2.0' in o and "dr.lat! = \"D4 0 (3, 3, 2, 4) 10.0 [(1, 1, 0, 0), (2, 0, 0, 0)]\"" in o
      and "dr.lat! = \"D4 1 (2, 3, 2, 4) 20.0 [(0, 1, 0, 0), (1, 0, 0, 0)]\"" in o
      and "dr.lat! = \"D4 0 (3, 3, 2, 4) 20.0 [(1, 1, 0, 0), (2, 0, 0, 0)]\"" in o, o + e)
rc, o, e = sh(d, 'python3 signet.py b.sg')
check('0.1.9.6 a D4 tessar with an occupied cell of the wrong parity is refused, naming it',
      rc != 0 and 'line 2: bad.t! is D4 (parity 0) but cell [1, 0, 0, 0] is occupied' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py p.sg')
check('0.1.9.6 the Python helper refuses a D4 tessar of the wrong parity', rc == 0
      and 'this tessar is D4 (parity 0) but cell [1, 0, 0, 0] is occupied' in o + e, o + e)
if shutil.which('g++'):
    D4CPP = ('// signet: in tessar::float::t, in tessar::complex::z, out text::report, out tessar::float::back, out tessar::complex::zback\n'
             '#include <signet.hpp>\n#include <cstdio>\nint main() {\n    auto t = signet::in<signet::Tessar>("t");\n'
             '    auto z = signet::in<signet::Tessar>("z");\n    auto e = t.extents();\n    char b[200];\n'
             '    std::snprintf(b, sizeof b, "%s %d|%s %s|%zu %zu %zu %zu|%g|%d %g %g|%g", t.lattice.type.c_str(), t.lattice.parity,\n'
             '                  t.units[0].c_str(), t.units[3].c_str(), e[0], e[1], e[2], e[3], t.data()[((1 * 3 + 1) * 2 + 0) * 4 + 0],\n'
             '                  z.is_complex(), z.cat(0, 0, 0, 0).real(), z.cat(0, 0, 0, 0).imag(), z.cat(1, 0, 0, 0).imag());\n'
             '    signet::out("report", std::string(b));\n    signet::out("back", t);\n    signet::out("zback", z);\n}\n')
    ZW = ('# signet: out tessar::complex::z\nfrom signet import signals\n'
          'signals.z = signals.tessar([[[[1 + 2j]]], [[[None]]]], [("a", [0, 1]), ("b", [0]), ("c", [0]), ("d", [0])])\n')
    d = folder(extra=[('dw.py', D4W), ('dr.py', D4R), ('zw.py', ZW), ('d4.cpp', D4CPP),
                      ('c.sg', 'run(dw)\nrun(zw)\nconnect(dw.t!, d4.t)\nconnect(zw.z!, d4.z)\nrun(d4)\necho(d4.report!)\n'
                               'connect(d4.back!, dr.t)\nrun(dr)\necho(dr.lat!)\necho(support(d4.zback!, "a"))\n')])
    rc, o, e = sh(d, 'python3 signet.py c.sg', timeout=300)
    check('0.1.9.6 signet::Tessar: lattice, units, extents, data() and complex cells in; out() writes a tessar back', rc == 0
          and 'd4.report! = "D4 0|m m/s|3 3 2 4|2|1 1 2|nan"' in o and "dr.lat! = \"D4 0 (3, 3, 2, 4) 10.0 [(1, 1, 0, 0), (2, 0, 0, 0)]\"" in o
          and '= [-0.5, 0.5]' in o, o + e)
else:
    results.append(('0.1.9.6 signet::Tessar lattice', None, 'g++ not installed')); print('SKIP 0.1.9.6 signet::Tessar lattice (g++ not installed)')
if shutil.which('julia'):
    d = folder(extra=[('jd.jl', '# signet: out tessar::float::t\nusing Signet: signals, tessar\nA = fill(NaN, 2, 1, 1, 2); A[1, 1, 1, 1] = 3.0\n'
                                'signals.t = tessar(A, [("a", [0, 1]), ("b", [0]), ("c", [0]), ("d", [0, 1])]; lattice=Dict("type" => "D4", "parity" => 0))\n'),
                      ('jr.jl', '# signet: in tessar::float::t, out text::lat\nusing Signet: signals\nt = signals.t\n'
                                'signals.lat = string(t.lattice["type"], " ", t.lattice["parity"])\n'),
                      ('jb.jl', '# signet: out float::ok\nusing Signet: signals, tessar\nA = fill(NaN, 2, 1, 1, 1); A[2, 1, 1, 1] = 1.0\n'
                                'try\n    tessar(A, [("a", [0, 1]), ("b", [0]), ("c", [0]), ("d", [0])]; lattice=Dict("type" => "D4", "parity" => 0))\n'
                                'catch e\n    println(sprint(showerror, e))\nend\nsignals.ok = 1.0\n'),
                      ('j.sg', 'run(jd)\nconnect(jd.t!, jr.t)\nrun(jr)\necho(jr.lat!)\nrun(jb)\n')])
    rc, o, e = sh(d, 'python3 signet.py j.sg')
    check('0.1.9.6 a D4 tessar in Julia: written, read back, and the wrong parity refused', rc == 0 and 'jr.lat! = "D4 0"' in o
          and 'this tessar is D4 (parity 0) but cell [1, 0, 0, 0] is occupied' in o + e, o + e)
else:
    results.append(('0.1.9.6 a D4 tessar in Julia', None, 'julia not installed')); print('SKIP 0.1.9.6 a D4 tessar in Julia (julia not installed)')
if shutil.which('julia'):
    d = folder(extra=[('jt.jl', '# signet: out tessar::float::t\nusing Signet: signals, tessar\nA = fill(NaN, 2, 1, 1, 1); A[2, 1, 1, 1] = 3.0\n'
                                'signals.t = tessar(A, [("distance", [1, 2]), ("azimuth", [0]), ("altitude", [0]), ("doppler", [-5])]; regions=["T1" => [(2, 1, 1, 1)]])\n'),
                      ('jr.jl', '# signet: in tessar::float::t, out float::n\nusing Signet: signals\nt = signals.t\n'
                                'signals.n = Float64(count(!isnan, t.values)) + t.axes[1]["coords"][2] + t.regions[1].second[1][1]\n'),
                      ('j.sg', 'run(jt)\necho(peak(jt.t!, "distance"), regions(jt.t!))\nconnect(jt.t!, jr.t)\nrun(jr)\necho(jr.n!)\n')])
    rc, o, e = sh(d, 'python3 signet.py j.sg')
    check('0.1.9.5 Tessar and its regions in Julia: written, read by Signet, read back', rc == 0 and '= 2.0, ["T1"]' in o and 'jr.n! = 5.0' in o, o + e)
else:
    results.append(('0.1.9.5 Tessar and its regions in Julia', None, 'julia not installed')); print('SKIP 0.1.9.5 Tessar and its regions in Julia (julia not installed)')

# ======== 26.b.0.1.9.7 additions: not in the book's first edition ========
# Cleanup, part 1: newly reserved words, end with its block word, case endings deprecated (removed in 0.1.9.9)
for code, msg in (('let sync = 3', 'line 1: sync is a reserved word: choose another name'),
                  ('let status = 3', 'line 1: status is a reserved word: choose another name'),
                  ('if true then\necho(1)\nend', 'line 3: end needs its block word: end if'),
                  ('function f(x)\nreturn x\nend\necho(f(2))', 'line 3: end needs its block word: end function'),
                  ('for k = 0:1\necho(k)\nend', 'line 3: end needs its block word: next k')):
    rc, o, e = run_sg(code + '\n')
    check(f'0.1.9.7 stops: {msg}', rc != 0 and msg in o + e, o + e)
ECHO = '# signet: in text::input, out text::output\nfrom signet import signals\nsignals.output = signals.input\n'
d = folder(extra=[('m.py', ECHO), ('c.sg', "connect('hi', m.input)\nrun(m)\nconnect(m.output.sta!, m.lle.input)\nrun(m)\necho(m.output!)\n")])
rc, o, e = sh(d, 'python3 signet.py c.sg')
check('0.1.9.7 case endings (removed in 0.1.9.9) stop, naming the prefix', rc != 0
      and 'line 3: case endings are gone: write ex m.output!' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py c.sg --check')
check('0.1.9.7 --check stops on case endings', rc != 0 and 'write ex m.output!' in o + e, o + e)
# let takes what a port takes: a complex or quaternion vector as vector::
rc, o, e = run_sg('let vector::v = [1 + 2i, 3i]\nlet vector::q = [(1, 0, 0, 0)]\necho(v, q)\n')
check('0.1.9.7 let vector:: takes a complex or quaternion vector', rc == 0 and '= [1.0 + 2.0i, 0.0 + 3.0i], [(1.0, 0.0, 0.0, 0.0)]' in o, o + e)
rc, o, e = run_sg('let vector::float::v = [1 + 2i]\n')
check('0.1.9.7 let vector::float:: still refuses a complex vector', rc != 0 and 'expected vector::float, got vector::complex' in o + e, o + e)
# status: a test point's status as a Signal (Starfire runs it; outside it, the wiring checks)
d = folder(extra=[('s.sg', 'connect(10:status!, 20:verdict)\nrun(20)\n'),
                  ('p.py', '# signet: in float::x, out float::status\nfrom signet import signals\nsignals.status = 1.0\n'),
                  ('w.sg', 'connect(1.0, p.x)\nrun(p)\n')])
rc, o, e = sh(d, 'python3 signet.py s.sg --check')
check('0.1.9.7 connect(10:status!, 20:verdict) checks', rc == 0 and 's.sg: ok' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py s.sg')
check('0.1.9.7 a point\'s status outside Starfire says so', rc != 0 and "10:status! is a test point's status: run this in Starfire" in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py s.sg --connections')
check('0.1.9.7 connections() lists the points whose status a connect passes on', rc == 0 and json.loads(o)[0]['status'] == ['10'], o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg')
check('0.1.9.7 status can\'t be a port name', rc != 0 and "status can't be a port name" in o + e, o + e)

# matrix:: and tensor:: beside tessar::: one named array of 2, 3 or 4 axes
rc, o, e = run_sg('let matrix::float:: m = [0.1, 0.9; 0.4, 0.2]\necho(m, size(m), length(m), m[0, 1])\n'
                  'let vector::vector::float:: v = m\necho(v)\necho(peak(m, 1), support(m, "axis1"))\n'
                  'let t = transpose(m)\necho(t, t[1, 0])\necho(vector::vector::float:: m * m)\n'
                  'let tensor::float:: z = [[[1.0, 2.0], [3.0, 4.0]], [[5.0, 6.0], [7.0, 8.0]]]\n'
                  'echo(z, size(z), z[0, 1, 1], tens2series(z, 2, [0, 1]))\n')
check('0.1.9.7 matrix and tensor: from vectors and back, size, index, peak, support, transpose, *, tens2series', rc == 0
      and '= matrix::float 2x2 (axis0, axis1), [2, 2], 4, 0.9' in o and '= [0.1, 0.9; 0.4, 0.2]' in o and '= 1.0, [-0.5, 1.5]' in o
      and '= matrix::float 2x2 (axis1, axis0), 0.9' in o and '= [0.37000000000000005, 0.27; 0.12000000000000002, 0.4]' in o
      and '= tensor::float 2x2x2 (axis0, axis1, axis2), [2, 2, 2], 7.0, {"domain": "axis2", "x": [0, 1], "values": [3.0, 7.0]}' in o, o + e)
SER = ('# signet: out series::time::a, out series::distance::b, out series::doppler::c\nfrom signet import signals\n'
       'signals.a = signals.series([1.0, 2.0], domain="time", start=0.0, step=1.0)\n'
       'signals.b = signals.series([1.0, 0.0, 3.0], domain="distance", start=10.0, step=5.0)\n'
       'signals.c = signals.series([2.0, 1.0], domain="doppler", start=-1.0, step=2.0)\n')
MPY = ('# signet: out matrix::float::m, out tensor::complex::t\nfrom signet import signals\n'
       'signals.m = signals.matrix([[1.0, None], [3.0, 4.0]], [("distance", [10.0, 20.0], "m"), ("doppler", [-1.0, 1.0])], {"A": [(1, 0)]})\n'
       'signals.t = signals.tensor([[[1 + 1j, 2.0]], [[3.0, 4.0]]], [("x", [0, 1]), ("y", [0]), ("z", [5, 6])])\n')
MRD = ('# signet: in matrix::float::m, in tensor::complex::t, out text::r\nfrom signet import signals\nm, t = signals.m, signals.t\n'
       'signals.r = f"{type(m).__name__} {m.shape} {m.names} {m.regions} {type(t).__name__} {t.shape} {t.values[0][0][0]}"\n')
d = folder(extra=[('ser.py', SER), ('pm.py', MPY), ('pr.py', MRD),
                  ('a.sg', 'run(ser)\nlet m = series2mat(ser.a!, ser.b!)\necho(m, mat2series(m, "distance"), mat2series(m, 1, [1.0]))\n'
                           'let t = series2tens(ser.a!, ser.b!, ser.c!)\necho(t, peak(t, "distance"), support(t))\n'),
                  ('b.sg', 'run(ser)\necho(series2mat(ser.a!, ser.a!))\n'),
                  ('c.sg', 'run(ser)\necho(mat2series(series2tens(ser.a!, ser.b!, ser.c!), 0))\n'),
                  ('p.sg', 'run(pm)\necho(pm.m!, pm.t!, regions(pm.m!), region(pm.m!, "A")[1, 0])\n'
                           'connect(pm.m!, pr.m)\nconnect(pm.t!, pr.t)\nrun(pr)\necho(pr.r!)\n')])
rc, o, e = sh(d, 'python3 signet.py a.sg')
check('0.1.9.7 series2mat, mat2series, series2tens; peak and support on a tensor', rc == 0
      and '= matrix::float 2x3 (time, distance), {"domain": "distance", "x": [10.0, 15.0, 20.0], "values": [2.0, 0.0, 6.0]}, '
          '{"domain": "distance", "x": [10.0, 15.0, 20.0], "values": [2.0, 0.0, 6.0]}' in o
      and '= tensor::float 2x3x2 (time, distance, doppler), 20.0, [-0.5, 1.5; 7.5, 22.5; -2.0, 2.0]' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py b.sg')
check('0.1.9.7 series2mat needs two different domains', rc != 0 and 'series2mat needs two different domains, got time, time' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py c.sg')
check('0.1.9.7 mat2series takes a matrix, not a tensor', rc != 0 and 'mat2series takes a matrix, got tensor::float' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py p.sg')
check('0.1.9.7 Matrix and Tensor in Python: written, read by Signet, read back', rc == 0
      and '= matrix::float 2x2 (distance, doppler), 1 region, tensor::complex 2x1x2 (x, y, z), ["A"], 3.0' in o
      and "pr.r! = \"Matrix (2, 2) ['distance', 'doppler'] {'A': [(1, 0)]} Tensor (2, 1, 2) (1+1j)\"" in o, o + e)
if shutil.which('g++'):
    MCPP = ('// signet: in matrix::float::m, in tensor::complex::t, out matrix::float::back, out text::r, out tensor::complex::tb\n'
            '#include <signet.hpp>\n#include <cstdio>\nint main() {\n    auto m = signet::in<signet::Matrix>("m");\n'
            '    auto t = signet::in<signet::Tensor>("t");\n    char b[256];\n'
            '    std::snprintf(b, sizeof b, "%s %zu %zu %g %g %zu %g%+gi", m.names[0].c_str(), m.extents()[0], m.extents()[1],\n'
            '                  m.at(1, 0), m.peak("doppler"), m.regions().size(), t.cat(0, 0, 0).real(), t.cat(0, 0, 0).imag());\n'
            '    signet::out("r", std::string(b));\n    signet::out("back", m.region("A"));\n    signet::out("tb", t);\n}\n')
    d = folder(extra=[('pm.py', MPY), ('cm.cpp', MCPP),
                      ('c.sg', 'run(pm)\nconnect(pm.m!, cm.m)\nconnect(pm.t!, cm.t)\nrun(cm)\n'
                               'echo(cm.r!, cm.back!, cm.tb!, cm.back![1, 0], cm.back![0, 0], cm.tb![0, 0, 0])\n')])
    rc, o, e = sh(d, 'python3 signet.py c.sg', timeout=300)
    check('0.1.9.7 signet::Matrix and signet::Tensor in C++: read, region, peak, written back', rc == 0
          and '= "distance 2 2 3 1 1 1+1i", matrix::float 2x2 (distance, doppler), 1 region, tensor::complex 2x1x2 (x, y, z), 3.0, null, 1.0 + 1.0i' in o, o + e)
else:
    results.append(('0.1.9.7 signet::Matrix in C++', None, 'g++ not installed')); print('SKIP 0.1.9.7 signet::Matrix in C++ (g++ not installed)')
if shutil.which('julia'):
    d = folder(extra=[('pm.py', MPY),
                      ('jm.jl', '# signet: in matrix::float::m, out tensor::float::t, out float::n\nusing Signet: signals, tensor\nm = signals.m\n'
                                'signals.n = m.values[2, 1] + m.axes[1]["coords"][2] + m.regions[1].second[1][1]\n'
                                'A = fill(NaN, 2, 1, 2); A[2, 1, 2] = 4.0\n'
                                'signals.t = tensor(A, [("x", [0, 1]), ("y", [0]), ("z", [5, 6])]; regions=["B" => [(2, 1, 2)]])\n'),
                      ('j.sg', 'run(pm)\nconnect(pm.m!, jm.m)\nrun(jm)\necho(jm.n!, jm.t!, jm.t![1, 0, 1], regions(jm.t!))\n')])
    rc, o, e = sh(d, 'python3 signet.py j.sg')
    check('0.1.9.7 matrix and tensor in Julia: read, written, regions kept', rc == 0
          and '= 25.0, tensor::float 2x1x2 (x, y, z), 1 region, 4.0, ["B"]' in o, o + e)
else:
    results.append(('0.1.9.7 matrix and tensor in Julia', None, 'julia not installed')); print('SKIP 0.1.9.7 matrix and tensor in Julia (julia not installed)')

# Assembly modules: GNU as through the C preprocessor, the C helper linked as an object
ASM = """// signet: in float::volts, in float::amps, out float::watts
#include "signet_asm.h"
        .text
        .globl  SIGNET_SYM(main)
SIGNET_SYM(main):
#if defined(__x86_64__) && defined(_WIN32)
        sub     $56, %rsp               // Shadow space, aligned
        lea     volts(%rip), %rcx
        call    signet_get_double
        movsd   %xmm0, 32(%rsp)
        lea     amps(%rip), %rcx
        call    signet_get_double
        mulsd   32(%rsp), %xmm0
        movapd  %xmm0, %xmm1            // Watts, the second argument
        lea     watts(%rip), %rcx
        xor     %r8d, %r8d              // No type
        call    signet_put_double
        xor     %eax, %eax
        add     $56, %rsp
        ret
#elif defined(__x86_64__)
        push    %rbx                    // Align the stack
        sub     $16, %rsp
        lea     volts(%rip), %rdi
        call    SIGNET_SYM(signet_get_double)
        movsd   %xmm0, (%rsp)
        lea     amps(%rip), %rdi
        call    SIGNET_SYM(signet_get_double)
        mulsd   (%rsp), %xmm0           // Watts
        lea     watts(%rip), %rdi
        xor     %esi, %esi              // No type
        call    SIGNET_SYM(signet_put_double)
        add     $16, %rsp
        pop     %rbx
        xor     %eax, %eax
        ret
#elif defined(__aarch64__)
        stp     x29, x30, [sp, -32]!
        mov     x29, sp
        adr     x0, volts
        bl      SIGNET_SYM(signet_get_double)
        str     d0, [sp, 16]
        adr     x0, amps
        bl      SIGNET_SYM(signet_get_double)
        ldr     d1, [sp, 16]
        fmul    d0, d1, d0              // Watts
        adr     x0, watts
        mov     x1, xzr                 // No type
        bl      SIGNET_SYM(signet_put_double)
        mov     w0, 0
        ldp     x29, x30, [sp], 32
        ret
#endif
volts:  .asciz  "volts"
amps:   .asciz  "amps"
watts:  .asciz  "watts"
#if defined(__ELF__)
        .section .note.GNU-stack,"",%progbits
#endif
"""
if any(shutil.which(c) for c in ('gcc', 'cc', 'clang')):
    d = folder(extra=[('multiply.s', ASM), ('w.sg', 'connect(12.0, multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\necho(multiply.watts!)\n')])
    rc, o, e = sh(d, 'python3 signet.py w.sg', timeout=300)
    check('0.1.9.7 multiply.s -> 6.0 (x86-64 or AArch64, one file)', rc == 0 and 'multiply.watts! = 6' in o, o + e)
else:
    results.append(('0.1.9.7 multiply.s', None, 'no C compiler')); print('SKIP 0.1.9.7 multiply.s (no C compiler)')
rc, o, e = sh(folder(), 'python3 signet.py --toolchains')
check('0.1.9.7 --toolchains names the processor assembly is built for', rc == 0 and re.search(r'^Assembly \((x86-64|aarch64|[\w-]+)\) ', o, re.M), o + e)
d = folder()
rc, o, e = sh(d, 'python3 signet.py --export-helpers include')
check('0.1.9.7 signet_asm.h and signet_asm.c exported', rc == 0 and os.path.exists(d + '/include/signet_asm.h') and os.path.exists(d + '/include/signet_asm.c'), o + e)
if shutil.which('gcc'):
    rc, o, e = sh(d, 'gcc -O2 -std=c11 -c -I include include/signet_asm.c -o asm.o')
    check('0.1.9.7 signet_asm.c compiles (signet.h with every function defined once)', rc == 0, e)

# System files: .sgx written by Signet; .sgx, .sfx and .skx read alike
d = folder(85, extra=[('w.sg', 'connect(12.0, multiply.volts)\nconnect(0.5, multiply.amps)\nrun(multiply)\necho(multiply.watts!)\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg --sgx')
sgx = json.load(open(d + '/w.sgx')) if rc == 0 and os.path.exists(d + '/w.sgx') else {}
check('0.1.9.7 --sgx writes the System file: wiring, modules with fingerprint and ports, connections, timing', rc == 0
      and sgx.get('format') == '0.0.1' and sgx['wiring']['file'] == 'w.sg' and sgx['modules']['multiply']['file'] == 'multiply.py'
      and len(sgx['modules']['multiply']['sha256']) == 64 and sgx['modules']['multiply']['ports']['out'] == {'watts': ['float']}
      and len(sgx['connections']) == 2 and 'system' in sgx['timing'], o + e)
rc, o, e = sh(d, 'python3 signet.py w.sgx')
check('0.1.9.7 a .sgx runs the System it holds', rc == 0 and 'multiply.watts! = 6' in o, o + e)
shutil.copy(d + '/w.sgx', d + '/w.sfx'); shutil.copy(d + '/w.sgx', d + '/w.skx')
rc, o, e = sh(d, 'python3 signet.py w.sfx --check'); rc2, o2, e2 = sh(d, 'python3 signet.py w.skx --graph')
check('0.1.9.7 .sfx and .skx read the same: --check, --graph', rc == 0 and 'w.sfx: ok' in o and rc2 == 0 and 'digraph signet' in o2, o + e + o2 + e2)
open(d + '/multiply.py', 'a').write('# changed\n')
rc, o, e = sh(d, 'python3 signet.py w.sgx')
check('0.1.9.7 a System file stops when a module has changed since', rc != 0 and 'w.sgx: multiply.py has changed since this System file was written' in o + e, o + e)
json.dump(dict(sgx, format='9.9.9'), open(d + '/v.sgx', 'w'))
rc, o, e = sh(d, 'python3 signet.py v.sgx')
check('0.1.9.7 a System file of another format is refused', rc != 0 and "v.sgx is System file format '9.9.9'; this Signet reads 0.0.1" in o + e, o + e)

# ======== 26.b.0.1.9.8 additions: not in the book's first edition (math, proper) ========
rc, o, e = run_sg('echo(exp(0), log(8, 2), ln(1), atan2(1, 1) * 4, sinh(0), cosh(0), tanh(0), asinh(0), acosh(1), atanh(0))\n'
                  'echo(floor(2.7), ceil(2.1), round(2.5), round(-2.5), mod(-7, 3), mod(7.5, 2), ln(-1), map(floor, [1.5, -1.5]))\n')
check('0.1.9.8 exp, ln, log, atan2, the hyperbolics, floor, ceil, round, mod; complex ln; map',
      rc == 0 and lines(o) == ['line 1: exp(0), log(8, 2), ln(1), atan2(1, 1) * 4, sinh(0), cosh(0), tanh(0), asinh(0), acosh(1), atanh(0) = 1.0, 3.0, 0.0, 3.141592653589793, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0',
                               'line 2: floor(2.7), ceil(2.1), round(2.5), round(-2.5), mod(-7, 3), mod(7.5, 2), ln(-1), map(floor, [1.5, -1.5]) = 2, 3, 3, -3, 2, 1.5, 0.0 + 3.141592653589793i, [1, -2]'], o + e)
for code, msg in [('echo(ln(0))', 'line 1: ln of 0 isn\'t defined'), ('echo(log(4, 1))', 'line 1: log needs a positive base other than 1, got 1'),
                  ('echo(mod(1, 0))', 'line 1: division by zero'), ('echo(atanh(1))', 'line 1: atanh of 1 or -1 isn\'t defined'),
                  ('echo(floor(1 + 2i))', 'line 1: floor needs real numbers, got complex'), ('let mod = 3', 'line 1: mod is built in and can\'t be a variable')]:
    rc, o, e = run_sg(code + '\n')
    check(f'0.1.9.8 stops: {msg}', rc != 0 and msg in o + e, o + e)
SENSOR = '# signet: out series::time::volts\nfrom signet import signals\nsignals.volts = signals.series([1.0, 2.0, 3.0], domain="time", start=0.0, step=0.001)\n'
LOGGER = '# signet: in series::time::v, out series::time::trace\nfrom signet import signals\nsignals.trace = signals.v\n'
d = folder(extra=[('sensor.py', SENSOR), ('logger.py', LOGGER),
                  ('w.sg', 'celerity(1000)\ncelerity(logger, 10)\nrun(sensor)\nsync(sensor.volts!)\nconnect(sensor.volts!, logger.v)\nrun(logger)\n'
                           'let p = proper(logger.trace!)\necho(logger.trace!, p, proper(sensor.volts!))\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg')
got = [json.loads('[' + l.split(' = ', 1)[1] + ']') for l in lines(o)]
check('0.1.9.8 proper undoes sync and a celerity override, hop by hop', rc == 0 and len(got) == 1
      and got[0][0]['step'] == 10.0 and got[0][1]['step'] == 0.001 and got[0][2]['step'] == 0.001, o + e)
rc, o, e = sh(d, 'python3 signet.py --lineage logger.trace.sig')
check('0.1.9.8 --lineage shows each hop\'s warp', rc == 0 and 'celerity warp x100' in o and 'v: synced, x100' in o, o + e)
open(d + '/x.sg', 'w').write('function dbl(x)\n  return 2 * x\nend function\nrun(sensor)\nconnect(warp(dbl, unity, sensor.volts!), logger.v)\nrun(logger)\necho(proper(logger.trace!))\n')
rc, o, e = sh(d, 'python3 signet.py x.sg')
check('0.1.9.8 proper refuses a Signal that went through warp() of its own', rc != 0
      and "line 7: proper can't undo logger.trace!: its input v went through warp() with an axis function of its own" in o + e, o + e)
rc, o, e = run_sg('echo(proper(3.0))\n')
check('0.1.9.8 proper takes a stamped Signal', rc != 0 and 'line 1: proper takes a stamped Signal' in o + e, o + e)

# ======== 26.b.0.1.9.9 additions: not in the book's first edition (cleanup, part 2) ========
for code, msg in (('connect(m.output.sig, m.input)', 'line 1: write m.output! (.sig is the file name)'),
                  ('echo(10:psu.volts.sig)', 'line 1: write 10:psu.volts! (.sig is the file name)'),
                  ('connect(m.output.sta!, m.input)', 'line 1: case endings are gone: write ex m.output!'),
                  ('connect(1.0, m.lle.input)', 'line 1: case endings are gone: write ad m.input'),
                  ('echo($volts.lta)', 'line 1: case endings are gone: write ab $volts'),
                  ('LET x = 1', 'line 1: keywords are lower case: let'),
                  ('let x = TRUE', 'line 1: keywords are lower case: true'),
                  ('let real::x = 1.0', 'line 1: real is float: write float::'),
                  ('echo(1 != 2)', 'line 1: not equal is /='),
                  ('if false then\necho(1)\nelse if true then\necho(2)\nend if', 'line 3: write elseif'),
                  ('let b = multiplex(1.0)\necho(demultiplex(b.watts!))', 'line 2: a bus field is b.watts, without !')):
    rc, o, e = run_sg(code + '\n')
    check(f'0.1.9.9 stops: {msg}', rc != 0 and msg in o + e, o + e)
rc, o, e = run_sg("echo('a.sig # m.sta', 1 /= 2)   # x.sig and LET in a comment\n")
check('0.1.9.9 strings and comments keep .sig and case endings', rc == 0 and 'a.sig # m.sta' in o and 'true' in o, o + e)
d = folder(extra=[('m.py', '# signet: in float::sta, out float::lla\nfrom signet import signals\nsignals.lla = signals.sta * 2\n'),
                  ('c.sg', 'connect(1.5, m.sta)\nrun(m)\nlet w = 4.0\nlet b = multiplex(m.lla!, w)\necho(b, demultiplex(b.m.lla), demultiplex(b.w))\n'),
                  ('w.sg', 'connect(1.0, r.x)\nrun(r)\n'), ('r.py', '# signet: in real::x\n')])
rc, o, e = sh(d, 'python3 signet.py c.sg')
check('0.1.9.9 sta and lla are port names; a bus field is the Signal\'s name without !', rc == 0
      and '"m.lla": {"value": 3.0' in o and '"w": {"value": 4.0' in o and '}}, 3.0, 4.0' in o, o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg')
check('0.1.9.9 a port declared real:: stops', rc != 0 and 'port x: real is float: write float::' in o + e, o + e)
d = folder(extra=[('c.sg', 'let b = old.dash!\necho(demultiplex(b.watts))\n')])
rc, o, e = sh(d, f'"{sys.executable}" -c "import json, signet; o = dict(value={{\'watts.sig\': dict(value=2.0, type=\'float\')}}, type=\'bus\', '
              f'origin=\'XX-000:old\', generated=\'2026-01-01T00:00:00Z\'); o[\'hash\'] = signet._sig_hash(o); open(\'old.dash.sig\', \'w\').write(json.dumps(o))"')
rc, o, e = sh(d, 'python3 signet.py c.sg') if rc == 0 else (rc, o, e)
check('0.1.9.9 demultiplex reads a bus written before 0.1.9.9', rc == 0 and '= 2.0' in o, o + e)

# ======== 26.b.0.1.9.9 additions: not in the book's first edition (plot, logo, series peak and support, sources) ========
SINE = ('# signet: in float::k, out series::time::float::y, out text::note, out vector::complex::path\nfrom signet import signals\n'
        'signals.y = signals.series([k * signals.k for k in range(5)], domain="time", start=0.0, step=0.5)\n'
        'signals.note = "gain k"\nsignals.path = [1 + 2j, 3 + 1j]\n')
for code, msg in (('let plot = 1', 'line 1: plot is a reserved word: choose another name'),
                  ('connect(1.0, plot.y)', 'line 1: plot is reserved: rename the module, such as chart'),
                  ("plot(1.0, [colour='red'])", 'line 1: plot has no option colour (title, style, panel, theme, label, units)'),
                  ("plot(1.0, [style='bar'])", "line 1: plot's style is one of auto, 3D, line, scatter, xy, heat, mesh, not 'bar'"),
                  ("plot(1.0, [panel='M'])", "line 1: plot's panel is one of L, R, not 'M'"),
                  ("plot(1.0, [title=3])", "line 1: plot's title is a text, such as title='...'"),
                  ('plot(1.0, 2.0, 3.0)', 'line 1: plot takes one or two values, then an option list'),
                  ("logo('mark.gif')", "line 1: logo writes a .svg or .png, not 'mark.gif'"),
                  ("logo('mark.png', 9)", 'line 1: logo\'s size is a whole number of pixels from 16 to 4096, got 9')):
    rc, o, e = run_sg(code + '\n')
    check(f'0.1.9.9 stops: {msg}', rc != 0 and msg in o + e, o + e)
d = folder(extra=[('sine.py', SINE), ('m.sg', "# signet: in float::x, out float::y\nplot(x)\noutput(y, x)\n"),
                  ('w.sg', "connect(2.0, sine.k)\nrun(sine)\nlet v = [1.0, 2.0]\n"
                           "plot(sine.y!, [title='Gain', label='y'])\nplot(sine.note!, [title='Gain'])\n"
                           "plot(v, [3.0, 4.0], [style='SCATTER', theme='nvis'])\nplot(sine.path!)\n"),
                  ('u.sg', 'connect(1.0, m.x)\nrun(m)\n')])
rc, o, e = sh(d, f'"{sys.executable}" -c "import json, signet; f = signet.plots(open(\'w.sg\').read()); print(json.dumps([f, signet.plot_pages(f, \'w\')]))"')
f, pages = json.loads(o) if rc == 0 else ([], [])
check('0.1.9.9 plots() reads plot() lines without running; pages group by title, an untitled line is its own',
      len(f) == 4 and f[0] == {'line': 4, 'refs': [['sine.y.sig']], 'values': ['sine.y!'], 'options': {'title': 'Gain', 'label': 'y'}}
      and f[2]['options'] == {'style': 'scatter', 'theme': 'NVIS'} and f[2]['values'] == ['v', 'value'] and f[2]['refs'] == [[], []]
      and [(p['title'], [l['line'] for l in p['lines']]) for p in pages] == [('Gain', [4, 5]), ('w-1', [6]), ('w-2', [7])], o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg')
spec = json.load(open(d + '/Gain.plot.json')) if os.path.isfile(d + '/Gain.plot.json') else {}
check('0.1.9.9 the CLI writes each page\'s spec, the Signals by path and other values inline', rc == 0
      and [l['line'] for l in spec.get('lines', [])] == [4, 5] and spec['lines'][0]['values'][0]['path'].endswith('sine.y.sig')
      and json.load(open(d + '/w-1.plot.json'))['lines'][0]['values'] == [{'label': 'v', 'type': 'vector::float', 'value': [1.0, 2.0]},
                                                                         {'label': 'value', 'type': 'vector::float', 'value': [3.0, 4.0]}], o + e)
try:
    if BIN:
        raise ImportError       # a binary of Signet never takes Plotly along
    import plotly  # noqa: F401
    html = open(d + '/Gain.html', encoding='utf-8').read() if os.path.isfile(d + '/Gain.html') else ''
    check('0.1.9.9 with plotly, each page is a self-contained .html (no external URL)', 'signet: plot Gain: Gain.html' in e
          and 'drawPage(document.getElementById' in html and 'gain k' in html and not re.search(r'<(script|link|img)[^>]+(src|href)=["\']https?:', html), e)
except ImportError:
    check('0.1.9.9 without plotly (or in a binary), the CLI says where the spec is', 'Gain.plot.json (pip install plotly' in e, e)
rc, o, e = sh(d, 'python3 signet.py u.sg')
check('0.1.9.9 plot in a module stops', rc != 0 and 'plot belongs in wiring or a Signals box, not a module' in o + e, o + e)
if shutil.which('node'):
    js = sh(REL, f'"{sys.executable}" -c "import signet; print(signet.plot_js())"')[1]
    open(d + '/plot.js', 'w').write(js)
    probe = ("const P = require('./plot.js'); const s = JSON.parse(require('fs').readFileSync('Gain.plot.json'));"
             "const vals = {}; s.lines.forEach(l => l.values.forEach(v => { if (v.path) vals[v.path] = JSON.parse(require('fs').readFileSync(v.path)); }));"
             "const f = P.plotFigure(s, vals); const t = JSON.parse(require('fs').readFileSync('w-2.plot.json')); const tv = {};"
             "t.lines.forEach(l => l.values.forEach(v => { if (v.path) tv[v.path] = JSON.parse(require('fs').readFileSync(v.path)); }));"
             "const g = P.plotFigure(t, tv, 'Retro');"
             "console.log(JSON.stringify([f.header, f.panels.L.data[0].x, f.panels.L.data[0].y, f.panels.L.layout.xaxis.title.text, f.theme,"
             " g.panels.L.data[0].x, g.panels.L.data[0].y, g.panels.L.layout.paper_bgcolor]))")
    rc, o, e = sh(d, f"node -e \"{probe}\"")
    check('0.1.9.9 plot.js: a text in the header, a series against its domain, a complex vector as a path, the theme',
          rc == 0 and json.loads(o) == [['gain k'], [0, 0.5, 1, 1.5, 2], [0, 2, 4, 6, 8], 'Time', 'Dark', [1, 3], [2, 1], '#0B0A0C'], o + e)
d = folder(extra=[('sine.py', SINE), ('w.sg', 'connect(-1.5, sine.k)\nrun(sine)\nlet s = sine.y!\nlet v = [0.0, 2.0, -4.0]\n'
                                             'echo(peak(s), support(s), peak(s, "time"), peak(v), support(v))\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg')
check('0.1.9.9 peak and support on a series and a vector', rc == 0 and '= 2.0, [-0.25, 2.25], 2.0, 2, [0, 2]' in o, o + e)
d = folder(extra=[('sine.py', SINE), ('w.sg', 'connect(2.0, sine.k)\nrun(sine)\nlogo()\nlogo(\'m.png\', 64)\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg')
png = open(d + '/m.png', 'rb').read() if os.path.isfile(d + '/m.png') else b''
check('0.1.9.9 logo() writes the aeroshock grid as .svg and .png', rc == 0 and '<svg' in open(d + '/logo.svg').read()
      and png[:8] == b'\x89PNG\r\n\x1a\n' and png[16:24] == bytes([0, 0, 0, 64, 0, 0, 0, 64]), o + e)
rc, o, e = sh(d, 'python3 signet.py w.sg --sgx --sources')
sx = json.load(open(d + '/w.sgx')) if rc == 0 else {}
shutil.move(d + '/sine.py', d + '/sine.keep')
rc2, o2, e2 = sh(d, 'python3 signet.py w.sgx --check')
check('0.1.9.9 --sgx --sources puts each module\'s source in the System file, which then stands in for the file',
      {k: v.replace('\r\n', '\n') for k, v in sx.get('sources', {}).items()} == {'sine': SINE}   # byte for byte: CRLF on Windows
      and rc2 == 0 and 'w.sgx: ok' in o2, o + e + o2 + e2)
d = folder(extra=[('q.py', '# signet: out series::time::quaternion::att\nfrom signet import signals\n'
                           'signals.att = {"domain": "time", "start": 0.0, "step": 1.0, "values": [(1, 0, 0, 0), (0.6, 0.8, 0, 0)]}\n'),
                  ('w.sg', 'run(q)\necho(q.att!)\n')])
rc, o, e = sh(d, 'python3 signet.py w.sg')
check('0.1.9.9 a Python module\'s series of (w, x, y, z) tuples is a quaternion series', rc == 0
      and json.load(open(d + '/q.att.sig')).get('type') == 'series::time::quaternion', o + e)

# ======== 26.b.0.1.9.9 additions: not in the book's first edition (editor support) ========
import zipfile
d = tempfile.mkdtemp()
rc, o, e = sh(d, f'"{sys.executable}" "{REL}/tools/vscode.py" ext')
tree = lambda root: {os.path.relpath(os.path.join(r, f), root).replace(os.sep, '/'): (open(os.path.join(r, f), 'rb') if f.endswith('.png') else open(os.path.join(r, f), encoding='utf-8')).read()   # text: CRLF on Windows
                     for r, _, fs in os.walk(root) for f in fs}
got, kept = tree(d + '/ext'), tree(REL + '/tools/vscode-signet')
png = lambda b: b[:8] == b'\x89PNG\r\n\x1a\n' and b[16:24] == bytes([0, 0, 1, 0, 0, 0, 1, 0])   # 256 x 256
icons = got.pop('icon.png', b''), kept.pop('icon.png', b'')        # zlib's bytes can differ by platform
check('0.1.9.9 the extension\'s icon is a 256-pixel PNG', all(map(png, icons)))
check('0.1.9.9 tools/vscode-signet is what tools/vscode.py builds', rc == 0 and got and got == kept,
      o + e + ' differ: ' + ', '.join(sorted(k for k in set(got) | set(kept) if got.get(k) != kept.get(k))))
pkg = json.loads(got.get('package.json', '{}'))
gram = json.loads(got.get('syntaxes/signet.tmLanguage.json', '{}'))
pats = []
def walk(x):
    if isinstance(x, dict):
        pats.extend(x[k] for k in ('match', 'begin', 'end') if isinstance(x.get(k), str))
        for v in x.values(): walk(v)
    elif isinstance(x, list):
        for v in x: walk(v)
walk(gram)
bad = []
for pt in pats:
    try: re.compile(pt)
    except re.error as err: bad.append(f'{pt[:40]}: {err}')
check('0.1.9.9 the extension: .sg and .signet, its grammar compiles, three Starfire themes',
      pkg.get('contributes', {}).get('languages', [{}])[0].get('extensions') == ['.sg', '.signet'] and len(pats) > 20 and not bad
      and [t['label'] for t in pkg['contributes']['themes']] == ['Starfire Dark', 'Starfire Retro', 'Starfire NVIS'], '; '.join(bad))
rc, o, e = sh(d, f'"{sys.executable}" "{REL}/tools/vscode.py" s.vsix')
z = zipfile.ZipFile(d + '/s.vsix') if rc == 0 and os.path.isfile(d + '/s.vsix') else None
names = set(z.namelist()) if z else set()
check('0.1.9.9 tools/vscode.py X.vsix writes the package', z and {'[Content_Types].xml', 'extension.vsixmanifest', 'extension/package.json',
      'extension/syntaxes/signet.tmLanguage.json', 'extension/themes/starfire-nvis.json'} <= names
      and f'Version="{pkg.get("version")}"' in z.read('extension.vsixmanifest').decode(), o + e + str(sorted(names)))
rc, o, e = sh(folder(), 'python3 signet.py --vscode')
check('0.1.9.9 signet itself has no --vscode: the extension comes from GitHub or the Marketplace', rc != 0, o + e)
rc, o, e = sh(REL, f'"{sys.executable}" -c "import signet; print(\' \'.join(sorted(set(signet._BUILTINS) - signet._KEYWORDS - {{\'im\', \'unity\', \'listen\', \'sample\'}})))"')
want = set(o.split())
gb = open(REL + '/tools/signet.gbnf', encoding='utf-8').read()
listed = set(re.findall(r'"([A-Za-z_][A-Za-z0-9_]*)"', gb.split('builtin   ::=')[1].split('\n\n')[0]))
check('0.1.9.9 tools/signet.gbnf lists every built-in function', rc == 0 and want and listed == want,
      'missing: ' + ', '.join(sorted(want - listed)) + '; extra: ' + ', '.join(sorted(listed - want)))

# ======== 26.b.0.1.9.12 additions: not in the book's first edition (series and streams of every kind) ========
KAX = '[("distance", [0.5, 1.5], "m"), ("azimuth", [0.0], "deg"), ("altitude", [0.0], "deg"), ("doppler", [-1.0, 1.0], "m/s")]'
KGEN = ('# signet: out series::time::vector::float::vs, out series::time::vector::complex::vc, out series::time::tessar::float::ts\n'
        'from signet import signals\n'
        f'def tess(k):\n    return signals.tessar([[[[float(k), None]]], [[[None, 2.0 * k]]]], {KAX}, {{"T1": [(0, 0, 0, 0)]}})\n'
        'signals.vs = signals.series([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]], "time", start=0.0, step=0.1)\n'
        'signals.vc = signals.series([[1 + 2j, 3j], [4, 5 - 1j]], "time", x=[0.0, 1.0])\n'
        'signals.ts = signals.series([tess(1), tess(2)], "time", x=[0.0, 0.5])\n')
KST = ('# signet: out stream::time::quaternion::qs, out stream::time::tessar::float::tst, out stream::time::vector::float::vst\n'
       'from signet import signals, Quaternion\n'
       f'def tess(k):\n    return signals.tessar([[[[float(k), None]]], [[[None, 2.0 * k]]]], {KAX}, {{"T1": [(0, 0, 0, 0)]}})\n'
       'q, t, v = signals.stream("qs"), signals.stream("tst"), signals.stream("vst")\n'
       'for k in range(3):\n    q.write(k, Quaternion(1.0, 0.0, 0.0, 0.5 * k))\n    t.write(k, tess(k + 1))\n    v.write(k, [k, 2 * k])\n')
KUSE = ('# signet: in series::time::vector::float::vs, in series::time::tessar::float::ts, in stream::time::tessar::float::tst, out text::got\n'
        'from signet import signals\n'
        'x, t = signals.tst.sample()\n'
        'signals.got = f"{signals.vs.values[2]} {type(signals.ts.values[1]).__name__} {signals.ts.values[1].regions} {x} {t.values[1][0][0][1]}"\n')
KBIG = ('# signet: out stream::time::tessar::float::big\nfrom signet import signals\n'
        'ax = [(n, [float(i) for i in range(m)]) for n, m in (("distance", 40), ("azimuth", 64), ("altitude", 8), ("doppler", 32))]\n'
        'v = [[[[None] * 32 for _ in range(8)] for _ in range(64)] for _ in range(40)]\nv[3][4][2][5] = 1.0\n'
        't = signals.tessar(v, ax)\ns = signals.stream("big")\nfor k in range(8):\n    s.write(float(k), t)\n')
KWANT = '# signet: in series::time::tessar::float::a, out float::ok\nfrom signet import signals\nsignals.ok = 1.0\n'
d = folder(extra=[('gen.py', KGEN), ('gst.py', KST), ('use.py', KUSE), ('big.py', KBIG), ('want.py', KWANT),
                  ('a.sg', 'run(gen)\nrun(gst)\nrun(big)\n'),
                  ('b.sg', 'echo(gen.vs![1], gen.vc![1], gen.ts![last])\necho(gen.ts!)\nlet f = freeze(gst.qs!)\necho(f)\n'
                           'echo($sample(gst.tst!))\necho(freeze(gst.tst!))\necho(freeze(gst.vst!)[2])\n'
                           'let m = melt(gen.ts!)\necho(freeze(m)[0])\necho(freeze(melt(gen.vc!))[1])\n'
                           'connect(gen.vs!, use.vs)\nconnect(gen.ts!, use.ts)\nconnect(gst.tst!, use.tst)\nrun(use)\necho(use.got!)\n'),
                  ('c.sg', 'connect(gen.vs!, want.a)\nrun(want)\n'),
                  ('p.sg', 'plot(gen.ts!)\n'),
                  ('g.sg', 'route(gen.ts!, merge, [gen.vs!])\n')])
rc, o, e = sh(d, 'python3 signet.py a.sg')
rc, o, e = sh(d, 'python3 signet.py b.sg')
ls = lines(o)
check('0.1.9.12 series of vectors and tessars: a sample by index, and shown by shape', rc == 0 and len(ls) > 8
      and ls[0].endswith('= [3.0, 4.0], [4.0 + 0.0i, 5.0 - 1.0i], tessar::float 2x1x1x2 (distance, azimuth, altitude, doppler), 1 region')
      and ls[1].endswith('gen.ts! = series::time::tessar::float, 2 samples of 2x1x1x2 (distance, azimuth, altitude, doppler)'), o + e)
check('0.1.9.12 streams of quaternions, tessars and vectors: freeze, $sample, melt', rc == 0 and len(ls) > 8
      and '"values": {"w": [1.0, 1.0, 1.0], "x": [0.0, 0.0, 0.0], "y": [0.0, 0.0, 0.0], "z": [0.0, 0.5, 1.0]}' in ls[2]
      and ls[3].endswith('$sample(gst.tst!) = tessar::float 2x1x1x2 (distance, azimuth, altitude, doppler), 1 region')
      and ls[4].endswith('= series::time::tessar::float, 3 samples of 2x1x1x2 (distance, azimuth, altitude, doppler)')
      and ls[5].endswith('= [2.0, 4.0]') and ls[6].endswith('= tessar::float 2x1x1x2 (distance, azimuth, altitude, doppler), 1 region')
      and ls[7].endswith('= [4.0 + 0.0i, 5.0 - 1.0i]'), o + e)
check('0.1.9.12 a Python module reads a series of vectors and tessars, and a tessar stream', rc == 0
      and 'use.got! = "[5.0, 6.0] Tessar {\'T1\': [(0, 0, 0, 0)]} 2 6.0"' in o, o + e)
big = json.load(open(d + '/big.big.sig'))['value'] if os.path.exists(d + '/big.big.sig') else {}
check('0.1.9.12 a stream of big tessars keeps as many as fit in 4,000,000 cells', big.get('window') == 6 and big.get('count') == 8
      and len(big.get('x', [])) == 6, str({k: big.get(k) for k in ('window', 'count')}))
rc, o, e = sh(d, 'python3 signet.py c.sg')
check('0.1.9.12 a port checks the kind of a series\' samples', rc != 0 and 'want.a takes series::time::tessar::float, got series::time::vector::float (from gen.vs!)' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py p.sg')
check('0.1.9.12 plot draws one sample of a series of tessars', rc != 0 and 'plot draws a series of numbers; for a series::time::tessar::float plot one sample, such as plot(s[last])' in o + e, o + e)
rc, o, e = sh(d, 'python3 signet.py g.sg')
check('0.1.9.12 route merge: series of different kinds don\'t merge', rc != 0 and "can't merge series::time::tessar::float with series::time::vector::float" in o + e, o + e)
KCPP = ('// signet: in series::time::tessar::float::ts, in series::time::vector::float::vs, in series::time::vector::complex::vc, '
        'out series::time::vector::float::vs2, out series::time::tessar::float::ts2, out stream::time::quaternion::qs, out stream::time::tessar::float::tst, out float::sum\n'
        '#include <signet.hpp>\nint main() {\n    auto ts = signet::in<signet::TessarSeries>("ts");\n    auto vs = signet::in<signet::VectorSeries>("vs");\n'
        '    auto vc = signet::in<signet::ComplexVectorSeries>("vc");\n    double sum = 0;\n    for (auto& v : vs.values) for (double e : v) sum += e;\n'
        '    signet::out("sum", sum + ts.values.back().at(1, 0, 0, 1) + ts.values.size() * 1000 + vc.values[1][1].imag() * 100);\n'
        '    signet::VectorSeries o{"time", vs.x, vs.values};\n    o.values[0][0] = 42;\n    signet::out("vs2", o);\n    signet::out("ts2", ts);\n'
        '    signet::QuaternionStream q("qs");\n    for (int k = 0; k < 3; k++) q.write(k, {1, 0, 0, 0.5 * k});\n'
        '    signet::TessarStream t("tst");\n    for (int k = 0; k < 2; k++) t.write(k, ts.values[k]);\n}\n')
if shutil.which('g++'):
    d2 = folder(extra=[('gen.py', KGEN), ('cx.cpp', KCPP), ('a.sg', 'run(gen)\nconnect(gen.ts!, cx.ts)\nconnect(gen.vs!, cx.vs)\nconnect(gen.vc!, cx.vc)\nrun(cx)\n'),
                       ('b.sg', 'echo(cx.sum!)\necho(cx.vs2![0], cx.ts2!)\necho(freeze(cx.qs!)[2], freeze(cx.tst!))\n')])
    sh(d2, 'python3 signet.py a.sg', timeout=300)
    rc, o, e = sh(d2, 'python3 signet.py b.sg')
    ls = lines(o)
    check('0.1.9.12 C++: series of vectors and tessars in and out, quaternion and tessar streams', rc == 0 and len(ls) == 3
          and ls[0].endswith('cx.sum! = 1925.0') and ls[1].endswith('= [42.0, 2.0], series::time::tessar::float, 2 samples of 2x1x1x2 (distance, azimuth, altitude, doppler)')
          and ls[2].endswith('= (1.0, 0.0, 0.0, 1.0), series::time::tessar::float, 2 samples of 2x1x1x2 (distance, azimuth, altitude, doppler)'), o + e)
else:
    results.append(('0.1.9.12 C++ series and streams', None, 'g++ not installed')); print('SKIP 0.1.9.12 C++ series and streams (g++ not installed)')
QSTREAM = {
    'c': ('gcc', '// signet: out stream::time::quaternion::q\n#include <signet.h>\nint main(void) {\n    signet_stream *s = signet_qstream_open("q", "time", 0);\n'
                 '    for (int k = 0; k < 3; k++) { signet_quaternion v = {1, 0, 0, 0.5 * k}; signet_qstream_write(s, k, v); }\n    return 0;\n}\n'),
    'rs': ('rustc', '// signet: out stream::time::quaternion::q\nuse signet::{Stream, Quaternion};\nfn main() {\n    let mut s = Stream::<Quaternion>::new("q", "time", 1024);\n'
                    '    for k in 0..3 { s.write(k as f64, Quaternion { w: 1.0, x: 0.0, y: 0.0, z: 0.5 * k as f64 }); }\n}\n'),
    'f90': ('gfortran', '! signet: out stream::time::quaternion::q\nprogram qf\n  use signet\n  type(signet_stream) :: s\n  integer :: k\n  call signet_stream_open(s, \'q\')\n'
                        '  do k = 0, 2\n    call signet_stream_write(s, dble(k), signet_quaternion(1d0, 0d0, 0d0, 0.5d0 * k))\n  end do\nend program\n'),
    'adb': ('gnatmake', '--  signet: out stream::time::quaternion::q\nwith Signet;\nprocedure Q is\n   S : Signet.Quaternion_Stream := Signet.Open_Quaternion ("q");\nbegin\n'
                        '   for K in 0 .. 2 loop\n      Signet.Write (S, Long_Float (K), (1.0, 0.0, 0.0, 0.5 * Long_Float (K)));\n   end loop;\nend Q;\n'),
    'jl': ('julia', '# signet: out stream::time::quaternion::q\nusing Signet: stream\nusing Quaternions\ns = stream("q")\n'
                    'for k in 0:2\n    write(s, k, Quaternion(1.0, 0.0, 0.0, 0.5 * k))\nend\n')}
for ext, (tool, src) in QSTREAM.items():
    if not shutil.which(tool):
        results.append((f'0.1.9.12 a quaternion stream in q.{ext}', None, f'{tool} not installed')); print(f'SKIP 0.1.9.12 a quaternion stream in q.{ext} ({tool} not installed)')
        continue
    d3 = folder(extra=[(f'q.{ext}', src), ('a.sg', 'run(q)\n'), ('b.sg', 'echo(freeze(q.q!))\n')])
    sh(d3, 'python3 signet.py a.sg', timeout=600)
    rc, o, e = sh(d3, 'python3 signet.py b.sg')
    check(f'0.1.9.12 a quaternion stream in q.{ext}', rc == 0 and '"values": {"w": [1.0, 1.0, 1.0], "x": [0.0, 0.0, 0.0], "y": [0.0, 0.0, 0.0], "z": [0.0, 0.5, 1.0]}' in o, o + e)
KJL = ('# signet: in series::time::tessar::float::ts, in series::time::vector::complex::vc, out stream::time::tessar::float::tst, out text::got\n'
       'using Signet: signals, stream, Tessar\nts, vc = signals.ts, signals.vc\ns = stream("tst")\nfor (k, t) in enumerate(ts.values)\n    write(s, ts.x[k], t)\nend\n'
       'signals.got = "$(length(ts.values)) $(ts.values[2] isa Tessar) $(ts.values[2].values[2, 1, 1, 2]) $(imag(vc.values[2][2]))"\n')
if shutil.which('julia'):
    d4 = folder(extra=[('gen.py', KGEN), ('j.jl', KJL), ('a.sg', 'run(gen)\nconnect(gen.ts!, j.ts)\nconnect(gen.vc!, j.vc)\nrun(j)\n'),
                       ('b.sg', 'echo(j.got!)\necho(freeze(j.tst!))\n')])
    sh(d4, 'python3 signet.py a.sg', timeout=600)
    rc, o, e = sh(d4, 'python3 signet.py b.sg')
    check('0.1.9.12 Julia: a series of tessars and of complex vectors in, a tessar stream out', rc == 0 and 'j.got! = "2 true 4.0 -1.0"' in o
          and '= series::time::tessar::float, 2 samples of 2x1x1x2 (distance, azimuth, altitude, doppler)' in o, o + e)
else:
    results.append(('0.1.9.12 Julia series and streams', None, 'julia not installed')); print('SKIP 0.1.9.12 Julia series and streams (julia not installed)')

# ======== 26.b.0.1.9.13 additions: not in the book's first edition (compiled modules read more) ========
KGEN13 = ('# signet: out series::time::vector::float::vs, out series::time::vector::complex::vc, out series::time::vector::quaternion::vq\n'
          'from signet import signals, Quaternion\n'
          'signals.vs = signals.series([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]], "time", start=0.0, step=0.1)\n'
          'signals.vc = signals.series([[1 + 2j, 3j], [4, 5 - 1j]], "time", x=[0.0, 1.0])\n'
          'signals.vq = signals.series([[Quaternion(1, 0, 0, 0), Quaternion(0, 1, 0, 0)], [Quaternion(0, 0, 1, 0), Quaternion(0, 0, 0, 1)]], "time", x=[0.0, 1.0])\n')
KST13 = ('# signet: out stream::time::complex::cs, out stream::time::quaternion::qs, out stream::time::float::fs, out stream::time::tessar::float::tst, '
         'out stream::time::vector::float::vst, out stream::time::vector::complex::vcs, out stream::time::tessar::complex::tcs\n'
         'from signet import signals, Quaternion\n'
         f'def tess(k):\n    return signals.tessar([[[[float(k), None]]], [[[None, 2.0 * k]]]], {KAX}, {{"T1": [(0, 0, 0, 0)]}})\n'
         'c, q, f, t, v, vc, tc = (signals.stream(n) for n in ("cs", "qs", "fs", "tst", "vst", "vcs", "tcs"))\n'
         'for k in range(3):\n    c.write(k, complex(k, -k)); q.write(k, Quaternion(1, 0, 0, 0.5 * k)); f.write(k, 1.5 * k); t.write(k, tess(k + 1))\n'
         f'    v.write(k, [k, 2 * k]); vc.write(k, [1j * k, 2]); tc.write(k, signals.tessar([[[[1j * k, None]]], [[[None, 2.0]]]], {KAX}))\n')
PORTS13 = ('in series::time::vector::float::vs, in series::time::vector::complex::vc, in series::time::vector::quaternion::vq, '
           'in stream::cs, in stream::qs, in stream::fs, out text::got')
WIRE13 = ''.join(f'connect(gen.{p}!, m.{p})\n' for p in ('vs', 'vc', 'vq')) + ''.join(f'connect(gst.{p}!, m.{p})\n' for p in ('cs', 'qs', 'fs')) + 'run(m)\necho(m.got!)\n'
F90FMT = '(I0,1X,I0,1X,F3.1,"|",F4.1,"|",F3.1,"|",I0,1X,F3.1,"|",F3.1,"|",F3.1,1X,F3.1)'
READ13 = {
    'c': ('gcc', f'// signet: {PORTS13}\n#include <signet.h>\n#include <stdio.h>\nint main(void) {{\n'
                 '    signet_vseries vs = signet_get_vseries("vs");\n    signet_cvseries vc = signet_get_cvseries("vc");\n    signet_qvseries vq = signet_get_qvseries("vq");\n'
                 '    signet_stream_in *cs = signet_get_stream("cs"), *qs = signet_get_stream("qs"), *fs = signet_get_stream("fs");\n'
                 '    double t, f; signet_complex z; signet_quaternion q;\n    int n = 0; while (signet_cstream_next(cs, &t, &z)) n++;\n'
                 '    signet_qstream_latest(qs, &t, &q); signet_cstream_latest(fs, &t, &z); signet_stream_latest(fs, &t, &f);\n    char b[200];\n'
                 '    snprintf(b, sizeof b, "%zu %zu %g|%g|%g|%d %g|%g|%g %g", vs.n, vs.m, vs.values[2 * vs.m + 1], vc.values[vc.m + 1].im, vq.values[vq.m + 1].z, n, q.z, z.re, f, t);\n'
                 '    signet_put_text("got", b, "");\n    return 0;\n}\n', '"3 2 6|-1|1|3 1|3|3 2"'),
    'rs': ('rustc', f'// signet: {PORTS13}\nuse signet::*;\nfn main() {{\n    let vs = get_vec_series("vs");\n    let vc = get_vec_complex_series("vc");\n'
                    '    let vq = get_vec_quaternion_series("vq");\n    let n = get_complex_stream("cs").count();\n    let q = get_quaternion_stream("qs").latest().unwrap().1;\n'
                    '    let z = get_complex_stream("fs").latest().unwrap().1;\n    let f = get_stream("fs").latest().unwrap();\n'
                    '    let got = format!("{} {} {}|{}|{}|{} {}|{}|{} {}", vs.values.len(), vs.values[0].len(), vs.values[2][1], vc.values[1][1].im, vq.values[1][1].z, n, q.z, z.re, f.1, f.0);\n'
                    '    put("got", got.as_str(), "");\n}\n', '"3 2 6|-1|1|3 1|3|3 2"'),
    'f90': ('gfortran', f'! signet: {PORTS13}\nprogram m\n  use signet\n  type(signet_vseries) :: vs\n  type(signet_cvseries) :: vc\n  type(signet_qvseries) :: vq\n'
                        '  type(signet_stream_in) :: cs, qs, fs\n  real(8) :: t, f\n  complex(8) :: z\n  type(signet_quaternion) :: q\n  integer :: n\n  character(200) :: b\n'
                        "  call signet_get('vs', vs)\n  call signet_get('vc', vc)\n  call signet_get('vq', vq)\n"
                        "  call signet_get_stream('cs', cs)\n  call signet_get_stream('qs', qs)\n  call signet_get_stream('fs', fs)\n"
                        '  n = 0\n  do while (signet_stream_next(cs, t, z))\n    n = n + 1\n  end do\n'
                        '  if (.not. signet_stream_latest(qs, t, q)) stop 1\n  if (.not. signet_stream_latest(fs, t, z)) stop 1\n  if (.not. signet_stream_latest(fs, t, f)) stop 1\n'
                        f"  write (b, '{F90FMT}') size(vs%values, 2), size(vs%values, 1), &\n"
                        '    vs%values(2, 3), aimag(vc%values(2, 2)), vq%values(2, 2)%z, n, q%z, real(z), f, t\n'
                        "  call signet_put('got', trim(b))\nend program\n", '"3 2 6.0|-1.0|1.0|3 1.0|3.0|3.0 2.0"'),
    'adb': ('gnatmake', f'--  signet: {PORTS13}\nwith Signet; use Signet;\nwith Ada.Numerics.Long_Complex_Types; use Ada.Numerics.Long_Complex_Types;\nprocedure M is\n'
                        '   VS : constant Vector_Series := Get_Vector_Series ("vs");\n   VC : constant Complex_Vector_Series := Get_Complex_Vector_Series ("vc");\n'
                        '   VQ : constant Quaternion_Vector_Series := Get_Quaternion_Vector_Series ("vq");\n   CS : Stream_In := Get_Stream ("cs");\n'
                        '   QS : constant Stream_In := Get_Stream ("qs");\n   FS : constant Stream_In := Get_Stream ("fs");\n   T, F : Long_Float;\n'
                        '   Z : Signet.Complex;\n   Q : Quaternion;\n   N : Natural := 0;\n'
                        "   function Img (X : Long_Float) return String is (Integer'Image (Integer (X * 10.0)));\nbegin\n"
                        '   while Next (CS, T, Z) loop\n      N := N + 1;\n   end loop;\n'
                        '   if not Latest (QS, T, Q) or else not Latest (FS, T, Z) or else not Latest (FS, T, F) then\n      raise Program_Error;\n   end if;\n'
                        "   Put (\"got\", Natural'Image (VS.N) & Natural'Image (VS.M) & Img (VS.Values (3, 2)) & \"|\" & Img (Im (VC.Values (2, 2))) & \"|\"\n"
                        "        & Img (VQ.Values (2, 2).Z) & \"|\" & Natural'Image (N) & Img (Q.Z) & \"|\" & Img (Re (Z)) & \"|\" & Img (F) & Img (T));\nend M;\n",
            '" 3 2 60|-10| 10| 3 10| 30| 30 20"')}
for ext, (tool, src, want) in READ13.items():
    if not shutil.which(tool):
        results.append((f'0.1.9.13 m.{ext} reads vector series and complex and quaternion streams', None, f'{tool} not installed'))
        print(f'SKIP 0.1.9.13 m.{ext} reads vector series and complex and quaternion streams ({tool} not installed)')
        continue
    d5 = folder(extra=[('gen.py', KGEN13), ('gst.py', KST13), (f'm.{ext}', src), ('a.sg', 'run(gen)\nrun(gst)\n'), ('b.sg', WIRE13)])
    sh(d5, 'python3 signet.py a.sg')
    rc, o, e = sh(d5, 'python3 signet.py b.sg', timeout=600)
    check(f'0.1.9.13 m.{ext} reads vector series and complex and quaternion streams', rc == 0 and f'm.got! = {want}' in o, o + e)
KCPP13 = ('// signet: in stream::qs, in stream::tst, in stream::vst, in stream::cs, in stream::vcs, in stream::tcs, out text::got\n'
          '#include <signet.hpp>\n#include <cstdio>\nint main() {\n'
          '    auto qs = signet::in<signet::QuaternionStreamIn>("qs");\n    auto ts = signet::in<signet::TessarStreamIn>("tst");\n'
          '    auto vs = signet::in<signet::VectorStreamIn>("vst");\n    auto cs = signet::in<signet::ComplexStreamIn>("cs");\n'
          '    auto vc = signet::in<signet::ComplexVectorStreamIn>("vcs");\n    auto tc = signet::in<signet::TessarStreamIn>("tcs");\n'
          '    double t; signet::Quaternion q; signet::Tessar g, h; std::vector<double> v; signet::Complex z; std::vector<signet::Complex> w;\n'
          '    int n = 0; while (qs.next(t, q)) n++;\n    ts.latest(t, g); vs.latest(t, v); cs.latest(t, z); vc.latest(t, w); tc.latest(t, h);\n    char b[300];\n'
          '    std::snprintf(b, sizeof b, "%d %g|%g %s %zu %g|%g %g|%g %g|%g %g|%d %g %g", n, q.z, t, g.regions().at(0).c_str(), g.cells.size(), g.at(1, 0, 0, 1),\n'
          '                  v[0], v[1], z.real(), z.imag(), w[0].imag(), w[1].real(), h.is_complex(), h.cat(0, 0, 0, 0).imag(), g.support("distance")[1]);\n'
          '    signet::out("got", std::string(b));\n}\n')
KLIVE = ('# signet: out stream::time::tessar::float::f\nfrom signet import signals\nimport time\ns = signals.stream("f")\n'
         f'for k in range(5):\n    s.write(0.1 * k, signals.tessar([[[[float(k), None]]], [[[None, 1.0]]]], {KAX}))\n    time.sleep(0.2)\n')
KFOLLOW = ('// signet: in stream::time::tessar::float::f, out text::got\n#include <signet.hpp>\nint main() {\n'
           '    auto f = signet::in<signet::TessarStreamIn>("f");\n    double t; signet::Tessar g; std::string s;\n'
           '    while (f.next(t, g)) s += std::to_string((int)g.at(0, 0, 0, 0));\n    signet::out("got", s);\n}\n')
KWRONG = ('// signet: in stream::f, out text::got\n#include <signet.hpp>\nint main() {\n    auto f = signet::in<signet::VectorStreamIn>("f");\n'
          '    double t; std::vector<double> v;\n    f.latest(t, v);\n    signet::out("got", std::string("no"));\n}\n')
if shutil.which('g++'):
    d6 = folder(extra=[('gst.py', KST13), ('rd.cpp', KCPP13), ('live.py', KLIVE), ('follow.cpp', KFOLLOW), ('wrong.cpp', KWRONG),
                       ('a.sg', 'run(gst)\n'),
                       ('b.sg', ''.join(f'connect(gst.{p}!, rd.{p})\n' for p in ('qs', 'tst', 'vst', 'cs', 'vcs', 'tcs')) + 'run(rd)\necho(rd.got!)\n'),
                       ('l.sg', 'run(live)\nconnect(live.f!, follow.f)\nrun(follow)\necho(follow.got!)\n'),
                       ('w.sg', 'connect(live.f!, wrong.f)\nrun(wrong)\n')])
    sh(d6, 'python3 signet.py a.sg')
    rc, o, e = sh(d6, 'python3 signet.py b.sg', timeout=300)
    check('0.1.9.13 C++ reads every stream kind: quaternion, complex, vectors, tessars real and complex', rc == 0
          and 'rd.got! = "3 1|2 T1 4 6|2 4|2 -2|2 2|1 2 2"' in o, o + e)
    rc, o, e = sh(d6, 'python3 signet.py l.sg', timeout=300)
    check('0.1.9.13 C++ follows a tessar stream while it is written', rc == 0 and 'follow.got! = "01234"' in o, o + e)
    rc, o, e = sh(d6, 'python3 signet.py w.sg', timeout=300)
    check('0.1.9.13 C++ names a stream read as the wrong kind', rc != 0 and 'live.f.sig is stream::time::tessar::float, not a stream of vector::float' in o + e, o + e)
else:
    results.append(('0.1.9.13 C++ stream inputs', None, 'g++ not installed')); print('SKIP 0.1.9.13 C++ stream inputs (g++ not installed)')

# ======== 26.b.0.1.9.15: an unconnected input's [] default takes its port's type ========
KEMPTY = ('// signet: in vector::float::v = [], in vector::int::n = [], out text::got\n#include <signet.hpp>\nint main() {\n'
          '    auto v = signet::in<std::vector<double>>("v");\n    auto n = signet::in<std::vector<long long>>("n");\n'
          '    signet::out("got", std::to_string(v.size()) + std::to_string(n.size()));\n}\n')
if shutil.which('g++'):
    d7 = folder(extra=[('empty.cpp', KEMPTY), ('e.sg', 'run(empty)\necho(empty.got!)\n')])
    rc, o, e = sh(d7, 'python3 signet.py e.sg', timeout=300)
    check('0.1.9.15 C++ reads an unconnected [] default as an empty vector of its type', rc == 0 and 'empty.got! = "00"' in o, o + e)
else:
    results.append(('0.1.9.15 C++ [] defaults', None, 'g++ not installed')); print('SKIP 0.1.9.15 C++ [] defaults (g++ not installed)')

# ======== 26.b.0.1.9.16: a C++ module reads a bus, field by field ========
KSRC = ('// signet: out float::x, out vector::float::v\n#include <signet.hpp>\nint main() {\n'
        '    signet::out("x", 2.5);\n    signet::out("v", std::vector<double>{1, 2, 3});\n}\n')
KBUS = ('// signet: in bus::b, out text::got\n#include <signet.hpp>\nint main() {\n    auto b = signet::in<signet::Bus>("b");\n'
        '    std::string m = "none";\n    try { b.in<double>("nope"); } catch (const std::runtime_error& e) { m = e.what(); }\n'
        '    signet::out("got", std::to_string(b.in<double>("src.x")) + "|" + std::to_string(b.in<std::vector<double>>("src.v").size()) + "|"\n'
        '                + b.in<std::string>("s") + "|" + std::to_string(b.fields().size()) + "|" + m);\n}\n')
if shutil.which('g++'):
    d8 = folder(extra=[('src.cpp', KSRC), ('rd.cpp', KBUS),
                       ('b.sg', "run(src)\nlet s = 'hi'\nconnect(multiplex(src.x!, src.v!, s), rd.b)\nrun(rd)\necho(rd.got!)\n")])
    rc, o, e = sh(d8, 'python3 signet.py b.sg', timeout=300)
    check('0.1.9.16 C++ reads a bus: each field as its type, the fields listed, a missing one named',
          rc == 0 and 'rd.got! = "2.500000|3|hi|3|bus b has no field nope"' in o, o + e)
else:
    results.append(('0.1.9.16 C++ bus', None, 'g++ not installed')); print('SKIP 0.1.9.16 C++ bus (g++ not installed)')

# ======== 26.b.0.1.9.17: messages write Signals with !, an input named input reads clearly, the Tetra plot theme ========
PROBE = '# signet: in float::input, out float::y\nimport signet\nsignet.out("y", signet.get("input") * 2)\n'
d9 = folder(extra=[('probe.py', PROBE), ('a.sg', 'run(probe)\n'), ('b.sg', 'connect(probe.y, probe.input)\nrun(probe)\n'),
                   ('c.sg', 'connect(probe.input, probe.input)\nrun(probe)\n'), ('t.sg', "plot(1.0, [theme='tetra'])\n")])
for f, msg in (('a.sg', 'nothing is connected to probe.input, which probe needs'),
               ('b.sg', "probe.y isn't a Signal; write probe.y! for probe's output"),
               ('c.sg', "read probe's output as probe.<output>! (probe writes y)")):
    rc, o, e = sh(d9, f'python3 signet.py {f}')
    check(f'0.1.9.17 message: {msg}', rc != 0 and msg in o + e and '.sig' not in o + e, o + e)
rc, o, e = sh(d9, f'"{sys.executable}" -c "import json, signet; print(json.dumps(signet.plots(open(\'t.sg\').read())))"')
check("0.1.9.17 plot theme 'tetra' reads as Tetra", rc == 0 and json.loads(o)[0]['options'] == {'theme': 'Tetra'}, o + e)
check('0.1.9.17 plot.js draws Tetra in its four colors', all(c in open(SIG, encoding='utf-8').read()
      for c in ('Tetra:  {paper: "#060B16", ink: "#FFB000"', '"#20A1D8", "#02B7AA", "#FF00FF"')), 'no Tetra in THEMES')

# ======== 26.b.0.1.9.18: fixes from an independent review ========
rc, o, e = run_sg("echo(1 ** 4096 befits 1, round(0.49999999999999994), round(-0.5), round(4503599627370497.0))\n")
check('0.1.9.18 a power past 4095 is a float; round takes halves away from zero, exactly',
      rc == 0 and o.strip().endswith('= false, 0, -1, 4503599627370497'), o + e)
rc, o, e = run_sg("let quaternion::q = (1, 0, 0, 0)\nlet m = [1.0, 2.0; 3.0, 4.0]\nlet matrix::float::g = m\n"
                  "echo(1.0 befits q, 2i befits q, q befits 1.0, g befits g)\n")
check('0.1.9.18 befits: reals and complexes fit a quaternion; a matrix fits its own type', rc == 0 and o.strip().endswith('= true, true, false, true'), o + e)
rc, o, e = run_sg("let k = 5\nfunction f(x)\n  for k = 1:3\n  next k\n  return x\nend function\necho(k)\n", '--check')
check("0.1.9.18 a function's loop can't take a global's name, as at run time", rc != 0 and 'line 3: k is already declared' in o + e
      and 'unknown name' not in o + e, o + e)
GRIDIN = '# signet: in matrix::float::m, out float::y\nfrom signet import signals\nsignals.y = 1.0\n'
BIG = '# signet: out matrix::float::m\nimport numpy as np\nfrom signet import signals\nsignals.m = signals.matrix(np.zeros((2001, 2000)), [("r", list(range(2001))), ("c", list(range(2000)))])\n'
HUGE = ('# signet: out matrix::float::m\nfrom signet import signals\nrow = [0.0] * 4000\n'      # rows shared: 16,004,000 cells, little memory
        'signals.m = signals.matrix([row] * 4001, [("r", list(range(4001))), ("c", list(range(4000)))])\n')
BR = '# signet: out float::bridge\nfrom signet import signals\n'
d10 = folder(extra=[('gridin.py', GRIDIN), ('big.py', BIG), ('huge.py', HUGE), ('br.py', BR), ('a.sg', 'connect(3, gridin.m)\nrun(gridin)\n'),
                    ('b.sg', 'connect([1.0, 2.0; 3.0, 4.0], gridin.m)\nrun(gridin)\n'), ('c.sg', 'run(big)\n'), ('d.sg', 'run(br)\n'),
                    ('e.sg', 'run(huge)\n')])
rc, o, e = sh(d10, 'python3 signet.py a.sg --check')
check('0.1.9.18 --check stops an int wired to a matrix:: port', rc != 0 and 'line 1: gridin.m takes matrix::float, got int' in o + e, o + e)
rc, o, e = sh(d10, 'python3 signet.py b.sg --check')
check('0.1.9.18 --check passes a 2-D vector to a matrix:: port', rc == 0, o + e)
rc, o, e = sh(d10, 'python3 signet.py d.sg --check')
check("0.1.9.18 a helper's own name (bridge) can't be a port name", rc != 0 and 'bridge can\'t be a port name' in o + e, o + e)
try:
    import numpy  # noqa: F401
    rc, o, e = sh(d10, 'python3 signet.py c.sg')
    check('27.1.0.1 the Python helper writes a grid past the old 4,000,000 cells', rc == 0, o + e)
except ImportError:
    results.append(('0.1.9.18 helper cell cap', None, 'numpy not installed')); print('SKIP 0.1.9.18 helper cell cap (numpy not installed)')
rc, o, e = sh(d10, 'python3 signet.py e.sg')
check('27.1.0.1 the Python helper refuses a grid past Signet\'s 16,000,000 cells', rc != 0 and 'at most 16,000,000 cells' in o + e, o + e)
rc, o, e = sh(REL, f'"{sys.executable}" -c "import signet; signet.run_module_code(\'echo(x, ~b)\', '
                   f'{{\'x\': {{\'value\': None, \'type\': \'float\'}}, \'b\': {{\'value\': 5, \'type\': \'bits::4\'}}}}, \'m.\')"')
check('0.1.9.18 run_module_code reads a float NaN and bits as a .sig does', rc == 0 and o.strip().endswith('x, ~b = null, bits::4::1010'), o + e)
SRC = '# signet: out series::time::volts\nfrom signet import signals\nsignals.volts = signals.series([1.0, 2.0, 3.0], domain="time", start=0.0, step=0.001)\n'
PASS = '# signet: in series::time::v, out series::time::trace\nfrom signet import signals\nsignals.trace = signals.v\n'
BUSIN = '# signet: in bus::b, out series::time::trace\nfrom signet import signals\nsignals.trace = signals.b["log1.trace"]\n'
W = 'celerity(1000)\ncelerity(log1, 10)\ncelerity(log2, {k})\nrun(sensor)\nconnect(sensor.volts!, log1.v)\nrun(log1)\nconnect(sensor.volts!, log2.v)\n' \
    'run(log2)\nconnect(multiplex(log1.trace!, log2.trace!), add.b)\nrun(add)\necho(proper(add.trace!))\n'
d11 = folder(extra=[('sensor.py', SRC), ('log1.py', PASS), ('log2.py', PASS), ('add.py', BUSIN), ('s.sg', W.format(k=10)), ('t.sg', W.format(k=20))])
rc, o, e = sh(d11, 'python3 signet.py s.sg')
check('0.1.9.18 proper: two Signals each stretched x100 into one input are x100, not x10000', rc == 0 and '"step": 0.001}' in o, o + e)
rc, o, e = sh(d11, 'python3 signet.py t.sg')
check('0.1.9.18 proper: an input whose Signals were stretched differently stops', rc != 0
      and 'its input b combines Signals stretched by different amounts (x50, x100)' in o + e, o + e)
MKC = '# signet: out tessar::complex::t\nimport numpy as np\nfrom signet import signals\nv = np.full((2, 2, 1, 1), np.nan, dtype=complex)\n' \
      'v[0, 0, 0, 0] = 1\nv[1, 0, 0, 0] = 10j\nsignals.t = signals.tessar(v, [("d", [0.0, 1.0], "m"), ("a", [0.0, 1.0]), ("e", [0.0]), ("v", [0.0])])\n'
PK = '// signet: in tessar::complex::t, out float::p\n#include <signet.hpp>\nint main() {\n    auto t = signet::in<signet::Tessar>("t");\n' \
     '    signet::out("p", t.peak("d") + 10 * t.support("d")[1]);\n    return 0;\n}\n'
if shutil.which('g++'):
    try:
        import numpy  # noqa: F401
        d12 = folder(extra=[('mk.py', MKC), ('pk.cpp', PK), ('w.sg', "run(mk)\nconnect(mk.t!, pk.t)\nrun(pk)\necho(pk.p!, peak(mk.t!, 'd'))\n")])
        rc, o, e = sh(d12, 'python3 signet.py w.sg', timeout=300)
        check("0.1.9.18 C++ peak and support weigh a complex cell by its magnitude, as Signet does", rc == 0 and o.strip().endswith('= 16.0, 1.0'), o + e)
    except ImportError:
        results.append(('0.1.9.18 C++ complex peak', None, 'numpy not installed')); print('SKIP 0.1.9.18 C++ complex peak (numpy not installed)')
else:
    results.append(('0.1.9.18 C++ complex peak', None, 'g++ not installed')); print('SKIP 0.1.9.18 C++ complex peak (g++ not installed)')
check('0.1.9.18 the plot page weighs a complex cell by its magnitude', 'Math.hypot(r, q === null ? 0 : q)' in open(SIG, encoding='utf-8').read(), '')
check('0.1.9.18 the ALGOL 68 helper quotes what it hands the shell', "PROC signet shell quote" in open(SIG, encoding='utf-8').read()
      and "system (\"rm -f '\" + tmp" not in open(SIG, encoding='utf-8').read(), '')

# ======== Docs: the Commands section lists every word Signet builds (after 26.b.0.1.9.7) ========
rc, o, e = sh(REL, f'"{sys.executable}" -c "import signet; print(\' \'.join(sorted(signet._KEYWORDS | signet._TYPE_WORDS | set(signet._BUILTINS))))"')
unbuilt = {'while', 'per', 'interchange', 'fixed', 'units', 'real'}  # reserved for a future version; real:: is gone
words = set(o.split()) - unbuilt
for doc, start, end in (('README.md', '## Commands', '## Visualizing a system'),
                        ('documentation/index.html', 'id="commands"', 'id="visualizing-a-system"')):
    text = open(os.path.join(REL, doc), encoding='utf-8').read()
    sec = text[text.find(start):text.find(end)] if start in text else ''
    missing = sorted(w for w in words if not re.search(r'(?<![A-Za-z0-9_])' + re.escape(w) + r'(?![A-Za-z0-9_])', sec))
    check(f'docs: {doc} Commands lists every built word', rc == 0 and len(words) > 100 and not missing, 'missing: ' + ', '.join(missing) + e)

ok = sum(1 for r in results if r[1]); bad = [r for r in results if r[1] is False]; skip = [r for r in results if r[1] is None]
print(f'\n{ok} passed, {len(bad)} failed, {len(skip)} skipped')
sys.exit(1 if bad else 0)
