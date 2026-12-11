# Welcome to
# __________         __    __  .__                               __
# \______   \_____ _/  |__/  |_|  |   ____   ______ ____ _____  |  | __ ____
#  |    |  _/\__  \\   __\   __\  | _/ __ \ /  ___//    \\__  \ |  |/ // __ \
#  |    |   \ / __ \|  |  |  | |  |_\  ___/ \___ \|   |  \/ __ \|    <\  ___/
#  |________/(______/__|  |__| |____/\_____>______>___|__(______/__|__\\_____>
#
# This file can be a nice home for your Battlesnake logic and helper functions.
#
# To get you started we've included code to prevent your Battlesnake from moving backwards.
# For more info see docs.battlesnake.com

from collections import deque
import random
import typing

VALID_MOVES: tuple[str, ...] = ("up", "down", "left", "right")
MOVE_DELTAS: dict[str, tuple[int, int]] = {
    "up": (0, 1),
    "down": (0, -1),
    "left": (-1, 0),
    "right": (1, 0),
}


def _in_bounds(x: int, y: int, width: int, height: int) -> bool:
    """座標が盤面内かどうかを判定する。"""
    return 0 <= x < width and 0 <= y < height


def _manhattan(a: tuple[int, int], b: tuple[int, int]) -> int:
    """2点間のマンハッタン距離を返す。"""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _bfs_distances(
    starts: list[tuple[int, int]],
    width: int,
    height: int,
    blocked: set[int],
) -> tuple[list[int], int]:
    """始点リストから盤面各マスへの最短距離（BFS）と到達可能マス数を返す。"""
    size = width * height
    dist = [-1] * size
    queue: deque[int] = deque()

    for sx, sy in starts:
        if not _in_bounds(sx, sy, width, height):
            continue
        s_idx = sy * width + sx
        if dist[s_idx] == -1:
            dist[s_idx] = 0
            queue.append(s_idx)

    count = len(queue)
    while queue:
        idx = queue.popleft()
        x = idx % width
        y = idx // width
        next_dist = dist[idx] + 1

        for dx, dy in ((0, 1), (0, -1), (-1, 0), (1, 0)):
            nx, ny = x + dx, y + dy
            if not _in_bounds(nx, ny, width, height):
                continue
            n_idx = ny * width + nx
            if dist[n_idx] != -1 or n_idx in blocked:
                continue
            dist[n_idx] = next_dist
            queue.append(n_idx)
            count += 1

    return dist, count


