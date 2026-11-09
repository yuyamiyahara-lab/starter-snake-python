"""外周閉路の生成と、ルート追従の検証。"""

import random

import main


DELTAS = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}


def assert_cycle(route, head, body, food, width, height):
    assert route, "閉路が空"
    assert route[0] == [head[0], head[1]], (route[0], head)
    cells = [(c[0], c[1]) for c in route]
    assert len(cells) == len(set(cells)), "マスが重複している"
    assert len(cells) >= 4
    for a, b in zip(cells, cells[1:]):
        assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1, (a, b)
    a, b = cells[-1], cells[0]
    assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1, (a, b)
    for x, y in cells:
        assert 0 <= x < width and 0 <= y < height, (x, y)
    # 頭からしっぽの閉路では、末尾が首で、体はそこから逆順に並ぶ。
    if len(body) >= 3 and len(set(body)) == len(body) and cells[-1] == body[1]:
        for index in range(1, len(body)):
            assert cells[-index] == body[index], (index, cells[-index], body[index])


def simulate(width, height, snake, food, steps=300):
    head = snake[0]
    built = main.build_cycle(head, snake, food, width, height)
    assert built, "閉路が空"
    route, _hits_food = built
    assert_cycle(route, head, snake, food, width, height)
    body = list(snake)
    for step in range(steps):
        move = main._next_move_on_route(route, body[0])
        assert move is not None, step
        dx, dy = DELTAS[move]
        nxt = (body[0][0] + dx, body[0][1] + dy)
        assert 0 <= nxt[0] < width and 0 <= nxt[1] < height, nxt
        body = [nxt] + body[:-1]
    return route


def random_snake(width, height, rng):
    occupied = set()
    head = (rng.randrange(width), rng.randrange(height))
    snake = [head]
    occupied.add(head)
    for _ in range(2):
        options = []
        x, y = snake[-1]
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in occupied:
                options.append((nx, ny))
        if not options:
            return None
        nxt = rng.choice(options)
        snake.append(nxt)
        occupied.add(nxt)
    return snake


def test_head_to_tail_cycle():
    body = [(2, 2), (2, 1), (2, 0)]
    # 空きの道があるので、離れた餌は踏まない。
    cycle, tail_index, hits_food = main._cycle_along_body(body, {(0, 0)}, 5, 5)
    assert cycle[0] == (2, 2)
    assert cycle[tail_index] == (2, 0)
    assert cycle[-1] == (2, 1)
    assert (0, 0) not in cycle
    assert hits_food is False
    route, hits_food = main.build_cycle((2, 2), body, [(0, 0)], 5, 5)
    assert [0, 0] not in route
    assert hits_food is False

    # 頭の周囲が餌だけなので、塞いでいる餌を通る。
    blocked_body = [(0, 1), (0, 0), (1, 0)]
    foods = {
        (x, y)
        for x in range(3)
        for y in range(3)
        if (x, y) not in blocked_body
    }
    forced, forced_tail, hits_food = main._cycle_along_body(blocked_body, foods, 3, 3)
    assert forced[forced_tail] == (1, 0)
    assert hits_food is True
    assert any(cell in foods for cell in forced[: forced_tail + 1])
    assert main._is_valid_cycle(forced)
    print("head to tail cycle ok")


def test_extend_open_pair():
    # →→→→ / 埋空空埋 を、→↓→→ / 埋→↑埋 にする。
    cycle = [
        (0, 2),
        (1, 2),
        (2, 2),
        (3, 2),
        (3, 3),
        (2, 3),
        (1, 3),
        (0, 3),
    ]
    food = {(0, 1), (3, 1), (0, 0), (1, 0), (2, 0), (3, 0)}
    route = main._extend_open_pairs(cycle, food, 4, 4, None)
    assert route == [
        (0, 2),
        (1, 2),
        (1, 1),
        (2, 1),
        (2, 2),
        (3, 2),
        (3, 3),
        (2, 3),
        (1, 3),
        (0, 3),
    ]
    # 体が2マスでは頭からしっぽの閉路を作らない。
    assert main.build_cycle((0, 0), [(0, 0), (0, 1)], [], 4, 4) is None
    route, _hits_food = main.build_cycle((0, 0), [(0, 0), (0, 1), (0, 2)], [], 4, 4)
    assert route[0] == [0, 0]
    assert route[-1] == [0, 1]
    assert main._is_valid_cycle([(c[0], c[1]) for c in route])
    print("extend open pair ok")


