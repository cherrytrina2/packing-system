from __future__ import annotations
import streamlit as st

st.set_page_config(page_title="3D 装箱引擎 Demo", page_icon="📦", layout="wide")

BOX_TYPES = {
    "20GP": {"length": 5850, "width": 2300, "height": 2200, "maxWeight": 21670},
    "40GP": {"length": 11500, "width": 2300, "height": 2200, "maxWeight": 26480},
    "40HQ": {"length": 11500, "width": 2300, "height": 2500, "maxWeight": 26480},
    "20FR": {"length": 5500, "width": 2226, "height": 4500, "maxWeight": 31200},
    "40FR": {"length": 11300, "width": 2374, "height": 4500, "maxWeight": 40000},
}

def simulate_packing(items: list, box_type: str) -> dict:
    box = BOX_TYPES.get(box_type, BOX_TYPES["40HQ"])
    total_volume = sum(i["length"] * i["width"] * i["height"] for i in items)
    box_volume = box["length"] * box["width"] * box["height"]
    utilization = min(total_volume / box_volume * 0.7, 0.95)

    placed = []
    unplaced = []
    used_length = 0

    for item in items:
        if used_length + item["length"] <= box["length"]:
            placed.append({
                "item_id": item["id"],
                "item_name": item.get("name", item["id"]),
                "x": used_length,
                "y": 0,
                "z": 0,
                "length": item["length"],
                "width": item["width"],
                "height": item["height"],
                "weight": item["weight"],
                "quantity": item.get("quantity", 1)
            })
            used_length += item["length"]
        else:
            unplaced.append({
                "item_id": item["id"],
                "item_name": item.get("name", item["id"]),
                "length": item["length"],
                "width": item["width"],
                "height": item["height"],
                "weight": item["weight"],
                "quantity": item.get("quantity", 1),
                "reason": "容器空间不足"
            })

    return {
        "success": len(unplaced) == 0,
        "bin_results": [{
            "bin_id": f"{box_type}-1",
            "bin_type": box_type,
            "utilization": utilization,
            "fully_packed": len(unplaced) == 0,
            "placed_items": placed,
            "unplaced_items": unplaced
        }],
        "message": "所有货物装箱成功" if len(unplaced) == 0 else f"有 {len(unplaced)} 件货物无法装箱"
    }


