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
from dataclasses import dataclass
import random
import time
import typing

VALID_MOVES: tuple[str, ...] = ("up", "down", "left", "right")
MOVE_DELTAS: dict[str, tuple[int, int]] = {
    "up": (0, 1),
    "down": (0, -1),
    "left": (-1, 0),
    "right": (1, 0),
}

MIN_SEARCH_DEPTH = 2
MAX_SEARCH_DEPTH = 4
SEARCH_TIME_LIMIT_SEC = 0.15


@dataclass
class _SimSnake:
    """シミュレーション用の蛇状態。"""

    snake_id: str
    body: list[tuple[int, int]]
    health: int
    alive: bool = True


@dataclass
class _SimState:
    """シミュレーション用の盤面状態。"""

    width: int
    height: int
    snakes: list[_SimSnake]
    food: set[tuple[int, int]]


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


def _build_sim_state(game_state: typing.Dict) -> _SimState | None:
    """API の game_state からシミュレーション用の盤面状態を構築する。"""
    board = game_state.get("board", {})
    width = int(board.get("width", 11))
    height = int(board.get("height", 11))
    if width <= 0 or height <= 0:
        return None

    you = game_state.get("you", {})
    my_raw_body = you.get("body", [])
    if not my_raw_body:
        return None

    my_id = str(you.get("id", "you"))
    snakes: list[_SimSnake] = [
        _SimSnake(
            snake_id=my_id,
            body=[(int(seg["x"]), int(seg["y"])) for seg in my_raw_body],
            health=int(you.get("health", 100)),
            alive=True,
        )
    ]

    for snake in board.get("snakes", []):
        sid = str(snake.get("id", ""))
        if sid == my_id:
            continue
        raw_body = snake.get("body", [])
        if not raw_body:
            continue
        snakes.append(
            _SimSnake(
                snake_id=sid,
                body=[(int(seg["x"]), int(seg["y"])) for seg in raw_body],
                health=int(snake.get("health", 100)),
                alive=True,
            )
        )

    food = {(int(f["x"]), int(f["y"])) for f in board.get("food", [])}
    return _SimState(width=width, height=height, snakes=snakes, food=food)


def _get_safe_moves_for_snake(state: _SimState, snake_idx: int) -> list[str]:
    """指定した蛇について、壁・自他体への即死衝突を避ける合法手リストを返す。"""
    me = state.snakes[snake_idx]
    if not me.alive or not me.body:
        return []

    head = me.body[0]
    opp_obstacles: set[tuple[int, int]] = set()
    for idx, other in enumerate(state.snakes):
        if idx == snake_idx or not other.alive or not other.body:
            continue
        other_head = other.body[0]
        adj_food = any(
            (other_head[0] + dx, other_head[1] + dy) in state.food
            for dx, dy in MOVE_DELTAS.values()
        )
        obs = other.body if adj_food else other.body[:-1]
        opp_obstacles.update(obs)

    safe: list[str] = []
    for direction in VALID_MOVES:
        dx, dy = MOVE_DELTAS[direction]
        nx, ny = head[0] + dx, head[1] + dy
        if not _in_bounds(nx, ny, state.width, state.height):
            continue
        next_pos = (nx, ny)
        will_eat = next_pos in state.food
        my_obs = me.body if will_eat else me.body[:-1]
        if next_pos in my_obs or next_pos in opp_obstacles:
            continue
        safe.append(direction)

    return safe


def _fallback_direction(snake: _SimSnake) -> str:
    """直前の進行方向からフォールバック用の移動方向を返す。"""
    if len(snake.body) >= 2 and snake.body[0] != snake.body[1]:
        dx = snake.body[0][0] - snake.body[1][0]
        dy = snake.body[0][1] - snake.body[1][1]
        for move_name, delta in MOVE_DELTAS.items():
            if delta == (dx, dy):
                return move_name
    return "up"


