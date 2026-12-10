#!/usr/bin/env python3
"""廊下の寸法表から、シミュレータの廊下（corridor.sdf）と評価用の正解ファイルを作る.
 
寸法を測り直したら、下の「廊下の寸法」の数字を書き換えて、もう一度実行すればよい。
使い方（このファイルがあるフォルダで）:
  python3 make_corridor.py
 
座標の決め方:
  ・スタート地点が原点 (0, 0)。ロボットは最初 +x の向き（突き当たりの壁に背を向けて、廊下の奥へ）
  ・窓側の壁（柱がある側）は、ロボットから見て右（y がマイナス）
  ・d = 突き当たりの壁からの距離 [m]。x = d - START
"""
import os
 
# ===== 廊下の寸法 [m] =====
WIDTH = 1.38          # 廊下の幅（窓側の壁の面 〜 反対側の壁の面）
START = 0.50          # 突き当たりの壁からスタート地点まで
SECTION = 16.38       # 測った区間の長さ（突き当たりの壁から一番奥の柱まで）
EXTRA = 1.00          # 測った区間より奥に、壁をどれだけ伸ばすか
DEPTH = 0.18          # 柱の出っ張り
# 窓側の壁の出っ張り（突き当たりの壁からの距離 d：始まり, 終わり）
PILLARS = [
    (0.00, 0.30),     # 突き当たりの角の出っ張り（30cm）
    (3.60, 4.32),     # 柱1（72cm）
    (7.62, 8.34),     # 柱2
    (11.64, 12.36),   # 柱3
    (15.66, 16.38),   # 柱4（一番奥）
]
# 床に置いてある物（写真から見積もった、だいたいの値）
#   box     : (名前, 'box', 突き当たりからの距離 d[中心], 壁の側, 廊下方向の長さ, 壁からの奥行き, 高さ)
#   cylinder: (名前, 'cylinder', 突き当たりからの距離 d[中心], 壁の側, 直径, 高さ)
#   壁の側：'window' = 柱の側（ロボットから見て右）、'other' = 反対側（左）
OBJECTS = [
    ('extinguisher', 'cylinder', 0.45, 'window', 0.16, 0.55),      # 消火器
    ('drawer_cart', 'box', 5.00, 'other', 0.44, 0.34, 0.65),       # 引き出しケース
]
WALL_T = 0.20         # シミュレータの壁の厚さ（見た目だけ。内側の面の位置は変わらない）
WALL_H = 0.50         # 壁の高さ（LiDARは床から約15cm）
# ==========================
 
HERE = os.path.dirname(os.path.abspath(__file__))
WORLD_OUT = os.path.join(HERE, '..', 'mentorpi_sim', 'worlds', 'corridor.sdf')
TRUTH_OUT = os.path.join(HERE, 'corridor_measurements.yaml')
 
 
def x_of(d):
    return d - START
 
 
def box(name, x, y, sx, sy, color, h=WALL_H):
    """床に置いた箱（中心 x, y、大きさ sx × sy、高さ h）."""
    return f'''      <link name="{name}">
<pose>{x:.4f} {y:.4f} {h / 2:.3f} 0 0 0</pose>
<collision name="collision"><geometry><box><size>{sx:.4f} {sy:.4f} {h}</size></box></geometry></collision>
<visual name="visual">
<geometry><box><size>{sx:.4f} {sy:.4f} {h}</size></box></geometry>
<material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
</visual>
</link>
'''
 
 
def cylinder(name, x, y, diameter, h, color):
    """床に置いた円柱（中心 x, y、直径、高さ h）."""
    return f'''      <link name="{name}">
<pose>{x:.4f} {y:.4f} {h / 2:.3f} 0 0 0</pose>
<collision name="collision"><geometry><cylinder><radius>{diameter / 2:.4f}</radius><length>{h}</length></cylinder></geometry></collision>
<visual name="visual">
<geometry><cylinder><radius>{diameter / 2:.4f}</radius><length>{h}</length></cylinder></geometry>
<material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
</visual>
</link>
'''
 
 
def wall_face(side, d):
    """その位置での壁の面の y 座標（柱の出っ張りも考える）."""
    if side == 'window':
        on_pillar = any(d0 <= d <= d1 for d0, d1 in PILLARS)
        return -WIDTH / 2 + (DEPTH if on_pillar else 0.0)
    return WIDTH / 2
 
 
