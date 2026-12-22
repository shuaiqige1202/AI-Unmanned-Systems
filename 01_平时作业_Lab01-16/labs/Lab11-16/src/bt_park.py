import py_trees as bt
from patrol_system import Mission, entry

S = bt.common.Status


class Leaf(bt.behaviour.Behaviour):
    def __init__(self, name, fn):
        super().__init__(name)
        self.fn = fn

    def update(self):
        return self.fn()


class TreeMission(Mission):
    def __init__(self, *args):
        super().__init__(*args)
        self.board = bt.blackboard.Client(name="Mission")
        self.board.register_key(key="waypoint", access=bt.common.Access.WRITE)

        def condition(name, check):
            return Leaf(name, lambda: S.SUCCESS if check() else S.FAILURE)

        def report():
            if self.pending:
                self.react()
            return S.SUCCESS

        def step():
            self.move()
            return S.RUNNING

        reaction = bt.composites.Sequence(
            "异常优先",
            memory=False,
            children=[
                condition(
                    "发现新异常或暂停中",
                    lambda: self.pending or self.now() < self.paused_until,
                ),
                Leaf("停车并上报一次", report),
                Leaf(
                    "等待三秒",
                    lambda: S.RUNNING if self.now() < self.paused_until else S.SUCCESS,
                ),
            ],
        )
        home = bt.composites.Sequence(
            "返航",
            memory=False,
            children=[
                condition(
                    "巡检航点已完成",
                    lambda: self.board.waypoint == len(self.points) - 1,
                ),
                Leaf("返回起点", step),
            ],
        )
        self.tree = bt.trees.BehaviourTree(
            bt.composites.Selector(
                "巡检", memory=False, children=[reaction, home, Leaf("巡逻", step)]
            )
        )

    def tick(self):
        self.board.waypoint = self.index
        self.tree.tick()


if __name__ == "__main__":
    entry(TreeMission)