def _step_simulation(state: _SimState, moves: dict[int, str]) -> _SimState:
    """Standard ルールに従って1ターン同時進行させた新しい盤面を返す。"""
    next_snakes = [
        _SimSnake(
            snake_id=s.snake_id,
            body=list(s.body),
            health=s.health,
            alive=s.alive,
        )
        for s in state.snakes
    ]
    next_food = set(state.food)
    eaten_food: set[tuple[int, int]] = set()

    for idx, snake in enumerate(next_snakes):
        if not snake.alive or not snake.body:
            continue
        direction = moves.get(idx) or _fallback_direction(snake)
        dx, dy = MOVE_DELTAS[direction]
        new_head = (snake.body[0][0] + dx, snake.body[0][1] + dy)
        snake.body.insert(0, new_head)
        snake.body.pop()
        snake.health -= 1

        if new_head in next_food:
            snake.health = 100
            snake.body.append(snake.body[-1])
            eaten_food.add(new_head)

    if eaten_food:
        next_food -= eaten_food

    # 死亡判定（壁・体力切れ・体衝突・頭同士の衝突）
    deaths: list[bool] = [False] * len(next_snakes)
    for i, snake in enumerate(next_snakes):
        if not snake.alive or not snake.body:
            continue
        head = snake.body[0]
        if snake.health <= 0 or not _in_bounds(head[0], head[1], state.width, state.height):
            deaths[i] = True
            continue
        if head in snake.body[1:]:
            deaths[i] = True
            continue

        for j, other in enumerate(next_snakes):
            if i == j or not other.alive or not other.body:
                continue
            if head in other.body[1:]:
                deaths[i] = True
                break
            if head == other.body[0] and len(snake.body) <= len(other.body):
                deaths[i] = True
                break

    for i, dead in enumerate(deaths):
        if dead:
            next_snakes[i].alive = False

    return _SimState(
        width=state.width,
        height=state.height,
        snakes=next_snakes,
        food=next_food,
    )


