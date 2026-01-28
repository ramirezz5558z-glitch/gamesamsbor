# main.py

import pygame, sys, random
from collections import defaultdict
from settings import *
from entities import *

pygame.init()
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Игра про Склад")
clock = pygame.time.Clock()
game_surface = pygame.Surface((GAME_WIDTH, SCREEN_HEIGHT))
dashboard_surface = pygame.Surface((DASHBOARD_WIDTH, SCREEN_HEIGHT))

def draw_dashboard(surface, player, game_orders, score, fails, r_time):
    surface.fill(DASHBOARD_COLOR); y_offset = 20
    s_text = FONT_BOLD.render(f"Выполнено: {score}/{WIN_SCORE}", True, WHITE); f_text = FONT_BOLD.render(f"Провалы: {fails}/{FAIL_LIMIT}", True, RED)
    surface.blit(s_text, (20, y_offset)); y_offset += 30; surface.blit(f_text, (20, y_offset)); y_offset += 30
    timer = FONT_BOLD.render(f"Осталось времени: {r_time}", True, WHITE); surface.blit(timer, (20, y_offset)); y_offset += 40
    pygame.draw.line(surface, GREY, (10, y_offset), (DASHBOARD_WIDTH - 10, y_offset), 2); y_offset += 15
    if game_orders:
        active_order = game_orders[0]; title = FONT_BOLD.render(f"Заказ: {active_order.address}", True, WHITE)
        surface.blit(title, (20, y_offset)); y_offset += 30; inv = player.get_current_inventory()
        for item_key, qty in active_order.items.items():
            product_color = PRODUCTS[item_key]['color']; product_name = PRODUCTS[item_key]['name']
            pygame.draw.rect(surface, product_color, (25, y_offset, 20, 20))
            text = FONT.render(f" x{qty} {product_name} (Собр: {inv.get(item_key, 0)})", True, WHITE); surface.blit(text, (55, y_offset)); y_offset += 25
    y_offset += 15; pygame.draw.line(surface, GREY, (10, y_offset), (DASHBOARD_WIDTH - 10, y_offset), 2); y_offset += 15
    next_title = FONT_BOLD.render("Следующие заказы:", True, WHITE); surface.blit(next_title, (20, y_offset)); y_offset += 25
    for i, order in enumerate(game_orders[1:8]):
        text = FONT.render(f"{i+1}. {order.address}", True, GREY); surface.blit(text, (25, y_offset)); y_offset += 25
def draw_end_screen(surface, message):
    overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA); overlay.fill(OVERLAY_COLOR); surface.blit(overlay, (0, 0))
    text = FONT_HUGE.render(message, True, WHITE); t_rect = text.get_rect(center=(SCREEN_WIDTH/2, SCREEN_HEIGHT/2)); surface.blit(text, t_rect)

player = None; carts, shelves, npcs = [], [], []; collidables = []; drop_off = None
for y, row in enumerate(LEVEL_MAP):
    for x, tile_char in enumerate(row):
        world_x, world_y = x * TILE_SIZE, y * TILE_SIZE
        if tile_char == '@': player = Player(world_x, world_y)
        elif tile_char == '#': carts.append(Cart(world_x, world_y))
        elif tile_char == 'N': npcs.append(NPC(world_x, world_y))
        elif tile_char == 'D':
            drop_off = Entity(world_x, world_y, TILE_SIZE, TILE_SIZE, YELLOW_DROP_OFF, 999, "drop_off"); collidables.append(drop_off)
        elif tile_char in PRODUCTS:
            shelf = Entity(world_x, world_y, TILE_SIZE, TILE_SIZE, PRODUCTS[tile_char]['color'], 999, tile_char); shelves.append(shelf); collidables.append(shelf)
for s in shelves: s.inventory[s.item_type] = s.capacity
order_items_keys = list(PRODUCTS.keys()); dropped_items = []
if player is None: player = Player(100, 100)
if drop_off is None: drop_off = Entity(MAP_WIDTH-100, MAP_HEIGHT-100, 50, 50, YELLOW_DROP_OFF, 999, "drop_off")

running, score, failed = True, 0, 0; game_over, won = False, False
max_items_in_order = carts[0].capacity if carts else 9
game_orders = [Order(order_items_keys, max_items_in_order) for _ in range(10)]
game_orders[0].is_active = True
order_start_time, last_interaction_time = pygame.time.get_ticks(), 0

