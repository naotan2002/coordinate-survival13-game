import streamlit as st
import random
import pandas as pd
import os

# --- 定数設定 ---
RANKING_FILE = "ranking.csv"
MAX_DISTANCE = 100
BASE_COST = 5

# --- クラス定義 ---
class EnemyBase:
    def __init__(self, coordinate, rank_name):
        self.coordinate = coordinate
        self.rank_name = rank_name
        self.is_active = True
        self.attack_range = random.randint(3, 8)

        if rank_name == "要塞(強)":
            self.loot_fuel = 60
            self.attack_power = 50
        elif rank_name == "駐屯地(中)":
            self.loot_fuel = 40
            self.attack_power = 30
        else: # 監視塔(小)
            self.loot_fuel = 20
            self.attack_power = 15

    def calculate_damage(self, player_x):
        dist = abs(self.coordinate - player_x)
        if dist == 0: return 0
        
        if dist < self.attack_range:
            p = self.attack_power
            # 計算エラー防止
            d = 2 ** max(0, dist - 1)
            return random.randint(1, max(1, p // d))
        return 0

# --- 関数群 ---
def add_log(message):
    if 'logs' not in st.session_state:
        st.session_state.logs = []
    st.session_state.logs.insert(0, message)

def init_game(full_reset=False):
    if full_reset:
        st.session_state.fuel = 100
        st.session_state.grand_total_score = 0
        st.session_state.stage_num = 1
        st.session_state.logs = []
        add_log("=== GAME START ===")

    st.session_state.current_x = 0
    st.session_state.stage_damage_taken = 0
    st.session_state.stage_looted_fuel = 0
    st.session_state.game_state = "playing"
    
    # 敵生成
    enemies = []
    ranks = ["要塞(強)", "駐屯地(中)", "監視塔(小)"]
    stage = st.session_state.stage_num
    
    # 敵の数をランダム決定
    count = random.randint(3, 5) + (stage - 1) // 2
    locs = random.sample(range(1, 101), min(100, count * 2))
    
    for loc in locs:
        enemies.append(EnemyBase(loc, random.choice(ranks)))
    
    st.session_state.enemies = enemies
    st.session_state.total_possible_fuel = sum(e.loot_fuel for e in enemies)
    add_log(f"STAGE {stage} 開始 (敵: {len(enemies)}箇所)")

def load_ranking():
    if not os.path.exists(RANKING_FILE):
        return pd.DataFrame(columns=["Name", "Stage", "Score"])
    try:
        return pd.read_csv(RANKING_FILE)
    except:
        return pd.DataFrame(columns=["Name", "Stage", "Score"])

def save_score(name, stage, score):
    df = load_ranking()
    new_data = pd.DataFrame([{"Name": name, "Stage": stage, "Score": score}])
    df = pd.concat([df, new_data], ignore_index=True)
    df = df.sort_values(by="Score", ascending=False)
    df.to_csv(RANKING_FILE, index=False)

def process_turn(move):
    sx = st.session_state.current_x
    fuel = st.session_state.fuel
    add_log(f"移動: {move}")
    
    sx += move
    if sx < 0: sx = 0
    st.session_state.current_x = sx

    cost = BASE_COST + abs(move)
    fuel -= cost
    
    if fuel <= 0:
        finish_game("燃料切れ(移動)")
        return

    active_e = [e for e in st.session_state.enemies if e.is_active]
    dmg_total = 0
    
    for e in active_e:
        dist = abs(sx - e.coordinate)
        if dist == 0:
            loot = e.loot_fuel
            fuel += loot
            st.session_state.stage_looted_fuel += loot
            e.is_active = False
            add_log(f"★ 制圧! {e.rank_name} (+{loot})")
        else:
            dmg = e.calculate_damage(sx)
            if dmg > 0:
                dmg_total += dmg
                add_log(f"敵襲! X={e.coordinate} (-{dmg})")

    st.session_state.stage_damage_taken += dmg_total
    fuel -= dmg_total

    if fuel <= 0:
        finish_game("燃料切れ(被弾)")
        return

    st.session_state.fuel = fuel

    if sx >= MAX_DISTANCE:
        calc_score()
        st.session_state.game_state = "stage_clear"

def finish_game(reason):
    st.session_state.fuel = 0
    st.session_state.game_state = "game_over"
    add_log(f"GAME OVER: {reason}")

def calc_score():
    fuel = st.session_state.fuel
    sx = st.session_state.current_x
    possible = st.session_state.total_possible_fuel
    looted = st.session_state.stage_looted_fuel
    
    s_loot = int((looted / possible) * 10000) if possible > 0 else 0
    s_fuel = max(0, fuel) * 100
    s_coord = sx * 100
    s_dmg = st.session_state.stage_damage_taken
    
    total = s_loot + s_fuel + s_coord - s_dmg
    st.session_state.grand_total_score += total
    
    st.session_state.last_stage_score_details = {
        "制圧": s_loot, "残燃料": s_fuel, 
        "到達": s_coord, "被弾": s_dmg, "合計": total
    }

# --- メイン処理 ---
def main():
    st.set