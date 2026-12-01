"""森仰：早上施工電梯排隊模擬（JuPedSim）
幾何：A207a 一層平面（m；x 向東、y 向北，原點 1軸×D軸）。
流程：朝會後師傅從北側集合區走到 SC200 施工電梯，在電梯口排隊，每趟最多 13 人。
電梯一趟 = 開門 10 s + 每人上車 2 s + 上行 + 開門 10 s + 每人下車 2 s + 下行（停靠樓層取平均）。
用法：python3 hoist_rush.py [輸出資料夾]
"""
import sys, os, math, json
import jupedsim as jps
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
GX = [0, 9.45, 20.70, 31.025]; GY = [0, 9.20, 17.90, 26.75]
LV = lambda n: 0.2 if n <= 1 else (4.4 if n == 2 else 7.9 + (n - 3) * 3.5)
SITE = Polygon([(-10.4, 31.9), (34.0, 31.9), (41.4, 10.6), (41.4, -9.0), (-4.8, -9.0), (-4.8, 7.0), (-10.4, 7.0)])
obst = []
for j, y in enumerate(GY):                                   # 1F SRC 柱
    for i, x in enumerate(GX):
        w, d = (1.6, 0.8) if (i == 2 and j in (1, 2)) else (1.15, 1.05)
        if i == 2 and j in (1, 2): x = 20.425
        obst.append(box(x - w / 2, y - d / 2, x + w / 2, y + d / 2))
for x, y in [(0.125, -4.35), (9.125, -4.35), (20.475, -4.525), (31.25, -4.475), (37.925, -4.225), (38.05, 0.075), (35.02, 10.025)]:
    obst.append(box(x - 0.42, y - 0.3, x + 0.42, y + 0.3))
for (x, z, sx, sz) in [(11.2, 13.4, 0.25, 7.4), (17.8, 13.4, 0.25, 7.4), (14.5, 9.8, 6.6, 0.25), (24.2, 12.4, 0.25, 6.2)]:  # 核心牆
    obst.append(box(x - sx / 2, z - sz / 2, x + sx / 2, z + sz / 2))
obst.append(Polygon([(-9.4, 27.4), (-3.9, 27.4), (-3.9, 21.7), (-0.6, 18.5), (-0.6, 13.0), (-9.4, 13.0)]))  # 車道開口
obst.append(box(28.5, 29.0, 33.1, 31.4))   # 工務所貨櫃
obst.append(box(-0.5, 30.4, 4.5, 31.3))    # 地面鋼筋加工區
obst.append(box(35.5, 14.8, 37.5, 18.0))   # 施工電梯基座與標準節
area = SITE.difference(unary_union(obst)).buffer(0)
if area.geom_type == "MultiPolygon": area = max(area.geoms, key=lambda g: g.area)

HOIST_DOOR = (34.0, 16.4)
QUEUE = [(32.9, 17.7 + k * 0.62) if k < 15 else (32.3 - (k - 15) * 0.62, 28.4) for k in range(60)]  # 沿東側通道排，滿了轉北側通道

def cycle_time(n, top_floor, speed):
    h = (LV(top_floor) - 0.6) * 0.75            # 平均停靠高度 ≈ 最高層的 3/4
    travel = h / speed
    return 10 + 2 * n + travel + 10 + 2 * n + travel, travel

def run(N, top_floor=12, speed=1.0, cap=13, seed=1):
    sim = jps.Simulation(model=jps.CollisionFreeSpeedModel(), geometry=area, dt=0.05)
    q = sim.add_queue_stage(QUEUE[:max(N, 1)])
    ex = sim.add_exit_stage(box(HOIST_DOOR[0] - 0.4, HOIST_DOOR[1] - 0.6, HOIST_DOOR[0] + 0.4, HOIST_DOOR[1] + 0.6))
    jd = jps.JourneyDescription([q, ex]); jd.set_transition_for_stage(q, jps.Transition.create_fixed_transition(ex))
    jid = sim.add_journey(jd); queue = sim.get_stage(q)
    import random; rnd = random.Random(seed)
    starts = []
    xs = [5 + i * 1.0 for i in range(16)]; ys = [28.2, 29.15, 30.1, 27.6]
    for k in range(N):
        p = (xs[k % 16] + rnd.uniform(-0.1, 0.1), ys[(k // 16) % 4])
        starts.append(p)
        sim.add_agent(jps.CollisionFreeSpeedModelAgentParameters(journey_id=jid, stage_id=q, position=p, desired_speed=rnd.uniform(1.0, 1.4), radius=0.22))
    t = 0.0; hoist_free_at = 0.0; boarded = 0; arrive_q = {}; board_t = []; up_done = []; qlen = []
    ids = [a.id for a in sim.agents()]
    while (boarded < N) and t < 3600:
        sim.iterate(); t = sim.elapsed_time()
        for a in sim.agents():
            if a.id not in arrive_q:
                x, y = a.position
                if (x > 32.3 and 15.5 < y < 27.6) or (y < 28.9 and x > 31.6 - 0.62 * max(0, len(arrive_q) - 15) and y > 27.6): arrive_q[a.id] = t
        waiting = sum(1 for a in sim.agents() if a.id in arrive_q)
        if int(t * 20) % 20 == 0: qlen.append((t, waiting))
        if t >= hoist_free_at and waiting > 0:
            k = min(cap, waiting); queue.pop(k)
            cyc, travel = cycle_time(k, top_floor, speed)
            for _ in range(k): board_t.append(t); up_done.append(t + 10 + 2 * k + travel)
            boarded += k; hoist_free_at = t + cyc
    qlen.append((t, 0))
    waits = []
    # 等候 = 被叫上車時間 − 走到排隊區時間（依抵達順序配對）
    arr = sorted(arrive_q.values())
    for a, b in zip(arr, sorted(board_t)): waits.append(max(0, b - a))
    return dict(N=N, top=top_floor, speed=speed, cap=cap, trips=math.ceil(N / cap),
                last_up_min=round(max(up_done) / 60, 1) if up_done else 0,
                max_wait_min=round(max(waits) / 60, 1) if waits else 0,
                mean_wait_min=round(sum(waits) / len(waits) / 60, 1) if waits else 0,
                max_queue=max((w for _, w in qlen), default=0), qlen=qlen)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for N in (17, 30, 45, 60):
        for sp in (0.6, 1.0):
            r = run(N, 12, sp); rows.append(r)
            print(json.dumps({k: v for k, v in r.items() if k != "qlen"}, ensure_ascii=False))
    plt.rcParams["font.family"] = ["WenQuanYi Zen Hei", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for r in rows:
        if r["speed"] == 0.6:
            ax.plot([t / 60 for t, _ in r["qlen"]], [w for _, w in r["qlen"]], label=f"{r['N']} 人搭電梯")
    ax.set_xlabel("朝會解散後（分）"); ax.set_ylabel("電梯口排隊人數"); ax.set_title("森仰 SC200 早上排隊（車速 36 m/min、每趟 13 人、停到 12F）")
    ax.grid(alpha=.3); ax.legend(); fig.tight_layout(); fig.savefig(os.path.join(OUT, "hoist_queue.png"), dpi=150)
    with open(os.path.join(OUT, "hoist_rush.json"), "w", encoding="utf-8") as f:
        json.dump([{k: v for k, v in r.items() if k != "qlen"} for r in rows], f, ensure_ascii=False, indent=1)
