from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

# 1. CATEGORÍAS
class Categoria(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), nullable=False)
    productos = db.relationship('Producto', backref='categoria', lazy=True)

# 2. INSUMOS (Inventario real)
class Insumo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    unidad_medida = db.Column(db.String(20)) # gr, kg, lts, unidad
    stock_actual = db.Column(db.Float, default=0.0)
    stock_minimo = db.Column(db.Float, default=5.0)

# 3. PRODUCTOS (El menú)
class Producto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    categoria_id = db.Column(db.Integer, db.ForeignKey('categoria.id'), nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    precio_usd = db.Column(db.Float, nullable=False)
    es_combo = db.Column(db.Boolean, default=False) # Para saber si es combo o producto normal
    activo = db.Column(db.Boolean, default=True)

# 4. LA RECETA (Producto -> Insumo)
class Receta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    producto_id = db.Column(db.Integer, db.ForeignKey('producto.id'))
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'))
    cantidad_necesaria = db.Column(db.Float, nullable=False)

# 5. EL COMBO (Combo -> Producto) - ¡Tu idea maestra!
class ComboDetalle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    combo_id = db.Column(db.Integer, db.ForeignKey('producto.id')) # El id del combo
    producto_incluido_id = db.Column(db.Integer, db.ForeignKey('producto.id')) # El id de la hamburguesa, etc.
    cantidad = db.Column(db.Integer, nullable=False)

# 6. VENTAS (Con soporte Venezuela)
class Venta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    tasa_bcv_dia = db.Column(db.Float, nullable=False) # Guardamos el dólar de ese momento
    total_usd = db.Column(db.Float, nullable=False)
    total_bs = db.Column(db.Float, nullable=False)
    metodo_pago = db.Column(db.String(20)) # Efectivo, Zelle, PagoMovil
    notas = db.Column(db.String(255), default="")

# 7. DETALLE DE VENTA
class VentaDetalle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    venta_id = db.Column(db.Integer, db.ForeignKey('venta.id'))
    producto_id = db.Column(db.Integer, db.ForeignKey('producto.id'))
    cantidad = db.Column(db.Integer, nullable=False)
    precio_usd_momento = db.Column(db.Float) # Por si cambian los precios del menú después

# 8. MOVIMIENTOS DE INVENTARIO (Auditoría)
class MovimientoInventario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumo.id'))
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    tipo = db.Column(db.String(10)) # "ENTRADA" (compras) o "SALIDA" (ventas/daños)
    cantidad = db.Column(db.Float, nullable=False)
    motivo = db.Column(db.String(100)) # "Venta #45" o "Compra a proveedor"

# 9. USUARIOS (La Seguridad)
class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    rol = db.Column(db.String(20), nullable=False) 
    # NUEVO: PREGUNTAS DE SEGURIDAD
    pregunta_1 = db.Column(db.String(150), default="¿Cuál es tu color favorito?")
    respuesta_1 = db.Column(db.String(150), default="ninguno")
    pregunta_2 = db.Column(db.String(150), default="¿Nombre de tu primera mascota?")
    respuesta_2 = db.Column(db.String(150), default="ninguno")

# 10. GASTOS OPERATIVOS Y COMPRAS
class Gasto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    descripcion = db.Column(db.String(200), nullable=False)
    monto_usd = db.Column(db.Float, nullable=False)