def _choose_aggressive_move(game_state: typing.Dict) -> str:
    """積極・圧力型アルゴリズム（早期餌回収・袋小路回避・領域支配）で次の一手を決定する。"""
    board = game_state.get("board", {})
    width = int(board.get("width", 11))
    height = int(board.get("height", 11))
    if width <= 0 or height <= 0:
        return random.choice(VALID_MOVES)

    you = game_state.get("you", {})
    my_raw_body = you.get("body", [])
    if not my_raw_body:
        return random.choice(VALID_MOVES)

    my_body = [(int(seg["x"]), int(seg["y"])) for seg in my_raw_body]
    my_head = my_body[0]
    my_len = len(my_body)
    my_health = int(you.get("health", 100))
    my_id = you.get("id")

    food_list = [(int(f["x"]), int(f["y"])) for f in board.get("food", [])]
    food_set = set(food_list)

    # 自分以外の生存している蛇を相手として抽出する
    opponents = []
    for snake in board.get("snakes", []):
        if snake.get("id") == my_id:
            continue
        raw_body = snake.get("body", [])
        if not raw_body:
            continue
        opp_body = [(int(seg["x"]), int(seg["y"])) for seg in raw_body]
        opp_head = opp_body[0]
        opp_adj_food = any(
            (opp_head[0] + dx, opp_head[1] + dy) in food_set
            for dx, dy in MOVE_DELTAS.values()
        )
        # 相手の頭の隣に餌がなければ、次ターンに尻尾が空きマスになる
        opp_obstacles = opp_body if opp_adj_food else opp_body[:-1]
        opponents.append(
            {
                "head": opp_head,
                "len": len(opp_body),
                "obstacles": opp_obstacles,
            }
        )

    all_opp_obstacle_set: set[tuple[int, int]] = set()
    for opp in opponents:
        all_opp_obstacle_set.update(opp["obstacles"])

    # 1. 即死しない合法手を抽出する
    safe_moves: list[tuple[str, tuple[int, int], bool]] = []
    for direction in VALID_MOVES:
        dx, dy = MOVE_DELTAS[direction]
        next_pos = (my_head[0] + dx, my_head[1] + dy)
        if not _in_bounds(next_pos[0], next_pos[1], width, height):
            continue

        my_will_eat = next_pos in food_set
        my_obstacles = my_body if my_will_eat else my_body[:-1]

        if next_pos in my_obstacles:
            continue
        if next_pos in all_opp_obstacle_set:
            continue

        safe_moves.append((direction, next_pos, my_will_eat))

    if not safe_moves:
        return random.choice(VALID_MOVES)

    # 各合法手をスコアリングする
    best_score = float("-inf")
    best_moves: list[str] = []
    base_dist = width + height
    center_x = width // 2
    center_y = height // 2
    center_max_dist = center_x + center_y
    max_opp_len = max((opp["len"] for opp in opponents), default=0)

    for direction, next_pos, my_will_eat in safe_moves:
        score = 0.0

        # 1ターン後の想定障害物セットを作成（Flood Fill & Voronoi 用）
        blocked: set[int] = set()
        next_my_len = my_len + 1 if my_will_eat else my_len
        my_body_end = my_len if my_will_eat else my_len - 1
        for sx, sy in my_body[:my_body_end]:
            if _in_bounds(sx, sy, width, height):
                blocked.add(sy * width + sx)
        for opp in opponents:
            for sx, sy in opp["obstacles"]:
                if _in_bounds(sx, sy, width, height):
                    blocked.add(sy * width + sx)

        start_idx = next_pos[1] * width + next_pos[0]
        blocked.discard(start_idx)

        # (A) 到達可能空間（Flood Fill）による袋小路回避
        my_dist, reachable = _bfs_distances([next_pos], width, height, blocked)
        if reachable < next_my_len:
            # 自分の体長より狭い空間は閉じ込められやすいため大きく減点する
            score -= 800 - reachable * 20
        else:
            score += min(reachable, 40) * 1.5

        # (B) 簡易 Voronoi（相手より先に到達できるマス数の差で圧力を評価）
        opp_dist: list[int] | None = None
        if opponents:
            opp_blocked = set(blocked)
            opp_blocked.add(start_idx)
            opp_heads = [opp["head"] for opp in opponents]
            for hx, hy in opp_heads:
                if _in_bounds(hx, hy, width, height):
                    opp_blocked.discard(hy * width + hx)
            opp_dist, _ = _bfs_distances(opp_heads, width, height, opp_blocked)

            my_area = 0.0
            opp_area = 0.0
            for idx in range(width * height):
                md = my_dist[idx]
                od = opp_dist[idx]
                if md == -1 and od == -1:
                    continue
                if md != -1 and (od == -1 or md < od):
                    my_area += 1.0
                elif od != -1 and (md == -1 or od < md):
                    opp_area += 1.0
                elif md != -1 and md == od:
                    if my_len > max_opp_len:
                        my_area += 0.5
                    elif my_len < max_opp_len:
                        opp_area += 0.5
            score += (my_area - opp_area) * 1.5

        # (C) 相手の頭への隣接（頭同士の衝突リスク vs 圧力）
        for opp in opponents:
            opp_head = opp["head"]
            opp_len = opp["len"]
            dist_to_opp_head = _manhattan(next_pos, opp_head)
            if dist_to_opp_head == 1:
                if my_len > opp_len:
                    score += 90.0 if reachable >= next_my_len else 10.0
                else:
                    score -= 500.0
            elif my_len > opp_len and dist_to_opp_head <= 4:
                score += (5 - dist_to_opp_head) * 10.0

        # (D) 積極的な餌回収（相手より長くても常に最短で取りにいく）
        if food_list:
            hungry = my_health <= 35
            behind_or_even = bool(opponents) and my_len <= max_opp_len
            step_weight = 75 if hungry else (55 if behind_or_even else 42)

            if my_will_eat:
                eat_bonus = 300 if hungry else 180
                score += base_dist * step_weight * 1.4 + eat_bonus
            else:
                best_food_score = float("-inf")
                for fx, fy in food_list:
                    if not _in_bounds(fx, fy, width, height):
                        continue
                    f_idx = fy * width + fx
                    d_me = my_dist[f_idx]
                    if d_me == -1:
                        continue
                    d_opp = opp_dist[f_idx] if opp_dist is not None else -1
                    can_win_food = (
                        d_opp == -1
                        or d_me < d_opp
                        or (d_me == d_opp and my_len > max_opp_len)
                    )
                    bonus = 1.35 if can_win_food else 0.75
                    f_score = (base_dist - d_me) * step_weight * bonus
                    if f_score > best_food_score:
                        best_food_score = f_score
                if best_food_score > float("-inf"):
                    score += best_food_score

        # (E) 中央制圧＆壁際回避の軽いバイアス
        center_dist = abs(next_pos[0] - center_x) + abs(next_pos[1] - center_y)
        score += (center_max_dist - center_dist) * 1.0

        # 次のターンの逃げ道数（自由度）も考慮する
        exits = 0
        for dx, dy in MOVE_DELTAS.values():
            px, py = next_pos[0] + dx, next_pos[1] + dy
            if _in_bounds(px, py, width, height) and (py * width + px) not in blocked:
                exits += 1
        score += exits * 4.0

        if score > best_score + 1e-6:
            best_score = score
            best_moves = [direction]
        elif abs(score - best_score) <= 1e-6:
            best_moves.append(direction)

    return best_moves[0] if len(best_moves) == 1 else random.choice(best_moves)


# info is called when you create your Battlesnake on play.battlesnake.com
# and controls your Battlesnake's appearance
# TIP: If you open your Battlesnake URL in a browser you should see this data
def info() -> typing.Dict:
    print("INFO")

    return {
        "apiversion": "1",
        "author": "",  # TODO: Your Battlesnake Username
        "color": "#6f4b3e",  # TODO: Choose color
        "head": "flytrap",  # TODO: Choose head
        "tail": "mouse",  # TODO: Choose tail
    }


# start is called when your Battlesnake begins a game
def start(game_state: typing.Dict):
    print("GAME START")


# end is called when your Battlesnake finishes a game
def end(game_state: typing.Dict):
    print("GAME OVER\n")


# move is called on every turn and returns your next move
# Valid moves are "up", "down", "left", or "right"
# See https://docs.battlesnake.com/api/example-move for available data
def move(game_state: typing.Dict) -> typing.Dict:
    next_move = _choose_aggressive_move(game_state)
    print(f"MOVE {game_state.get('turn', 0)}: {next_move}")
    return {"move": next_move}


# Start server when `python main.py` is run
if __name__ == "__main__":
    from server import run_server

    run_server({"info": info, "start": start, "move": move, "end": end})