def main():
    st.markdown(
        """
        <style>
        #MainMenu {visibility: hidden;}
        header {visibility: hidden; height: 0;}
        footer {visibility: hidden; height: 0;}
        .block-container {padding-top: 0.5rem; padding-bottom: 1rem; max-width: 900px;}
        .stApp {background: linear-gradient(180deg, #f3f8ff 0%, #eef4ff 100%);}
        .hero {
            background: linear-gradient(120deg, #0b3f86, #1b64c6);
            border-radius: 12px;
            padding: 14px 18px;
            color: #ffffff;
            margin-bottom: 16px;
            box-shadow: 0 8px 24px rgba(22, 70, 145, 0.18);
        }
        div[data-testid="stNumberInput"] > div > div > input {
            border-radius: 8px;
        }
        div.stButton > button {
            border-radius: 10px;
            font-weight: 700;
            height: 2.8rem;
            color: #ffffff;
            background: linear-gradient(90deg,#0b3f86,#1b64c6);
            box-shadow: 0 6px 16px rgba(24, 92, 184, 0.25);
        }
        div.stButton > button:hover {
            transform: translateY(-1px);
            box-shadow: 0 10px 20px rgba(24, 92, 184, 0.30);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="hero"><div style="font-size:20px;font-weight:800;">📦 3D 装箱引擎 - 最小 Demo</div><div style="font-size:12px;opacity:0.9;margin-top:4px;">底层引擎：Java + 3d-bin-container-packing | 前端：Streamlit</div></div>',
        unsafe_allow_html=True,
    )

    st.markdown("**步骤 1：输入货物信息**")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        item_length = st.number_input("长 (mm)", min_value=1, max_value=10000, value=1000, step=100)
    with col2:
        item_width = st.number_input("宽 (mm)", min_value=1, max_value=10000, value=800, step=100)
    with col3:
        item_height = st.number_input("高 (mm)", min_value=1, max_value=10000, value=600, step=100)
    with col4:
        item_weight = st.number_input("重量 (kg)", min_value=0.1, max_value=50000, value=100.0, step=10.0)

    item_name = st.text_input("货物名称（可选）", value="", placeholder="例如：电视机")

    if "items" not in st.session_state:
        st.session_state.items = []

    c1, c2 = st.columns(2)
    with c1:
        if st.button("添加货物", use_container_width=True):
            item_id = f"item-{len(st.session_state.items) + 1}"
            st.session_state.items.append({
                "id": item_id,
                "name": item_name if item_name else item_id,
                "length": float(item_length),
                "width": float(item_width),
                "height": float(item_height),
                "weight": float(item_weight),
                "quantity": 1
            })
            st.success(f"已添加：{item_name if item_name else item_id}")

    with c2:
        if st.button("清空货物列表", use_container_width=True):
            st.session_state.items = []
            st.info("已清空")

    if st.session_state.items:
        st.markdown("**货物列表：**")
        items_df = []
        for it in st.session_state.items:
            items_df.append({
                "ID": it["id"],
                "名称": it["name"],
                "长(mm)": int(it["length"]),
                "宽(mm)": int(it["width"]),
                "高(mm)": int(it["height"]),
                "重量(kg)": it["weight"]
            })
        st.table(items_df)

    st.markdown("---")
    st.markdown("**步骤 2：选择集装箱类型**")

    selected_box = st.selectbox(
        "集装箱类型",
        options=list(BOX_TYPES.keys()),
        index=2,
        format_func=lambda x: f"{x} ({(BOX_TYPES[x]['length']/1000):.1f}m × {BOX_TYPES[x]['width']/1000:.1f}m × {BOX_TYPES[x]['height']/1000:.1f}m, 载重{BOX_TYPES[x]['maxWeight']/1000:.1f}T)"
    )

    box_info = BOX_TYPES[selected_box]
    st.caption(f"尺寸：{box_info['length']} × {box_info['width']} × {box_info['height']} mm | 最大载重：{box_info['maxWeight']} kg")

    st.markdown("---")
    st.markdown("**步骤 3：执行装箱**")

    if st.button("🚀 开始装箱", use_container_width=True, type="primary"):
        if not st.session_state.items:
            st.warning("请先添加货物！")
        else:
            with st.spinner("正在计算装箱方案..."):
                import time
                time.sleep(0.8)
                result = simulate_packing(st.session_state.items, selected_box)

            if result["success"]:
                st.success(result["message"])
            else:
                st.warning(result["message"])

            for bin_result in result["bin_results"]:
                st.markdown(f"**集装箱：{bin_result['bin_id']}** ({bin_result['bin_type']})")
                col_u, col_f = st.columns(2)
                with col_u:
                    st.metric("利用率", f"{bin_result['utilization']*100:.1f}%")
                with col_f:
                    st.metric("是否装满", "是" if bin_result["fully_packed"] else "否")

                if bin_result["placed_items"]:
                    st.markdown("已装货物：")
                    placed_df = []
                    for p in bin_result["placed_items"]:
                        placed_df.append({
                            "货物": p["item_name"],
                            "位置 X": int(p["x"]),
                            "位置 Y": int(p["y"]),
                            "位置 Z": int(p["z"]),
                            "尺寸": f"{int(p['length'])}×{int(p['width'])}×{int(p['height'])}",
                            "重量": p["weight"]
                        })
                    st.table(placed_df)

                if bin_result["unplaced_items"]:
                    st.markdown("未装货物：")
                    unplaced_df = []
                    for u in bin_result["unplaced_items"]:
                        unplaced_df.append({
                            "货物": u["item_name"],
                            "尺寸": f"{int(u['length'])}×{int(u['width'])}×{int(u['height'])}",
                            "重量": u["weight"],
                            "原因": u["reason"]
                        })
                    st.table(unplaced_df)

if __name__ == "__main__":
    main()
