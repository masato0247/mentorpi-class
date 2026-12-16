#!/usr/bin/env python3
"""廊下を自動で走らせるプログラム（実験で毎回同じ走り方にするため）.
 
部屋用の drive_loop.py と同じ仕組み（/odom を見ながら目標の線をたどる）で、
スタート地点から廊下の真ん中をまっすぐ奥へ進み、一番奥の柱の横で止まる。
使い方（drive_loop.py と同じフォルダで）:
  python3 drive_corridor.py --ros-args -p use_sim_time:=true
"""
import drive_loop
 
# 通る点 [m]（スタート地点が (0, 0)。廊下の真ん中 y = 0 をまっすぐ奥へ）
#   x = 15.6 m は、突き当たりから 16.1 m（一番奥の柱の横）
drive_loop.WAYPOINTS = [(0.0, 0.0), (15.6, 0.0)]
 
if __name__ == '__main__':
    drive_loop.main()