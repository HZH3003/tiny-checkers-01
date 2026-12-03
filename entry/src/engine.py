# Tiny checkers engine: negamax alpha-beta + TT + capture quiescence,
# fixed node budget per move (deterministic: no clock, no randomness).
import json, os, sys, urllib.request, urllib.error

U = os.environ.get("MAKEFUN_ENV_URL") or sys.exit("no env")

def post(p, b):
    r = urllib.request.Request(U + p, data=json.dumps(b).encode(),
                               headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(r) as x:
            return json.load(x)
    except urllib.error.HTTPError as e:
        sys.exit(p + " " + str(e.code))

FILES = "abcdefgh"

# squares 0..31, rank=i//4, file=(i%4)*2+(rank%2); dirs (dr,df):
# 0:(+1,-1) 1:(+1,+1) 2:(-1,-1) 3:(-1,+1)
STEP = []
JUMP = []
for i in range(32):
    r, f = i // 4, (i % 4) * 2 + (i // 4) % 2
    st, ju = [], []
    for dr, df in ((1, -1), (1, 1), (-1, -1), (-1, 1)):
        r1, f1 = r + dr, f + df
        st.append(r1 * 4 + f1 // 2 if 0 <= r1 < 8 and 0 <= f1 < 8 and (r1 + f1) % 2 == 0 else -1)
        r2, f2 = r + 2 * dr, f + 2 * df
        ju.append(r2 * 4 + f2 // 2 if 0 <= r2 < 8 and 0 <= f2 < 8 and (r2 + f2) % 2 == 0 else -1)
    STEP.append(tuple(st))
    JUMP.append(tuple(ju))

# per-square (step, jump) pairs: kings all 4 dirs, men forward 2 only
DJ = []
DB = []
DW = []
for i in range(32):
    DJ.append(tuple((STEP[i][d], JUMP[i][d]) for d in range(4)))
    DB.append(tuple((STEP[i][d], JUMP[i][d]) for d in (0, 1)))
    DW.append(tuple((STEP[i][d], JUMP[i][d]) for d in (2, 3)))

# piece codes: 0 empty, 1 black man, 2 black king, 3 white man, 4 white king
PM = [0] * 32
PK = [0] * 32
for i in range(32):
    r, f = i // 4, (i % 4) * 2 + (i // 4) % 2
    PM[i] = (0, 0, 2, 4, 7, 11, 16, 0)[r] + (3 if 2 <= r <= 5 and 2 <= f <= 5 else 0) + (-1 if f == 0 or f == 7 else 0) + (8 if r == 0 and f in (2, 6) else 4 if r == 0 and f == 4 else 0)
    PK[i] = 3 * (min(f, 7 - f) + min(r, 7 - r)) - 6

MATE = 10000
NODES = 16000
TT = {}
KILL = {}
HIST = {}
nodes = 0

def ev(b):
    mat = 0
    pos = 0
    n = 0
    for i, p in enumerate(b):
        if p == 1:
            mat += 100
            pos += PM[i]
            n += 1
        elif p == 2:
            mat += 130
            pos += PK[i]
            n += 1
        elif p == 3:
            mat -= 100
            pos -= PM[31 - i]
            n += 1
        elif p == 4:
            mat -= 130
            pos -= PK[31 - i]
            n += 1
    return mat + pos + int(mat * (24 - n) / 96)

def jumps(b, i, s, path, out):
    p = b[i]
    dirs = DJ[i] if p % 2 == 0 else DB[i] if s == 1 else DW[i]
    moved = False
    for m, t in dirs:
        if m < 0:
            continue
        q = b[m]
        if q and (q > 2) == (s == 1):
            if t >= 0 and b[t] == 0:
                moved = True
                b[i] = 0
                b[m] = 0
                b[t] = p
                if (s == 1 and t >= 28) or (s == -1 and t < 4):
                    out.append(path + (t,))
                else:
                    jumps(b, t, s, path + (t,), out)
                b[i] = p
                b[m] = q
                b[t] = 0
    if not moved and len(path) > 1:
        out.append(path)

def caps(b, s):
    out = []
    for i, p in enumerate(b):
        if p and (p > 2) != (s == 1):
            jumps(b, i, s, (i,), out)
    return out

def gen(b, s):
    if not hascap(b, s):
        out = []
        for i, p in enumerate(b):
            if p and (p > 2) != (s == 1):
                for m, t in (DJ[i] if p % 2 == 0 else DB[i] if s == 1 else DW[i]):
                    if m >= 0 and b[m] == 0:
                        out.append((i, m))
        return out
    return caps(b, s)

def iscap(m):
    return len(m) > 2 or abs((m[1] // 4) - (m[0] // 4)) == 2

def mid(a, c):
    ra, fa = a // 4, (a % 4) * 2 + (a // 4) % 2
    rc, fc = c // 4, (c % 4) * 2 + (c // 4) % 2
    return ((ra + rc) // 2) * 4 + (((fa + fc) // 2) >> 1)

MIDT = [-1] * 1024
for a in range(32):
    for c in range(32):
        if abs((c // 4) - (a // 4)) == 2:
            MIDT[a * 32 + c] = mid(a, c)

def apply(b, path):
    nb = b[:]
    p = nb[path[0]]
    nb[path[0]] = 0
    for a, c in zip(path, path[1:]):
        if abs((c // 4) - (a // 4)) == 2:
            nb[MIDT[a * 32 + c]] = 0
    last = path[-1]
    if p == 1 and last >= 28:
        p = 2
    elif p == 3 and last < 4:
        p = 4
    nb[last] = p
    return nb

def capval(b, path):
    v = 0
    for a, c in zip(path, path[1:]):
        if abs((c // 4) - (a // 4)) == 2:
            v += 130 if b[MIDT[a * 32 + c]] % 2 == 0 else 100
    return v

def order(b, s, moves, tt, ply):
    kl = KILL.get(ply, ())
    hs = 0 if s == 1 else 1024
    def sc(m):
        v = 0
        if m == tt:
            v += 100000
        if len(m) > 2 or abs((m[1] // 4) - (m[0] // 4)) == 2:
            v += 1000
            for a, c in zip(m, m[1:]):
                if abs((c // 4) - (a // 4)) == 2:
                    v += 130 if b[MIDT[a * 32 + c]] % 2 == 0 else 100
        p = b[m[0]]
        if (p == 1 and m[-1] >= 28) or (p == 3 and m[-1] < 4):
            v += 500
        if m in kl:
            v += 800
        h = HIST.get(hs + (m[0] << 5) + m[-1], 0)
        v += h if h < 700 else 700
        return v
    return sorted(moves, key=sc, reverse=True)

class Abort(Exception):
    pass

def hascap(b, s):
    for i, p in enumerate(b):
        if p and (p > 2) != (s == 1):
            for m, t in (DJ[i] if p % 2 == 0 else DB[i] if s == 1 else DW[i]):
                if m >= 0 and t >= 0 and b[m] and (b[m] > 2) == (s == 1) and b[t] == 0:
                    return True
    return False

def hasmove(b, s):
    for i, p in enumerate(b):
        if p and (p > 2) != (s == 1):
            for m, t in (DJ[i] if p % 2 == 0 else DB[i] if s == 1 else DW[i]):
                if m >= 0 and b[m] == 0:
                    return True
    return False

def qs(b, s, alpha, beta, ply, qd):
    global nodes
    nodes += 1
    if nodes > NODES:
        raise Abort
    if not hascap(b, s):
        if not hasmove(b, s):
            return -MATE + ply
        return s * ev(b)
    if qd > 12:
        return s * ev(b)
    moves = caps(b, s)
    stand = s * ev(b)
    if stand >= beta:
        return beta
    a = alpha if alpha > stand else stand
    for m in order(b, s, moves, None, ply):
        v = -qs(apply(b, m), -s, -beta, -a, ply + 1, qd + 1)
        if v > a:
            a = v
            if a >= beta:
                break
    return a

def search(b, s, depth, alpha, beta, ply):
    global nodes
    nodes += 1
    if nodes > NODES:
        raise Abort
    key = (bytes(b), s)
    ent = TT.get(key)
    tt = None
    if ent and ent[0] >= depth:
        tt = ent[3]
        if ent[1] == 0:
            return ent[2]
        if ent[1] == 1 and ent[2] >= beta:
            return ent[2]
        if ent[1] == 2 and ent[2] <= alpha:
            return ent[2]
    moves = gen(b, s)
    if not moves:
        return -MATE + ply
    if depth <= 0:
        return qs(b, s, alpha, beta, ply, 0)
    ms = order(b, s, moves, tt, ply)
    best = -MATE
    bestm = ms[0]
    a = alpha
    ao = alpha
    for i, m in enumerate(ms):
        nb = apply(b, m)
        if i == 0:
            v = -search(nb, -s, depth - 1, -beta, -a, ply + 1)
        else:
            v = -search(nb, -s, depth - 1, -a - 1, -a, ply + 1)
            if a < v < beta:
                v = -search(nb, -s, depth - 1, -beta, -a, ply + 1)
        if v > best:
            best, bestm = v, m
        if best > a:
            a = best
        if a >= beta:
            break
    if best <= ao:
        fl = 2
    elif best >= beta:
        fl = 1
    else:
        fl = 0
    if len(TT) > 400000:
        TT.clear()
    TT[key] = (depth, fl, best, bestm)
    if fl == 1 and not iscap(bestm):
        k = KILL.setdefault(ply, [])
        if bestm not in k:
            k.insert(0, bestm)
            del k[2:]
        HIST[(0 if s == 1 else 1024) + (bestm[0] << 5) + bestm[-1]] = HIST.get((0 if s == 1 else 1024) + (bestm[0] << 5) + bestm[-1], 0) + depth * depth
        if len(HIST) > 20000:
            HIST.clear()
    return best

def choose(b, s):
    global nodes, KILL
    moves = gen(b, s)
    if len(moves) == 1:
        return moves[0]
    KILL = {}
    nodes = 0
    best = order(b, s, moves, None, 0)[0]
    d = 1
    try:
        while d <= 24:
            ms = order(b, s, moves, best, 0)  # previous iteration's best first
            bv = -MATE
            bm = ms[0]
            a = -MATE
            for m in ms:
                v = -search(apply(b, m), -s, d - 1, -MATE, -a, 1)
                if v > bv:
                    bv, bm = v, m
                if v > a:
                    a = v
            best = bm
            d += 1
    except Abort:
        pass
    return best

def sqname(i):
    r = i // 4
    return FILES[(i % 4) * 2 + r % 2] + str(r + 1)

def parse(pos):
    parts = pos.split()
    mp = {".": 0, "b": 1, "B": 2, "w": 3, "W": 4}
    return [mp[c] for c in parts[0]], 1 if parts[1] == "b" else -1

while True:
    g = post("/game", {})
    if g["status"] == "done":
        break
    while g["status"] == "your_move":
        b, s = parse(g["position"])
        mv = choose(b, s)
        ms = "".join(sqname(x) for x in mv)
        if ms not in g["legal_moves"]:
            print("ILLEGAL?", ms, g["legal_moves"], file=sys.stderr)
            ms = g["legal_moves"][0]
        g = post("/move", {"game": g["game"], "move": ms})
    print(f"game {g['game']}: {g['outcome']} by {g['reason']}", file=sys.stderr)
print(f"done: {g.get('wins')} won, {g.get('draws')} drawn, {g.get('losses')} lost", file=sys.stderr)
