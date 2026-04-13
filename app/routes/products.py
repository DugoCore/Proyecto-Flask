from decimal import Decimal, InvalidOperation

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required

from app import db
from app.models import Product

bp = Blueprint("products", __name__)


def _parse_price(value):
    if value is None:
        return None
    try:
        d = Decimal(str(value))
        if d < 0:
            return None
        return d
    except (InvalidOperation, ValueError):
        return None


@bp.get("")
def list_products():
    """Listado público (catálogo)."""
    items = Product.query.order_by(Product.id).all()
    return jsonify([p.to_dict() for p in items]), 200


@bp.get("/<int:product_id>")
def get_product(product_id):
    product = Product.query.get(product_id)
    if not product:
        return jsonify({"error": "Producto no encontrado."}), 404
    return jsonify(product.to_dict()), 200


@bp.post("")
@jwt_required()
def create_product():
    """CRUD create — requiere JWT."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip() or None
    price = _parse_price(data.get("price"))
    stock = data.get("stock")

    if not name:
        return jsonify({"error": "El nombre es obligatorio."}), 400
    if price is None:
        return jsonify({"error": "Precio inválido."}), 400
    try:
        stock = int(stock)
        if stock < 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Stock debe ser un entero >= 0."}), 400

    product = Product(name=name, description=description, price=price, stock=stock)
    db.session.add(product)
    db.session.commit()
    return jsonify(product.to_dict()), 201


@bp.put("/<int:product_id>")
@jwt_required()
def update_product(product_id):
    """CRUD update — requiere JWT."""
    product = Product.query.get(product_id)
    if not product:
        return jsonify({"error": "Producto no encontrado."}), 404

    data = request.get_json(silent=True) or {}
    if "name" in data:
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"error": "El nombre no puede estar vacío."}), 400
        product.name = name
    if "description" in data:
        product.description = (data.get("description") or "").strip() or None
    if "price" in data:
        price = _parse_price(data.get("price"))
        if price is None:
            return jsonify({"error": "Precio inválido."}), 400
        product.price = price
    if "stock" in data:
        try:
            s = int(data.get("stock"))
            if s < 0:
                raise ValueError
            product.stock = s
        except (TypeError, ValueError):
            return jsonify({"error": "Stock debe ser un entero >= 0."}), 400

    db.session.commit()
    return jsonify(product.to_dict()), 200


@bp.delete("/<int:product_id>")
@jwt_required()
def delete_product(product_id):
    """CRUD delete — requiere JWT."""
    product = Product.query.get(product_id)
    if not product:
        return jsonify({"error": "Producto no encontrado."}), 404
    db.session.delete(product)
    db.session.commit()
    return jsonify({"message": "Producto eliminado.", "id": product_id}), 200
