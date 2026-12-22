# Cambia tus primeras líneas para que queden así:
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, Categoria, Insumo, Producto, Receta, Venta, VentaDetalle, MovimientoInventario, Usuario, Gasto, ComboDetalle
import requests
from bs4 import BeautifulSoup
import os
import json
from sqlalchemy import text # <- AGREGA ESTO
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# --- CONFIGURACIÓN DE LA BASE DE DATOS ---
# Lee DATABASE_URL desde el entorno/.env (Supabase PostgreSQL).
# Si no está definida, usa SQLite local como respaldo.
database_url = os.getenv('DATABASE_URL', '').strip()
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)

if database_url:
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url
    if not database_url.startswith('sqlite'):
        app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
            'pool_pre_ping': True,
            'pool_recycle': 300,
        }
else:
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sistema_comida.db'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'clave_super_secreta_tesis_xd' # Esto permite enviar mensajes de error a la pantalla

# Inicializamos la base de datos con nuestra app
db.init_app(app)

# ¡EL TRUCO MÁGICO! 
if not os.environ.get('VERCEL'):

    with app.app_context():
        db.create_all()
        
        # 1. TRUCO PARA ACTUALIZAR USUARIOS (Preguntas de seguridad)
        try:
            db.session.execute(text("ALTER TABLE usuario ADD COLUMN pregunta_1 VARCHAR(150) DEFAULT '¿Color favorito?'"))
            db.session.execute(text("ALTER TABLE usuario ADD COLUMN respuesta_1 VARCHAR(150) DEFAULT 'ninguno'"))
            db.session.execute(text("ALTER TABLE usuario ADD COLUMN pregunta_2 VARCHAR(150) DEFAULT '¿Nombre de tu mascota?'"))
            db.session.execute(text("ALTER TABLE usuario ADD COLUMN respuesta_2 VARCHAR(150) DEFAULT 'ninguno'"))
            db.session.commit()
        except Exception as e:
            db.session.rollback() 

        # 2. TRUCO PARA ACTUALIZAR VENTAS (Notas de cocina) - ¡AHORA SÍ INDEPENDIENTE!
        try:
            db.session.execute(text("ALTER TABLE venta ADD COLUMN notas VARCHAR(255) DEFAULT ''"))
            db.session.commit()
            print("¡Columna 'notas' agregada a la base de datos con éxito!")
        except Exception as e:
            db.session.rollback()

        # Creación de usuarios por defecto (jefe y caja1)
        if not Usuario.query.first():
            admin = Usuario(username="jefe", password_hash=generate_password_hash("1234"), rol="admin")
            cajero = Usuario(username="caja1", password_hash=generate_password_hash("1234"), rol="cajero")
            db.session.add(admin)
            db.session.add(cajero)
            db.session.commit()

# --- LOS VIGILANTES DE SEGURIDAD ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session: # Si no hay sesión iniciada, pa' fuera
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session or session.get('user_rol') != 'admin':
            flash("¡Epa! No tienes permiso para entrar ahí. Solo el jefe.", "danger")
            return redirect(url_for('bienvenida')) # Lo mandamos pa' la caja
        return f(*args, **kwargs)
    return decorated_function

# --- FUNCIÓN DEL DÓLAR (La que ya tenías) ---
def obtener_dolar_bcv():
    url = "https://www.bcv.org.ve/"
    try:
        response = requests.get(url, verify=False)
        soup = BeautifulSoup(response.content, 'html.parser')
        fila_dolar = soup.find(id="dolar")
        texto_sucio = fila_dolar.get_text().strip()
        solo_numero = texto_sucio.split()[-1].replace(',', '.')
        return float(solo_numero)
    except Exception as e:
        return f"Error al procesar: {e}"
    
    

# --- RUTAS DE LOGIN ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = request.form['username']
        password = request.form['password']
        
        usuario_db = Usuario.query.filter_by(username=user).first()
        
        # Comparamos la contraseña encriptada (Esto es 20 en la tesis, xd)
        if usuario_db and check_password_hash(usuario_db.password_hash, password):
            session['user_id'] = usuario_db.id
            session['username'] = usuario_db.username
            session['user_rol'] = usuario_db.rol
            return redirect(url_for('bienvenida'))
        else:
            flash("Usuario o contraseña incorrectos.", "danger")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear() # Borramos la sesión
    return redirect(url_for('login'))

