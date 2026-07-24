"""Tank Battle - a small, dependency-free local game made with tkinter.

Controls: WASD / arrow keys to drive, Space to fire, R to restart.
"""
import random
import tkinter as tk


# 游戏窗口和刷新速度的基础设置：
# WIDTH/HEIGHT 是窗口宽高，TILE 是地图方块大小，FPS_MS 是每隔多少毫秒刷新一次画面。
WIDTH, HEIGHT = 960, 640
TILE = 40
FPS_MS = 16


class Tank:
    """表示一辆坦克，玩家和敌人都用这个类创建。"""

    def __init__(self, x, y, color, direction="up", enemy=False):
        # 记录坦克的位置、颜色、朝向和身份。enemy=True 表示这是敌方坦克。
        self.x, self.y = x, y
        self.color = color
        self.direction = direction
        self.enemy = enemy
        # alive 表示坦克是否还活着；cooldown 控制开火间隔，避免连续发射过快。
        self.alive = True
        self.cooldown = 0
        # 敌人会隔一段时间重新决定移动方向，这个计时器让敌人看起来不会一直直线移动。
        self.move_timer = random.randint(35, 120)

    def rect(self):
        # 返回坦克占用的矩形区域，用来判断是否撞到墙、边界或其他坦克。
        return (self.x - 16, self.y - 16, self.x + 16, self.y + 16)

    def move(self, game, direction):
        # 根据方向移动坦克。玩家速度快一些，敌人速度慢一些。
        self.direction = direction
        speed = 3 if not self.enemy else 1.45
        dx, dy = {"up": (0, -speed), "down": (0, speed),
                  "left": (-speed, 0), "right": (speed, 0)}[direction]
        # 先尝试移动，如果发现撞到了障碍物，就退回原位置。
        old_x, old_y = self.x, self.y
        self.x += dx
        self.y += dy
        if game.tank_blocked(self, self.rect()):
            self.x, self.y = old_x, old_y
            return False
        return True

    def fire(self, game):
        # 如果还在冷却中，或者坦克已经被击毁，就不能发射子弹。
        if self.cooldown > 0 or not self.alive:
            return
        # 子弹从炮口方向飞出。dx/dy 表示子弹在横向和纵向上的移动方向。
        dx, dy = {"up": (0, -1), "down": (0, 1),
                  "left": (-1, 0), "right": (1, 0)}[self.direction]
        game.bullets.append(Bullet(self.x + dx * 22, self.y + dy * 22,
                                   dx, dy, self.enemy))
        # 设置开火冷却时间：玩家发射更快，敌人发射更慢。
        self.cooldown = 25 if not self.enemy else 55

    def tick(self, game):
        # 每一帧都会调用 tick，用来更新坦克状态。
        if self.cooldown:
            self.cooldown -= 1
        # 玩家坦克只需要处理冷却；敌方坦克还要自动移动和开火。
        if not self.enemy or not self.alive:
            return
        self.move_timer -= 1
        # 敌人有时会瞄准玩家，有时会随机巡逻，让行为更自然。
        if self.move_timer <= 0:
            if game.player.alive and random.random() < 0.52:
                dx, dy = game.player.x - self.x, game.player.y - self.y
                self.direction = "right" if abs(dx) > abs(dy) and dx > 0 else \
                                 "left" if abs(dx) > abs(dy) else \
                                 "down" if dy > 0 else "up"
            else:
                self.direction = random.choice(["up", "down", "left", "right"])
            self.move_timer = random.randint(35, 110)
        # 如果当前方向走不通，就尽快重新选择方向。
        if not self.move(game, self.direction):
            self.move_timer = 0
        # 敌人有一个小概率自动开火。
        if self.cooldown == 0 and random.random() < 0.018:
            self.fire(game)


class Bullet:
    """表示一颗子弹，负责飞行、撞墙、击中坦克等逻辑。"""

    def __init__(self, x, y, dx, dy, from_enemy):
        # x/y 是子弹当前位置，dx/dy 是飞行方向，from_enemy 标记它来自玩家还是敌人。
        self.x, self.y, self.dx, self.dy = x, y, dx, dy
        self.from_enemy = from_enemy
        self.alive = True

    def tick(self, game):
        # 子弹每一帧向自己的方向前进一小段距离。
        self.x += self.dx * 7
        self.y += self.dy * 7
        # 飞出战场后，子弹就消失。
        if not (0 <= self.x <= WIDTH and 48 <= self.y <= HEIGHT):
            self.alive = False
            return
        # 打到砖墙时，砖墙和子弹都会消失。
        for brick in game.bricks[:]:
            if brick[0] <= self.x <= brick[0] + TILE and brick[1] <= self.y <= brick[1] + TILE:
                game.bricks.remove(brick)
                self.alive = False
                return
        # 打到钢墙时，子弹消失，但钢墙保留。
        for x, y in game.steel:
            if x <= self.x <= x + TILE and y <= self.y <= y + TILE:
                self.alive = False
                return
        # 玩家子弹只打敌人；敌人子弹只打玩家。
        targets = game.enemies if not self.from_enemy else [game.player]
        for tank in targets:
            if tank.alive and tank.x - 17 <= self.x <= tank.x + 17 and tank.y - 17 <= self.y <= tank.y + 17:
                tank.alive = False
                self.alive = False
                # 击毁敌人会加分。
                if tank.enemy:
                    game.score += 100
                return


