# entities.py

import pygame
import random
import math
from collections import defaultdict
from settings import *

class Order:
    def __init__(self, all_product_keys, max_items):
        self.address = self._generate_address()
        self.items = self._generate_items(all_product_keys, max_items)
    def _generate_address(self):
        street, (min_h, max_h) = random.choice(list(STREETS.items())); num = random.randint(min_h, max_h)
        return f"{street}, {num}"
    def _generate_items(self, keys, max_cap):
        size = random.randint(3, max_cap); items = defaultdict(int); total = 0
        shuffled = random.sample(keys, len(keys))
        for key in shuffled:
            space = size - total
            if space <= 0: break
            qty = random.randint(1, min(3, space))
            items[key], total = qty, total + qty
        if not items: items[random.choice(keys)] = 1
        return items

class Entity:
    def __init__(self, x, y, w, h, color, cap=10, item_type=None, durability=None):
        self.rect = pygame.Rect(x, y, w, h)
        self.original_color, self.color = color, color
        self.capacity, self.inventory = cap, defaultdict(int)
        self.item_type, self.flash_timer, self.durability = item_type, 0, durability
    def draw(self, surface, cam_x, cam_y, current_order_items={}, player_inventory={}):
        final_color = self.original_color
        if self.flash_timer > 0: final_color, self.flash_timer = FLASH_RED, self.flash_timer - 1
        if self.item_type in PRODUCTS and self.item_type in current_order_items:
            needed = current_order_items[self.item_type]; collected = player_inventory.get(self.item_type, 0)
            if collected < needed:
                pulse = abs(math.sin(pygame.time.get_ticks() * 0.005)); brightness = int(70 * pulse)
                r, g, b = min(255, self.original_color[0]+brightness), min(255, self.original_color[1]+brightness), min(255, self.original_color[2]+brightness)
                final_color = (r, g, b)
        display_rect = self.rect.move(-cam_x, -cam_y); pygame.draw.rect(surface, final_color, display_rect)
        if self.item_type in ("player", "cart", "npc"): self.draw_visual_inventory(surface, display_rect)
        if self.item_type == "cart" and self.durability is not None:
            dura_text = FONT.render(f"{self.durability}", True, BLACK); surface.blit(dura_text, (display_rect.x + 5, display_rect.bottom + 2))
    def flash(self): self.flash_timer = 20
    def draw_visual_inventory(self, surface, display_rect):
        items = [PRODUCTS[key]['color'] for key, count in self.inventory.items() for _ in range(count)]; cols = 2 if self.capacity <= 4 else 3
        item_size, padding = self.rect.width // cols - 6, 4
        for i, color in enumerate(items):
            if i >= self.capacity: break
            row, col = i // cols, i % 3; item_x, item_y = display_rect.x + (col * (item_size + padding)) + padding, display_rect.y + (row * (item_size + padding)) + padding
            pygame.draw.rect(surface, color, (item_x, item_y, item_size, item_size))
    def collides_with(self, other): return self.rect.colliderect(other.rect)

class Cart(Entity):
    def __init__(self, x, y): super().__init__(x, y, 55, 55, WHITE, cap=9, item_type="cart", durability=CART_DURABILITY)
class DroppedItem:
    def __init__(self, x, y, item_key): self.rect, self.item_type, self.color = pygame.Rect(x, y, 15, 15), item_key, PRODUCTS[item_key]['color']
    def draw(self, surface, cam_x, cam_y): display_rect = self.rect.move(-cam_x, -cam_y); pygame.draw.rect(surface, self.color, display_rect)
