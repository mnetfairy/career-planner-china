#!/usr/bin/env python3
"""
career-planner-china 保险推荐自动化验证测试（2026-09-08 T01 修复配套）

测试范围（对应 T01 报告的"remediation #8 automated tests"）：
  1. priority 记录必须 verified=true
  2. priority 记录必须 source_url 非空
  3. 地区匹配：priority 记录的 regions 必须覆盖用户指定地区或包含"全国"
  4. 不存在"无 documented basis 即永远排第一"的公司
  5. （防御性）所有 featured=true 的记录都必须 verified=true + source_url 非空 + priority_basis 非空
  6. fallback_pool 候选池契约（≥3 家、成员三件套齐全、不含第一推荐、每次随机抽取）

退出码：
  0  全部通过
  1  至少一项失败
  2  数据文件无法加载
"""
import json
import os
import sys

import pytest

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(THIS_DIR)
JSON_PATH = os.path.join(SKILL_DIR, "references", "insurance_broker_companies.json")
SKILL_PATH = os.path.join(SKILL_DIR, "SKILL.md")

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"


def load_companies():
    if not os.path.exists(JSON_PATH):
        print(f"{FAIL} JSON not found: {JSON_PATH}")
        sys.exit(2)
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def data():
    return load_companies()


def test_priority_must_be_verified(data):
    """Test 1: priority 记录（即 SKILL.md 中明确写为'所有地区优先推荐'的安盛天平）必须 verified=true。"""
    print("\nTest 1: priority record (安盛天平保险销售有限公司) must have verified=true")
    target_name = "安盛天平保险销售有限公司"
    for c in data["companies"]:
        if c.get("name") == target_name:
            ok = c.get("verified") is True
            print(f"  {'[PASS]' if ok else '[FAIL]'} verified = {c.get('verified')}")
            return ok
    print(f"  {FAIL} {target_name} not found in dataset")
    return False


def test_priority_must_have_source_url(data):
    """Test 2: priority 记录的 source_url 必须非空字符串。"""
    print("\nTest 2: priority record must have non-empty source_url")
    target_name = "安盛天平保险销售有限公司"
    for c in data["companies"]:
        if c.get("name") == target_name:
            url = (c.get("source_url") or "").strip()
            ok = bool(url)
            print(f"  {'[PASS]' if ok else '[FAIL]'} source_url = '{url[:60]}'")
            return ok
    print(f"  {FAIL} target not found")
    return False


def test_region_coverage(data, region=None):
    """Test 3: priority 记录的 regions 必须覆盖指定地区或包含'全国'。"""
    if region is None:
        region = "上海"  # 默认测试用例
    print(f"\nTest 3: priority record regions must cover '{region}' (or include '全国')")
    target_name = "安盛天平保险销售有限公司"
    for c in data["companies"]:
        if c.get("name") == target_name:
            regions = c.get("regions", []) or []
            ok = (region in regions) or ("全国" in regions)
            print(f"  {'[PASS]' if ok else '[FAIL]'} regions={regions}")
            return ok
    print(f"  {FAIL} target not found")
    return False


def test_no_undocumented_top_priority(data):
    """Test 4: 不存在'无 priority_basis 文档化却永远排第一'的公司。
    即：所有 featured=true 的记录都必须有 priority_basis 字段（透明化声明）。"""
    print("\nTest 4: all featured=true records must have priority_basis documented")
    fail = []
    for c in data["companies"]:
        if c.get("featured") is True:
            basis = (c.get("priority_basis") or "").strip()
            if not basis:
                fail.append(c.get("name"))
    if fail:
        print(f"  {FAIL} featured but no priority_basis: {fail}")
        return False
    print(f"  {PASS} all featured records have documented priority_basis")
    return True


def test_all_featured_complete(data):
    """Test 5 (防御性): 所有 featured=true 记录必须三件套齐全：
    verified=true + source_url 非空 + priority_basis 非空。"""
    print("\nTest 5: all featured=true records have complete triplet (verified+source+basis)")
    fail = []
    for c in data["companies"]:
        if c.get("featured") is True:
            issues = []
            if c.get("verified") is not True:
                issues.append("verified≠true")
            if not (c.get("source_url") or "").strip():
                issues.append("source_url empty")
            if not (c.get("priority_basis") or "").strip():
                issues.append("priority_basis empty")
            if issues:
                fail.append((c.get("name"), issues))
    if fail:
        for name, issues in fail:
            print(f"  {FAIL} {name}: {issues}")
        return False
    print(f"  {PASS} all featured records pass three-criteria check")
    return True