# --- RUTA: RECUPERAR CONTRASEÑA ---
@app.route('/recuperar', methods=['GET', 'POST'])
def recuperar_password():
    if request.method == 'POST':
        paso = request.form.get('paso')
        username = request.form.get('username')
        
        # Buscamos si el usuario existe
        usuario = Usuario.query.filter_by(username=username).first()

        if not usuario:
            flash("Ese nombre de usuario no existe en el sistema.", "danger")
            return redirect(url_for('recuperar_password'))

        if paso == '1':
            # PASO 1 EXITOSO: El usuario existe, le mandamos sus preguntas a la pantalla
            return render_template('recuperar.html', usuario=usuario, paso=2)
        
        elif paso == '2':
            # PASO 2: Validamos las respuestas
            # Ponemos todo en minúscula y quitamos espacios a los lados para evitar errores tontos
            resp1 = request.form.get('respuesta_1').lower().strip()
            resp2 = request.form.get('respuesta_2').lower().strip()
            nueva_clave = request.form.get('nueva_password')

            # Comparamos con la base de datos
            if resp1 == usuario.respuesta_1 and resp2 == usuario.respuesta_2:
                usuario.password_hash = generate_password_hash(nueva_clave)
                db.session.commit()
                flash("¡Contraseña recuperada con éxito! Ya puedes iniciar sesión con tu nueva clave. 🎉", "success")
                return redirect(url_for('login'))
            else:
                flash("Las respuestas no coinciden. Intenta de nuevo.", "danger")
                # Lo devolvemos al paso 2 para que vuelva a intentar responder
                return render_template('recuperar.html', usuario=usuario, paso=2)

    # Si es GET, mostramos el Paso 1 (pedir usuario)
    return render_template('recuperar.html', paso=1)

# --- PÁGINA DE BIENVENIDA ---
@app.route('/')
@login_required
def home():
    return redirect(url_for('bienvenida'))


@app.route('/bienvenida')
@login_required
def bienvenida():
    return render_template(
        'bienvenida.html',
        username=session.get('username'),
        rol=session.get('user_rol')
    )
# --- NUEVA RUTA: GESTIÓN DE INSUMOS ---
@app.route('/insumos', methods=['GET', 'POST'])
@admin_required
def gestionar_insumos():
    if request.method == 'POST':
        # 1. Agarramos lo que el usuario escribió en el formulario web
        nombre = request.form['nombre']
        unidad = request.form['unidad']
        stock = float(request.form['stock'])
        stock_minimo = float(request.form['stock_minimo'])

        # 2. Preparamos el objeto para la base de datos
        nuevo_insumo = Insumo(
            nombre=nombre, 
            unidad_medida=unidad, 
            stock_actual=stock, 
            stock_minimo=stock_minimo
        )

        # 3. Lo guardamos (Insert)
        db.session.add(nuevo_insumo)
        db.session.commit() # Confirmamos los cambios

        # 4. Recargamos la página para ver el nuevo insumo
        return redirect(url_for('gestionar_insumos'))

    # Si entramos normal a la página (GET), leemos la BD y la mostramos
    lista_insumos = Insumo.query.all()
    return render_template('insumos.html', insumos=lista_insumos)

# --- FIN NUEVA RUTA ---

# --- NUEVA RUTA: GESTIÓN DE MENÚ Y CATEGORÍAS ---
@app.route('/menu', methods=['GET', 'POST'])
@admin_required
def gestionar_menu():
    if request.method == 'POST':
        tipo_form = request.form.get('tipo_form') # Vemos qué formulario se mandó
        
        # Si mandaron el formulario de Categoría
        if tipo_form == 'categoria':
            nombre_cat = request.form['nombre_categoria']
            nueva_categoria = Categoria(nombre=nombre_cat)
            db.session.add(nueva_categoria)
            db.session.commit()
            
        # Si mandaron el formulario de Producto
        elif tipo_form == 'producto':
            cat_id = request.form['categoria_id']
            nombre_prod = request.form['nombre_producto']
            precio = float(request.form['precio_usd'])
            # Leemos si marcaron la casilla (si no la marcan, get devuelve None)
           
            es_combo_marcado = bool(request.form.get('es_combo'))
            if str(cat_id) == '3':
                es_combo_marcado = True


            
            nuevo_producto = Producto(
                categoria_id=cat_id, 
                nombre=nombre_prod, 
                precio_usd=precio,
                es_combo=es_combo_marcado # Guardamos en la base de datos si es combo o no
            )
            db.session.add(nuevo_producto)
            db.session.commit()

            #¿ Si mandaron el formulario de Categoría
        if tipo_form == 'categoria':
            nombre_cat = request.form['nombre_categoria']
            nueva_categoria = Categoria(nombre=nombre_cat)
            db.session.add(nueva_categoria)
            db.session.commit()
            flash(f"Categoría '{nombre_cat}' creada con éxito.", "success") # <- NUEVO
            
        # Si mandaron el formulario de Producto
        elif tipo_form == 'producto':
            # ... tu código de crear producto ...
            db.session.add(nuevo_producto)
            db.session.commit()
            flash(f"Producto '{nombre_prod}' añadido al menú exitosamente.", "success") # <- NUEVO
            
        return redirect(url_for('gestionar_menu'))

    # Si es GET, consultamos la base de datos para llenar la página
    lista_categorias = Categoria.query.all()
    lista_productos = Producto.query.all()
    
    return render_template('menu.html', categorias=lista_categorias, productos=lista_productos)

