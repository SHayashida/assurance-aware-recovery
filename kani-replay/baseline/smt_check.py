#!/usr/bin/env python3
"""SMT checks of reduced obligations using the native Z3 C API (not Kani/Dafny)."""
import ctypes as c, ctypes.util, json, pathlib
lib=ctypes.util.find_library('z3')
if not lib: raise SystemExit('libz3 required')
z=c.CDLL(lib)
z.Z3_mk_config.restype=c.c_void_p
z.Z3_mk_context.argtypes=[c.c_void_p];z.Z3_mk_context.restype=c.c_void_p
z.Z3_eval_smtlib2_string.argtypes=[c.c_void_p,c.c_char_p];z.Z3_eval_smtlib2_string.restype=c.c_char_p
z.Z3_del_config.argtypes=[c.c_void_p];z.Z3_del_context.argtypes=[c.c_void_p]
z.Z3_get_full_version.restype=c.c_char_p
root=pathlib.Path(__file__).parent
queries=[]
def add(case,name,decl,bad,expect):
    queries.append(dict(case=case,name=name,smtlib='(set-option :timeout 5000)\n'+decl+'\n(assert '+bad+')\n(check-sat)\n'+('(get-model)\n' if expect=='sat' else ''),expected=expect))
# #622: unbounded integer formulas on degenerate modulus; parity impossibility via the
# arithmetic equation for an inverse modulo an even m (x*y - k*m is even).
d='(declare-const x Int)(declare-const m Int)(declare-const y Int)'
add('622','old rejects documented reachable call',d,'(and (= x 0) (= m 1) (= (mod x 2) 0))','sat')
add('622','guard rejects that call',d,'(and (= x 0) (= m 1) (not (or (= m 1) (distinct (mod x 2) 0))))','unsat')
add('622','old post impossible at modulus one',d,'(and (= m 1) (= (mod (* x y) m) 1))','unsat')
add('622','new post can fail at modulus one',d,'(and (= m 1) (distinct (mod (* x y) m) (mod 1 m)))','unsat')
add('622','blanket admission includes even noninvertible example',d,'(and (= x 0) (= m 2) (not (= (mod (* x y) m) (mod 1 m))))','sat')
add('622','even integer equals one','(declare-const t Int)','(= (* 2 t) 1)','unsat')
# #625: propositional abstraction; a = same-allocation satisfied, z = zero offset, t = ZST.
d='(declare-const z Bool)(declare-const t Bool)(declare-const a Bool)(declare-const r Bool)'
add('625','old rejects safe zero-offset case',d,'(and (or z t a) (not (or t a)))','sat')
add('625','guard excludes reference domain',d,'(and (or z t a) (not (or z t a)))','unsat')
add('625','blanket admits outside reference domain',d,'(not (or z t a))','sat')
add('625','guarded pre with old post undefined on admitted allocationless case',d,'(and (or z t a) (not t) (not a))','sat')
add('625','guarded post undefined on reference domain',d,'(and (or z t a) (not z) (not t) (not a))','unsat')
add('625','dropped post permits forbidden result',d,'(and (or z t a) (not (or z t r)))','sat')
# #627: unbounded nonnegative lengths; dereference validity is a separate Boolean.
d='(declare-const n Int)(declare-const r Int)(declare-const valid Bool)'
add('627','old contract evaluation undefined',d,'(and (>= n 0) (>= r 0) (= n r) (not valid))','sat')
add('627','metadata equality violates reference',d,'(and (>= n 0) (>= r 0) (= n r) (distinct n r))','unsat')
add('627','deleted post permits wrong metadata',d,'(and (>= n 0) (>= r 0) (distinct n r))','sat')
# controlled Trend/Percent domain only, not arithmetic result or full source verification.
d='(declare-const s Int)'
for name,bad,expect in [('original','(and (distinct s 0) (not (> s 0)))','sat'),('caller-strengthening-local','(and (> s 0) (not (> s 0)))','unsat'),('caller-strengthening-client','(and (distinct s 0) (not (> s 0)))','sat'),('callee-weakening','(and (distinct s 0) (not (distinct s 0)))','unsat'),('guarded-implementation','(and (distinct s 0) (not (or (< s 0) (> s 0))))','unsat')]:add('Trend',name,d,bad,expect)
for q in queries:
    cfg=z.Z3_mk_config(); ctx=z.Z3_mk_context(cfg);z.Z3_del_config(cfg)
    try: out=z.Z3_eval_smtlib2_string(ctx,q['smtlib'].encode()).decode().strip()
    finally: z.Z3_del_context(ctx)
    q['output']=out;q['status']=out.splitlines()[0]
    assert q['status']==q['expected'],q
(root/'smt_results.json').write_text(json.dumps(dict(version=z.Z3_get_full_version().decode(),queries=queries),indent=2)+'\n')
print(z.Z3_get_full_version().decode(),len(queries),'queries:',sum(q['status']=='sat' for q in queries),'sat,',sum(q['status']=='unsat' for q in queries),'unsat; 0 unexpected')