def test_extend_food_before_exhaustion():
    # 下段の (2,0) が餌。(2,1)→(3,1) の下が餌と空き。
    cycle = [
        [0, 1],
        [0, 0],
        [1, 0],
        [1, 1],
        [2, 1],
        [3, 1],
        [3, 2],
        [2, 2],
        [1, 2],
        [0, 2],
    ]
    food = {(2, 0)}
    # 5手目で (3,1) に着いて尽きる。その手前の辺から餌へ伸ばせる。
    reached = main._extend_open_pairs_from_exhaustion(cycle, food, 5, 4, 3, None)
    assert [2, 0] in reached
    assert [3, 0] in reached
    assert reached[0] == [0, 1]
    assert main._is_valid_cycle([(c[0], c[1]) for c in reached])
    # 2手目で尽きるため、餌の辺まで辿らない。
    missed = main._extend_open_pairs_from_exhaustion(cycle, food, 2, 4, 3, None)
    assert missed == cycle
    print("extend food before exhaustion ok")


def test_fixed_cases():
    cases = [
        ((5, 5), [(5, 4), (5, 3)], []),
        ((0, 0), [(1, 0), (2, 0)], []),
        ((10, 5), [(9, 5), (8, 5)], [(0, 0), (3, 0), (10, 10)]),
        ((1, 1), [(1, 0), (2, 0)], [(0, 5), (5, 0), (5, 10), (10, 5)]),
        ((7, 2), [(7, 1), (7, 0)], [(0, 0), (1, 0), (10, 1)]),
    ]
    for head, body, food in cases:
        snake = [head] + body
        simulate(11, 11, snake, food, steps=200)
    print("fixed cases ok")


def test_random(n=80):
    rng = random.Random(0)
    ok = 0
    for _ in range(n):
        snake = random_snake(11, 11, rng)
        if snake is None:
            continue
        cells = [(x, y) for x in range(11) for y in range(11) if (x, y) not in snake]
        rng.shuffle(cells)
        food = cells[: rng.randint(0, 6)]
        try:
            simulate(11, 11, snake, food, steps=120)
        except AssertionError as exc:
            print("FAIL", snake, food, exc)
            raise
        ok += 1
    print(f"random ok {ok}")


def game_state(game_id, turn, snake, food, width=11, height=11, health=None):
    you = {
        "length": len(snake),
        "body": [{"x": x, "y": y} for x, y in snake],
    }
    if health is not None:
        you["health"] = health
    return {
        "game": {"id": game_id},
        "turn": turn,
        "board": {
            "width": width,
            "height": height,
            "food": [{"x": x, "y": y} for x, y in food],
            "snakes": [],
        },
        "you": you,
    }