# --- RUTA PRO: ASIGNACIÓN MASIVA DE RECETAS ---
@app.route('/receta/<int:producto_id>', methods=['GET', 'POST'])
@admin_required
def gestionar_receta(producto_id):
    producto = Producto.query.get(producto_id)
    
    if request.method == 'POST':
        # 1. Borramos la receta vieja para que no se dupliquen las cosas
        Receta.query.filter_by(producto_id=producto.id).delete()
        
        # 2. Recorremos TODOS los cuadritos que la jefa llenó en la pantalla
        for key, value in request.form.items():
            if key.startswith('insumo_') and value.strip(): # Si el cuadrito tiene un número
                try:
                    cantidad = float(value)
                    if cantidad > 0: # Si puso más de cero
                        insumo_id = int(key.split('_')[1]) # Sacamos el ID del nombre del input
                        
                        nueva_receta = Receta(
                            producto_id=producto.id, 
                            insumo_id=insumo_id, 
                            cantidad_necesaria=cantidad
                        )
                        db.session.add(nueva_receta)
                except ValueError:
                    pass # Si puso una letra rara por error, el sistema la ignora pa' que no explote

        # 3. Guardamos todo de un solo golpe
        db.session.commit()
        flash("🍔 ¡Receta actualizada masivamente con éxito!", "success")
        return redirect(url_for('gestionar_receta', producto_id=producto.id))

    # --- SI ES GET (Para mostrar la pantalla) ---
    lista_insumos = Insumo.query.all()
    receta_actual = Receta.query.filter_by(producto_id=producto.id).all()
    
    # Truco de Ingeniero: Creamos un diccionario para que la página sepa qué cuadritos ya estaban llenos
    cantidades_actuales = {r.insumo_id: r.cantidad_necesaria for r in receta_actual}
    
    return render_template('receta.html', producto=producto, insumos=lista_insumos, cantidades_actuales=cantidades_actuales)

# --- RUTA PRO: ARMAR COMBOS MASIVAMENTE ---
@app.route('/armar_combo/<int:combo_id>', methods=['GET', 'POST'])
@admin_required
def armar_combo(combo_id):
    combo = Producto.query.get(combo_id)
    
    if request.method == 'POST':
        # 1. Borramos el combo viejo si lo están editando
        ComboDetalle.query.filter_by(combo_id=combo.id).delete()
        
        # 2. Recorremos todos los cuadritos
        for key, value in request.form.items():
            if key.startswith('prod_') and value.strip(): 
                try:
                    cantidad = int(value) # Aquí son cantidades enteras (Ej: 2 hamburguesas)
                    if cantidad > 0: 
                        producto_incluido_id = int(key.split('_')[1])
                        
                        nuevo_detalle = ComboDetalle(
                            combo_id=combo.id, 
                            producto_incluido_id=producto_incluido_id, 
                            cantidad=cantidad
                        )
                        db.session.add(nuevo_detalle)
                except ValueError:
                    pass

        db.session.commit()
        flash(f"🍔🍟🥤 ¡El {combo.nombre} ha sido armado con éxito!", "success")
        return redirect(url_for('armar_combo', combo_id=combo.id))

    # GET: Buscamos solo los productos normales (que NO son combos) para meterlos al combo
    productos_normales = Producto.query.filter_by(es_combo=False).all()
    combo_actual = ComboDetalle.query.filter_by(combo_id=combo.id).all()
    
    # Diccionario para pre-llenar los cuadritos
    cantidades_actuales = {c.producto_incluido_id: c.cantidad for c in combo_actual}
    
    return render_template('combo.html', combo=combo, productos_normales=productos_normales, cantidades_actuales=cantidades_actuales)