def _evaluate_state(state: _SimState, depth_from_root: int, root_my_len: int = 0) -> float:
    """盤面状態を自分（snakes[0]）視点で静的評価する。"""
    me = state.snakes[0]
    alive_opps = [s for s in state.snakes[1:] if s.alive and s.body]

    if not me.alive:
        # 敗北時は少しでも長く生き延びる手を選ぶ
        return -100000.0 + depth_from_root * 50.0
    if len(state.snakes) > 1 and not alive_opps:
        # 相手を全員倒して勝利した場合は最短手数を優先する
        return 100000.0 - depth_from_root * 50.0

    my_head = me.body[0]
    my_len = len(me.body)
    width = state.width
    height = state.height

    # 探索中に実際に餌を食べて体長が増えた分へ十分な報酬を与える（残存餌スコアに負けない重み）
    score = 0.0
    if root_my_len > 0 and my_len > root_my_len:
        score += (my_len - root_my_len) * 2200.0

    # 障害物セット（頭を除く胴体。頭はそれぞれの BFS 始点として開ける）
    blocked: set[int] = set()
    for sx, sy in me.body[1:]:
        if _in_bounds(sx, sy, width, height):
            blocked.add(sy * width + sx)
    for opp in alive_opps:
        for sx, sy in opp.body[1:]:
            if _in_bounds(sx, sy, width, height):
                blocked.add(sy * width + sx)

    # (A) 到達可能空間（Flood Fill）と尻尾到達性による袋小路回避
    my_blocked = set(blocked)
    my_blocked.discard(my_head[1] * width + my_head[0])
    for opp in alive_opps:
        oh = opp.body[0]
        if _in_bounds(oh[0], oh[1], width, height):
            my_blocked.add(oh[1] * width + oh[0])

    my_dist, reachable = _bfs_distances([my_head], width, height, my_blocked)

    # 自分の尻尾の隣に到達できるか（尻尾を追って時間稼ぎ・脱出できる余地があるか）
    my_tail = me.body[-1]
    can_reach_tail = False
    for dx, dy in MOVE_DELTAS.values():
        tx, ty = my_tail[0] + dx, my_tail[1] + dy
        if _in_bounds(tx, ty, width, height) and my_dist[ty * width + tx] != -1:
            can_reach_tail = True
            break

    if reachable < my_len:
        if can_reach_tail:
            # 尻尾に逃げて粘れる余地はあるが危険な狭い空間
            score -= 1200.0 - reachable * 30.0
        else:
            # 尻尾にも届かず確実に詰む袋小路（餌報酬より重い致命的ペナルティ）
            score -= 6000.0 - reachable * 50.0
    else:
        score += min(reachable, 40) * 1.5
        warn_limit = my_len * 1.3
        if reachable < warn_limit:
            # 余裕空間が少ない場合は外周への追い込みを警戒して減点する
            tight_penalty = (warn_limit - reachable) * 60.0
            score -= tight_penalty * (0.5 if can_reach_tail else 1.0)

    # (B) 簡易 Voronoi（支配マス数 + 支配餌数）
    opp_dist: list[int] | None = None
    max_opp_len = max((len(opp.body) for opp in alive_opps), default=0)

    if alive_opps:
        opp_blocked = set(blocked)
        if _in_bounds(my_head[0], my_head[1], width, height):
            opp_blocked.add(my_head[1] * width + my_head[0])
        opp_heads = [opp.body[0] for opp in alive_opps]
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

        # Voronoi 支配領域内の餌数差に大きなボーナスを与える
        my_food_area = 0
        opp_food_area = 0
        for fx, fy in state.food:
            if not _in_bounds(fx, fy, width, height):
                continue
            f_idx = fy * width + fx
            d_me = my_dist[f_idx]
            d_opp = opp_dist[f_idx]
            if d_me == -1 and d_opp == -1:
                continue
            if d_me != -1 and (d_opp == -1 or d_me < d_opp or (d_me == d_opp and my_len > max_opp_len)):
                my_food_area += 1
            elif d_opp != -1 and (d_me == -1 or d_opp < d_me or (d_me == d_opp and my_len <= max_opp_len)):
                opp_food_area += 1
        score += (my_food_area - opp_food_area) * 180.0

        # 体長リードを直接評価（先読みで餌を食べた展開を正しく評価するため）
        score += (my_len - max_opp_len) * 120.0

    # 次のターンの逃げ道数（自由度）を算出する
    exits = 0
    for dx, dy in MOVE_DELTAS.values():
        px, py = my_head[0] + dx, my_head[1] + dy
        if _in_bounds(px, py, width, height) and (py * width + px) not in my_blocked:
            exits += 1

    # (C) 相手の頭との距離（頭衝突リスク vs 圧力）
    for opp in alive_opps:
        opp_head = opp.body[0]
        opp_len = len(opp.body)
        dist_to_opp_head = _manhattan(my_head, opp_head)
        if dist_to_opp_head == 1:
            if my_len > opp_len:
                score += 90.0 if reachable >= my_len else 10.0
            elif exits <= 1:
                # 逃げ道が1つ以下で詰みやすい状況のみ減点する
                score -= 300.0
        elif my_len > opp_len and dist_to_opp_head <= 4:
            score += (5 - dist_to_opp_head) * 10.0

    # (D) 餌回収評価（安全餌は温存・接戦餌を優先）
    if state.food:
        hungry = me.health <= 35
        behind_or_even = bool(alive_opps) and my_len <= max_opp_len
        step_weight = 75.0 if hungry else (55.0 if behind_or_even else 42.0)
        base_dist = width + height

        best_food_score = float("-inf")
        for fx, fy in state.food:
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

            if not hungry and not can_win_food:
                # 先着できない（または非リードで同着の）餌は無視する
                continue

            if hungry:
                bonus = 1.50 if can_win_food else 1.15
            elif d_opp == -1:
                bonus = 1.00
            else:
                margin = d_opp - d_me
                if margin <= 3:
                    # 先着・リード同着できる接戦餌は優先して取りに行く
                    bonus = 1.65
                elif margin == 4:
                    bonus = 1.20
                else:
                    # 相手から遠くいつでも取れる安全餌は緊急度をやや抑える
                    bonus = 0.85

            f_score = (base_dist - d_me) * step_weight * bonus
            if f_score > best_food_score:
                best_food_score = f_score

        if best_food_score > float("-inf"):
            score += best_food_score

    # (E) 中央制圧＆次の逃げ道数（自由度）
    center_x = width // 2
    center_y = height // 2
    center_dist = abs(my_head[0] - center_x) + abs(my_head[1] - center_y)
    score += ((center_x + center_y) - center_dist) * 1.0
    score += exits * 4.0

    return score


