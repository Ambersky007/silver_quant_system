import pandas as pd

def volume_extreme_signal(df, lookback=120, threshold_ratio=1.05):
    """
    检查上一分钟成交量是否达到或接近过去lookback根K线中最小5根的平均成交量（缩量极值）
    核心规则：
    - 回溯数据不足100根时 → 函数逻辑完全无效，直接返回False
    - 数据≥100根时 → 按原有逻辑判断缩量极值信号
    :param df: 包含volume列的K线DataFrame（时间正序）
    :param lookback: 回溯周期（默认120根1分钟K线=2小时）
    :param threshold_ratio: 阈值比例（允许5%误差）
    :return: bool - 数据≥100根时返回缩量信号结果，不足100根返回False（逻辑无效）
    """
    # 核心规则：数据不足100根 → 函数逻辑无效，直接返回False
    if len(df) < 100:
        return False

    # 数据≥100根时，执行原有缩量极值判断逻辑
    # 前置校验：数据量需至少满足lookback+1根（避免索引越界）
    if len(df) < lookback + 1:
        return False

    # 提取回溯周期内的成交量（排除最后一根，用于计算历史极值）
    recent_vols = df['volume'].iloc[-(lookback + 1):-1]

    # 处理边界情况：若回溯数据不足5根，取所有数据的最小值
    if len(recent_vols) < 5:
        min_5_vols = recent_vols.nsmallest(len(recent_vols))
    else:
        min_5_vols = recent_vols.nsmallest(5)  # 取最小的5根成交量

    # 计算最小5根成交量的平均值
    min_vol_avg = min_5_vols.mean()

    # 仅判断上一分钟成交量
    prev_vol = df['volume'].iloc[-2]

    # 判断是否触发缩量极值信号
    return prev_vol <= min_vol_avg * threshold_ratio

# --------------------------- 测试验证 ---------------------------
if __name__ == "__main__":
    # 测试场景1：数据不足100根（99根）→ 函数逻辑无效，返回False
    df_99 = pd.DataFrame({'volume': [1000]*99})
    res1 = volume_extreme_signal(df_99)
    print(f"场景1（99根数据）：{res1} → 解读：数据不足100根，函数逻辑无效")

    # 测试场景2：数据≥100根但不足lookback+1根（100根，lookback=120）→ 返回False
    df_100 = pd.DataFrame({'volume': [1000]*100})
    res2 = volume_extreme_signal(df_100)
    print(f"场景2（100根数据）：{res2} → 解读：数据≥100根但不足lookback+1，返回False")

    # 测试场景3：数据≥100根且≥lookback+1根，触发缩量信号 → 返回True
    df_121 = pd.DataFrame({
        'volume': [1500 - i*10 for i in range(121)]  # 逐步缩量，最后一根达极值
    })
    res3 = volume_extreme_signal(df_121)
    print(f"场景3（121根数据）：{res3} → 解读：数据足够且触发缩量，返回True")

    # 测试场景4：数据≥100根且≥lookback+1根，未触发缩量信号 → 返回False
    df_121_no = pd.DataFrame({'volume': [2000]*121})
    res4 = volume_extreme_signal(df_121_no)
    print(f"场景4（121根数据）：{res4} → 解读：数据足够但未触发缩量，返回False")