# --- LA CAJA REGISTRADORA (VERSIÓN TÁCTIL McDONALDS + JSON) ---
@app.route('/pos', methods=['GET', 'POST'])
@login_required
def punto_de_venta():
    tasa_actual = obtener_dolar_bcv()
    if type(tasa_actual) != float: tasa_actual = 36.50 

    if request.method == 'POST':
        tasa_actual = float(request.form.get('tasa_manual_form', tasa_actual))
        
        # 1. LEEMOS EL CARRITO EN FORMATO JSON (La magia moderna)
        pedido_json = request.form.get('pedido_json', '[]')
        elementos_pedido = json.loads(pedido_json) # Lo convierte en una lista de Python
        
        if not elementos_pedido:
            flash("La comanda estaba vacía.", "warning")
            return redirect(url_for('punto_de_venta'))

        total_usd = 0
        insumos_necesarios = {}

        # 2. PROCESAMOS CADA LÍNEA DEL PEDIDO (Con sus exclusiones)
        
        for item in elementos_pedido:
            prod = Producto.query.get(item['id'])

            # Comprobamos que el producto exista
            if prod is None:
                flash("Uno de los productos del pedido no existe.", "danger")
                return redirect(url_for('punto_de_venta'))

            cant = item['cantidad']
            exclusiones_ids = item.get('exclusiones', [])

            total_usd += (prod.precio_usd * cant)


            # Calculamos ingredientes respetando las exclusiones de ESTA línea
           
            if prod.es_combo:
                detalles_combo = ComboDetalle.query.filter_by(combo_id=prod.id).all()

                if not detalles_combo:
                    flash(f"El combo {prod.nombre} no tiene productos asociados.", "warning")
                    return redirect(url_for('punto_de_venta'))

                for dc in detalles_combo:
                    prod_interno = Producto.query.get(dc.producto_incluido_id)

                    # Comprobamos que exista el producto incluido
                    if prod_interno is None:
                        print("================================")
                        print("ERROR AL FACTURAR COMBO")
                        print(f"Combo: {prod.nombre} (ID: {prod.id})")
                        print(f"Detalle del combo: {dc.id}")
                        print(f"Producto incluido ID: {dc.producto_incluido_id}")
                        print("================================")

                        flash(
                            f"No se puede facturar el combo {prod.nombre}: "
                            "uno de sus productos no existe. "
                            "Contacta al administrador.",
                            "danger"
                        )
                        return redirect(url_for('punto_de_venta'))

                    recetas = Receta.query.filter_by(
                        producto_id=prod_interno.id
                    ).all()

                    for r in recetas:
                        if r.insumo_id not in exclusiones_ids:
                            cant_total_insumo = (
                                r.cantidad_necesaria * dc.cantidad * cant
                            )
                            insumos_necesarios[r.insumo_id] = (
                                insumos_necesarios.get(r.insumo_id, 0)
                                + cant_total_insumo
                            )

            else:
                recetas = Receta.query.filter_by(producto_id=prod.id).all()
                for r in recetas:
                    if r.insumo_id not in exclusiones_ids: # Si NO está excluido, lo sumamos
                        cant_total_insumo = r.cantidad_necesaria * cant
                        insumos_necesarios[r.insumo_id] = insumos_necesarios.get(r.insumo_id, 0) + cant_total_insumo

        # 3. FRENO DE EMERGENCIA
        hay_error = False
        mensaje_error = ""
        for id_insumo, cantidad_pedida in insumos_necesarios.items():
                insumo = Insumo.query.get(id_insumo)
                if insumo: 
                    # Si el insumo existe, verificamos que haya suficiente stock
                    if insumo.stock_actual < cantidad_pedida:
                        hay_error = True
                        mensaje_error += f"Faltan {cantidad_pedida - insumo.stock_actual} de '{insumo.nombre}'. "
                else:
                    # SI EL INSUMO ES UN FANTASMA (Fue borrado pero sigue en la receta)
                    hay_error = True
                    mensaje_error += "🛑 Error grave: Un ingrediente de este producto fue eliminado del sistema. Por favor, ve al menú y actualiza la receta. "

        if hay_error:
            flash(mensaje_error, 'danger')
            return redirect(url_for('punto_de_venta'))

        # 4. GUARDAR VENTA Y PAGOS
        total_bs = total_usd * tasa_actual
        metodo = request.form.get('metodo_pago_resumen')
        fecha_venta = datetime.now()
        fecha_atrasada_str = request.form.get('fecha_atrasada')
        if fecha_atrasada_str:
                pass_admin = request.form.get('admin_password_atrasada')
                admin_user = Usuario.query.get(session['user_id'])
                
                # Verificamos la contraseña
                if not check_password_hash(admin_user.password_hash, pass_admin):
                    flash("🛑 Contraseña incorrecta. Venta atrasada cancelada por seguridad.", "danger")
                    return redirect(url_for('punto_de_venta'))
                
                try: 
                    fecha_venta = datetime.strptime(fecha_atrasada_str, '%Y-%m-%dT%H:%M')
                except ValueError: 
                    pass

        # Ya NO pasamos 'notas' porque las eliminaste a petición
        nueva_venta = Venta(fecha=fecha_venta, tasa_bcv_dia=tasa_actual, total_usd=total_usd, total_bs=total_bs, metodo_pago=metodo)
        db.session.add(nueva_venta)
        db.session.commit()

        # 5. DESCONTAMOS INVENTARIO DE VERDAD
        for id_insumo, cant_final in insumos_necesarios.items():
            if cant_final > 0:
                insumo = Insumo.query.get(id_insumo)
                insumo.stock_actual -= cant_final
                movimiento = MovimientoInventario(insumo_id=insumo.id, fecha=fecha_venta, tipo="SALIDA", cantidad=cant_final, motivo=f"Venta #{nueva_venta.id}")
                db.session.add(movimiento)

        db.session.commit()
        if fecha_atrasada_str: flash("¡Venta ATRASADA procesada! ✅", 'success')
        else: flash("¡Venta procesada con éxito! ✅", 'success')

        return redirect(url_for('punto_de_venta'))

    # Si es GET (Final de la ruta /pos)
    productos_activos = Producto.query.filter_by(activo=True).all()
    lista_insumos = Insumo.query.all()
    
    mapa_recetas = {}
    for r in Receta.query.all():
        if r.producto_id not in mapa_recetas: mapa_recetas[r.producto_id] = []
        mapa_recetas[r.producto_id].append(r.insumo_id)


    info_combos = {}

    for c in ComboDetalle.query.all():

        if c.combo_id not in info_combos:
            info_combos[c.combo_id] = []

        prod_interno = Producto.query.get(c.producto_incluido_id)

        if prod_interno is None:
            print("==============================")
            print("ERROR EN LOS COMBOS")
            print(f"ID del detalle: {c.id}")
            print(f"ID del combo: {c.combo_id}")
            print(f"ID del producto incluido: {c.producto_incluido_id}")
            print("==============================")
            continue

        info_combos[c.combo_id].append(
            f"{c.cantidad}x {prod_interno.nombre}"
        )

    # CALCULAMOS ALERTAS DE STOCK CRÍTICO
    insumos_criticos = [
        i for i in lista_insumos
        if i.stock_actual <= i.stock_minimo
    ]

    return render_template(
        'pos.html',
        productos=productos_activos,
        tasa=tasa_actual,
        insumos=lista_insumos,
        mapa_recetas=mapa_recetas,
        info_combos=info_combos,
        insumos_criticos=insumos_criticos
    )

    
    # --- NUEVO: CALCULAMOS ALERTAS DE STOCK CRÍTICO ---
    insumos_criticos = [i for i in lista_insumos if i.stock_actual <= i.stock_minimo]

    # Añadimos 'insumos_criticos' al render_template
    return render_template(
        'pos.html', 
        productos=productos_activos, 
        tasa=tasa_actual, 
        insumos=lista_insumos, 
        mapa_recetas=mapa_recetas, 
        info_combos=info_combos,
        insumos_criticos=insumos_criticos # <- ESTO ES NUEVO
    )