def _select_primary_opponent(state: _SimState) -> int | None:
    """先読み時に敵対プレイヤーとして扱う最も近い生存相手のインデックスを返す。"""
    my_head = state.snakes[0].body[0]
    best_idx: int | None = None
    best_dist = float("inf")
    for idx in range(1, len(state.snakes)):
        opp = state.snakes[idx]
        if not opp.alive or not opp.body:
            continue
        d = _manhattan(my_head, opp.body[0])
        if d < best_dist:
            best_dist = d
            best_idx = idx
    return best_idx


def _order_moves_toward_center(state: _SimState, snake_idx: int, moves: list[str]) -> list[str]:
    """Alpha-Beta 枝刈り効率を上げるため中央寄りの手を先に並べる。"""
    if len(moves) <= 1:
        return moves
    head = state.snakes[snake_idx].body[0]
    cx, cy = state.width // 2, state.height // 2
    return sorted(
        moves,
        key=lambda m: abs((head[0] + MOVE_DELTAS[m][0]) - cx) + abs((head[1] + MOVE_DELTAS[m][1]) - cy),
    )


def _minimax(
    state: _SimState,
    depth: int,
    max_depth: int,
    alpha: float,
    beta: float,
    deadline: float,
    root_my_len: int = 0,
) -> float:
    """同時手番 Minimax（Alpha-Beta 枝刈り・時間制限付き）で盤面を先読み評価する。"""
    me = state.snakes[0]
    alive_opps = [s for s in state.snakes[1:] if s.alive and s.body]

    if depth >= max_depth or not me.alive or (len(state.snakes) > 1 and not alive_opps):
        return _evaluate_state(state, depth, root_my_len)

    if time.perf_counter() >= deadline:
        return _evaluate_state(state, depth, root_my_len)

    my_moves = _order_moves_toward_center(state, 0, _get_safe_moves_for_snake(state, 0))
    if not my_moves:
        my_moves = [_fallback_direction(me)]

    primary_opp_idx = _select_primary_opponent(state)

    # 他の相手（3体以上対戦時の非主要相手）は安全手の先頭1手で近似する
    base_other_moves: dict[int, str] = {}
    for idx in range(1, len(state.snakes)):
        if idx == primary_opp_idx or not state.snakes[idx].alive:
            continue
        other_safe = _get_safe_moves_for_snake(state, idx)
        base_other_moves[idx] = other_safe[0] if other_safe else _fallback_direction(state.snakes[idx])

    if primary_opp_idx is None:
        best_val = float("-inf")
        for my_move in my_moves:
            next_state = _step_simulation(state, {0: my_move, **base_other_moves})
            val = _minimax(next_state, depth + 1, max_depth, alpha, beta, deadline, root_my_len)
            best_val = max(best_val, val)
            alpha = max(alpha, best_val)
            if alpha >= beta or time.perf_counter() >= deadline:
                break
        return best_val

    opp_moves = _order_moves_toward_center(
        state,
        primary_opp_idx,
        _get_safe_moves_for_snake(state, primary_opp_idx),
    )
    if not opp_moves:
        opp_moves = [_fallback_direction(state.snakes[primary_opp_idx])]

    best_val = float("-inf")
    for my_move in my_moves:
        worst_for_me = float("inf")
        for opp_move in opp_moves:
            turn_moves = {0: my_move, primary_opp_idx: opp_move, **base_other_moves}
            next_state = _step_simulation(state, turn_moves)
            val = _minimax(next_state, depth + 1, max_depth, alpha, beta, deadline, root_my_len)
            worst_for_me = min(worst_for_me, val)
            if worst_for_me <= alpha:
                break
            if time.perf_counter() >= deadline:
                break

        if worst_for_me > best_val:
            best_val = worst_for_me
        alpha = max(alpha, best_val)
        if alpha >= beta or time.perf_counter() >= deadline:
            break

    return best_val