while running:
    time = pygame.time.get_ticks()
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False
        if not game_over and not won and event.type == pygame.KEYDOWN and event.key == pygame.K_g:
            if player.has_cart: player.has_cart, player.cart_ref = False, None
            else:
                carts.sort(key=lambda c: pygame.math.Vector2(c.rect.center).distance_to(player.rect.center))
                if carts and player.collides_with(carts[0]):
                    player.has_cart, player.cart_ref = True, carts[0]
                    for item, count in list(player.inventory.items()):
                        space, transfer = carts[0].capacity - sum(carts[0].inventory.values()), min(count, space)
                        if transfer > 0: carts[0].inventory[item] += transfer; player.inventory[item] -= transfer
                        if player.inventory[item] == 0: del player.inventory[item]
    if not game_over and not won:
        player.update_movement(collidables); [npc.update_ai(collidables, shelves, drop_off, order_items_keys) for npc in npcs]
        for cart in carts[:]:
            if cart.durability is not None and cart.durability <= 0:
                for item_type, count in cart.inventory.items():
                    for _ in range(count):
                        x, y = cart.rect.centerx + random.randint(-30, 30), cart.rect.centery + random.randint(-30, 30); dropped_items.append(DroppedItem(x, y, item_type))
                if player.cart_ref == cart: player.has_cart, player.cart_ref = False, None
                carts.remove(cart)
        for item in dropped_items[:]:
            if player.collides_with(item):
                if player.pick_up_dropped_item(item): dropped_items.remove(item)
        if time - order_start_time > ORDER_TIME_LIMIT:
            failed += 1; game_orders.pop(0); game_orders.append(Order(order_items_keys, max_items_in_order)); game_orders[0].is_active = True
            if failed >= FAIL_LIMIT: game_over = True
            else: order_start_time = time
        keys = pygame.key.get_pressed()
        if time - last_interaction_time > 250:
            interaction_rect = player.rect.inflate(6, 6)
            if keys[pygame.K_e]:
                for s in shelves:
                    if interaction_rect.colliderect(s.rect): player.take_item(s); last_interaction_time = time; break
            if keys[pygame.K_r]:
                for s in shelves:
                    if interaction_rect.colliderect(s.rect): player.return_item(s); last_interaction_time = time; break
            if keys[pygame.K_f] and interaction_rect.colliderect(drop_off.rect):
                if player.drop_order(game_orders[0].items):
                    score += 1; game_orders.pop(0); game_orders.append(Order(order_items_keys, max_items_in_order)); game_orders[0].is_active = True
                    if score >= WIN_SCORE: won = True
                    else: order_start_time = time
                else: drop_off.flash()
                last_interaction_time = time
    
    game_surface.fill(GREEN_BG)
    cam_x = player.rect.centerx - GAME_WIDTH / 2; cam_y = player.rect.centery - SCREEN_HEIGHT / 2
    cam_x = max(0, min(MAP_WIDTH - GAME_WIDTH, cam_x)); cam_y = max(0, min(MAP_HEIGHT - SCREEN_HEIGHT, cam_y))
    player_inventory = player.get_current_inventory()
    active_order_items = game_orders[0].items if game_orders else {}
    for obj in collidables: obj.draw(game_surface, cam_x, cam_y, active_order_items, player_inventory)
    for cart in carts: cart.draw(game_surface, cam_x, cam_y, active_order_items, player_inventory)
    for item in dropped_items: item.draw(game_surface, cam_x, cam_y)
    for npc in npcs: npc.draw(game_surface, cam_x, cam_y)
    player.draw(game_surface, cam_x, cam_y, active_order_items, player_inventory)
    
    r_time = max(0, (ORDER_TIME_LIMIT - (time - order_start_time)) // 1000)
    draw_dashboard(dashboard_surface, player, game_orders, score, failed, r_time)
    
    screen.blit(game_surface, (0, 0)); screen.blit(dashboard_surface, (GAME_WIDTH, 0))
    if game_over: draw_end_screen(screen, "Игра окончена")
    elif won: draw_end_screen(screen, "Вы победили!")
    pygame.display.flip()
    clock.tick(FPS)
pygame.quit()
sys.exit()