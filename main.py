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

import collections
import typing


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


def make_hamiltonian_cycle(width: int, height: int):
    """Return a cycle covering the board when at least one dimension is even."""
    transpose = False
    if height % 2:
        if width % 2:
            return None
        width, height = height, width
        transpose = True

    # Top row, then serpentine through the remaining columns, leaving column 0
    # for the return path. This closes cleanly because height is even.
    cycle = [(x, 0) for x in range(width)]
    for y in range(1, height):
        xs = range(width - 1, 0, -1) if y % 2 else range(1, width)
        cycle.extend((x, y) for x in xs)
    cycle.extend((0, y) for y in range(height - 1, 0, -1))

    if transpose:
        cycle = [(y, x) for x, y in cycle]
    return cycle


def shortest_path(start, goal, width, height, blocked):
    """BFS distance and first step through unoccupied board squares."""
    queue = collections.deque([(start, 0, None)])
    seen = {start}
    while queue:
        pos, distance, first_step = queue.popleft()
        if pos == goal:
            return distance, first_step
        for name, (dx, dy) in (("up", (0, 1)), ("down", (0, -1)),
                               ("left", (-1, 0)), ("right", (1, 0))):
            nxt = (pos[0] + dx, pos[1] + dy)
            if (0 <= nxt[0] < width and 0 <= nxt[1] < height
                    and nxt not in blocked and nxt not in seen):
                seen.add(nxt)
                queue.append((nxt, distance + 1, first_step or name))
    return None, None


def shortest_path_to_any(start, goals, width, height, blocked):
    """Return the shortest route to any goal square."""
    goals = set(goals)
    if not goals:
        return None, None
    queue = collections.deque([(start, 0, None)])
    seen = {start}
    while queue:
        pos, distance, first_step = queue.popleft()
        if pos in goals:
            return distance, first_step
        for name, (dx, dy) in (("up", (0, 1)), ("down", (0, -1)),
                               ("left", (-1, 0)), ("right", (1, 0))):
            nxt = (pos[0] + dx, pos[1] + dy)
            if (0 <= nxt[0] < width and 0 <= nxt[1] < height
                    and nxt not in blocked and nxt not in seen):
                seen.add(nxt)
                queue.append((nxt, distance + 1, first_step or name))
    return None, None


def reachable_area(start, width, height, blocked):
    queue = collections.deque([start])
    seen = {start}
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((0, 1), (0, -1), (-1, 0), (1, 0)):
            nxt = (x + dx, y + dy)
            if (0 <= nxt[0] < width and 0 <= nxt[1] < height
                    and nxt not in blocked and nxt not in seen):
                seen.add(nxt)
                queue.append(nxt)
    return len(seen)


