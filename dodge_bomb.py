import math
import os
import random
import sys
import time

import pygame as pg


WIDTH, HEIGHT = 1100, 650
DELTA = {
    pg.K_UP: (0, -5),
    pg.K_DOWN: (0, +5),
    pg.K_LEFT: (-5, 0),
    pg.K_RIGHT: (+5, 0),
}
os.chdir(os.path.dirname(os.path.abspath(__file__)))


def check_bound(obj_rct: pg.Rect) -> tuple[bool, bool]:
    """
    引数: こうかとんRectかばくだんRect
    戻り値: タプル(横方向判定結果, 縦方向判定結果)
    画面内ならTrue, 画面外ならFalse
    """
    yoko, tate = True, True
    if obj_rct.left < 0 or WIDTH < obj_rct.right:
        yoko = False
    if obj_rct.top < 0 or HEIGHT < obj_rct.bottom:
        tate = False
    return yoko, tate


def gameover(screen: pg.Surface) -> None:
    """
    ゲームオーバー時に画面を暗転させ、泣いているこうかとんと
    「Game Over」の文字を5秒間表示する。
    引数: screen: ゲーム画面のSurface
    戻り値: なし
    """
    go_img = pg.Surface((WIDTH, HEIGHT))
    pg.draw.rect(go_img, (0, 0, 0), (0, 0, WIDTH, HEIGHT))
    go_img.set_alpha(180)

    font = pg.font.Font(None, 80)
    txt_img = font.render("Game Over", True, (255, 255, 255))
    txt_rct = txt_img.get_rect(center=(WIDTH // 2, HEIGHT // 2))
    go_img.blit(txt_img, txt_rct)

    cry_img = pg.transform.rotozoom(pg.image.load("fig/8.png"), 0, 0.9)
    cry_rct_l = cry_img.get_rect(center=(WIDTH // 2 - 180, HEIGHT // 2))
    cry_rct_r = cry_img.get_rect(center=(WIDTH // 2 + 180, HEIGHT // 2))
    go_img.blit(cry_img, cry_rct_l)
    go_img.blit(cry_img, cry_rct_r)

    screen.blit(go_img, [0, 0])
    pg.display.update()
    time.sleep(5)


def init_bb_imgs() -> tuple[list[pg.Surface], list[int]]:
    """
    爆弾のサイズ（10段階）のSurfaceリストと加速度リストを生成して返す。
    引数: なし
    戻り値: (爆弾Surfaceのリスト, 加速度のリスト) のタプル
    """
    bb_imgs: list[pg.Surface] = []
    for r in range(1, 11):
        bb_img = pg.Surface((20 * r, 20 * r))
        pg.draw.circle(bb_img, (255, 0, 0), (10 * r, 10 * r), 10 * r)
        bb_img.set_colorkey((0, 0, 0))
        bb_imgs.append(bb_img)
    bb_accs = [a for a in range(1, 11)]
    return bb_imgs, bb_accs


def get_kk_imgs() -> dict[tuple[int, int], pg.Surface]:
    """
    移動量タプルに対応する回転・反転済みのこうかとん画像辞書を返す。
    引数: なし
    戻り値: {(dx, dy): こうかとんSurface} の辞書
    """
    base_img = pg.transform.rotozoom(pg.image.load("fig/3.png"), 0, 0.9)
    flipped_img = pg.transform.flip(base_img, True, False)
    return {
        (0, 0): base_img,
        (0, -5): pg.transform.rotozoom(flipped_img, -90, 1.0),
        (+5, -5): pg.transform.rotozoom(flipped_img, -45, 1.0),
        (+5, 0): flipped_img,
        (+5, +5): pg.transform.rotozoom(flipped_img, 45, 1.0),
        (0, +5): pg.transform.rotozoom(flipped_img, 90, 1.0),
        (-5, +5): pg.transform.rotozoom(base_img, -45, 1.0),
        (-5, 0): base_img,
        (-5, -5): pg.transform.rotozoom(base_img, 45, 1.0),
    }


def calc_orientation(
    org: pg.Rect, dst: pg.Rect, current_xy: tuple[float, float]
) -> tuple[float, float]:
    """
    orgからdstへ向かう速度ベクトルを計算して返す。
    距離が300未満の場合は慣性としてcurrent_xyをそのまま返す。
    引数:
        org: 追従する側（爆弾）のRect
        dst: 追われる側（こうかとん）のRect
        current_xy: 現在の速度ベクトル (vx, vy)
    戻り値: 移動量タプル (vx, vy)
    """
    diff_x = dst.centerx - org.centerx
    diff_y = dst.centery - org.centery
    norm = math.hypot(diff_x, diff_y)
    if norm < 300 or norm == 0:
        return current_xy
    target_speed = math.sqrt(50)
    return diff_x / norm * target_speed, diff_y / norm * target_speed


def draw_time(screen: pg.Surface, tmr: int) -> None:
    """
    経過時間（秒）を画面左上に表示する。
    引数:
        screen: ゲーム画面のSurface
        tmr: フレームカウンタ（50fps想定）
    戻り値: なし
    """
    seconds = tmr // 50
    font = pg.font.Font(None, 40)
    time_img = font.render(f"Time: {seconds}s", True, (0, 0, 0))
    screen.blit(time_img, (20, 20))


def draw_score(screen: pg.Surface, score: int) -> None:
    """
    現在のスコアを画面左上に表示する。
    引数:
        screen: ゲーム画面のSurface
        score: 現在のスコア値
    戻り値: なし
    """
    font = pg.font.Font(None, 40)
    score_img = font.render(f"Score: {score}", True, (0, 0, 0))
    screen.blit(score_img, (20, 60))


def spawn_extra_bomb(
    bb_imgs: list[pg.Surface], kk_rct: pg.Rect
) -> tuple[pg.Surface, pg.Rect, float, float]:
    """
    こうかとんから離れた位置に追加の爆弾を1つ生成して返す。
    引数:
        bb_imgs: 爆弾Surfaceのリスト
        kk_rct: こうかとんのRect
    戻り値: (爆弾Surface, 爆弾Rect, vx, vy) のタプル
    """
    img = bb_imgs[0]
    rct = img.get_rect()
    while True:
        x = random.randint(0, WIDTH)
        y = random.randint(0, HEIGHT)
        if math.hypot(x - kk_rct.centerx, y - kk_rct.centery) > 200:
            rct.center = (x, y)
            break
    vx = random.choice([-5.0, +5.0])
    vy = random.choice([-5.0, +5.0])
    return img, rct, vx, vy


def main():
    """
    ゲームのメインループを実行する。
    引数: なし
    戻り値: なし
    """
    pg.display.set_caption("逃げろ！こうかとん")
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    bg_img = pg.image.load("fig/pg_bg.jpg")
    kk_imgs = get_kk_imgs()
    kk_img = kk_imgs[(0, 0)]
    kk_rct = kk_img.get_rect()
    kk_rct.center = 300, 200

    bb_imgs, bb_accs = init_bb_imgs()
    bb_img = bb_imgs[0]
    bb_rct = bb_img.get_rect()
    bb_rct.center = random.randint(0, WIDTH), random.randint(0, HEIGHT)
    vx, vy = +5.0, +5.0

    extra_bombs: list[tuple[pg.Surface, pg.Rect, float, float]] = []

    clock = pg.time.Clock()
    tmr = 0
    score = 0
    while True:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return
        screen.blit(bg_img, [0, 0])

        key_lst = pg.key.get_pressed()
        sum_mv = [0, 0]
        for key, mv in DELTA.items():
            if key_lst[key]:
                sum_mv[0] += mv[0]
                sum_mv[1] += mv[1]
        kk_rct.move_ip(sum_mv)
        if check_bound(kk_rct) != (True, True):
            kk_rct.move_ip(-sum_mv[0], -sum_mv[1])
        kk_img = kk_imgs.get(tuple(sum_mv), kk_imgs[(0, 0)])
        screen.blit(kk_img, kk_rct)

        idx = min(tmr // 500, 9)
        vx, vy = calc_orientation(bb_rct, kk_rct, (vx, vy))
        avx = vx * bb_accs[idx]
        avy = vy * bb_accs[idx]
        bb_img = bb_imgs[idx]
        bb_center = bb_rct.center
        bb_rct.width = bb_img.get_rect().width
        bb_rct.height = bb_img.get_rect().height
        bb_rct.center = bb_center
        bb_rct.move_ip(avx, avy)

        yoko, tate = check_bound(bb_rct)
        if not yoko:
            vx *= -1
            score += 10
        if not tate:
            vy *= -1
            score += 10
        screen.blit(bb_img, bb_rct)

        if tmr > 0 and tmr % 500 == 0 and len(extra_bombs) < 4:
            extra_bombs.append(spawn_extra_bomb(bb_imgs, kk_rct))

        updated_bombs: list[tuple[pg.Surface, pg.Rect, float, float]] = []
        for e_img, e_rct, e_vx, e_vy in extra_bombs:
            e_rct.move_ip(e_vx * bb_accs[idx], e_vy * bb_accs[idx])
            e_yoko, e_tate = check_bound(e_rct)
            if not e_yoko:
                e_vx *= -1
            if not e_tate:
                e_vy *= -1
            screen.blit(e_img, e_rct)
            if kk_rct.colliderect(e_rct):
                gameover(screen)
                return
            updated_bombs.append((e_img, e_rct, e_vx, e_vy))
        extra_bombs = updated_bombs

        if tmr % 50 == 0:
            score += 1

        draw_time(screen, tmr)
        draw_score(screen, score)

        if kk_rct.colliderect(bb_rct):
            gameover(screen)
            return

        pg.display.update()
        tmr += 1
        clock.tick(50)


if __name__ == "__main__":
    pg.init()
    main()
    pg.quit()
    sys.exit()