class Player(Entity):
    def __init__(self, x, y):
        super().__init__(x, y, 50, 50, GREY, cap=2, item_type="player")
        self.speed_x, self.speed_y = 0, 0; self.has_cart, self.cart_ref = False, None
        self.last_move_direction = pygame.math.Vector2(0, 1)
    def get_current_capacity(self): return self.cart_ref.capacity if self.has_cart else self.capacity
    def get_current_inventory(self): return self.cart_ref.inventory if self.has_cart else self.inventory
    def update_movement(self, collidables):
        keys, accel, fric, base_max_speed = pygame.key.get_pressed(), 0.5, 0.3, 5
        current_max_speed = base_max_speed * SPRINT_SPEED_MULTIPLIER if self.has_cart and (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) else base_max_speed
        if keys[pygame.K_a]: self.speed_x -= accel
        elif keys[pygame.K_d]: self.speed_x += accel
        else: self.speed_x = self.speed_x - fric * (1 if self.speed_x > 0 else -1) if abs(self.speed_x) > fric else 0
        if keys[pygame.K_w]: self.speed_y -= accel
        elif keys[pygame.K_s]: self.speed_y += accel
        else: self.speed_y = self.speed_y - fric * (1 if self.speed_y > 0 else -1) if abs(self.speed_y) > fric else 0
        self.speed_x = max(-current_max_speed, min(current_max_speed, self.speed_x))
        self.speed_y = max(-current_max_speed, min(current_max_speed, self.speed_y))
        if pygame.math.Vector2(self.speed_x, self.speed_y).length() > 0.1: self.last_move_direction.update(self.speed_x, self.speed_y); self.last_move_direction.normalize_ip()
        self.rect.x += self.speed_x
        for obj in collidables:
            if self.rect.colliderect(obj.rect):
                if self.speed_x > 0: self.rect.right = obj.rect.left
                if self.speed_x < 0: self.rect.left = obj.rect.right
        self.rect.y += self.speed_y
        for obj in collidables:
            if self.rect.colliderect(obj.rect):
                if self.speed_y > 0: self.rect.bottom = obj.rect.top
                if self.speed_y < 0: self.rect.top = obj.rect.bottom
        if self.has_cart: self.cart_ref.rect.center = self.rect.center + self.last_move_direction * 45
        self.rect.clamp_ip(pygame.Rect(0, 0, MAP_WIDTH, MAP_HEIGHT))
    def take_item(self, source):
        inv, cap = self.get_current_inventory(), self.get_current_capacity()
        if sum(inv.values()) < cap and source.inventory.get(source.item_type, 0) > 0:
            inv[source.item_type] += 1; source.inventory[source.item_type] -= 1
            if self.has_cart: self.cart_ref.durability -= 1
    def return_item(self, target):
        inv = self.get_current_inventory()
        if inv.get(target.item_type, 0) > 0 and sum(target.inventory.values()) < target.capacity:
            inv[target.item_type] -= 1; target.inventory[target.item_type] += 1
            if self.has_cart: self.cart_ref.durability -= 1
    def pick_up_dropped_item(self, item):
        inv, cap = self.get_current_inventory(), self.get_current_capacity()
        if sum(inv.values()) < cap: inv[item.item_type] += 1; return True
        return False
    def drop_order(self, order_items):
        player_inv = self.get_current_inventory()
        for item_key, req_qty in order_items.items():
            if player_inv.get(item_key, 0) < req_qty: return False
        for item_key, req_qty in order_items.items():
            player_inv[item_key] -= req_qty
            if player_inv[item_key] == 0: del player_inv[item_key]
        return True
class NPC(Entity):
    def __init__(self, x, y):
        super().__init__(x, y, 50, 50, ORANGE_NPC, cap=9, item_type="npc")
        self.speed, self.state, self.order, self.target_pos = 2.5, "GETTING_ORDER", None, None
        self.speed_x, self.speed_y = 0, 0
    def _get_new_order(self, keys): self.order, self.state = Order(keys, 3).items, "FINDING_TARGET"
    def _find_next_target(self, shelves, drop_off):
        if self.order:
            key = next(iter(self.order))
            for s in shelves:
                if s.item_type == key: self.target_pos, self.state = s.rect.center, "MOVING_TO_SHELF"; return
        else: self.target_pos, self.state = drop_off.rect.center, "MOVING_TO_DROPOFF"
    def update_ai(self, collidables, shelves, drop_off, keys):
        self.speed_x, self.speed_y = 0, 0
        if self.state == "GETTING_ORDER": self._get_new_order(keys); self._find_next_target(shelves, drop_off)
        elif self.state in ["MOVING_TO_SHELF", "MOVING_TO_DROPOFF"]:
            if self.target_pos is None: self.state = "GETTING_ORDER"; return
            direction = pygame.math.Vector2(self.target_pos) - self.rect.center
            if direction.length() < TILE_SIZE / 2:
                if self.state == "MOVING_TO_SHELF":
                    key = next(iter(self.order)); self.inventory[key] += 1; self.order.pop(key)
                    self.state = "FINDING_TARGET"
                elif self.state == "MOVING_TO_DROPOFF": self.inventory.clear(); self.state = "GETTING_ORDER"
            else: self.speed_x, self.speed_y = direction.normalize() * self.speed
        elif self.state == "FINDING_TARGET": self._find_next_target(shelves, drop_off)
        self.rect.x += self.speed_x; self.rect.y += self.speed_y
        for obj in collidables:
            if self.rect.colliderect(obj.rect):
                if self.speed_x > 0: self.rect.right = obj.rect.left
                if self.speed_x < 0: self.rect.left = obj.rect.right
                if self.speed_y > 0: self.rect.bottom = obj.rect.top
                if self.speed_y < 0: self.rect.top = obj.rect.bottom
        self.rect.clamp_ip(pygame.Rect(0, 0, MAP_WIDTH, MAP_HEIGHT))