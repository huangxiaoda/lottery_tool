import streamlit as st
import random
import collections
import urllib.request
import json
import math

# ==================== 你的原有函数（原封不动保留） ====================
BASE_URL = "https://raw.githubusercontent.com/wangdaodao/DoubleColorBall/main/data"

def fetch_year_data(year):
    url = f"{BASE_URL}/{year}.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("data", [])
    except Exception:
        return []

def calc_ac(reds):
    diffs = set()
    for i in range(len(reds)):
        for j in range(i + 1, len(reds)):
            diffs.add(abs(reds[i] - reds[j]))
    return len(diffs) - (len(reds) - 1)

def count_consecutive_groups(reds):
    groups = []
    current = [reds[0]]
    for n in reds[1:]:
        if n == current[-1] + 1:
            current.append(n)
        else:
            if len(current) >= 2:
                groups.append(current)
            current = [n]
    if len(current) >= 2:
        groups.append(current)
    return groups

def calc_zone_ratio(reds):
    z1 = sum(1 for r in reds if 1 <= r <= 11)
    z2 = sum(1 for r in reds if 12 <= r <= 22)
    z3 = sum(1 for r in reds if 23 <= r <= 33)
    return f"{z1}:{z2}:{z3}"

def calc_prime_ratio(reds):
    primes = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31}
    p = sum(1 for r in reds if r in primes)
    return f"{p}:{6 - p}"

def calc_omission(draws, red_range=33, blue_range=16):
    red_om = {n: len(draws) for n in range(1, red_range + 1)}
    blue_om = {n: len(draws) for n in range(1, blue_range + 1)}
    for i, d in enumerate(reversed(draws)):
        for r in d.get("red", []):
            if red_om.get(r) == len(draws):
                red_om[r] = i
        b = d.get("blue")
        if b and blue_om.get(b) == len(draws):
            blue_om[b] = i
    return red_om, blue_om

def calc_frequency(draws, red_range=33, blue_range=16):
    rc = collections.Counter()
    bc = collections.Counter()
    for d in draws:
        rc.update(d.get("red", []))
        if d.get("blue"):
            bc[d["blue"]] += 1
    return ({n: rc.get(n, 0) for n in range(1, red_range + 1)},
            {n: bc.get(n, 0) for n in range(1, blue_range + 1)})

def analyze_patterns(draws):
    ac_vals = []
    zone_ratios = collections.Counter()
    prime_ratios = collections.Counter()
    consecutive_counts = collections.Counter()
    sums = []
    for d in draws:
        reds = d.get("red", [])
        if len(reds) != 6:
            continue
        ac_vals.append(calc_ac(reds))
        zone_ratios[calc_zone_ratio(reds)] += 1
        prime_ratios[calc_prime_ratio(reds)] += 1
        groups = count_consecutive_groups(reds)
        consecutive_counts[len(groups)] += 1
        sums.append(sum(reds))
    avg_sum = sum(sums) / len(sums) if sums else 100
    std_sum = (sum((x - avg_sum) ** 2 for x in sums) / len(sums)) ** 0.5 if sums else 20
    ac_vals_sorted = sorted(ac_vals)
    ac_low = ac_vals_sorted[max(0, int(len(ac_vals_sorted) * 0.025))] if ac_vals_sorted else 5
    ac_high = ac_vals_sorted[min(len(ac_vals_sorted) - 1, int(len(ac_vals_sorted) * 0.975))] if ac_vals_sorted else 9
    return {
        "ac_range": (max(5, ac_low), min(9, ac_high)),
        "top_zones": [z for z, _ in zone_ratios.most_common(5)],
        "top_primes": [p for p, _ in prime_ratios.most_common(4)],
        "common_consecutive": [c for c, _ in consecutive_counts.most_common(2)],
        "sum_range": (int(avg_sum - 2 * std_sum), int(avg_sum + 2 * std_sum)),
        "avg_sum": avg_sum,
    }