# --- RUTA: REPORTES Y CUADRE DE CAJA (NIVEL DIOS) ---
@app.route('/reportes', methods=['GET'])
@admin_required
def reportes_ventas():
    hoy_inicio = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    mes_actual = datetime.now().month
    año_actual = datetime.now().year

    # --- 1. CALCULOS RÁPIDOS (Tarjetas de arriba) ---
    todas_las_ventas = Venta.query.order_by(Venta.fecha.desc()).all()
    
    ventas_hoy = [v for v in todas_las_ventas if v.fecha >= hoy_inicio]
    total_usd_hoy = sum(v.total_usd for v in ventas_hoy)
    total_bs_hoy = sum(v.total_bs for v in ventas_hoy)
    cant_hoy = len(ventas_hoy)

    ventas_mes = [v for v in todas_las_ventas if v.fecha.month == mes_actual and v.fecha.year == año_actual]
    total_usd_mes = sum(v.total_usd for v in ventas_mes)

    todos_los_gastos = Gasto.query.all()
    gastos_mes = [g for g in todos_los_gastos if g.fecha.month == mes_actual and g.fecha.year == año_actual]
    total_gastos_mes = sum(g.monto_usd for g in gastos_mes)
    
    ganancia_neta_mes = total_usd_mes - total_gastos_mes
    total_usd_historico = sum(v.total_usd for v in todas_las_ventas)

    # --- 2. HERRAMIENTA DE COMPARACIÓN DE DÍAS ---
    dia1_str = request.args.get('dia1')
    dia2_str = request.args.get('dia2')
    comparacion = None
    
    if dia1_str and dia2_str:
        # Sumamos la plata del Día 1
        ventas_d1 = [v for v in todas_las_ventas if v.fecha.strftime('%Y-%m-%d') == dia1_str]
        total_d1 = sum(v.total_usd for v in ventas_d1)
        # Sumamos la plata del Día 2
        ventas_d2 = [v for v in todas_las_ventas if v.fecha.strftime('%Y-%m-%d') == dia2_str]
        total_d2 = sum(v.total_usd for v in ventas_d2)
        
        diferencia = abs(total_d1 - total_d2)
        ganador = dia1_str if total_d1 > total_d2 else dia2_str if total_d2 > total_d1 else 'Empate'
        
        comparacion = {
            'dia1': dia1_str, 'total_d1': total_d1, 'cant_d1': len(ventas_d1),
            'dia2': dia2_str, 'total_d2': total_d2, 'cant_d2': len(ventas_d2),
            'diferencia': diferencia, 'ganador': ganador
        }

    # --- 3. AGRUPACIÓN DOBLE (Por Meses y luego por Días) ---
    meses_nombres = {1:'Enero', 2:'Febrero', 3:'Marzo', 4:'Abril', 5:'Mayo', 6:'Junio', 7:'Julio', 8:'Agosto', 9:'Septiembre', 10:'Octubre', 11:'Noviembre', 12:'Diciembre'}
    
    historial_agrupado = {}
    
    for v in todas_las_ventas:
        mes_año_key = f"{meses_nombres[v.fecha.month]} {v.fecha.year}"
        dia_key = v.fecha.strftime('%Y-%m-%d')
        
        # Si el mes no existe en el diccionario, lo creamos
        if mes_año_key not in historial_agrupado:
            historial_agrupado[mes_año_key] = {'total_usd': 0, 'dias': {}}
            
        # Si el día no existe dentro de ese mes, lo creamos
        if dia_key not in historial_agrupado[mes_año_key]['dias']:
            historial_agrupado[mes_año_key]['dias'][dia_key] = {'ventas': [], 'total_usd': 0, 'total_bs': 0}
            
        # Metemos la venta en su día correspondiente
        historial_agrupado[mes_año_key]['dias'][dia_key]['ventas'].append(v)
        historial_agrupado[mes_año_key]['dias'][dia_key]['total_usd'] += v.total_usd
        historial_agrupado[mes_año_key]['dias'][dia_key]['total_bs'] += v.total_bs
        # Sumamos al total del mes
        historial_agrupado[mes_año_key]['total_usd'] += v.total_usd

    return render_template(
        'reportes.html', 
        total_usd_hoy=total_usd_hoy, total_bs_hoy=total_bs_hoy, cant_hoy=cant_hoy,
        total_usd_mes=total_usd_mes, total_usd_historico=total_usd_historico,
        total_gastos_mes=total_gastos_mes, ganancia_neta_mes=ganancia_neta_mes,
        historial_agrupado=historial_agrupado,
        comparacion=comparacion
    )