def test_recompute_timing():
    main._routes.clear()
    snake = [(5, 5), (5, 4), (5, 3)]
    food = [(0, 0), (10, 3)]
    state = game_state("g1", 0, snake, food)
    main.start(state)
    assert "g1" not in main._routes
    # 1手目はルートを作らず、餌を避けて進む。
    move = main.move(state)
    assert move["move"] in {"up", "down", "left", "right"}
    assert "g1" not in main._routes

    # 2手目で頭からしっぽの閉路を保存する。
    state = game_state("g1", 1, snake, food)
    main.move(state)
    route_at_start = [tuple(c) for c in main._routes["g1"]["route"]]
    assert route_at_start[0] == (5, 5)

    # 餌を取っていないターンは同じ配列を使い続ける。
    for turn in range(2, 5):
        move = main.move(game_state("g1", turn, snake, food))
        assert move["move"] in {"up", "down", "left", "right"}
    assert [tuple(c) for c in main._routes["g1"]["route"]] == route_at_start

    # 体長が増えた次のターンだけ作り直す。
    grown = [(4, 5), (5, 5), (5, 4), (5, 3)]
    main.move(game_state("g2", 1, snake, food))
    before = main._routes["g2"]["route"]
    main.move(game_state("g2", 2, snake, food))
    assert main._routes["g2"]["route"] == before
    main.move(game_state("g2", 3, grown, [(10, 3)]))
    after = main._routes["g2"]["route"]
    assert after[0] == [4, 5]
    assert after != before
    assert main._routes["g2"]["avoid_food_retry"] is main._routes["g2"]["hits_food"]
    main.end(game_state("g2", 3, grown, [(10, 3)]))
    assert "g2" not in main._routes
    print("recompute timing ok")


def test_retry_route_until_it_avoids_food():
    main._routes.clear()
    # 食べる前の閉路。次の手で体長が増える。
    main._routes["eat"] = {
        "route": [[1, 1], [1, 0], [2, 0], [2, 1]],
        "food_route": None,
        "snake_length": 3,
        "avoid_food_retry": False,
    }
    # 頭 (0,0) の出口は餌 (0,1) だけ。閉路はその餌を通る。
    boxed = [(0, 0), (1, 0), (2, 0), (2, 1)]
    main.move(game_state("eat", 5, boxed, [(0, 1)], width=6, height=6))
    assert main._routes["eat"]["avoid_food_retry"] is True
    assert [0, 1] in main._routes["eat"]["route"]

    # 体長はそのまま。印があるので作り直し、離れた餌を通らない閉路で印を消す。
    opened = [(1, 2), (1, 1), (1, 0), (2, 0)]
    main.move(game_state("eat", 6, opened, [(5, 5)], width=6, height=6))
    assert main._routes["eat"]["avoid_food_retry"] is False
    assert [5, 5] not in main._routes["eat"]["route"]
    kept = [list(cell) for cell in main._routes["eat"]["route"]]
    main.move(game_state("eat", 7, opened, [(5, 5)], width=6, height=6))
    assert main._routes["eat"]["route"] == kept
    print("retry route until it avoids food ok")


def test_food_route_only_on_deadly_loop():
    main._routes.clear()
    cycle = [
        [0, 1],
        [0, 0],
        [1, 0],
        [1, 1],
        [2, 1],
        [3, 1],
        [3, 2],
        [2, 2],
        [1, 2],
        [0, 2],
    ]
    snake = [(0, 1), (0, 2)]
    food = [(2, 0)]
    main._routes["gf"] = {
        "route": [list(cell) for cell in cycle],
        "food_route": None,
        "snake_length": len(snake),
    }
    # 一周が10手。体力が長さ+1と違うあいだは既存ルートのまま。
    main.move(game_state("gf", 0, snake, food, width=4, height=3, health=100))
    assert main._routes["gf"]["food_route"] is None
    main.move(game_state("gf", 1, snake, food, width=4, height=3, health=10))
    assert main._routes["gf"]["food_route"] is None
    assert main._routes["gf"]["route"] == cycle

    # 体力がルートの長さ+1と一致したとき、頭から戻って餌を挟む。
    main.move(game_state("gf", 2, snake, food, width=4, height=3, health=11))
    food_route = main._routes["gf"]["food_route"]
    assert [2, 0] in food_route
    assert [3, 0] in food_route
    assert food_route[0] == [0, 1]
    # 一度移ったら、作り直すまでそのルートを保持する。
    main.move(game_state("gf", 3, snake, food, width=4, height=3, health=9))
    assert main._routes["gf"]["food_route"] == food_route
    print("food route only on deadly loop ok")