def _choose_aggressive_move(game_state: typing.Dict) -> str:
    """Voronoi餌支配・接戦餌優先・先読み探索を組み合わせて次の一手を決定する。"""
    sim_state = _build_sim_state(game_state)
    if sim_state is None:
        return random.choice(VALID_MOVES)

    my_safe_moves = _order_moves_toward_center(
        sim_state,
        0,
        _get_safe_moves_for_snake(sim_state, 0),
    )
    if not my_safe_moves:
        return random.choice(VALID_MOVES)
    if len(my_safe_moves) == 1:
        return my_safe_moves[0]

    deadline = time.perf_counter() + SEARCH_TIME_LIMIT_SEC
    primary_opp_idx = _select_primary_opponent(sim_state)
    root_my_len = len(sim_state.snakes[0].body)

    base_other_moves: dict[int, str] = {}
    for idx in range(1, len(sim_state.snakes)):
        if idx == primary_opp_idx or not sim_state.snakes[idx].alive:
            continue
        other_safe = _get_safe_moves_for_snake(sim_state, idx)
        base_other_moves[idx] = other_safe[0] if other_safe else _fallback_direction(sim_state.snakes[idx])

    opp_moves: list[str] = []
    if primary_opp_idx is not None:
        opp_moves = _order_moves_toward_center(
            sim_state,
            primary_opp_idx,
            _get_safe_moves_for_snake(sim_state, primary_opp_idx),
        )
        if not opp_moves:
            opp_moves = [_fallback_direction(sim_state.snakes[primary_opp_idx])]

    best_moves: list[str] = [my_safe_moves[0]]
    ordered_moves = list(my_safe_moves)

    # 反復深化：時間制限内で深さ2〜4まで探索し、完走した最深の結果を採用する
    for target_depth in range(MIN_SEARCH_DEPTH, MAX_SEARCH_DEPTH + 1):
        if target_depth > MIN_SEARCH_DEPTH and time.perf_counter() >= deadline:
            break

        depth_best_score = float("-inf")
        depth_best_moves: list[str] = []
        alpha = float("-inf")
        beta = float("inf")
        aborted = False

        for my_move in ordered_moves:
            if target_depth > MIN_SEARCH_DEPTH and time.perf_counter() >= deadline:
                aborted = True
                break

            if primary_opp_idx is None:
                next_state = _step_simulation(sim_state, {0: my_move, **base_other_moves})
                move_score = _minimax(next_state, 1, target_depth, alpha, beta, deadline, root_my_len)
            else:
                move_score = float("inf")
                for opp_move in opp_moves:
                    turn_moves = {0: my_move, primary_opp_idx: opp_move, **base_other_moves}
                    next_state = _step_simulation(sim_state, turn_moves)
                    val = _minimax(next_state, 1, target_depth, alpha, beta, deadline, root_my_len)
                    if val < move_score:
                        move_score = val
                    if move_score <= alpha:
                        break
                    if target_depth > MIN_SEARCH_DEPTH and time.perf_counter() >= deadline:
                        aborted = True
                        break

            if aborted:
                break

            if move_score > depth_best_score + 1e-6:
                depth_best_score = move_score
                depth_best_moves = [my_move]
            elif abs(move_score - depth_best_score) <= 1e-6:
                depth_best_moves.append(my_move)

            alpha = max(alpha, depth_best_score)

        if not aborted and depth_best_moves:
            best_moves = depth_best_moves
            # 次の深さでは前回良かった手を先に探索して枝刈り効率を高める
            ordered_moves = depth_best_moves + [m for m in ordered_moves if m not in depth_best_moves]

    return best_moves[0] if len(best_moves) == 1 else random.choice(best_moves)


# info is called when you create your Battlesnake on play.battlesnake.com
# and controls your Battlesnake's appearance
# TIP: If you open your Battlesnake URL in a browser you should see this data
def info() -> typing.Dict:
    print("INFO")

    return {
        "apiversion": "1",
        "author": "",  # TODO: Your Battlesnake Username
        "color": "#00aa00",  # TODO: Choose color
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
