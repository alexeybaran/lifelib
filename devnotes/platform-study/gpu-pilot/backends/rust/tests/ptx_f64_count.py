"""Float64 instructions in a PTX file, per kernel, inside and outside its month loop.

    python3 ptx_f64_count.py KERNEL.ptx

The month loop of a kernel is found from the PTX control flow: basic blocks (labels), back edges (a branch to an
earlier label), and each back edge's natural loop (the blocks that reach the back edge's source without passing
its head), kept to the blocks laid out between the head and the back edge. The month loop is the largest such loop that holds a bar.sync (rb_main, rb_item: the per-month block
reduction), or the largest loop if the kernel has no barrier (rb_top, the reduce kernels). An instruction is
float64 if its opcode names .f64.
"""
import collections, re, sys


def kernels(txt):
    parts = re.split(r"\n(?=(?:\.visible |\.weak |)?\.(?:entry|func) )", txt)
    for p in parts:
        m = re.match(r"(?:\.visible |\.weak |)?\.(entry|func)\s+(?:\([^)]*\)\s*)?(\S+?)\(", p)
        if m:
            yield m.group(2), p


def analyse(body):
    lines = [l.strip() for l in body.split("{", 1)[1].split("\n")] if "{" in body else []
    blocks, order, cur = {}, [], "__entry"
    blocks[cur] = []
    order.append(cur)
    for l in lines:
        if not l or l.startswith("//"):
            continue
        m = re.match(r"^(\$?[\w$]+):(?:\s*//.*)?$", l)
        if m:
            cur = m.group(1)
            blocks[cur] = []
            order.append(cur)
            continue
        blocks[cur].append(l)
    pos = {b: i for i, b in enumerate(order)}
    succ = collections.defaultdict(set)
    for i, b in enumerate(order):
        fall = True
        for l in blocks[b]:
            m = re.search(r"\bbra(?:\.uni)?\s+(\$?[\w$]+);", l)
            if m and m.group(1) in pos:
                succ[b].add(m.group(1))
                if not l.startswith("@"):
                    fall = False
            if l.startswith("ret") or l.startswith("exit"):
                fall = False
        if fall and i + 1 < len(order):
            succ[b].add(order[i + 1])
    pred = collections.defaultdict(set)
    for b, ss in list(succ.items()):
        for s in ss:
            pred[s].add(b)
    loops = []
    for b, ss in list(succ.items()):
        for h in ss:
            if pos[h] <= pos[b]:                       # back edge b -> h
                body_ = {h, b}
                stack = [b]
                while stack:
                    x = stack.pop()
                    for p in pred[x]:
                        if p not in body_:
                            body_.add(p)
                            stack.append(p)
                # LLVM lays a loop out contiguously: keep the blocks between its head and its back edge
                loops.append({x for x in body_ if pos[h] <= pos[x] <= pos[b]})

    def has_bar(bs):
        return any("bar.sync" in l or "barrier" in l for x in bs for l in blocks[x])
    cand = [l for l in loops if has_bar(l)] or loops
    month = max(cand, key=len) if cand else set()

    def f64ops(bs):
        c = collections.Counter()
        for x in bs:
            for l in blocks[x]:
                op = l.split()[0].rstrip(";")
                if op.startswith("@"):
                    op = l.split()[1]
                if ".f64" in op:
                    c[op] += 1
        return c
    return f64ops(month), f64ops(set(order) - month)


def main():
    txt = open(sys.argv[1]).read()
    tot_in = tot_out = 0
    for name, body in kernels(txt):
        i, o = analyse(body)
        if not i and not o:
            continue
        tot_in += sum(i.values())
        tot_out += sum(o.values())
        print(f"{name}: inside the month loop {sum(i.values())} {dict(i)}; outside {sum(o.values())} {dict(o)}")
    print(f"TOTAL inside {tot_in}, outside {tot_out}")


if __name__ == "__main__":
    main()
