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

    # ???????????????????????????????
    longer_than_opponents = bool(snakes) and all(len(my_body) > len(s["body"]) for s in snakes)
    target = None
    if longer_than_opponents:
        target = min(snakes, key=lambda s: abs(s["body"][0]["x"] - head[0]) + abs(s["body"][0]["y"] - head[1]))["body"][0]
    else:
        food = board.get("food", [])
        if food:
            target = min(food, key=lambda f: abs(f["x"] - head[0]) + abs(f["y"] - head[1]))

    occupied = {(p["x"], p["y"]) for p in my_body[:-1]}
    for snake in snakes:
        occupied.update((p["x"], p["y"]) for p in snake["body"][:-1])
    # ????????????????????
    dangerous_heads = {(s["body"][0]["x"], s["body"][0]["y"]) for s in snakes if len(my_body) <= len(s["body"])}
    food_positions = {(f["x"], f["y"]) for f in board.get("food", [])}
    safe_moves = []
    for name, (dx, dy) in directions.items():
        pos = (head[0] + dx, head[1] + dy)
        if pos == (neck["x"], neck["y"]):
            continue
        if not (0 <= pos[0] < board["width"] and 0 <= pos[1] < board["height"]):
            continue
        if pos in occupied or pos in dangerous_heads:
            continue
        safe_moves.append((name, pos))

    if not safe_moves:
        # ?????????????????
        return {"move": "up"}

    def score(item):
        _, pos = item
        if target is None:
            return 0
        distance = abs(target["x"] - pos[0]) + abs(target["y"] - pos[1])
        if not longer_than_opponents and pos in food_positions:
            distance -= 10
        return distance

    next_move = min(safe_moves, key=score)[0]
    print(f"MOVE {game_state['turn']}: {next_move}; longer={longer_than_opponents}")
    return {"move": next_move}

# Start server when `python main.py` is run
if __name__ == "__main__":
    from server import run_server

    run_server({"info": info, "start": start, "move": move, "end": end})
