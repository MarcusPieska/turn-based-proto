#!/usr/bin/env python3
import sys
import pygame

def load_ppm(path):
    with open(path, "rb") as f:
        assert f.readline().strip() == b"P6"
        line = f.readline()
        while line.startswith(b"#"):
            line = f.readline()
        w, h = [int(x) for x in line.split()]
        assert int(f.readline().strip()) == 255
        data = f.read(w * h * 3)
    return w, h, data

def main():
    if len(sys.argv) != 3:
        print("usage: flood_border_claim_pick.py base.ppm pick.txt")
        return 1
    base_path, pick_path = sys.argv[1], sys.argv[2]
    w, h, data = load_ppm(base_path)
    pygame.init()
    view_w, view_h = min(1280, w), min(800, h)
    screen = pygame.display.set_mode((view_w, view_h), pygame.RESIZABLE)
    pygame.display.set_caption("flood border claim — click center (wheel zoom, drag pan)")
    src = pygame.image.frombuffer(bytearray(data), (w, h), "RGB").convert()
    zoom = max(1.0, min(view_w / w, view_h / h))
    ox = (w - view_w / zoom) * 0.5
    oy = (h - view_h / zoom) * 0.5
    drag = False
    last = (0, 0)
    clock = pygame.time.Clock()
    running = True
    picked = None
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.VIDEORESIZE:
                view_w, view_h = max(320, ev.w), max(240, ev.h)
                screen = pygame.display.set_mode((view_w, view_h), pygame.RESIZABLE)
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1:
                    drag = True
                    last = ev.pos
                elif ev.button == 4:
                    mx, my = ev.pos
                    wx = ox + mx / zoom
                    wy = oy + my / zoom
                    zoom = min(64.0, zoom * 1.25)
                    ox = wx - mx / zoom
                    oy = wy - my / zoom
                elif ev.button == 5:
                    mx, my = ev.pos
                    wx = ox + mx / zoom
                    wy = oy + my / zoom
                    zoom = max(0.05, zoom / 1.25)
                    ox = wx - mx / zoom
                    oy = wy - my / zoom
            elif ev.type == pygame.MOUSEBUTTONUP:
                if ev.button == 1:
                    drag = False
                    dx = ev.pos[0] - last[0]
                    dy = ev.pos[1] - last[1]
                    if abs(dx) + abs(dy) < 4:
                        tx = int(ox + ev.pos[0] / zoom)
                        ty = int(oy + ev.pos[1] / zoom)
                        if 0 <= tx < w and 0 <= ty < h:
                            picked = (tx, ty)
                            running = False
            elif ev.type == pygame.MOUSEMOTION and drag:
                dx = ev.pos[0] - last[0]
                dy = ev.pos[1] - last[1]
                last = ev.pos
                ox -= dx / zoom
                oy -= dy / zoom
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                running = False
        sw, sh = screen.get_size()
        scale = pygame.transform.scale(src, (max(1, int(w * zoom)), max(1, int(h * zoom))))
        screen.fill((20, 20, 20))
        screen.blit(scale, (-int(ox * zoom), -int(oy * zoom)))
        pygame.display.flip()
        clock.tick(60)
    pygame.quit()
    if picked is None:
        return 1
    with open(pick_path, "w") as f:
        f.write("%d %d\n" % picked)
    print("picked", picked[0], picked[1])
    return 0

if __name__ == "__main__":
    sys.exit(main())