def object_span(obj):
    """物の、突き当たりからの距離の範囲（始まり, 終わり）."""
    length = obj[4]  # box は廊下方向の長さ、cylinder は直径
    return obj[2] - length / 2, obj[2] + length / 2
 
 
def object_link(obj):
    name, kind, d, side = obj[:4]
    face = wall_face(side, d)
    sign = 1.0 if side == 'window' else -1.0   # 壁から廊下の内側へ向かう向き
    if kind == 'box':
        length, depth, h = obj[4:7]
        return box(name, x_of(d), face + sign * depth / 2, length, depth, '0.75 0.8 0.9 1', h)
    diameter, h = obj[4:6]
    return cylinder(name, x_of(d), face + sign * diameter / 2, diameter, h, '0.8 0.1 0.1 1')
 
 
def make_world():
    wall = '0.85 0.85 0.8 1'
    pillar = '0.6 0.6 0.55 1'
    d_far = SECTION + EXTRA
    x0, x1 = x_of(-WALL_T), x_of(d_far)          # 壁の端から端まで
    links = []
    # 窓側の壁（右、y がマイナス）と反対側の壁（左、y がプラス）
    links.append(box('window_wall', (x0 + x1) / 2, -WIDTH / 2 - WALL_T / 2, x1 - x0, WALL_T, wall))
    links.append(box('other_wall', (x0 + x1) / 2, WIDTH / 2 + WALL_T / 2, x1 - x0, WALL_T, wall))
    # 突き当たりの壁
    links.append(box('end_wall', x_of(-WALL_T / 2), 0.0, WALL_T, WIDTH + 2 * WALL_T, wall))
    # 柱（窓側の壁から DEPTH だけ出っ張る）
    for i, (d0, d1) in enumerate(PILLARS):
        links.append(box(f'pillar_{i}', x_of((d0 + d1) / 2), -WIDTH / 2 + DEPTH / 2,
                         d1 - d0, DEPTH, pillar))
    # 床に置いてある物
    for obj in OBJECTS:
        links.append(object_link(obj))
 
    return f'''<?xml version="1.0"?>
<!-- 廊下のワールド（make_corridor.py で自動生成。直接書き換えず、寸法は make_corridor.py で直す）
     幅 {WIDTH} m、測った区間 {SECTION} m、柱の出っ張り {DEPTH} m -->
<sdf version="1.8">
<world name="corridor">
<physics name="1ms" type="ignored">
<max_step_size>0.001</max_step_size>
<real_time_factor>1.0</real_time_factor>
</physics>
<plugin filename="ignition-gazebo-physics-system" name="ignition::gazebo::systems::Physics"/>
<plugin filename="ignition-gazebo-user-commands-system" name="ignition::gazebo::systems::UserCommands"/>
<plugin filename="ignition-gazebo-scene-broadcaster-system" name="ignition::gazebo::systems::SceneBroadcaster"/>
<plugin filename="ignition-gazebo-sensors-system" name="ignition::gazebo::systems::Sensors">
<render_engine>{{{{RENDER_ENGINE}}}}</render_engine>
</plugin>
 
    <light type="directional" name="sun">
<cast_shadows>true</cast_shadows>
<pose>0 0 10 0 0 0</pose>
<diffuse>0.8 0.8 0.8 1</diffuse>
<specular>0.2 0.2 0.2 1</specular>
<direction>-0.5 0.1 -0.9</direction>
</light>
 
    <model name="ground_plane">
<static>true</static>
<link name="link">
<collision name="collision">
<geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
</collision>
<visual name="visual">
<geometry><plane><normal>0 0 1</normal><size>100 100</size></plane></geometry>
<material><ambient>0.8 0.8 0.8 1</ambient><diffuse>0.8 0.8 0.8 1</diffuse></material>
</visual>
</link>
</model>
 
    <model name="corridor_walls">
<static>true</static>
{''.join(links)}    </model>
 
    <!-- ロボット（sim.launch.py が practice.sdf の mentorpi をここに入れる） -->
    {{{{ROBOT}}}}
</world>
</sdf>
'''
 
 
def truth_items():
    """地図で測る場所と正解の寸法: (名前, 説明, x, y, 向き, 正解)."""
    items = []
    gaps = [(PILLARS[i][1], PILLARS[i + 1][0]) for i in range(len(PILLARS) - 1)]
    for i, (a, b) in enumerate(gaps, 1):
        d = (a + b) / 2
        items.append((f'width_gap_{i}', f'柱と柱の間の廊下の幅（突き当たりから {d:.2f} m）',
                      round(x_of(d), 3), 0.0, 'y', round(WIDTH, 3)))
    for i, (a, b) in enumerate(PILLARS[1:], 1):
        d = (a + b) / 2
        items.append((f'width_pillar_{i}', f'柱のところの廊下の幅（突き当たりから {d:.2f} m）',
                      round(x_of(d), 3), 0.0, 'y', round(WIDTH - DEPTH, 3)))
    return items
 
 
