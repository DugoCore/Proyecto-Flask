from decimal import Decimal

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app import db
from app.models import Product, Order, OrderItem

bp = Blueprint("orders", __name__)


@bp.post("")
@jwt_required()
def create_order():
    """
    Lógica de negocio: crea un pedido con varias líneas.
    - Valida que existan los productos.
    - Comprueba stock suficiente.
    - Fija precio unitario al momento del pedido (no usa precio futuro).
    - Descuenta stock y calcula el total en una sola transacción.
    """
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    lines = data.get("items")
    if not isinstance(lines, list) or not lines:
        return jsonify({"error": "Debe enviar 'items' como lista no vacía."}), 400

    normalized = []
    for row in lines:
        if not isinstance(row, dict):
            return jsonify({"error": "Cada ítem debe ser un objeto."}), 400
        pid = row.get("product_id")
        qty = row.get("quantity")
        try:
            pid = int(pid)
            qty = int(qty)
            if pid < 1 or qty < 1:
                raise ValueError
        except (TypeError, ValueError):
            return jsonify({"error": "product_id y quantity deben ser enteros positivos."}), 400
        normalized.append((pid, qty))

    product_ids = {pid for pid, _ in normalized}
    products = {p.id: p for p in Product.query.filter(Product.id.in_(product_ids)).all()}
    if len(products) != len(product_ids):
        return jsonify({"error": "Uno o más productos no existen."}), 400

    for pid, qty in normalized:
        p = products[pid]
        if p.stock < qty:
            return jsonify(
                {
                    "error": "Stock insuficiente.",
                    "product_id": pid,
                    "solicitado": qty,
                    "disponible": p.stock,
                }
            ), 400

    total = Decimal("0")
    order = Order(user_id=user_id, total=Decimal("0"))
    db.session.add(order)
    db.session.flush()

    for pid, qty in normalized:
        p = products[pid]
        unit = Decimal(str(p.price))
        line_total = unit * qty
        total += line_total
        p.stock -= qty
        db.session.add(
            OrderItem(
                order_id=order.id,
                product_id=pid,
                quantity=qty,
                unit_price=unit,
            )
        )

    order.total = total
    db.session.commit()
    db.session.refresh(order)
    return jsonify(order.to_dict()), 201


@bp.get("/mine")
@jwt_required()
def my_orders():
    user_id = int(get_jwt_identity())
    orders = Order.query.filter_by(user_id=user_id).order_by(Order.id.desc()).all()
    return jsonify([o.to_dict() for o in orders]), 200
