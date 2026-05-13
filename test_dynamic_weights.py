#!/usr/bin/env python3
"""
动态权重调整测试脚本
验证权重引擎和策略生成器的功能
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.weight_engine import get_weight_engine
from src.strategy_generator import EnhancedStrategyGenerator


def test_weight_engine():
    """测试动态权重引擎"""
    print("=== 动态权重引擎测试 ===")

    engine = get_weight_engine()

    regimes = ["BULL", "NEUTRAL", "BEAR"]
    for regime in regimes:
        weights = engine.get_weights(regime)
        print(f"\n{regime}市场权重:")
        total = 0.0
        for factor, weight in sorted(weights.items()):
            if factor.startswith('_'):
                continue
            print(f"  {factor}: {weight:.3f}")
            total += weight
        print(f"  权重总和: {total:.3f}")

        # 验证权重
        is_valid = engine.validate_weights(weights)
        print(f"  权重验证: {'通过' if is_valid else '失败'}")

        # 测试股票池不足时的调整
        adjusted = engine.adjust_for_symbol_count(weights, 15)
        print(f"  股票池<20时北向资金权重: {adjusted.get('north_bound', 0):.3f}")


def test_strategy_generator():
    """测试策略生成器"""
    print("\n=== 策略生成器测试 ===")

    generator = EnhancedStrategyGenerator()
    test_symbols = ["600276", "300142", "000963", "600196", "600867"]

    for regime in ["BULL", "NEUTRAL", "BEAR"]:
        try:
            result = generator.generate_signals(test_symbols, regime)
            print(f"\n{regime}市场信号:")
            print(f"  选中股票: {result['selected_symbols']}")
            print(f"  Top3评分: {[f\"{s}:{result['scores'][s]:.3f}\" for s in result['selected_symbols'][:3]]}")

            # 显示使用的权重
            print(f"  动量因子权重: {result['weights_used'].get('mom_20d', 0):.3f}")
            print(f"  北向资金权重: {result['weights_used'].get('north_bound', 0):.3f}")

        except Exception as e:
            print(f"  {regime}市场测试失败: {e}")


def test_edge_cases():
    """测试边界情况"""
    print("\n=== 边界情况测试 ===")

    engine = get_weight_engine()
    generator = EnhancedStrategyGenerator()

    # 测试无效市场状态
    invalid_regime = "INVALID"
    weights = engine.get_weights(invalid_regime)
    print(f"\n无效市场状态'{invalid_regime}'使用默认权重")
    print(f"  实际使用: {list(weights.keys())[0] if weights else '无'}")

    # 测试空股票列表
    empty_result = generator.generate_signals([], "NEUTRAL")
    print(f"\n空股票列表测试结果: {empty_result['selected_symbols']}")


if __name__ == "__main__":
    print("动态权重调整模块测试开始...\n")

    try:
        test_weight_engine()
        test_strategy_generator()
        test_edge_cases()

        print("\n✅ 所有测试完成，无语法错误")

    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        print("请检查src目录结构和文件是否存在")

    except Exception as e:
        print(f"❌ 测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()