def make_truth(example):

    """部屋の評価ファイル（example）と同じ書き方で、廊下の評価ファイルを作る."""

    import yaml

    with open(example) as f:

        ref = yaml.safe_load(f)

    # 部屋のファイルの形を調べる

    #   list : いきなり「- name: ...」が並ぶ

    #   group: 「何かの名前:」の下に「- name: ...」が並ぶ

    #   dict : 「W_x:」のように、測る場所の名前ごとに書く

    group = None

    if isinstance(ref, list):

        style, first = 'list', ref[0]

    elif isinstance(ref, dict) and any(isinstance(v, list) and v and isinstance(v[0], dict)

                                       for v in ref.values()):

        group = next(k for k, v in ref.items()

                     if isinstance(v, list) and v and isinstance(v[0], dict))

        style, first = 'group', ref[group][0]

    else:

        style, first = 'dict', next(iter(ref.values()))

    truth_key = next(k for k, v in first.items()

                     if k != 'point' and isinstance(v, (int, float)) and not isinstance(v, bool))

    name_key = next((k for k, v in first.items()

                     if isinstance(v, str) and k != 'direction'), 'name')
 
    lines = ['# 廊下の評価箇所（make_corridor.py で自動生成。寸法は make_corridor.py で直す）',

             '# point: 測り始める点 [m]（スタート地点が原点）、direction: 測る向き、'

             + truth_key + ': 正解 [m]']

    if style == 'group':

        lines.append(f'{group}:')

    for name, note, x, y, direction, truth in truth_items():

        if style == 'dict':

            lines += [f'{name}:   # {note}', f'  point: [{x}, {y}]',

                      f'  direction: {direction}', f'  {truth_key}: {truth}']

        else:

            pre = '  ' if style == 'group' else ''

            lines += [f'{pre}- {name_key}: {name}   # {note}', f'{pre}  point: [{x}, {y}]',

                      f'{pre}  direction: {direction}', f'{pre}  {truth_key}: {truth}']

    return '\n'.join(lines) + '\n'
 
 
 
def check_lines():
    """評価の線が、床に置いた物にかかっていないか調べる."""
    ok = True
    for name, _, x, _, _, _ in truth_items():
        d = x + START
        for obj in OBJECTS:
            d0, d1 = object_span(obj)
            if d0 - 0.10 <= d <= d1 + 0.10:
                print(f'注意: {name}（突き当たりから {d:.2f} m）の線が {obj[0]} にかかっています')
                ok = False
    return ok
 
 
if __name__ == '__main__':
    check_lines()
    with open(WORLD_OUT, 'w') as f:
        f.write(make_world())
    with open(TRUTH_OUT, 'w') as f:
        f.write(make_truth(os.path.join(HERE, 'sim_room_measurements.yaml')))
    print('作りました:', os.path.normpath(WORLD_OUT))
    print('作りました:', os.path.normpath(TRUTH_OUT))