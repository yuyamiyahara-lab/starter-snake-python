# 12班 / Duel個人練習用 / Python 3.13で動作確認
# 戦略B: 衝突回避、空き領域、体力と体長による餌取り、食後の出口確認。
# 探索は標準ライブラリのみ。直接起動時は同梱server.pyとFlaskを使用。

from collections import deque
from time import perf_counter


DIRECTIONS = (("up", 0, 1), ("down", 0, -1), ("left", -1, 0), ("right", 1, 0))
FOOD_MARGIN = 12


def _neighbors(cell, width, height):
    x, y = cell
    return [
        (x + dx, y + dy)
        for _, dx, dy in DIRECTIONS
        if 0 <= x + dx < width and 0 <= y + dy < height
    ]


def _distances(start, blocked, width, height):
    """壁と胴体を避け、各空きマスまでの距離をBFSで数える。"""
    distance = {start: 0}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        for neighbor in _neighbors(cell, width, height):
            if neighbor in blocked or neighbor in distance:
                continue
            distance[neighbor] = distance[cell] + 1
            queue.append(neighbor)
    return distance


def _body(snake):
    return [(cell["x"], cell["y"]) for cell in snake["body"]]


def _escape_distances(start, blocked, enemy_distances, own_length, enemy_lengths, width, height):
    """相手に先に塞がれるマスを通らずに届く領域を数える。"""
    distance = {start: 0}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        for neighbor in _neighbors(cell, width, height):
            if neighbor in blocked or neighbor in distance:
                continue
            # startは自分が1手進んだ位置なので、ここまでの手数に1を足す。
            arrival = distance[cell] + 2
            blocked_by_enemy = False
            for enemy_map, enemy_length in zip(enemy_distances, enemy_lengths):
                enemy_arrival = enemy_map.get(neighbor, width * height + 1)
                if enemy_arrival < arrival or (enemy_arrival == arrival and enemy_length >= own_length):
                    blocked_by_enemy = True
                    break
            if not blocked_by_enemy:
                distance[neighbor] = distance[cell] + 1
                queue.append(neighbor)
    return distance


def _moved_body(body, destination, food):
    """自分が1歩動いた後の胴体。食べた場合は新しい尾を重ねる。"""
    moved = [destination] + body[:-1]
    if destination in food:
        moved.append(moved[-1])
    return moved


def _choose_move(game_state):
    board = game_state["board"]
    width, height = board["width"], board["height"]
    own = game_state["you"]
    body = _body(own)
    head = body[0]
    food = {(cell["x"], cell["y"]) for cell in board["food"]}
    opponents = [snake for snake in board["snakes"] if snake["id"] != own["id"]]
    enemy_bodies = [_body(snake) for snake in opponents]

    # 直後に尾が退くマスは入れる。尾が重なっていれば末尾を1つ
    # 除いても座標が残るので、成長直後の衝突を防げる。
    occupied = set(body[:-1])
    enemy_occupied = set()
    for enemy_body in enemy_bodies:
        enemy_occupied.update(enemy_body[:-1])
    occupied.update(enemy_occupied)
    enemy_distances = [
        _distances(enemy_body[0], occupied, width, height)
        for enemy_body in enemy_bodies
    ]
    enemy_lengths = [len(enemy_body) for enemy_body in enemy_bodies]

    # 相手の次の進入候補を列挙する。長さが同じか相手のほうが
    # 長い場合、そのマスで頭同士が重なる危険を避ける。
    threats = set()
    for snake, enemy_body in zip(opponents, enemy_bodies):
        if len(enemy_body) < len(body):
            continue
        for cell in _neighbors(enemy_body[0], width, height):
            if cell not in occupied:
                threats.add(cell)

    options = []
    for direction, dx, dy in DIRECTIONS:
        destination = (head[0] + dx, head[1] + dy)
        x, y = destination
        if not (0 <= x < width and 0 <= y < height):
            continue
        if destination in occupied:
            continue
        if own["health"] <= 1 and destination not in food:
            continue
        moved = _moved_body(body, destination, food)
        # 1歩後の盤面で、次に尾が退くことも考えて空きを数える。
        blocked = set(moved[1:-1]) | enemy_occupied
        distances = _distances(destination, blocked, width, height)
        escape_distances = _escape_distances(
            destination, blocked, enemy_distances, len(moved), enemy_lengths, width, height
        )
        area = len(escape_distances)
        exits = sum(cell in escape_distances for cell in _neighbors(destination, width, height))
        tail_reachable = moved[-1] in escape_distances
        options.append({
            "move": direction,
            "cell": destination,
            "area": area,
            "exits": exits,
            "head_safe": destination not in threats,
            "space_safe": area >= len(moved) + 2 or tail_reachable,
            "ate": destination in food,
            "distances": distances,
            "escape_distances": escape_distances,
        })

    if not options:
        return "up", "no-safe-move"

    head_safe = [option for option in options if option["head_safe"]]
    if head_safe:
        options = head_safe
    space_safe = [option for option in options if option["space_safe"]]
    if space_safe:
        options = space_safe
    else:
        # 全候補が狭いなら、動けるマスが最も多い候補へ退避する。
        largest = max(option["area"] for option in options)
        options = [option for option in options if option["area"] == largest]

    current_distances = _distances(head, occupied, width, height)
    reachable_food = [cell for cell in sorted(food) if cell in current_distances]
    target = None
    if reachable_food:
        def food_priority(cell):
            own_distance = current_distances[cell]
            enemy_first = any(
                distance.get(cell, width * height + 1) < own_distance
                for distance in enemy_distances
            )
            return enemy_first, own_distance

        target = min(reachable_food, key=food_priority)

    nearest_food = min((current_distances[cell] for cell in reachable_food), default=width * height)
    hungry = own["health"] <= nearest_food + FOOD_MARGIN
    enemy_length = max((len(enemy_body) for enemy_body in enemy_bodies), default=0)
    need_growth = bool(opponents) and len(body) <= enemy_length

    if target is not None and (hungry or need_growth):
        if hungry:
            target = min(reachable_food, key=current_distances.get)

        def feeding_priority(option):
            distance = option["escape_distances"].get(target, width * height + 1)
            if hungry and distance == width * height + 1:
                distance = option["distances"].get(target, width * height + 1)
            if option["ate"]:
                distance = 0
            return -distance, option["area"], option["exits"]

        chosen = max(options, key=feeding_priority)
        mode = "food-for-health" if hungry else "food-for-length"
    else:
        def space_priority(option):
            x, y = option["cell"]
            center_distance = abs(2 * x - width + 1) + abs(2 * y - height + 1)
            return option["area"], option["exits"], not option["ate"], -center_distance

        chosen = max(options, key=space_priority)
        mode = "keep-space"
    return chosen["move"], mode


def info():
    return {
        "apiversion": "1", "author": "group-12", "color": "#296f9b",
        "head": "flytrap", "tail": "mouse",
    }


def start(game_state):
    pass


def end(game_state):
    pass


def move(game_state):
    began = perf_counter()
    direction, mode = _choose_move(game_state)
    elapsed = (perf_counter() - began) * 1000
    print(f"turn={game_state['turn']} move={direction} mode={mode} ms={elapsed:.2f}")
    return {"move": direction}


if __name__ == "__main__":
    from server import run_server

    run_server({"info": info, "start": start, "move": move, "end": end})