# --- RUTA: AUDITORÍA Y ENTRADAS DE INVENTARIO (CON GASTOS) ---
@app.route('/auditoria/<int:insumo_id>', methods=['GET', 'POST'])
@admin_required
def auditoria_insumo(insumo_id):
    insumo = Insumo.query.get(insumo_id)

    # Si mandan el formulario para agregar mercancía (POST)
    if request.method == 'POST':
        cantidad_agregada = float(request.form['cantidad'])
        motivo_entrada = request.form['motivo']
        costo_compra = float(request.form.get('costo_compra', 0)) # Leemos el costo

        # 1. Le sumamos al stock actual
        insumo.stock_actual += cantidad_agregada

        # 2. Registramos el movimiento en la bitácora
        nuevo_movimiento = MovimientoInventario(
            insumo_id=insumo.id, tipo="ENTRADA", cantidad=cantidad_agregada, motivo=motivo_entrada
        )
        db.session.add(nuevo_movimiento)
        
        # 3. Si puso un costo, lo registramos como un GASTO
        if costo_compra > 0:
            nuevo_gasto = Gasto(
                descripcion=f"Compra de Insumo: {insumo.nombre} ({motivo_entrada})", 
                monto_usd=costo_compra
            )
            db.session.add(nuevo_gasto)

        db.session.commit()
        flash(f"¡Se agregaron {cantidad_agregada} {insumo.unidad_medida} a {insumo.nombre} y se registró el gasto!", "success")
        return redirect(url_for('auditoria_insumo', insumo_id=insumo.id))

    # --- LA PARTE QUE FALTABA (GET) ---
    # Si entramos normal a ver la página, buscamos el historial y devolvemos el HTML
    lista_movimientos = MovimientoInventario.query.filter_by(insumo_id=insumo_id).order_by(MovimientoInventario.fecha.desc()).all()
    
    return render_template('auditoria.html', insumo=insumo, movimientos=lista_movimientos)

# --- RUTA: REGISTRAR MERMAS (INSUMOS DAÑADOS) ---
@app.route('/auditoria/merma/<int:insumo_id>', methods=['POST'])
@admin_required
def registrar_merma(insumo_id):
    insumo = Insumo.query.get(insumo_id)
    cantidad_merma = float(request.form['cantidad_merma'])
    motivo = request.form['motivo_merma']

    if cantidad_merma > insumo.stock_actual:
        flash(f"Error: No puedes reportar {cantidad_merma} dañados porque solo hay {insumo.stock_actual} en stock.", "danger")
    else:
        # 1. Restamos del stock real
        insumo.stock_actual -= cantidad_merma

        # 2. Registramos la SALIDA en la auditoría con etiqueta de MERMA
        nuevo_movimiento = MovimientoInventario(
            insumo_id=insumo.id, 
            tipo="SALIDA", 
            cantidad=cantidad_merma, 
            motivo=f"MERMA/DAÑO: {motivo}"
        )
        db.session.add(nuevo_movimiento)
        
        # 3. Opcional pero Pro: Registrarlo como un gasto operativo (Pérdida de dinero)
        # Aquí asumimos que la dueña asume el costo de lo perdido. Si no quieres que sume a gastos, borra este bloque.
        # nuevo_gasto = Gasto(descripcion=f"Pérdida de Insumo: {insumo.nombre} ({motivo})", monto_usd=0) # Habría que ponerle precio al insumo para que sea exacto. Mejor lo dejamos solo en inventario.
        
        db.session.commit()
        flash(f"🚨 Se descontaron {cantidad_merma} {insumo.unidad_medida} de {insumo.nombre} por pérdida.", "warning")

    return redirect(url_for('auditoria_insumo', insumo_id=insumo.id))

# ==========================================
# RUTAS PARA ELIMINAR (LA BASURA)
# ==========================================

