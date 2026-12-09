# Vaciar los datos de prueba y cargar el ganado real

Para empezar a usar el sistema con datos reales: se borra todo lo capturado en pruebas, se conservan los usuarios y los
catálogos fijos, y se vuelve a cargar el ganado del Excel del rancho.

| Se conserva | Se borra |
| --- | --- |
| Usuarios y sus roles | Animales, pesajes y asistencia |
| Especies, razas y situaciones de manejo | Sanidad, medicamentos, visitas y veterinarios |
| Tipos de insumo, tipos de producto y tipos de cliente | Partos, ordeñas y leche comprada |
| Productos (quesos, cabrito, becerro) con sus precios | Tandas, compras de asadero y mermas |
| | Matanzas, clientes, proveedores, ventas, pagos, facturas y pedidos de la página |
| | La bitácora |

## Pasos en el servidor

1. Copia el SQL del ganado a `datos-privados/ganado-real.sql` (se genera con `scripts/importar_ganado.py`, ver
   [carga-ganado-real.md](carga-ganado-real.md)). Desde la laptop: `scp ganado-real.sql servidor-casa:~/rancho-san-carlos/datos-privados/`.
2. En `~/rancho-san-carlos`:

   ```bash
   ./scripts/vaciar-datos.sh --con-ganado
   ```

   Muestra cuántas filas hay, pide escribir `VACIAR`, saca un respaldo lógico, vacía y carga el ganado. Al final muestra
   cuántas filas quedaron. Sin `--con-ganado` solo vacía.

Si algo no queda bien: `./scripts/restaurar.sh logico <archivo del respaldo que imprimió>`.

Después de vaciar, el queso, los clientes, proveedores, veterinarios y medicamentos se capturan a mano desde el panel.