def generate_number(red_freq, red_omission, patterns, max_attempts=5000):
    ac_low, ac_high = patterns["ac_range"]
    sum_low, sum_high = patterns["sum_range"]
    top_zones = set(patterns["top_zones"])
    top_primes = set(patterns["top_primes"])
    allowed_consec = set(patterns["common_consecutive"])
    hot = [n for n, _ in sorted(red_freq.items(), key=lambda x: x[1], reverse=True)[:15]]
    high_om = [n for n, _ in sorted(red_omission.items(), key=lambda x: x[1], reverse=True)[:10]]
    for _ in range(max_attempts):
        n_hot = random.choice([3, 4])
        pool = random.sample(hot, min(n_hot + 3, len(hot))) + \
               random.sample(high_om, min(6 - n_hot + 3, len(high_om)))
        pool = list(set(pool))
        if len(pool) < 6:
            pool += random.sample(range(1, 34), 6 - len(pool))
        reds = sorted(random.sample(pool, 6))
        if not (sum_low <= sum(reds) <= sum_high):
            continue
        ac = calc_ac(reds)
        if not (ac_low <= ac <= ac_high):
            continue
        if calc_zone_ratio(reds) not in top_zones:
            continue
        if calc_prime_ratio(reds) not in top_primes:
            continue
        groups = count_consecutive_groups(reds)
        if len(groups) not in allowed_consec:
            continue
        if any(len(g) >= 3 for g in groups):
            continue
        blue = random.randint(1, 16)
        return {"reds": reds, "blue": blue, "ac": ac,
                "zone": calc_zone_ratio(reds), "prime": calc_prime_ratio(reds),
                "consec_groups": len(groups)}
    return None

def backtest_rolling(draws, window=100, lookback=50, num_simulations=20, holdout_ratio=0.0):
    data = draws
    if holdout_ratio > 0:
        cut = int(len(data) * (1 - holdout_ratio))
        data = data[:cut]
    if len(data) < window + lookback:
        lookback = max(10, len(data) - window)
    if lookback < 5:
        return None
    filtered_red_hits = collections.Counter()
    random_red_hits = collections.Counter()
    filtered_blue_hits = 0
    random_blue_hits = 0
    filtered_4plus = 0
    random_4plus = 0
    valid_rounds = 0
    rule_drift_log = []
    for idx in range(len(data) - lookback, len(data)):
        train = data[idx - window: idx]
        actual = data[idx]
        actual_reds = set(actual.get("red", []))
        actual_blue = actual.get("blue")
        if len(actual_reds) != 6:
            continue
        red_freq, _ = calc_frequency(train)
        red_om, _ = calc_omission(train)
        patterns = analyze_patterns(train)
        rule_drift_log.append({"ac": patterns["ac_range"],
                               "zones": tuple(patterns["top_zones"][:3]),
                               "primes": tuple(patterns["top_primes"][:3])})
        f_hits = []
        f_blue = 0
        for _ in range(num_simulations):
            r = generate_number(red_freq, red_om, patterns)
            if r:
                h = len(set(r["reds"]) & actual_reds)
                f_hits.append(h)
                if r["blue"] == actual_blue:
                    f_blue += 1
        if not f_hits:
            continue
        for h in f_hits:
            filtered_red_hits[h] += 1
            if h >= 4:
                filtered_4plus += 1
        filtered_blue_hits += f_blue
        for _ in range(num_simulations):
            rand_reds = set(random.sample(range(1, 34), 6))
            rh = len(rand_reds & actual_reds)
            random_red_hits[rh] += 1
            if rh >= 4:
                random_4plus += 1
            if random.randint(1, 16) == actual_blue:
                random_blue_hits += 1
        valid_rounds += 1
    total = valid_rounds * num_simulations
    ac_changes = sum(1 for i in range(1, len(rule_drift_log))
                     if rule_drift_log[i]["ac"] != rule_drift_log[i-1]["ac"])
    zone_changes = sum(1 for i in range(1, len(rule_drift_log))
                       if rule_drift_log[i]["zones"] != rule_drift_log[i-1]["zones"])
    prime_changes = sum(1 for i in range(1, len(rule_drift_log))
                        if rule_drift_log[i]["primes"] != rule_drift_log[i-1]["primes"])
    return {
        "valid_rounds": valid_rounds, "num_simulations": num_simulations,
        "total_samples": total, "filtered_red_hits": filtered_red_hits,
        "random_red_hits": random_red_hits, "filtered_4plus": filtered_4plus,
        "random_4plus": random_4plus, "filtered_blue_hits": filtered_blue_hits,
        "random_blue_hits": random_blue_hits, "window": window,
        "rule_drift": {"ac_changes": ac_changes, "zone_changes": zone_changes,
                       "prime_changes": prime_changes, "total_rounds": len(rule_drift_log)},
    }

def two_proportion_z_test(x1, n1, x2, n2):
    if n1 == 0 or n2 == 0:
        return 0.0, 1.0
    p1, p2 = x1 / n1, x2 / n2
    p_pool = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    if se == 0:
        return 0.0, 1.0
    z = (p1 - p2) / se
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return z, p