@app.route('/eliminar_categoria/<int:id>')
@admin_required
def eliminar_categoria(id):
    categoria = Categoria.query.get(id)
    try:
        # Borra todos los productos de esta categoría y sus recetas
        productos = Producto.query.filter_by(categoria_id=id).all()
        for p in productos:
            Receta.query.filter_by(producto_id=p.id).delete()
            ComboDetalle.query.filter_by(combo_id=p.id).delete()
            ComboDetalle.query.filter_by(producto_incluido_id=p.id).delete()
            db.session.delete(p)
            
        db.session.delete(categoria)
        db.session.commit()
        flash(f"Categoría '{categoria.nombre}' y todos sus productos eliminados.", "success")
    except Exception as e:
        db.session.rollback()
        flash("Error: Algunos productos ya tienen ventas registradas.", "danger")
    return redirect(url_for('gestionar_menu'))

@app.route('/eliminar_producto/<int:id>')
@admin_required
def eliminar_producto(id):
    producto = Producto.query.get(id)
    try:
        # Intentamos borrarlo. Si ya tiene ventas registradas, la BD va a chillar por seguridad.
        db.session.delete(producto)
        db.session.commit()
        flash("🗑️ Producto eliminado del menú.", "success")
    except Exception as e:
        db.session.rollback() # Cancelamos el borrado
        flash("🛑 No puedes borrar este producto porque ya tiene ventas o recetas registradas.", "danger")
    return redirect(url_for('gestionar_menu'))

@app.route('/eliminar_insumo/<int:id>')
@admin_required
def eliminar_insumo(id):
    insumo = Insumo.query.get(id)
    try:
        db.session.delete(insumo)
        db.session.commit()
        flash("🗑️ Insumo eliminado del inventario.", "success")
    except Exception as e:
        db.session.rollback()
        flash("🛑 Error: Este insumo ya está siendo usado en el menú. No se puede borrar.", "danger")
    return redirect(url_for('gestionar_insumos'))

# --- RUTA PARA EDITAR PRECIOS ---
@app.route('/editar_precio/<int:id>', methods=['POST'])
@admin_required
def editar_precio(id):
    prod = Producto.query.get(id)
    try:
        nuevo_precio = float(request.form['nuevo_precio'])
        prod.precio_usd = nuevo_precio
        db.session.commit()
        flash(f"Precio de {prod.nombre} actualizado a ${nuevo_precio}", "success")
    except ValueError:
        flash("Precio inválido.", "danger")
    return redirect(url_for('gestionar_menu'))

# --- RUTA: CIERRE DE CAJA MANUAL ---
@app.route('/cierre_caja')
@admin_required
def cierre_caja():
    # 1. Obtenemos la fecha de hoy a las 00:00:00
    hoy_inicio = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    # 2. Buscamos todas las ventas de hoy
    ventas_hoy = Venta.query.filter(Venta.fecha >= hoy_inicio).all()
    
    if not ventas_hoy:
        flash("🛑 No hay ventas registradas hoy para hacer el cierre.", "warning")
    else:
        total_usd = sum(v.total_usd for v in ventas_hoy)
        total_bs = sum(v.total_bs for v in ventas_hoy)
        cantidad = len(ventas_hoy)
        
        # 3. Mandamos el ticket virtual
        mensaje_cierre = f"🧾 CIERRE DE CAJA EXITOSO: Se procesaron {cantidad} ventas el día de hoy. TOTAL RECAUDADO: ${total_usd:.2f} | {total_bs:.2f} Bs."
        flash(mensaje_cierre, "success")
        
    # Lo mandamos a la página de reportes para que vea el acordeón guardado
    return redirect(url_for('reportes_ventas'))

# ==========================================
# GESTIÓN DE PERFILES Y USUARIOS
# ==========================================

@app.route('/perfil', methods=['GET', 'POST'])
@login_required
def perfil():
    usuario = Usuario.query.get(session['user_id'])
    
    if request.method == 'POST':
        # Actualizamos datos básicos
        usuario.username = request.form['username']
        usuario.pregunta_1 = request.form['pregunta_1']
        usuario.respuesta_1 = request.form['respuesta_1'].lower() # Guardamos la respuesta en minúscula por seguridad
        usuario.pregunta_2 = request.form['pregunta_2']
        usuario.respuesta_2 = request.form['respuesta_2'].lower()
        
        # Si escribió una clave nueva, la cambiamos. Si lo dejó en blanco, se queda la vieja.
        nueva_clave = request.form['password']
        if nueva_clave.strip():
            usuario.password_hash = generate_password_hash(nueva_clave)
            
        try:
            db.session.commit()
            session['username'] = usuario.username # Actualizamos el nombre arriba en la esquina
            flash("¡Perfil actualizado con éxito! 👤✅", "success")
        except:
            db.session.rollback()
            flash("Ese nombre de usuario ya está ocupado.", "danger")
            
        return redirect(url_for('perfil'))
        
    return render_template('perfil.html', usuario=usuario)