class TankBattle:
    """游戏主类，负责创建窗口、处理键盘、更新规则和绘制画面。"""

    def __init__(self, root):
        # 初始化窗口和画布。Canvas 是 tkinter 中用来画图形的区域。
        self.root = root
        self.root.title("Tank Battle")
        self.root.resizable(False, False)
        self.canvas = tk.Canvas(root, width=WIDTH, height=HEIGHT, bg="#18212b", highlightthickness=0)
        self.canvas.pack()
        # keys 用来记录当前按住了哪些键，这样可以持续移动，而不是只移动一下。
        self.keys = set()
        root.bind("<KeyPress>", self.key_down)
        root.bind("<KeyRelease>", self.key_up)
        # 开始一局新游戏，并启动循环刷新。
        self.restart()
        self.game_loop()

    def restart(self):
        # 重置分数、游戏状态、玩家坦克、敌方坦克、子弹和地图障碍物。
        self.score, self.state = 0, "playing"
        self.player = Tank(WIDTH / 2, HEIGHT - 52, "#5cc8ff")
        self.enemies = [Tank(100, 100, "#ff716b", "down", True),
                        Tank(480, 100, "#ffb84c", "down", True),
                        Tank(860, 100, "#e985ff", "down", True),
                        Tank(270, 235, "#ff716b", "right", True),
                        Tank(690, 235, "#ffb84c", "left", True)]
        self.bullets = []
        # 砖墙位置：每个坐标代表一个 40 像素的可破坏墙块。
        self.bricks = [(x, y) for x, y in [
            (160, 160), (200, 160), (320, 120), (640, 120), (720, 160), (760, 160),
            (80, 320), (120, 320), (160, 320), (400, 280), (440, 280), (480, 280),
            (800, 320), (840, 320), (320, 440), (360, 440), (600, 440), (640, 440),
        ]]
        # 钢墙位置：钢墙不能被子弹打掉，只能阻挡移动和子弹。
        self.steel = [(x, y) for x, y in [(280, 200), (680, 200), (240, 360), (680, 360), (440, 480), (480, 480)]]

    def key_down(self, event):
        # 有按键按下时记录下来；空格发射，游戏结束后按 R 重新开始。
        key = event.keysym.lower()
        if key == "r" and self.state != "playing":
            self.restart()
        if key == "space" and self.state == "playing":
            self.player.fire(self)
        self.keys.add(key)

    def key_up(self, event):
        # 松开按键时，从已按住的按键集合中移除。
        self.keys.discard(event.keysym.lower())

    def tank_blocked(self, tank, rect):
        # 判断坦克移动后的矩形区域是否被挡住。
        x1, y1, x2, y2 = rect
        # 不能开出窗口，也不能进入顶部信息栏区域。
        if x1 < 0 or x2 > WIDTH or y1 < 48 or y2 > HEIGHT:
            return True
        # 不能穿过砖墙和钢墙。
        for x, y in self.bricks + self.steel:
            if x1 < x + TILE and x2 > x and y1 < y + TILE and y2 > y:
                return True
        # 不能穿过其他还活着的坦克。
        for other in [self.player] + self.enemies:
            if other is not tank and other.alive:
                ox1, oy1, ox2, oy2 = other.rect()
                if x1 < ox2 and x2 > ox1 and y1 < oy2 and y2 > oy1:
                    return True
        return False

    def update(self):
        # 更新一帧游戏逻辑：移动、开火冷却、敌人行动、子弹碰撞、输赢判断。
        if self.state != "playing":
            return
        # 根据当前按住的 WASD 或方向键，决定玩家坦克移动方向。
        direction = None
        for keys, d in [(("w", "up"), "up"), (("s", "down"), "down"),
                        (("a", "left"), "left"), (("d", "right"), "right")]:
            if any(k in self.keys for k in keys):
                direction = d
        if direction:
            self.player.move(self, direction)
        # 玩家开火冷却倒计时。
        if self.player.cooldown:
            self.player.cooldown -= 1
        # 更新所有敌人和所有子弹。
        for enemy in self.enemies:
            enemy.tick(self)
        for bullet in self.bullets:
            bullet.tick(self)
        # 清理已经消失的子弹，避免列表越来越长。
        self.bullets = [b for b in self.bullets if b.alive]
        # 判断游戏结束条件：玩家被击毁则失败，敌人全灭则胜利。
        if not self.player.alive:
            self.state = "lost"
        elif not any(e.alive for e in self.enemies):
            self.state = "won"

    def draw_tank(self, tank):
        # 在画布上画一辆坦克，包括车身、炮管和中心圆点。
        if not tank.alive:
            return
        x, y = tank.x, tank.y
        self.canvas.create_rectangle(x - 16, y - 16, x + 16, y + 16, fill=tank.color, outline="#f4f7fb", width=2)
        self.canvas.create_rectangle(x - 10, y - 12, x + 10, y + 12, fill=tank.color, outline="")
        dx, dy = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[tank.direction]
        self.canvas.create_line(x, y, x + dx * 25, y + dy * 25, fill="#f4f7fb", width=6)
        self.canvas.create_oval(x - 5, y - 5, x + 5, y + 5, fill="#29333e", outline="")

    def render(self):
        # 重新绘制整个画面。每一帧都会先清空画布，再按顺序画出最新状态。
        c = self.canvas
        c.delete("all")
        # 顶部状态栏：显示标题、分数和剩余敌人数量。
        c.create_rectangle(0, 0, WIDTH, 48, fill="#0e141c", outline="")
        c.create_text(22, 24, anchor="w", text="TANK BATTLE", fill="#f7fbff", font=("Arial", 16, "bold"))
        c.create_text(WIDTH - 22, 24, anchor="e", text=f"SCORE  {self.score:04d}     ENEMIES  {sum(e.alive for e in self.enemies)}", fill="#aebdcd", font=("Arial", 12, "bold"))
        # 绘制钢墙。
        for x, y in self.steel:
            c.create_rectangle(x, y, x + TILE, y + TILE, fill="#657382", outline="#a7b4c0", width=2)
            c.create_line(x + 4, y + 10, x + 36, y + 10, fill="#394652", width=2)
            c.create_line(x + 4, y + 28, x + 36, y + 28, fill="#394652", width=2)
        # 绘制砖墙，并用几条线画出砖块纹理。
        for x, y in self.bricks:
            c.create_rectangle(x, y, x + TILE, y + TILE, fill="#ae633f", outline="#e29a6b")
            c.create_line(x, y + 20, x + TILE, y + 20, fill="#70402d")
            c.create_line(x + 20, y, x + 20, y + 20, fill="#70402d")
            c.create_line(x + 10, y + 20, x + 10, y + 40, fill="#70402d")
            c.create_line(x + 30, y + 20, x + 30, y + 40, fill="#70402d")
        # 绘制所有正在飞行的子弹。
        for bullet in self.bullets:
            c.create_oval(bullet.x - 4, bullet.y - 4, bullet.x + 4, bullet.y + 4, fill="#fff47b", outline="")
        # 绘制玩家和敌人坦克。
        self.draw_tank(self.player)
        for enemy in self.enemies:
            self.draw_tank(enemy)
        # 底部操作提示。
        c.create_text(18, HEIGHT - 14, anchor="w", text="Move: WASD / Arrow keys    Fire: Space", fill="#91a2b5", font=("Arial", 10))
        # 如果游戏结束，显示胜利或失败提示，并提示按 R 重开。
        if self.state != "playing":
            c.create_rectangle(190, 225, WIDTH - 190, 420, fill="#101923", outline="#5c7186", width=2)
            title = "MISSION COMPLETE" if self.state == "won" else "TANK DESTROYED"
            color = "#79ed9b" if self.state == "won" else "#ff887d"
            c.create_text(WIDTH / 2, 285, text=title, fill=color, font=("Arial", 28, "bold"))
            c.create_text(WIDTH / 2, 328, text=f"Final score: {self.score}", fill="#eff6fc", font=("Arial", 15))
            c.create_text(WIDTH / 2, 375, text="Press R to play again", fill="#aebdcd", font=("Arial", 13))

    def game_loop(self):
        # 游戏循环：先更新规则，再绘制画面，然后预约下一次刷新。
        self.update()
        self.render()
        self.root.after(FPS_MS, self.game_loop)


if __name__ == "__main__":
    # 只有直接运行这个文件时，才创建窗口并启动游戏。
    app = tk.Tk()
    TankBattle(app)
    app.mainloop()