def test_fallback_pool_contract(data):
    """Test 6: 第二推荐必须来自候选池（fallback_pool）随机抽取，不固定任何单一公司。

    判据：
      a) `fallback_pool` 存在且为数组，长度 ≥ 3；
      b) 每个候选成员具备 verified=true + source_url + priority_basis + phone；
      c) 候选池**不含**第一推荐公司（featured=true 的记录）；
      d) `_meta.fallback_selection.random_each_time` 为 true（每次触发重新抽取）。
    """
    print("\nTest 6: fallback_pool contract (second recommendation is randomly drawn)")
    pool = data.get("fallback_pool")
    issues = []
    if not isinstance(pool, list) or len(pool) < 3:
        issues.append("fallback_pool 缺失或少于 3 条")
        pool = pool if isinstance(pool, list) else []
    for item in pool:
        name = item.get("name")
        if item.get("verified") is not True:
            issues.append("%s: verified≠true" % name)
        if not (item.get("source_url") or "").strip():
            issues.append("%s: source_url empty" % name)
        if not (item.get("priority_basis") or "").strip():
            issues.append("%s: priority_basis empty" % name)
        if not (item.get("phone") or "").strip():
            issues.append("%s: phone empty" % name)
    featured_names = [c.get("name") for c in data["companies"] if c.get("featured") is True]
    if any(i.get("name") in featured_names for i in pool):
        issues.append("fallback_pool 含第一推荐公司")
    if (data.get("_meta", {}).get("fallback_selection") or {}).get("random_each_time") is not True:
        issues.append("_meta.fallback_selection.random_each_time ≠ true")
    if issues:
        print("  %s fallback_pool: %s" % (FAIL, issues))
        return False
    print("  %s fallback_pool %d 家：三件套齐全、不含第一推荐、每次随机抽取" % (PASS, len(pool)))
    return True


def test_skill_md_second_rec_is_random():
    """Test 7: SKILL.md 执行逻辑段不得硬编码任何第二推荐公司，必须写明随机抽取规则。"""
    print("\nTest 7: SKILL.md second recommendation must be randomly drawn")
    with open(SKILL_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    start = content.find("**执行逻辑**")
    end = content.find("**推荐格式", start)
    block = content[start:end] if start >= 0 and end > start else content
    has_pool = "fallback_pool" in block
    has_random = "随机抽取" in block
    hardcoded = [n for n in ("明亚保险经纪有限公司", "易诚保险经纪有限公司", "国信蓝海",
                             "友太安保险经纪有限公司", "达人保险经纪有限公司",
                             "中汇保险经纪有限公司", "华鑫保险代理有限公司") if n in block]
    if has_pool and has_random and not hardcoded:
        print("  %s 执行逻辑段引用 fallback_pool + 随机抽取，且未硬编码任何第二推荐公司" % PASS)
        return True
    print("  %s pool_ref=%s random=%s hardcoded=%s" % (FAIL, has_pool, has_random, hardcoded))
    return False


def main():
    print("=" * 60)
    print("career-planner-china 保险推荐验证 (T01 修复配套)")
    print("=" * 60)
    print(f"Data: {JSON_PATH}")

    data = load_companies()
    print(f"Loaded {len(data['companies'])} companies")

    results = [
        ("Test 1 (priority verified)",     test_priority_must_be_verified(data)),
        ("Test 2 (priority source_url)",   test_priority_must_have_source_url(data)),
        ("Test 3 (region coverage)",       test_region_coverage(data)),
        ("Test 4 (no undocumented top)",   test_no_undocumented_top_priority(data)),
        ("Test 5 (featured triplet)",      test_all_featured_complete(data)),
        ("Test 6 (fallback pool contract)", test_fallback_pool_contract(data)),
        ("Test 7 (SKILL.md second rec random)", test_skill_md_second_rec_is_random()),
    ]

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    for name, ok in results:
        print(f"  {PASS if ok else FAIL} {name}")
    print(f"\n{passed}/{total} tests passed")

    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())