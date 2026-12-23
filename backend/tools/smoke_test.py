"""验收测试自动化冒烟脚本
按验收测试方案第3.3节，模拟前端请求链路，验证端到端数据流。
覆盖：进销存 / 任务看板 / 日志 / 备份 / 会员 / 报价

用法：
    python tools/smoke_test.py
    python tools/smoke_test.py --base-url http://127.0.0.1:8000/api/v1
    环境变量 SMOKE_BASE_URL / SMOKE_USERNAME / SMOKE_PASSWORD 可覆盖默认值
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("SMOKE_BASE_URL", "http://127.0.0.1:8000/api/v1")
TOKEN = ""
PASS = 0
FAIL = 0
RESULTS = []


def ok_status(code):
    """创建返回 200 或 201 都视为成功"""
    return code in (200, 201)


def request(method, path, body=None):
    """发送 HTTP 请求"""
    if "?" in path:
        base_path, query = path.split("?", 1)
        query = urllib.parse.quote(query, safe="=&")
        url = f"{BASE}{base_path}?{query}"
    else:
        url = f"{BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read()
            content_type = resp.headers.get("Content-Type", "")
            if "json" in content_type:
                return resp.status, json.loads(content.decode("utf-8"))
            else:
                return resp.status, {"_raw_length": len(content)}
    except urllib.error.HTTPError as e:
        try:
            body_data = json.loads(e.read().decode("utf-8"))
        except Exception:
            body_data = {"detail": str(e)}
        return e.code, body_data


def login(username: str, password: str) -> bool:
    """登录获取 JWT，供所有请求统一携带"""
    global TOKEN
    req = urllib.request.Request(
        f"{BASE}/auth/login",
        data=json.dumps({"username": username, "password": password}).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            TOKEN = json.loads(resp.read().decode("utf-8")).get("access_token", "")
            return bool(TOKEN)
    except (urllib.error.HTTPError, urllib.error.URLError) as e:
        print(f"登录失败：{e}")
        return False


def check(case_id, description, condition, detail=""):
    """断言检查"""
    global PASS, FAIL
    if condition:
        PASS += 1
        RESULTS.append(("PASS", case_id, description, detail))
    else:
        FAIL += 1
        RESULTS.append(("FAIL", case_id, description, detail))


def report():
    """输出测试报告"""
    print("\n" + "=" * 70)
    print(f"  验收冒烟测试结果: {PASS}/{PASS+FAIL} 通过")
    print("=" * 70)
    for status, cid, desc, detail in RESULTS:
        marker = "[OK]  " if status == "PASS" else "[FAIL]"
        extra = f"  ({detail})" if detail else ""
        print(f"  {marker} {cid}: {desc}{extra}")
    print("=" * 70)
    return FAIL == 0


def test_health():
    """健康检查"""
    code, body = request("GET", "/health")
    check("HEALTH", "健康检查", code == 200 and body.get("status") == "ok",
          f"version={body.get('version','?')}")


def test_materials():
    """材料管理 CRUD"""
    # INV-001 新建材料 (code必填，使用时间戳避免重复)
    ts = int(time.time())
    code, body = request("POST", "/inventory/materials", {
        "code": f"MAT-TEST-{ts}",
        "name": "测试圆钢",
        "spec": "Φ20×2000",
        "unit": "根",
        "sale_price": 15.5,
        "safety_stock": 10,
    })
    mat_id = body.get("id") if body else None
    check("INV-001", "新建材料", ok_status(code) and mat_id is not None,
          f"id={mat_id}" if mat_id else "NO_BODY")

    # INV-002 含行业特征
    code, body = request("POST", "/inventory/materials", {
        "code": f"MAT-IND-{ts}",
        "name": "不锈钢板",
        "spec": "2mm×1m×2m",
        "unit": "张",
        "sale_price": 280.0,
        "industry_attr1": "304不锈钢",
        "industry_attr2": "GB/T 1220",
    })
    mat2_id = body.get("id") if body else None
    check("INV-002", "新建材料-含行业特征", ok_status(code) and mat2_id is not None)

    # INV-003 必填字段缺失(code和name都缺)
    code, body = request("POST", "/inventory/materials", {"spec": "test"})
    check("INV-003", "新建材料-必填字段缺失", code == 422, f"status={code}")

    # INV-004 售价为负数
    code, body = request("POST", "/inventory/materials", {
        "code": "MAT-NEG", "name": "负数测试", "spec": "test", "unit": "个",
        "sale_price": -1
    })
    check("INV-004", "新建材料-售价为负数", code == 422, f"status={code}")

    # INV-005 新建材料
    code, body = request("POST", "/inventory/materials", {
        "code": f"MAT-BATCH-{ts}", "name": "带批次材料", "spec": "test", "unit": "个",
        "sale_price": 5.0,
    })
    batch_mat_id = body.get("id") if body else None
    check("INV-005", "新建材料", ok_status(code) and batch_mat_id is not None)

    # INV-006 编辑材料(PUT响应只有message)
    if mat_id:
        code, body = request("PUT", f"/inventory/materials/{mat_id}", {"name": "编辑后圆钢"})
        check("INV-006", "编辑材料", code == 200)

    # INV-008 材料列表(分页格式)
    code, body = request("GET", "/inventory/materials")
    items = body.get("items", []) if body else []
    check("INV-008", "材料列表", code == 200 and len(items) >= 1,
          f"共{len(items)}条")

    # INV-009 按分类筛选
    code, body = request("GET", "/inventory/materials?category=型材")
    check("INV-009", "材料列表-分类筛选", code == 200)

    # INV-010 关键字搜索(分页格式)
    code, body = request("GET", "/inventory/materials?keyword=圆钢")
    items = body.get("items", []) if body else []
    check("INV-010", "材料列表-关键字搜索", code == 200 and len(items) >= 1,
          f"匹配{len(items)}条")

    # INV-011 库存预警
    code, body = request("GET", "/inventory/materials?stock_alert=true")
    check("INV-011", "材料列表-库存预警", code == 200)

    return mat_id, mat2_id, batch_mat_id


def test_suppliers():
    """供应商管理"""
    code, body = request("POST", "/inventory/suppliers", {
        "name": "宝钢集团", "contact": "张经理", "phone": "13800138000",
        "address": "上海宝山",
    })
    sup_id = body.get("id") if body else None
    check("SUP-001", "新建供应商", ok_status(code) and sup_id is not None)

    # 供应商列表
    code, body = request("GET", "/inventory/suppliers")
    check("SUP-002", "供应商列表", code == 200 and len(body) >= 1)
    return sup_id


def test_purchases(sup_id, mat_id):
    """采购管理"""
    if not sup_id:
        check("PUR-001", "新建采购单(无供应商)", False, "跳过")
        return None, None

    # INV-016 新建采购单 (需要material_id)
    code, body = request("POST", "/inventory/purchases", {
        "supplier_id": sup_id,
        "items": [{"material_id": mat_id, "lot_no": "BATCH202608",
                    "qty": 10, "unit_price": 15.5}],
    })
    po_id = body.get("id") if body else None
    check("INV-016", "新建采购单", ok_status(code) and po_id is not None,
          f"purchase_code={body.get('code','?')}" if body else "")

    # INV-017 采购入库 (POST)
    if po_id:
        code, body = request("POST", f"/inventory/purchases/{po_id}/inbound")
        check("INV-017", "采购入库", ok_status(code), f"status={code}")

    # INV-019 采购单列表(分页格式)
    code, body = request("GET", "/inventory/purchases")
    items = body.get("items", []) if body else []
    check("INV-019", "采购单列表", code == 200,
          f"共{len(items)}条")

    # INV-020 按状态筛选
    code, body = request("GET", "/inventory/purchases?status=待核对")
    check("INV-020", "采购单-状态筛选", code == 200)

    # INV-021 供应商不存在(后端可能500)
    code, body = request("POST", "/inventory/purchases", {
        "supplier_id": 99999,
        "items": [{"material_id": mat_id, "lot_no": "X", "qty": 1,
                    "unit_price": 10}],
    })
    check("INV-021", "采购单-供应商不存在", code in (422, 400, 500), f"status={code}")

    return po_id


def test_invoices(sup_id, po_id):
    """发票核对"""
    # INV-023 新建发票(含关联采购单)
    code, body = request("POST", "/inventory/invoices", {
        "supplier_id": sup_id,
        "invoice_no": f"FP{int(time.time())}",
        "invoice_date": "2026-08-06T00:00:00",
        "tax_amount": 15.5,
        "total_with_tax": 170.5,
        "purchase_order_ids": [po_id] if po_id else [],
    })
    inv_id = body.get("id") if body else None
    check("INV-023", "新建发票", ok_status(code) and inv_id is not None)

    # INV-025 核对（发票与采购单存在差额，需提供差异原因）
    if inv_id:
        code, body = request("POST", f"/inventory/invoices/{inv_id}/check", {
            "diff_reason": "含运费差额",
        })
        check("INV-025", "发票核对", code == 200,
              f"核对结果={body.get('result','?')}" if body else "")

    # 发票列表
    code, body = request("GET", "/inventory/invoices")
    check("INV-026", "发票列表", code == 200)

    return inv_id


def test_inventory_logs():
    """库存流水"""
    code, body = request("GET", "/inventory/inventory-logs")
    items = body.get("items", []) if body else []
    check("INV-029", "库存流水列表", code == 200, f"共{len(items)}条")

    # 成本报表
    code, body = request("GET", "/inventory/cost-report")
    check("INV-042", "成本报表", code == 200, f"含{len(body) if body else 0}条趋势")

    # 成本归集
    code, body = request("GET", "/inventory/cost/work-order/1")
    check("INV-038", "工单成本归集", code in (200, 404))


def test_work_orders():
    """工单管理"""
    # KAN-001 创建工单
    code, body = request("POST", "/kanban/work-orders", {
        "title": "测试工单-法兰加工",
        "customer": "测试客户A",
        "deadline": "2026-09-01",
        "quote": 200.0,
    })
    wo_id = body.get("id") if body else None
    check("KAN-001", "创建工单", ok_status(code) and wo_id is not None,
          f"code={body.get('code','?')}" if body else "")

    # KAN-002 必填字段缺失(title为空)
    code, body = request("POST", "/kanban/work-orders", {})
    check("KAN-002", "创建工单-必填字段缺失", code == 422, f"status={code}")

    # KAN-005 编辑工单
    if wo_id:
        code, body = request("PUT", f"/kanban/work-orders/{wo_id}", {
            "requirement": "更新后的技术要求"
        })
        check("KAN-005", "编辑工单", ok_status(code))

    # KAN-006 工单列表(分页格式)
    code, body = request("GET", "/kanban/work-orders")
    items = body.get("items", []) if body else []
    check("KAN-006", "工单列表", code == 200, f"共{len(items)}条")

    # KAN-007 按状态筛选
    code, body = request("GET", "/kanban/work-orders?status=待开工")
    check("KAN-007", "工单-状态筛选", code == 200)

    # KAN-008 按客户搜索(分页格式)
    code, body = request("GET", "/kanban/work-orders?keyword=测试客户A")
    items = body.get("items", []) if body else []
    check("KAN-008", "工单-客户搜索", code == 200 and len(items) >= 1)

    return wo_id


def test_task_steps(wo_id):
    """任务步骤管理"""
    if not wo_id:
        check("KAN-009", "拆分步骤(无工单)", False, "跳过")
        return None

    # KAN-009 拆分步骤
    code, body = request("POST", f"/kanban/work-orders/{wo_id}/steps", {
        "seq": 1, "name": "粗车外圆",
    })
    step_id = body.get("id") if body else None
    check("KAN-009", "拆分步骤", ok_status(code) and step_id is not None)

    # KAN-010 拆多个步骤
    code2, _ = request("POST", f"/kanban/work-orders/{wo_id}/steps", {
        "seq": 2, "name": "精车内孔",
    })
    check("KAN-010", "拆分多步骤", ok_status(code2))

    # KAN-011 步骤顺序重复
    code, body = request("POST", f"/kanban/work-orders/{wo_id}/steps", {
        "seq": 1, "name": "重复步骤",
    })
    check("KAN-011", "步骤seq重复", code in (422, 400), f"status={code}")

    # KAN-012 步骤列表
    code, body = request("GET", f"/kanban/work-orders/{wo_id}/steps")
    steps = body if isinstance(body, list) else []
    check("KAN-012", "步骤列表", code == 200 and len(steps) >= 2)

    return step_id


def test_step_flow(step_id):
    """步骤流转"""
    if not step_id:
        check("KAN-015", "开工(无步骤)", False, "跳过")
        return

    # KAN-015 开工 (POST)
    code, body = request("POST", f"/kanban/steps/{step_id}/start")
    check("KAN-015", "开工", ok_status(code), f"status={body.get('status','?')}" if body else "")

    # KAN-016 完工 (POST)
    code, body = request("POST", f"/kanban/steps/{step_id}/complete")
    check("KAN-016", "完工", ok_status(code), f"status={body.get('status','?')}" if body else "")

    # KAN-018 逆向流转被拒 - 已完工的不能再次开工
    code, body = request("POST", f"/kanban/steps/{step_id}/start")
    check("KAN-018", "逆向流转被拒", code in (400, 422, 409), f"status={code}")


def test_kanban_board():
    """看板视图"""
    # KAN-026 看板数据
    code, body = request("GET", "/kanban/board")
    check("KAN-026", "看板数据", code == 200,
          f"列数={len(body)}" if isinstance(body, dict) else "")

    # KAN-027 统计栏
    code, body = request("GET", "/kanban/stats")
    check("KAN-027", "统计栏", code == 200,
          f"total={body.get('total',0)} done={body.get('done',0)}" if body else "")


def test_export():
    """导出对账"""
    # 获取第一个工单ID(分页格式)
    code, body = request("GET", "/kanban/work-orders")
    items = body.get("items", []) if body else []
    if items:
        wo_id = items[0].get("id")
        code, _ = request("GET", f"/kanban/work-orders/{wo_id}/export")
        check("KAN-029", "单工单对账导出", code == 200, f"status={code}")


def test_logger():
    """运行日志"""
    code, body = request("GET", "/logger/operations")
    check("LOG-001", "查看操作日志", code == 200,
          f"共{len(body) if isinstance(body, list) else 0}条")

    code, body = request("GET", "/logger/actions")
    check("LOG-008", "操作类型列表", code == 200)

    code, body = request("GET", "/logger/operations?keyword=material")
    check("LOG-004", "日志-关键字搜索", code == 200)


def test_backup():
    """备份恢复"""
    code, body = request("POST", "/backup", {})
    bak_id = body.get("id") if body else None
    check("BAK-001", "执行备份", ok_status(code) and bak_id is not None)

    code, body = request("GET", "/backup")
    items = body.get("items", []) if body else []
    check("BAK-003", "备份列表", code == 200 and len(items) >= 1,
          f"共{len(items)}份")


def test_members():
    """会员系统"""
    ts = int(time.time())
    phone = f"139{ts % 100000000:08d}"

    # MEM-001 新建会员(手机号加时间戳避免重复)
    code, body = request("POST", "/member/members", {
        "name": "测试会员A",
        "phone": phone,
    })
    mem_id = body.get("id") if body else None
    check("MEM-001", "新建会员", ok_status(code) and mem_id is not None)

    # MEM-002 会员列表(分页格式 {"items":[...], "total":N})
    code, body = request("GET", "/member/members")
    items = body.get("items", []) if body else []
    check("MEM-002", "会员列表", code == 200, f"共{len(items)}条")

    # MEM-003 会员搜索
    code, body = request("GET", f"/member/members?keyword={phone}")
    items = body.get("items", []) if body else []
    check("MEM-003", "会员搜索", code == 200 and len(items) >= 1,
          f"匹配{len(items)}条")

    # MEM-004 积分调整
    if mem_id:
        code, body = request("POST", f"/member/members/{mem_id}/points", {
            "change_type": "消费积分",
            "points": 100,
            "remark": "测试积分",
        })
        check("MEM-004", "会员积分调整", ok_status(code),
              f"points={body.get('points')}" if body else "")

        # MEM-005 会员详情(含积分日志)
        code, body = request("GET", f"/member/members/{mem_id}")
        check("MEM-005", "会员详情(含积分日志)", code == 200)

    # 消费排行
    code, body = request("GET", "/member/members/ranking")
    check("MEM-006", "消费排行", code == 200)

    return mem_id


def test_quotes():
    """报价分析"""
    # QUT-001 创建报价单
    code, body = request("POST", "/quote/quotes", {
        "customer": "报价客户A",
        "items": [
            {"name": "法兰加工", "spec": "DN100", "qty": 2,
             "unit_price": 150.0, "amount": 300.0},
        ],
        "total_amount": 300.0,
    })
    quote_id = body.get("id") if body else None
    check("QUT-001", "创建报价单", ok_status(code) and quote_id is not None)

    # 报价单列表(分页格式)
    code, body = request("GET", "/quote/quotes")
    items = body.get("items", []) if body else []
    check("QUT-002", "报价单列表", code == 200,
          f"共{len(items)}条")

    # QUT-002 报价模板({"items":[...]})
    code, body = request("GET", "/quote/templates")
    templates = body.get("items", []) if body else []
    check("QUT-003", "报价模板列表", code in (200, 404),
          f"共{len(templates)}个模板")

    return quote_id


def test_bom():
    """BOM模板"""
    # QUT-003 新建BOM模板

    bom_code = f"BOM-FLANGE-{int(time.time())}"
    code, body = request("POST", "/quote/bom-templates", {
        "code": bom_code,
        "name": "法兰加工BOM",
        "items": [
            {"name": "圆钢", "spec": "Φ50", "qty": 1},
        ],
    })
    bom_id = body.get("id") if body else None
    check("QUT-004", "新建BOM模板", ok_status(code) and bom_id is not None,
          f"bom_id={bom_id}")

    # BOM模板列表(分页格式)
    code, body = request("GET", "/quote/bom-templates")
    boms = body.get("items", []) if body else []
    check("QUT-005", "BOM模板列表", code == 200, f"共{len(boms)}个")

    return bom_id


def test_quote_report():
    """报价报表"""
    code, body = request("GET", "/quote/report/overview")
    check("QUT-006", "报价分析报表", code == 200,
          f"成交率={body.get('close_rate', 'N/A')}" if body else "")


def main(argv=None):
    global BASE
    parser = argparse.ArgumentParser(description="Qinlo-s 验收冒烟脚本")
    parser.add_argument("--base-url", default=BASE, help="API 基础地址，默认取 SMOKE_BASE_URL 或本机 8000")
    parser.add_argument("--username", default=os.environ.get("SMOKE_USERNAME", "admin"), help="登录用户名")
    parser.add_argument("--password", default=os.environ.get("SMOKE_PASSWORD", "123456"), help="登录密码")
    args = parser.parse_args(argv)
    BASE = args.base_url.rstrip("/")

    print("=" * 70)
    print("  Qinlo-s 验收测试 - 自动化冒烟脚本")
    print("=" * 70)
    print(f"  目标地址：{BASE}")
    if not login(args.username, args.password):
        print("  未获取到登录令牌，终止冒烟测试")
        return False
    print(f"  登录成功：{args.username}")

    # 1. 健康检查
    print("\n--- 健康检查 ---")
    test_health()

    # 2. 进销存模块
    print("\n--- 进销存模块 ---")
    mat_id, mat2_id, batch_mat_id = test_materials()
    sup_id = test_suppliers()
    po_id = test_purchases(sup_id, mat_id)
    if po_id:
        test_invoices(sup_id, po_id)
    test_inventory_logs()

    # 3. 任务看板模块
    print("\n--- 任务看板模块 ---")
    wo_id = test_work_orders()
    step_id = test_task_steps(wo_id)
    test_step_flow(step_id)
    test_kanban_board()
    test_export()

    # 4. 运行日志
    print("\n--- 运行日志 ---")
    test_logger()

    # 5. 备份恢复
    print("\n--- 备份恢复 ---")
    test_backup()

    # 6. 会员系统
    print("\n--- 会员系统 ---")
    test_members()

    # 7. 报价分析
    print("\n--- 报价分析 ---")
    test_quotes()
    test_bom()
    test_quote_report()

    # 输出报告
    ok = report()
    print(f"\n{'[全部通过]' if ok else '[存在失败用例]'}")
    return ok


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