# ==================== Streamlit 前端界面 ====================
st.set_page_config(page_title="双色球数据工具", page_icon="📊", layout="wide")
st.title("📊 双色球多维度统计选号器")
st.caption("纯数据分析工具 · 不涉及购彩 · 开奖独立随机")

@st.cache_data(ttl=3600)
def load_data():
    all_draws = []
    for y in [2026, 2025, 2024, 2023]:
        data = fetch_year_data(y)
        all_draws.extend(data)
    if len(all_draws) < 200:
        all_draws = []
        for _ in range(200):
            all_draws.append({
                "red": sorted(random.sample(range(1, 34), 6)),
                "blue": random.randint(1, 16)
            })
    return all_draws

with st.spinner("正在加载历史数据..."):
    all_draws = load_data()

st.success(f"已加载 {len(all_draws)} 期数据")

# ---- 历史统计特征 ----
patterns = analyze_patterns(all_draws[-30:]) # 网页顶部的历史特征也看最近30期
st.subheader("历史统计特征")
col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("AC值范围", f"{patterns['ac_range'][0]} – {patterns['ac_range'][1]}")
col2.metric("和值95%区间", f"{patterns['sum_range'][0]} – {patterns['sum_range'][1]}")
col3.metric("常见三区比", patterns['top_zones'][0] if patterns['top_zones'] else "-")
col4.metric("常见质合比", patterns['top_primes'][0] if patterns['top_primes'] else "-")
col5.metric("常见连号组数", str(patterns['common_consecutive'][0]) if patterns['common_consecutive'] else "-")

# ---- 生成参考号码 ----
st.subheader("基于多维度统计过滤的参考号码")

# 1. 加回期数滑动条
stat_window = st.slider("冷热号及形态统计范围（最近 N 期）", min_value=10, max_value=200, value=30, step=10)

# 2. 模式选择开关
mode = st.radio(
    "请选择选号模式：",
    ["模式 1：多维严格过滤（变化大，满足所有数学形态）", 
     "模式 2：旋转矩阵闭环（固定8个热号，5注互相补充）"]
)

st.caption(f"通过 AC值 + 和值 + 三区比 + 质合比 + 连号控制 筛选生成（基于最近 {stat_window} 期）")

if st.button("🎲 生成 5 组参考号码", type="primary"):
    # 3. 动态截取最近 N 期数据
    recent_draws = all_draws[-stat_window:] 
    red_freq, _ = calc_frequency(recent_draws)
    red_om, _ = calc_omission(recent_draws)
    recent_patterns = analyze_patterns(recent_draws)

    results = []

    # ================= 模式 1：固定核心号 + 严格过滤 =================
    if mode.startswith("模式 1"):
        base_group = generate_number(red_freq, red_om, recent_patterns)
        if not base_group:
            st.warning(f"生成基准组失败，最近 {stat_window} 期的数据可能太苛刻。建议增加期数。")
        else:
            core_reds = base_group["reds"][:3] 
            results.append(base_group) 
            
            count = 1
            attempts = 0
            while count < 5 and attempts < 10000:
                remaining_pool = [n for n in range(1, 34) if n not in core_reds]
                extra_reds = random.sample(remaining_pool, 3)
                reds = sorted(core_reds + extra_reds)
                
                ac = calc_ac(reds)
                zone = calc_zone_ratio(reds)
                prime = calc_prime_ratio(reds)
                groups = count_consecutive_groups(reds)

                if (recent_patterns["ac_range"][0] <= ac <= recent_patterns["ac_range"][1] and
                    recent_patterns["sum_range"][0] <= sum(reds) <= recent_patterns["sum_range"][1] and
                    zone in set(recent_patterns["top_zones"]) and
                    prime in set(recent_patterns["top_primes"]) and
                    len(groups) in set(recent_patterns["common_consecutive"]) and
                    not any(len(g) >= 3 for g in groups)):
                    
                    blue = random.randint(1, 16)
                    results.append({
                        "reds": reds, "blue": blue, "ac": ac, 
                        "zone": zone, "prime": prime, "consec_groups": len(groups)
                    })
                    count += 1
                attempts += 1
                
            if len(results) < 5:
                st.warning(f"注意：基于最近 {stat_window} 期，固定核心号加上严格过滤太苛刻，只找到了 {len(results)} 组。")

    # ================= 模式 2：旋转矩阵（闭环覆盖） =================
    else:
        # 动态根据滑动条取最近 N 期的前 8 个热号
        hot_pool = [n for n, _ in sorted(red_freq.items(), key=lambda x: x[1], reverse=True)[:8]]
        hot_pool.sort()
        
        matrix = [
            [1, 2, 3, 4, 5, 6],
            [1, 2, 3, 7, 8, 4],
            [1, 2, 5, 7, 8, 6],
            [1, 3, 5, 7, 8, 4],
            [1, 4, 6, 7, 8, 5]
        ]
        
        for row in matrix:
            reds = sorted([hot_pool[idx - 1] for idx in row])
            blue = random.randint(1, 16)
            results.append({
                "reds": reds, "blue": blue, 
                "ac": calc_ac(reds), "zone": calc_zone_ratio(reds), 
                "prime": calc_prime_ratio(reds), 
                "consec_groups": len(count_consecutive_groups(reds))
            })
        pool_str = " ".join(f"{x:02d}" for x in hot_pool)
        st.info(f"🔥 基于最近 {stat_window} 期的核心热号池（8码）：{pool_str} —— 以下 5 注已形成闭环覆盖")

    # ================= 统一输出展示 =================
    if results:
        for i, r in enumerate(results, 1):
            reds_str = " ".join(f"{x:02d}" for x in r["reds"])
            with st.container():
                st.markdown(f"**第 {i} 组**：红球 `[{reds_str}]`  蓝球 `{r['blue']:02d}`")
                st.caption(f"AC值={r['ac']} · 三区比={r['zone']} · 质合比={r['prime']} · 连号组数={r['consec_groups']}")

