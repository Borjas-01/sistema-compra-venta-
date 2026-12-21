# Nuñez Burguer — Sistema de Compra y Venta

Sistema web de punto de venta (POS), gestión de menú, combos, recetas, inventario de insumos, reportes y auditoría desarrollado con **Flask** y **SQLite**.

## Características principales

- **Autenticación y roles**: inicio de sesión (`admin` y `cajero`), gestión de usuarios y recuperación de contraseña mediante preguntas de seguridad.
- **Caja (POS)**: registro de ventas en USD y Bs. con consulta de tasa BCV, notas de cocina y múltiples métodos de pago.
- **Menú, recetas y combos**: administración de categorías, productos, recetas vinculadas a insumos y combos.
- **Inventario y auditoría**: control de insumos, stock mínimo y registro de movimientos (`ENTRADA` / `SALIDA`).
- **Reportes y gastos**: métricas de ventas, gastos operativos y respaldos de la base de datos SQLite.

## Instalación y ejecución local

1. Crear y activar un entorno virtual:
   ```powershell
   python -m venv env
   .\env\Scripts\Activate.ps1
   ```
2. Instalar las dependencias:
   ```powershell
   pip install -r requirements.txt
   ```
3. Ejecutar la aplicación:
   ```powershell
   python app.py
   ```

La base de datos SQLite se crea automáticamente en `instance/sistema_comida.db` si no existe (la carpeta `instance/` y los archivos `*.db` están excluidos en `.gitignore`).

## Credenciales iniciales (solo base de datos nueva)

Al iniciar con una base de datos vacía, la aplicación crea dos usuarios por defecto:

- Administrador: `jefe` / `1234`
- Cajero: `caja1` / `1234`

> **Nota de seguridad**: antes de usar en producción, cambia las contraseñas por defecto y define una `secret_key` segura mediante variables de entorno en `app.py`.
