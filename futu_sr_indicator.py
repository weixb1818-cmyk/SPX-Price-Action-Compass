# -*- coding: utf-8 -*-
"""
富途牛牛 (Futu Niuniu) 自定义 Python 指标：
支撑与阻力区间自动分析 (Support & Resistance Zones Compass)

本脚本复刻了 TypeScript 版本的基础 Price Action 算法，包括：
1. 局部高低点 (Swing High / Swing Low) 的检测
2. 最近窗口内的价格聚类，识别支撑阻力线并计算触碰次数
3. 用当前ATR自适应聚类容差，避免固定百分比跨波动环境失真

富途版输出6条当前水平中心线，不输出区域填充、文字或历史确认时间。
"""

# 定义指标基础信息 (缩写, 全名, 是否画在主图, 指标介绍)
indicator("SR_COMPASS2", "SR Zones Compass", True, "自动计算局部 K 线波段高低点并进行聚类分析，生成最高强度的支撑阻力线")

LEFT_STRENGTH = 5
RIGHT_STRENGTH = 5
LOOKBACK_BARS = 504
MIN_TOUCHES = 2
LEVELS_PER_SIDE = 3
ATR_PERIOD = 14
BASE_TOLERANCE = 0.0015
ATR_TOLERANCE_FACTOR = 0.25


def _build_levels(highs, lows, closes):
    """Return R1-R3/S1-S3 from confirmed swings in the recent window."""
    n = len(closes)
    if n < max(20, LEFT_STRENGTH + RIGHT_STRENGTH + 1) or closes[-1] <= 0:
        return [float('nan')] * (LEVELS_PER_SIDE * 2)

    # ATR keeps the price tolerance useful in both quiet and volatile regimes.
    true_ranges = []
    for i in range(n):
        previous_close = closes[i]
        if i > 0:
            previous_close = closes[i - 1]
        range_value = highs[i] - lows[i]
        high_gap = abs(highs[i] - previous_close)
        low_gap = abs(lows[i] - previous_close)
    true_ranges.append(max(range_value, high_gap, low_gap))
    atr_window = true_ranges[-ATR_PERIOD:]
    atr_total = 0.0
    for value in atr_window:
        atr_total += value
    current_atr = atr_total / len(atr_window)
    tolerance_percent = ATR_TOLERANCE_FACTOR * current_atr / closes[-1]
    if tolerance_percent < BASE_TOLERANCE:
        tolerance_percent = BASE_TOLERANCE
    start = max(LEFT_STRENGTH, n - LOOKBACK_BARS)

    # Only pivots with a complete right-side window are confirmed.
    swing_highs = []
    swing_lows = []

    for i in range(start, n - RIGHT_STRENGTH):
        current_high = highs[i]
        current_low = lows[i]
        is_high = True
        is_low = True

        for j in range(1, LEFT_STRENGTH + 1):
            if highs[i - j] >= current_high:
                is_high = False
            if lows[i - j] <= current_low:
                is_low = False

        for j in range(1, RIGHT_STRENGTH + 1):
            if highs[i + j] > current_high:
                is_high = False
            if lows[i + j] < current_low:
                is_low = False

        if is_high:
            swing_highs.append({"index": i, "price": current_high, "type": "high"})
        if is_low:
            swing_lows.append({"index": i, "price": current_low, "type": "low"})

    all_points = swing_highs + swing_lows
    if not all_points:
        return [float('nan')] * (LEVELS_PER_SIDE * 2)

    all_points.sort(key=lambda x: x["price"])
    clusters = []
    current_cluster = []

    for pt in all_points:
        if not current_cluster:
            current_cluster.append(pt)
        else:
            total_price = 0.0
            for p in current_cluster:
                total_price += p["price"]
            avg_price = total_price / len(current_cluster)
            if abs(pt["price"] - avg_price) / avg_price <= tolerance_percent:
                current_cluster.append(pt)
            else:
                clusters.append(current_cluster)
                current_cluster = [pt]

    if current_cluster:
        clusters.append(current_cluster)

    zones = []
    for cluster in clusters:
        total_price = 0.0
        high_touches = 0
        low_touches = 0
        for p in cluster:
            total_price += p["price"]
            if p["type"] == "high":
                high_touches += 1
            else:
                low_touches += 1
        avg_price = total_price / len(cluster)
        zone_type = "flip"
        if high_touches > 0 and low_touches == 0:
            zone_type = "resistance"
        elif low_touches > 0 and high_touches == 0:
            zone_type = "support"

        if len(cluster) >= MIN_TOUCHES:
            zones.append({
                "price": avg_price,
                "type": zone_type,
                "strength": len(cluster),
            })

    zones.sort(key=lambda x: x["strength"], reverse=True)
    latest_close = closes[-1]
    resistances = []
    supports = []
    for z in zones:
        if z["price"] > latest_close:
            resistances.append(z)
        else:
            supports.append(z)
    resistances.sort(key=lambda x: x["price"])
    supports.sort(key=lambda x: x["price"], reverse=True)

    resistance_values = []
    support_values = []
    for z in resistances[:LEVELS_PER_SIDE]:
        resistance_values.append(z["price"])
    for z in supports[:LEVELS_PER_SIDE]:
        support_values.append(z["price"])
    levels = []
    for value in resistance_values:
        levels.append(value)
    while len(levels) < LEVELS_PER_SIDE:
        levels.append(float('nan'))
    for value in support_values:
        levels.append(value)
    while len(levels) < LEVELS_PER_SIDE * 2:
        levels.append(float('nan'))
    return levels


def calculate_sr_zones():
    raw_close = close()
    n = len(raw_close)
    if n < 20:
        nan_seq = raw_close * 0.0 + float('nan')
        return [nan_seq, nan_seq, nan_seq, nan_seq, nan_seq, nan_seq]

    raw_high = high()
    raw_low = low()
    highs = []
    lows = []
    closes = []
    for i in range(n):
        highs.append(float(raw_high[i]))
        lows.append(float(raw_low[i]))
        closes.append(float(raw_close[i]))
    level_values = _build_levels(highs, lows, closes)

    c_seq = close()
    values = level_values
    outputs = []
    for value in values:
        outputs.append(c_seq * 0.0 + value)
    
    # 保持富途指标的6条Sequence输出接口。
    return outputs

# 富途指标运行时直接执行输出声明；回测器要求显式注册Sequence结果。
outputs = calculate_sr_zones()
r1 = outputs[0]
r2 = outputs[1]
r3 = outputs[2]
s1 = outputs[3]
s2 = outputs[4]
s3 = outputs[5]
output_parameter(R1=r1, R2=r2, R3=r3, S1=s1, S2=s2, S3=s3)

# 绘制支撑阻力线（富途牛牛简化版API，不支持颜色、线宽等参数）
plot("R1", r1)
plot("R2", r2)
plot("R3", r3)
plot("S1", s1)
plot("S2", s2)
plot("S3", s3)
