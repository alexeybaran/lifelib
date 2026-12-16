"""Two independent live modelx sessions, overlap enforced by a barrier."""
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
from live import *


def sequence(changing,barrier):
    m=mx.new_model()
    p=session(m,ROOT/"round2/va-inputs",5)
    results=[]
    for case in ("amount2","amount1","amount2"):
        if changing:
            p.fee_by_amount.formula=revision(case)[0]["fee_by_amount"]
        barrier.wait(timeout=120)
        results.append(query(p))
    m.close()
    return dict(pid=os.getpid(),changing=changing,results=results)


if __name__=="__main__":
    with multiprocessing.Manager() as manager, ProcessPoolExecutor(max_workers=2) as pool:
        b=manager.Barrier(2)
        steady,edited=pool.map(sequence,[False,True],[b,b])
        assert steady["pid"]!=edited["pid"]
        same=[x["net"] for x in steady["results"]]
        new=[x["net"] for x in edited["results"]]
        assert len(set(same))==1 and new[0]==new[2]==same[0] and new[1]!=same[1]
        print(json.dumps([steady,edited]))
