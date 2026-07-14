"""SM-2 间隔重复算法（Anki 同款）"""


def sm2_update(quality: int, interval: int, ease_factor: float, repetitions: int):
    """
    根据用户评分更新 SM-2 参数。

    参数:
        quality: 用户评分 (0-4)
            0 = 完全忘记
            1 = 模糊记忆
            2 = 想起但有困难
            3 = 比较轻松
            4 = 秒杀 / 完全掌握
        interval: 当前间隔天数
        ease_factor: 当前简易度因子
        repetitions: 当前重复次数

    返回:
        (new_interval, new_ease_factor, new_repetitions)
    """
    if quality >= 3:
        # 回答正确
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = round(interval * ease_factor)
        new_repetitions = repetitions + 1
    else:
        # 回答错误，重置
        new_interval = 1
        new_repetitions = 0

    # 更新简易度因子
    q = quality  # 0-4
    new_ef = ease_factor + (0.1 - q * (0.08 + q * 0.02))
    if new_ef < 1.3:
        new_ef = 1.3

    # 最小间隔 1 天
    if new_interval < 1:
        new_interval = 1

    return new_interval, round(new_ef, 4), new_repetitions