def test_lone_food_uses_nearest_path():
    main._routes.clear()
    # 外周8マスの閉路。中央の餌は2マスの膨らみでは入れない。
    cycle = [
        [0, 0],
        [1, 0],
        [2, 0],
        [2, 1],
        [2, 2],
        [1, 2],
        [0, 2],
        [0, 1],
    ]
    snake = [(0, 0), (0, 1)]
    food = [(1, 1)]
    main._routes["hole"] = {
        "route": [list(cell) for cell in cycle],
        "food_route": None,
        "snake_length": len(snake),
    }
    main.move(game_state("hole", 0, snake, food, width=3, height=3, health=9))
    food_route = main._routes["hole"]["food_route"]
    assert food_route[0] == [0, 0]
    assert food_route[-1] == [1, 1]
    assert [1, 1] in food_route
    assert main._next_move_on_route(food_route, (0, 0)) == "right"
    assert main._routes["hole"]["route"] == cycle
    print("lone food uses nearest path ok")


def test_food_bulge_stops_when_food_is_included():
    # 頭 (0,0)。戻ると先に (1,2) と (0,2) がある。ここが餌なら、奥の (2,2) は足さない。
    route = [(0, 0), (1, 0), (1, 1), (0, 1)]
    with_food = main._extend_backward_from_head(route, {(1, 2)}, 4, 4, None)
    assert (1, 2) in with_food
    assert (0, 2) in with_food
    assert (2, 2) not in with_food
    assert (2, 1) not in with_food

    # (1,2) が空きなら、その辺を足したあと新しい辺から (2,2) の餌へ入って終える。
    opened = main._extend_backward_from_head(route, {(2, 2)}, 4, 4, None)
    assert (1, 2) in opened
    assert (0, 2) in opened
    assert (2, 2) in opened
    assert (2, 1) in opened
    assert (3, 0) not in opened
    assert (2, 0) not in opened

    # 閉路にすでに餌があるときは、膨らませない。
    already = [(0, 0), (1, 0), (1, 1), (0, 1)]
    kept = main._extend_backward_from_head(already, {(1, 0)}, 4, 4, None)
    assert kept == already
    print("food bulge stops when food is included ok")


def test_stacked_tail_avoids_body():
    # 食べた次のターンは、しっぽの座標が末尾に2回入る。
    body = [(1, 2), (1, 1), (1, 0), (0, 0), (0, 0)]
    route, _hits_food = main.build_cycle((1, 2), body, [], 6, 6)
    cells = [(cell[0], cell[1]) for cell in route]
    assert cells[0] == (1, 2)
    assert cells[-1] == (1, 1)
    assert cells[1] not in {(1, 1), (1, 0), (0, 0)}
    print("stacked tail avoids body ok")


def test_stacked_tail_does_not_step_directly_into_tail():
    # 頭 (2,1) はしっぽ (1,1) の真横。空きは (2,0) にもある。
    # 食べた直後の直行は、残ったしっぽに衝突する。
    body = [
        (2, 1),
        (3, 1),
        (3, 2),
        (2, 2),
        (1, 2),
        (1, 1),
        (1, 1),
    ]
    route, _hits_food = main.build_cycle((2, 1), body, [], 6, 6)
    assert route is not None
    assert route[0] == [2, 1]
    assert route[1] != [1, 1]
    assert route[-1] == [3, 1]
    print("stacked tail does not step directly into tail ok")


if __name__ == "__main__":
    test_head_to_tail_cycle()
    test_extend_open_pair()
    test_extend_food_before_exhaustion()
    test_fixed_cases()
    test_random()
    test_recompute_timing()
    test_retry_route_until_it_avoids_food()
    test_food_route_only_on_deadly_loop()
    test_lone_food_uses_nearest_path()
    test_food_bulge_stops_when_food_is_included()
    test_stacked_tail_avoids_body()
    test_stacked_tail_does_not_step_directly_into_tail()
    print("all passed")
