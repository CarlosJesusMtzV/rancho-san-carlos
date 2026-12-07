using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;

namespace TecNM.Api.Modules.Audit;

/// <summary>Lee la bitácora (audit_log) con el nombre de quien hizo cada cambio y los campos en texto.</summary>
public sealed class AuditService([FromKeyedServices(TecNMDbContext.ReadOnlyKey)] TecNMDbContext db)
{
    private const int PageSize = 20;
    private static readonly HashSet<string> Noise = ["status", "created_at", "created_by", "updated_at", "updated_by", "deleted_by"];
    private static readonly TimeSpan RanchOffset = TimeSpan.FromHours(-6);

    /// <summary>Nombre en español de cada tabla para la pantalla.</summary>
    public static readonly IReadOnlyDictionary<string, string> Labels = new Dictionary<string, string>
    {
        ["users"] = "Usuarios", ["roles"] = "Roles", ["user_roles"] = "Roles de usuario",
        ["species"] = "Especies", ["breeds"] = "Razas", ["animal_lots"] = "Situaciones de manejo", ["animals"] = "Animales",
        ["weight_records"] = "Pesajes", ["supply_types"] = "Tipos de insumo", ["supplies"] = "Insumos", ["supply_movements"] = "Almacén de medicamentos",
        ["diets"] = "Dietas", ["feeding_records"] = "Alimentación", ["birth_events"] = "Partos",
        ["departments"] = "Departamentos", ["positions"] = "Puestos", ["employees"] = "Empleados", ["payroll_payments"] = "Nómina",
        ["attendance_records"] = "Asistencia", ["training_records"] = "Capacitación",
        ["veterinarians"] = "Veterinarios", ["vet_visits"] = "Visitas del veterinario", ["health_events"] = "Eventos de sanidad", ["treatments"] = "Tratamientos",
        ["slaughter_runs"] = "Jornadas de matanza", ["kid_slaughters"] = "Cabritos sacrificados",
        ["milk_lots"] = "Ordeñas", ["milk_records"] = "Cabras ordeñadas",
        ["product_types"] = "Tipos de producto", ["products"] = "Productos", ["cheese_batches"] = "Tandas de queso", ["cheese_batch_outputs"] = "Queso de las tandas",
        ["customer_types"] = "Tipos de cliente", ["customers"] = "Clientes", ["orders"] = "Pedidos y ventas", ["order_items"] = "Renglones de pedido",
        ["invoices"] = "Facturas", ["web_orders"] = "Pedidos de la página", ["web_order_items"] = "Renglones de pedidos de la página", ["payments"] = "Pagos",
        ["suppliers"] = "Proveedores", ["purchase_orders"] = "Órdenes de compra", ["purchase_order_items"] = "Renglones de compra",
        ["cheese_purchases"] = "Compras de asadero", ["milk_purchases"] = "Compras de leche", ["cheese_batch_milk"] = "Leche de las tandas",
        ["cheese_stock_adjustments"] = "Ajustes de existencia",
        ["cost_centers"] = "Centros de costo", ["bank_accounts"] = "Cuentas bancarias", ["transactions"] = "Movimientos", ["expenses"] = "Gastos",
    };

    public async Task<AuditPage> ListAsync(string? table, string? action, int? userId, long? recordId, DateOnly? from, DateOnly? to, int page,
        CancellationToken cancellationToken)
    {
        if (page < 1)
        {
            throw ApiException.BadRequest("La página empieza en 1.");
        }

        var query = db.AuditLog.AsNoTracking();
        if (!string.IsNullOrWhiteSpace(table))
        {
            if (!Labels.ContainsKey(table))
            {
                throw ApiException.BadRequest("Esa tabla no existe.");
            }

            query = query.Where(entry => entry.TableName == table);
        }

        if (!string.IsNullOrWhiteSpace(action))
        {
            if (action is not (AuditLogEntry.Insert or AuditLogEntry.Update or AuditLogEntry.Delete or AuditLogEntry.Restore))
            {
                throw ApiException.BadRequest("La acción es insert, update, delete o restore.");
            }

            query = query.Where(entry => entry.Action == action);
        }

        if (userId is int user)
        {
            query = user == 0 ? query.Where(entry => entry.UserId == null) : query.Where(entry => entry.UserId == user);
        }

        if (recordId is long record)
        {
            query = query.Where(entry => entry.RecordId == record);
        }

        // Los días son del rancho (UTC-6): se convierten a instantes UTC.
        if (from is { } start)
        {
            var since = new DateTimeOffset(start.ToDateTime(TimeOnly.MinValue), RanchOffset).UtcDateTime;
            query = query.Where(entry => entry.ChangedAt >= since);
        }

        if (to is { } end)
        {
            var until = new DateTimeOffset(end.AddDays(1).ToDateTime(TimeOnly.MinValue), RanchOffset).UtcDateTime;
            query = query.Where(entry => entry.ChangedAt < until);
        }

        var total = await query.CountAsync(cancellationToken);
        var rows = await query.OrderByDescending(entry => entry.Id).Skip((page - 1) * PageSize).Take(PageSize).ToListAsync(cancellationToken);
        var userIds = rows.Where(row => row.UserId is not null).Select(row => row.UserId!.Value).Distinct().ToList();
        var names = await db.Users.IgnoreQueryFilters().AsNoTracking().Where(item => userIds.Contains(item.Id))
            .ToDictionaryAsync(item => item.Id, item => item.FullName, cancellationToken);
        var items = rows.Select(row => new AuditItem(row.Id, row.ChangedAt, row.TableName, Labels.GetValueOrDefault(row.TableName, row.TableName), row.RecordId,
                row.Action, row.UserId, row.UserId is int id ? names.GetValueOrDefault(id, $"Usuario {id}") : "Página pública o sistema", Changes(row)))
            .ToList();
        return new AuditPage(total, page, PageSize, items, Labels.Select(pair => new AuditTable(pair.Key, pair.Value)).OrderBy(item => item.Label).ToList());
    }

    private static List<AuditChange> Changes(AuditLogEntry entry)
    {
        var before = Parse(entry.OldData);
        var after = Parse(entry.NewData);
        var fields = before.Keys.Union(after.Keys).Where(field => !Noise.Contains(field)).ToList();
        return fields
            .Select(field => new AuditChange(field, before.GetValueOrDefault(field), after.GetValueOrDefault(field)))
            // En altas y bajas se omiten los campos vacíos.
            .Where(change => entry.Action == AuditLogEntry.Update || entry.Action == AuditLogEntry.Restore || change.Before is not null || change.After is not null)
            .ToList();
    }

    private static Dictionary<string, string?> Parse(string? json)
    {
        if (string.IsNullOrEmpty(json))
        {
            return [];
        }

        using var document = JsonDocument.Parse(json);
        return document.RootElement.EnumerateObject().ToDictionary(
            property => property.Name,
            property => property.Value.ValueKind switch
            {
                JsonValueKind.Null => null,
                JsonValueKind.String => property.Value.GetString(),
                _ => property.Value.GetRawText(),
            });
    }
}