@app.route('/usuarios', methods=['GET', 'POST'])
@admin_required
def gestionar_usuarios():
    # Esta ruta es SOLO para que la Jefa cree o borre cajeros
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if Usuario.query.filter_by(username=username).first():
            flash("Ese nombre de usuario ya existe. Elige otro.", "danger")
        else:
            nuevo_cajero = Usuario(username=username, password_hash=generate_password_hash(password), rol='cajero')
            db.session.add(nuevo_cajero)
            db.session.commit()
            flash(f"¡Cajero '{username}' creado con éxito! ✅", "success")
        return redirect(url_for('gestionar_usuarios'))
        
    cajeros = Usuario.query.filter_by(rol='cajero').all()
    return render_template('usuarios.html', cajeros=cajeros)

@app.route('/eliminar_usuario/<int:id>')
@admin_required
def eliminar_usuario(id):
    user = Usuario.query.get(id)
    if user and user.rol != 'admin': # Seguridad: ¡La jefa no se puede borrar a sí misma!
        db.session.delete(user)
        db.session.commit()
        flash("Cajero eliminado del sistema. 🗑️", "success")
    return redirect(url_for('gestionar_usuarios'))

# ==========================================
# SISTEMA DE RESPALDO (BACKUPS)
# ==========================================

@app.route('/backup/descargar')
@admin_required
def descargar_backup():
    # Buscamos dónde está el archivo físico de la base de datos
    ruta_db = os.path.join(app.instance_path, 'sistema_comida.db')
    
    # Le ponemos la fecha al nombre del archivo para que la jefa sepa de cuándo es
    fecha_hoy = datetime.now().strftime('%Y-%m-%d_%H-%M')
    nombre_archivo = f"Respaldo_Nunez_{fecha_hoy}.db"
    
    try:
        # Se lo mandamos como descarga directa al navegador
        return send_file(ruta_db, as_attachment=True, download_name=nombre_archivo)
    except Exception as e:
        flash("Error al generar el respaldo.", "danger")
        return redirect(url_for('perfil'))

@app.route('/backup/restaurar', methods=['POST'])
@admin_required
def restaurar_backup():
    if 'archivo_db' not in request.files:
        flash("No se seleccionó ningún archivo.", "danger")
        return redirect(url_for('perfil'))
        
    archivo = request.files['archivo_db']
    
    if archivo.filename == '':
        flash("Archivo no válido.", "danger")
        return redirect(url_for('perfil'))
        
    if archivo and archivo.filename.endswith('.db'):
        ruta_db = os.path.join(app.instance_path, 'sistema_comida.db')
        # ¡SOBREESCRIBIMOS LA BASE DE DATOS VIEJA CON LA NUEVA!
        archivo.save(ruta_db)
        flash("🚨 ¡SISTEMA RESTAURADO CON ÉXITO! Por seguridad, apaga y vuelve a prender el servidor (la ventana negra) para aplicar los cambios.", "success")
    else:
        flash("El archivo debe ser un .db (Base de datos SQLite)", "danger")
        
    return redirect(url_for('perfil'))

# --- RUTA PARA EDITAR CAJEROS ---
@app.route('/editar_usuario/<int:id>', methods=['POST'])
@admin_required
def editar_usuario(id):
    user = Usuario.query.get(id)
    nuevo_username = request.form['username']
    nueva_clave = request.form['password']
    
    existente = Usuario.query.filter_by(username=nuevo_username).first()
    if existente and existente.id != user.id:
        flash("Ese nombre de usuario ya está ocupado.", "danger")
    else:
        user.username = nuevo_username
        if nueva_clave.strip(): # Si escribió una clave nueva, la encriptamos y cambiamos
            user.password_hash = generate_password_hash(nueva_clave)
        db.session.commit()
        flash(f"Usuario '{user.username}' actualizado con éxito.", "success")
    return redirect(url_for('gestionar_usuarios'))

# --- RUTA DE SEGURIDAD PARA ENTRAR A AUDITORÍA/INVENTARIO ---
@app.route('/verificar_inventario/<int:insumo_id>', methods=['POST'])
@admin_required
def verificar_inventario(insumo_id):
    password = request.form['admin_password']
    admin_user = Usuario.query.get(session['user_id'])
    
    if check_password_hash(admin_user.password_hash, password):
        # Si la clave es correcta, lo dejamos pasar a la pantalla de Auditoría
        return redirect(url_for('auditoria_insumo', insumo_id=insumo_id))
    else:
        flash("🛑 Contraseña de administrador incorrecta. Acceso al inventario denegado.", "danger")
        return redirect(url_for('gestionar_insumos'))
with app.app_context():

    print("\n========== PRODUCTOS ==========")

    productos = Producto.query.all()

    for p in productos:
        print(
            f"ID: {p.id} | Nombre: {p.nombre} | Combo: {p.es_combo}"
        )

    print("\n========== DETALLES DE COMBOS ==========")

    detalles = ComboDetalle.query.all()

    for d in detalles:
        print(
            f"Detalle: {d.id} | "
            f"Combo: {d.combo_id} | "
            f"Producto incluido: {d.producto_incluido_id} | "
            f"Cantidad: {d.cantidad}"
        )

    print("================================")
if __name__ == '__main__':
    app.run(debug=True)
