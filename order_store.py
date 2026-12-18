import glob
import json
import os
import re
from datetime import datetime

ORDERS_ARCHIVE_DIR = os.path.join(".kaine_cache", "orders")


def _safe_order_id(order_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "", str(order_id or ""))


def load_all_orders() -> list[dict]:
    if not os.path.exists(ORDERS_ARCHIVE_DIR):
        return []
    orders = []
    for path in sorted(glob.glob(os.path.join(ORDERS_ARCHIVE_DIR, "*.json")), reverse=True):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("order_id"):
                orders.append(data)
        except Exception:
            pass
    return orders


def update_order_fulfillment(order_id: str, lane: str, new_status: str) -> bool:
    safe_id = _safe_order_id(order_id)
    path = os.path.join(ORDERS_ARCHIVE_DIR, f"{safe_id}.json")
    if not os.path.exists(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        fulfillment = data.setdefault("fulfillment", {})
        fulfillment[lane] = new_status
        data["updated_at"] = datetime.now().strftime("%d %b %Y %H:%M:%S")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def get_orders_for_partner(store_name: str) -> list[dict]:
    target = (store_name or "").strip().lower()
    if not target:
        return []
    result = []
    for order in load_all_orders():
        blocks = [
            b for b in (order.get("blocks") or [])
            if (b.get("toko") or "").strip().lower() == target
        ]
        if not blocks:
            continue
        gifts = [
            g for g in (order.get("gift_lines") or [])
            if g.lower().startswith(f"- {target}:")
        ]
        fulfillment = order.get("fulfillment") or {}
        result.append({
            "order_id": order.get("order_id"),
            "paid_at": order.get("paid_at") or order.get("created_at"),
            "payment_status": order.get("status", "Tagihan Sudah Dibayar"),
            "fulfillment_status": fulfillment.get(order.get("blocks", [{}])[0].get("toko", store_name), "Menunggu Koordinasi"),
            "buyer_name": order.get("buyer_name", "-"),
            "buyer_phone": order.get("buyer_phone", "-"),
            "buyer_addr": order.get("buyer_addr", "-"),
            "blocks": blocks,
            "gift_lines": gifts,
        })
    return result