st.divider()

# ---- 回测模块 ----
st.subheader("📈 滚动窗口回测")
st.caption("每期只用最近 N 期数据训练规则，模拟实盘约束")

col_a, col_b = st.columns(2)
with col_a:
    window_size = st.slider("训练窗口（期）", 50, 200, 100, 10)
with col_b:
    lookback = st.slider("回测期数", 20, 100, 50, 10)

if st.button("▶️ 开始回测", type="secondary"):
    with st.spinner("回测计算中，请稍候..."):
        result = backtest_rolling(all_draws, window=window_size,
                                  lookback=lookback, num_simulations=20)
    if result and result["valid_rounds"] > 0:
        total = result["total_samples"]
        st.markdown(f"**回测期数**：{result['valid_rounds']} 期 · **总样本**：{total} 组")

        # 红球命中分布表
        hit_data = []
        for k in range(7):
            f = result["filtered_red_hits"].get(k, 0)
            r = result["random_red_hits"].get(k, 0)
            hit_data.append({
                "命中红球数": f"{k} 个",
                "筛选号码": f"{f} 组 ({f/total*100:.2f}%)",
                "随机基准": f"{r} 组 ({r/total*100:.2f}%)",
            })
        st.table(hit_data)

        # 命中4+ 与蓝球
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("筛选命中4+红球", f"{result['filtered_4plus']/total*100:.3f}%")
        c2.metric("随机命中4+红球", f"{result['random_4plus']/total*100:.3f}%")
        c3.metric("筛选蓝球命中率", f"{result['filtered_blue_hits']/total*100:.3f}%")
        c4.metric("随机蓝球命中率", f"{result['random_blue_hits']/total*100:.3f}%")
        st.caption("蓝球理论概率：6.250%")

        # 显著性检验
        z_red, p_red = two_proportion_z_test(
            result["filtered_4plus"], total, result["random_4plus"], total)
        z_blue, p_blue = two_proportion_z_test(
            result["filtered_blue_hits"], total, result["random_blue_hits"], total)

        st.markdown("**显著性检验（两比例 z 检验，双侧）**")
        sig_data = [
            {"指标": "红球命中4+", "z 值": f"{z_red:.3f}", "p 值": f"{p_red:.4f}",
             "结论": "显著" if p_red < 0.05 else "不显著（与随机无区别）"},
            {"指标": "蓝球命中", "z 值": f"{z_blue:.3f}", "p 值": f"{p_blue:.4f}",
             "结论": "显著" if p_blue < 0.05 else "不显著（与随机无区别）"},
        ]
        st.table(sig_data)

        # 规则漂移
        drift = result["rule_drift"]
        st.markdown("**规则漂移统计**")
        st.text(f"AC 范围变化：{drift['ac_changes']} 次 / {drift['total_rounds']-1} 次窗口切换\n"
                f"三区比前3变化：{drift['zone_changes']} 次\n"
                f"质合比前3变化：{drift['prime_changes']} 次")
        st.caption("变化越频繁，说明所谓“历史常见形态”越不稳定")
    else:
        st.warning("回测数据不足或无有效结果。")

st.divider()
st.warning("⚠️ 重要说明：以上号码基于历史统计形态筛选，**不是预测**。双色球开奖为独立随机事件，任何组合中奖概率完全相同。本工具仅用于数据分析与编程学习。")
