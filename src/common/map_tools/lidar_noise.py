#!/usr/bin/env python3
"""LiDARのノイズ（測った距離のばらつき）を、止まった状態の記録から計算する.
 
ロボットを平らな壁に向けて止め、/scan_raw を30秒ほど記録したものを使う。
壁にまっすぐ向いた方向（いちばん距離が短い方向）の前後 ±WINDOW 度の点について、
「壁までの垂直な距離」を計算し、そのばらつき（標準偏差）をノイズとする。
 
使い方:
  python3 lidar_noise.py 記録のフォルダ メジャーで測った距離[m] [--angle 壁の方向[度]] [--csv 結果.csv]
  例: python3 lidar_noise.py ~/bags/lidar_noise/noise_100 1.00 --angle 0 --csv ~/results/noise.csv
  --angle を付けると、その方向の前後 ±SEARCH 度の中だけで壁を探す（横の壁とまちがえないため）
"""
import argparse
import math
import os
 
import numpy as np
 
WINDOW = 5.0   # 壁に垂直な方向から何度までの点を使うか [度]
FIT = 15.0     # 壁の向きを求めるのに使う範囲 [度]
SEARCH = 30.0  # --angle を付けたとき、壁を探す範囲 [度]
TOPIC = '/scan_raw'
 
 
def read_scans(bag_path, topic=TOPIC):
    """rosbag から LaserScan を読み、(角度の配列, 距離の配列) のリストを返す."""
    import yaml
    import rosbag2_py
    from rclpy.serialization import deserialize_message
    from sensor_msgs.msg import LaserScan
 
    with open(os.path.join(bag_path, 'metadata.yaml')) as f:
        info = yaml.safe_load(f)['rosbag2_bagfile_information']
    reader = rosbag2_py.SequentialReader()
    reader.open(
        rosbag2_py.StorageOptions(uri=bag_path, storage_id=info['storage_identifier']),
        rosbag2_py.ConverterOptions('cdr', 'cdr'))
    scans = []
    while reader.has_next():
        name, data, _ = reader.read_next()
        if name != topic:
            continue
        msg = deserialize_message(data, LaserScan)
        r = np.array(msg.ranges, dtype=float)
        a = msg.angle_min + msg.angle_increment * np.arange(len(r))
        ok = np.isfinite(r) & (r >= max(msg.range_min, 0.01)) & (r <= msg.range_max)
        scans.append((a[ok], r[ok]))
    return scans
 
 
def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi
 
 
def analyze(scans, expected, angle=None):
    """壁に垂直な方向を探し、壁までの距離の平均とばらつきを返す."""
    angles = np.concatenate([a for a, _ in scans])
    ranges = np.concatenate([r for _, r in scans])
    ok = np.isfinite(ranges) & (ranges > 0.01)
    angles, ranges = wrap(angles[ok]), ranges[ok]
 
    # 1度ごとに距離の中央値を出し、メジャーの距離に近い(±30%)方向の中で一番短い方向を探す
    bins = np.floor(np.degrees(angles)).astype(int)
    best, best_r = None, float('inf')
    for b in np.unique(bins):
        if angle is not None and abs(wrap(math.radians(b + 0.5 - angle))) > math.radians(SEARCH):
            continue  # 指定した方向から離れている
        rb = ranges[bins == b]
        if len(rb) < len(scans) * 0.5:
            continue  # 点が少ない方向は使わない
        med = float(np.median(rb))
        if abs(med - expected) <= 0.3 * expected and med < best_r:
            best, best_r = b, med
    if best is None:
        raise RuntimeError('メジャーの距離に近い壁が見つかりませんでした。距離と --angle の値を確認してください')
 
    # 見つけた方向のまわり ±FIT 度の点に直線（壁）を当てはめ、壁に垂直な向きを求める
    c = math.radians(best + 0.5)
    near = np.abs(wrap(angles - c)) <= math.radians(FIT)
    xy = np.column_stack([ranges[near] * np.cos(angles[near]),
                          ranges[near] * np.sin(angles[near])])
    center = np.median(xy, axis=0)
    _, _, vt = np.linalg.svd(xy - center, full_matrices=False)
    normal = vt[1]                      # 直線に垂直な向き
    if normal @ center < 0:
        normal = -normal                # LiDARから壁へ向かう向きにそろえる
    theta0 = math.atan2(normal[1], normal[0])
 
    # 垂直な向きの前後 ±WINDOW 度の点について、壁までの垂直な距離を求める
    use = np.abs(wrap(angles - theta0)) <= math.radians(WINDOW)
    perp = ranges[use] * np.cos(wrap(angles[use] - theta0))
    # 明らかに外れた点（人の足など）は除く（中央値から10cm以上）
    med = np.median(perp)
    perp = perp[np.abs(perp - med) < 0.10]
 
    return {
        'angle_deg': math.degrees(theta0),
        'scans': len(scans),
        'points': int(len(perp)),
        'mean_m': float(np.mean(perp)),
        'std_m': float(np.std(perp, ddof=1)),
    }
 
 
def main():
    p = argparse.ArgumentParser(description='止まった状態の記録からLiDARのノイズを計算する')
    p.add_argument('bag', help='記録のフォルダ（ros2 bag record -o で付けた名前）')
    p.add_argument('distance', type=float, help='メジャーで測った、壁からLiDARの中心までの距離[m]')
    p.add_argument('--angle', type=float, help='壁のある方向[度]（0.5mの結果で出た「壁の方向」）')
    p.add_argument('--csv', help='結果を追記するCSVファイル')
    args = p.parse_args()
 
    bag = os.path.abspath(os.path.expanduser(args.bag))
    res = analyze(read_scans(bag), args.distance, args.angle)
    bias = res['mean_m'] - args.distance
    name = os.path.basename(bag.rstrip('/'))
 
    print(f'記録: {name}')
    print(f'  壁の方向        : {res["angle_deg"]:.1f} 度')
    print(f'  使ったスキャン数: {res["scans"]} 回（点の数 {res["points"]}）')
    print(f'  メジャーの距離  : {args.distance:.3f} m')
    print(f'  LiDARの平均距離 : {res["mean_m"]:.3f} m（差 {bias * 1000:+.0f} mm）')
    print(f'  ばらつき（σ）   : {res["std_m"] * 1000:.1f} mm  ← これがノイズの大きさ')
 
    if args.csv:
        path = os.path.expanduser(args.csv)
        new = not os.path.exists(path)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, 'a') as f:
            if new:
                f.write('bag,tape_m,lidar_mean_m,bias_m,std_m,angle_deg,scans,points\n')
            f.write(f'{name},{args.distance:.3f},{res["mean_m"]:.4f},{bias:.4f},'
                    f'{res["std_m"]:.4f},{res["angle_deg"]:.1f},{res["scans"]},{res["points"]}\n')
        print(f'結果を {path} に追記しました')
 
 
if __name__ == '__main__':
    main()