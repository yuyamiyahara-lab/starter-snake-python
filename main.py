# Battlesnake (1v1 Duel 向け) - 安全確認 + 頭同士の衝突 + 空間支配(Voronoi) + 食べ物
import typing
from collections import deque

HUNGRY_HEALTH = 50   # この体力以下なら食べ物を取りに行く
CHASE_WEIGHT = 8     # 相手の頭を追いかける強さ(相手より長いとき)
FOOD_WEIGHT = 5     # 食べ物への欲しがり具合(空間支配の点数より大きめにする)
OPP_MOVE_WEIGHT = 15     # 相手の逃げ道1つあたりの減点
TRAP_BONUS = 2000        # 相手の次の手がゼロ = 確定勝ち
AREA_TRAP_BONUS = 300    # 相手のいる空間が体長より小さい(いずれ詰む)

DIRS = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}


def info() -> typing.Dict:
    print("INFO")
    return {
        "apiversion": "1",
        "author": "PBL12",  # TODO: Your Battlesnake Username
        "color": "#111111",
        "head": "flytrap",
        "tail": "mouse",
    }


def start(game_state: typing.Dict):
    print("GAME START")


def end(game_state: typing.Dict):
    print("GAME OVER\n")


def bfs(start, blocked, w, h):
    """start から各マスへの最短距離 {(x, y): 距離} を返す。"""
    dist = {start: 0}
    q = deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in DIRS.values():
            n = (x + dx, y + dy)
            if 0 <= n[0] < w and 0 <= n[1] < h and n not in blocked and n not in dist:
                dist[n] = dist[(x, y)] + 1
                q.append(n)
    return dist


def build_blocked(snakes):
    """通れないマス。尻尾は次のターンに動くので除く(食べた直後で重なっている場合は除かない)。"""
    blocked = set()
    for s in snakes:
        body = [(p["x"], p["y"]) for p in s["body"]]
        if len(body) >= 2 and body[-1] == body[-2]:
            blocked.update(body)
        else:
            blocked.update(body[:-1])
    return blocked

def opp_pressure(opps, blocked_after, nxt, my_len, w, h):
    #nxt に動いた後の、相手の逃げ道の少なさを点数にする。
    score = 0.0
    for o in opps:
        ox, oy = o["head"]["x"], o["head"]["y"]
        exits = 0.0
        for dx, dy in DIRS.values():
            c = (ox + dx, oy + dy)
            if not (0 <= c[0] < w and 0 <= c[1] < h):
                continue
            if c == nxt:
                if o["length"] >= my_len:
                    exits += 1      # 相手が長い/同じ → ここに入られると負け・相打ち
                continue
            if c in blocked_after:
                continue
            if o["length"] < my_len and abs(c[0] - nxt[0]) + abs(c[1] - nxt[1]) == 1:
                exits += 0.5
            else:
                exits += 1
        score -= exits * OPP_MOVE_WEIGHT
        if exits == 0:
            score += TRAP_BONUS
        # 相手が入れる空間が体長より小さければ、いずれ詰む
        area = len(bfs((ox, oy), blocked_after, w, h)) - 1
        if area < o["length"]:
            score += AREA_TRAP_BONUS
    return score


def move(game_state: typing.Dict) -> typing.Dict:
    board = game_state["board"]
    w, h = board["width"], board["height"]
    me = game_state["you"]
    my_body = [(p["x"], p["y"]) for p in me["body"]]
    my_head = my_body[0]
    my_len = me["length"]
    health = me["health"]
    opps = [s for s in board["snakes"] if s["id"] != me["id"]]
    foods = [(f["x"], f["y"]) for f in board["food"]]

    blocked = build_blocked(board["snakes"])

    # 相手の頭が次に進めるマス → 相手の長さ
    opp_next = {}
    for o in opps:
        ox, oy = o["head"]["x"], o["head"]["y"]
        for dx, dy in DIRS.values():
            opp_next.setdefault((ox + dx, oy + dy), []).append(o["length"])

    # 相手の頭からの距離(相手が複数なら、各マスで一番近い相手を採用)
    opp_dist = {}
    for o in opps:
        d = bfs((o["head"]["x"], o["head"]["y"]), blocked, w, h)
        for cell, v in d.items():
            if cell not in opp_dist or v < opp_dist[cell]:
                opp_dist[cell] = v

    best_move, best_score = None, float("-inf")
    for name, (dx, dy) in DIRS.items():
        nxt = (my_head[0] + dx, my_head[1] + dy)
        if not (0 <= nxt[0] < w and 0 <= nxt[1] < h) or nxt in blocked:
            continue

        score = 0.0

         # 自分が nxt に動いた後の盤面(自分の新しい頭も壁になる)
        blocked_after = blocked | {nxt}

        # 相手の頭からの距離(自分の動きを反映して毎回計算)
        opp_dist = {}
        for o in opps:
            d = bfs((o["head"]["x"], o["head"]["y"]), blocked_after, w, h)
            for cell, v in d.items():
                if cell not in opp_dist or v < opp_dist[cell]:
                    opp_dist[cell] = v

        # 頭同士の衝突
        for ol in opp_next.get(nxt, []):
            if ol >= my_len:
                score -= 1000  # 負け or 相打ち
            else:
                score += 30  # 勝てる

        # 空間支配(Voronoi): 自分が先に着くマス - 相手が先に着くマス
        my_dist = bfs(nxt, blocked, w, h)
        mine = sum(1 for c, d in my_dist.items() if d < opp_dist.get(c, 999))
        theirs = sum(1 for c, d in opp_dist.items() if d < my_dist.get(c, 999))
        score += (mine - theirs)
        score += opp_pressure(opps, blocked_after, nxt, my_len, w, h)

        # 自分が入れる空間が体より小さいと詰む
        if len(my_dist) < my_len:
            score -= 300

        next_free = sum(
            1 for ddx, ddy in DIRS.values()
            if 0 <= nxt[0] + ddx < w and 0 <= nxt[1] + ddy < h
            and (nxt[0] + ddx, nxt[1] + ddy) not in blocked_after
        )
        if next_free == 0:
            score -= 800

        # 追撃: 相手より長いとき(かつ体力に余裕があるとき)、相手の頭に近づく
        

        # 食べ物: 「相手より短い」または「体力が一定以下」のときだけ取りに行く
        if foods:
            dist_food = min((my_dist[f] for f in foods if f in my_dist), default=None)
            if dist_food is not None:
                longest_opp = max((o["length"] for o in opps), default=0)
                shorter = my_len <= longest_opp         # 相手と同じか短い
                hungry = health <= HUNGRY_HEALTH        # 体力が一定以下
                if shorter or hungry:
                    # 体力が減るほど食べ物を重視する
                    weight = FOOD_WEIGHT + max(0, HUNGRY_HEALTH - health)
                    score -= dist_food * weight         # 食べ物に近い手ほど高得点
                    if nxt in foods:
                        score += 20                     # 今すぐ食べられるなら加点

        print(f"  {name}: mine={mine} theirs={theirs} score={score:.1f}")
        if score > best_score:
            best_move, best_score = name, score

    if best_move is None:
        print(f"MOVE {game_state['turn']}: No safe moves! Moving down")
        return {"move": "down"}

    print(f"MOVE {game_state['turn']}: {best_move} (score {best_score:.1f})")
    return {"move": best_move}


if __name__ == "__main__":
    from server import run_server

    run_server({"info": info, "start": start, "move": move, "end": end})