# move is called on every turn and returns your next move
# Valid moves are "up", "down", "left", or "right"
# See https://docs.battlesnake.com/api/example-move for available data
def move(game_state: typing.Dict) -> typing.Dict:
    directions = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}
    you = game_state["you"]
    my_body = you["body"]
    my_head = my_body[0]
    head = (my_head["x"], my_head["y"])
    neck = my_body[1] if len(my_body) > 1 else my_head
    board = game_state["board"]
    snakes = [s for s in board["snakes"] if s["id"] != you["id"]]

    width, height = board["width"], board["height"]
    food = board.get("food", [])
    food_positions = {(f["x"], f["y"]) for f in food}

    # Treat snake bodies as walls. Our tail may move away unless we eat this turn.
    occupied = {(p["x"], p["y"]) for p in my_body}
    if (my_body[-1]["x"], my_body[-1]["y"]) not in food_positions:
        occupied.discard((my_body[-1]["x"], my_body[-1]["y"]))
    for snake in snakes:
        occupied.update((p["x"], p["y"]) for p in snake["body"])

    legal_moves = []
    safe_moves = []
    for name, (dx, dy) in directions.items():
        pos = (head[0] + dx, head[1] + dy)
        if pos == (neck["x"], neck["y"]):
            continue
        if not (0 <= pos[0] < board["width"] and 0 <= pos[1] < board["height"]):
            continue
        if pos in occupied:
            continue
        legal_moves.append((name, pos))
        # Avoid head-to-head squares against an equal or longer opponent.
        # If we are longer, these squares become useful attack opportunities.
        if any(len(s["body"]) >= len(my_body)
               and abs(s["body"][0]["x"] - pos[0]) + abs(s["body"][0]["y"] - pos[1]) <= 1
               for s in snakes):
            continue
        safe_moves.append((name, pos))

    if not safe_moves:
        if legal_moves:
            fallback = max(legal_moves, key=lambda item: reachable_area(
                item[1], width, height, occupied - {item[1]}))[0]
            return {"move": fallback}
        return {"move": "up"}

    cycle = make_hamiltonian_cycle(width, height)
    cycle_next = {}
    if cycle:
        cycle_next = {cycle[i]: cycle[(i + 1) % len(cycle)] for i in range(len(cycle))}

    health = you.get("health", 100)

    # Find food routes and estimate whether we can beat opponents to each item.
    candidates = []
    for item in food:
        goal = (item["x"], item["y"])
        my_distance, first_step = shortest_path(head, goal, width, height, occupied)
        if my_distance is None or first_step is None:
            continue
        opponents = []
        for snake in snakes:
            other_head = (snake["body"][0]["x"], snake["body"][0]["y"])
            other_blocked = {(p["x"], p["y"]) for p in snake["body"][:-1]}
            for other_snake in board["snakes"]:
                if other_snake["id"] != snake["id"]:
                    other_blocked.update((p["x"], p["y"]) for p in other_snake["body"])
            dist, _ = shortest_path(other_head, goal, width, height, other_blocked)
            if dist is not None:
                opponents.append((dist, len(snake["body"])))
        # Prefer food we can reach first; a tie favors us only when we are longer.
        margin = min((dist - my_distance + (1 if len(my_body) > size else -1)
                      for dist, size in opponents), default=width * height)
        candidates.append((margin, -my_distance, first_step))

    winning_food = [candidate for candidate in candidates if candidate[0] >= 0]
    # Among apples we can win, prefer the nearest one; use the lead as a tiebreaker.
    best_food = (max(winning_food, key=lambda candidate: (candidate[1], candidate[0]))
                 if winning_food else (max(candidates) if candidates else None))
    food_step = best_food[2] if best_food else None
    food_distance = -best_food[1] if best_food else None
    food_margin = best_food[0] if best_food else None

    # With a clear size lead, approach from the side opposite the nearest edge
    # to pressure the opponent toward that edge.
    attack_routes = []
    for snake in snakes:
        if len(my_body) < max(6, len(snake["body"]) + 2):
            continue
        enemy_head = (snake["body"][0]["x"], snake["body"][0]["y"])
        edge_steps = [
            (enemy_head[0], (-1, 0)),
            (width - 1 - enemy_head[0], (1, 0)),
            (enemy_head[1], (0, -1)),
            (height - 1 - enemy_head[1], (0, 1)),
        ]
        _, toward_edge = min(edge_steps, key=lambda item: item[0])
        behind = (enemy_head[0] - toward_edge[0], enemy_head[1] - toward_edge[1])
        distance, first_step = None, None
        if (0 <= behind[0] < width and 0 <= behind[1] < height
                and behind not in occupied):
            distance, first_step = shortest_path(head, behind, width, height, occupied)

        # If the preferred herding square is blocked, approach another side.
        attack_squares = []
        for dx, dy in directions.values():
            square = (enemy_head[0] + dx, enemy_head[1] + dy)
            if (0 <= square[0] < width and 0 <= square[1] < height
                    and square not in occupied and square != behind):
                attack_squares.append(square)
        if distance is None:
            distance, first_step = shortest_path_to_any(
                head, attack_squares, width, height, occupied)
        if distance is not None and first_step:
            attack_routes.append((distance, first_step, snake))

    attack_routes.sort(key=lambda route: route[0])
    if attack_routes:
        attack_distance, attack_step, target_snake = attack_routes[0]
        attack_is_safe = any(name == attack_step and reachable_area(
            pos, width, height, occupied - {pos}) >= len(my_body) + 2
            for name, pos in safe_moves)
        # Favor a nearby attack when we have a size advantage. Low health still
        # makes food the priority unless the opponent is within striking range.
        attack_range = 7 if health > 70 else 3
        food_is_urgent = health <= 45
        if (attack_is_safe and attack_distance <= attack_range
                and (not food_is_urgent or attack_distance <= 1)):
            for name, _ in safe_moves:
                if name == attack_step:
                    print(f"MOVE {game_state['turn']}: {name}; attacking={target_snake['id']}")
                    return {"move": name}

    # Take an apple we can beat an opponent to, then resume the cycle.
    if food_step and (health <= 65 or (food_distance <= 4 and food_margin >= 0)):
        for name, _ in safe_moves:
            if name == food_step:
                return {"move": name}

    # With no immediate attack or food opportunity, follow the full-board loop.
    if health > 65 and cycle and head in cycle_next:
        preferred = cycle_next[head]
        for name, pos in safe_moves:
            if pos == preferred:
                return {"move": name}

    # If no safe food route (or no circuit on an odd-by-odd board), choose the
    # safe move that leaves the largest reachable region.
    best_move = max(safe_moves, key=lambda move_and_pos: reachable_area(
        move_and_pos[1], width, height, occupied - {move_and_pos[1]}))[0]
    next_move = best_move
    print(f"MOVE {game_state['turn']}: {next_move}; health={you.get('health', 100)}")
    return {"move": next_move}

# Start server when `python main.py` is run
if __name__ == "__main__":
    from server import run_server

    run_server({"info": info, "start": start, "move": move, "end": end})
