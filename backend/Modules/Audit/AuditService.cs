using System.Text.Json;
using ClosedXML.Excel;
using Microsoft.EntityFrameworkCore;
using TecNM.Api.Core.Entities;
using TecNM.Api.Core.Errors;
using TecNM.Api.Data;
using TecNM.Api.Modules.Sales;

namespace TecNM.Api.Modules.Audit;

/// <summary>Lee la bitácora (audit_log) con el nombre de quien hizo cada cambio y los campos en texto.</summary>
public sealed class AuditService([FromKeyedServices(TecNMDbContext.ReadOnlyKey)] TecNMDbContext db)
{
    private const int PageSize = 20;
    private const int MaxExport = 10_000;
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

    public async Task<AuditPage> ListAsync(string? table, string? action, int? userId, long? recordId, DateOnly? from, DateOnly? to, bool logins, int page,
        CancellationToken cancellationToken)
    {
        if (page < 1)
        {
            throw ApiException.BadRequest("La página empieza en 1.");
        }

        var query = Filter(table, action, userId, recordId, from, to, logins);
        var total = await query.CountAsync(cancellationToken);
        var rows = await query.OrderByDescending(entry => entry.Id).Skip((page - 1) * PageSize).Take(PageSize).ToListAsync(cancellationToken);
        var items = await ToItemsAsync(rows, cancellationToken);
        return new AuditPage(total, page, PageSize, items, Labels.Select(pair => new AuditTable(pair.Key, pair.Value)).OrderBy(item => item.Label).ToList());
    }

    /// <summary>Los mismos cambios que la pantalla con esos filtros, en Excel (como máximo los <see cref="MaxExport"/> más recientes).</summary>
    public async Task<(byte[] File, string Name)> ExportAsync(string? table, string? action, int? userId, long? recordId, DateOnly? from, DateOnly? to,
        bool logins, CancellationToken cancellationToken)
    {
        var rows = await Filter(table, action, userId, recordId, from, to, logins).OrderByDescending(entry => entry.Id).Take(MaxExport)
            .ToListAsync(cancellationToken);
        var items = await ToItemsAsync(rows, cancellationToken);
        var actions = new Dictionary<string, string>
        {
            [AuditLogEntry.Insert] = "Alta", [AuditLogEntry.Update] = "Cambio", [AuditLogEntry.Delete] = "Baja", [AuditLogEntry.Restore] = "Recuperado",
        };

        using var book = new XLWorkbook();
        var sheet = book.Worksheets.Add("Bitácora");
        var period = (from, to) switch
        {
            ({ } start, { } end) => $" del {SalesExportService.Day(start)} al {SalesExportService.Day(end)}",
            ({ } start, null) => $" desde el {SalesExportService.Day(start)}",
            (null, { } end) => $" hasta el {SalesExportService.Day(end)}",
            _ => "",
        };
        SalesExportService.Title(sheet, $"Bitácora de cambios{period}", 7);
        SalesExportService.Header(sheet, 3, "Fecha y hora", "Usuario", "Acción", "Tabla", "Registro", "Qué", "Detalle");
        var row = 4;
        foreach (var item in items)
        {
            sheet.Cell(row, 1).Value = new DateTimeOffset(DateTime.SpecifyKind(item.ChangedAt, DateTimeKind.Utc)).ToOffset(RanchOffset).DateTime;
            sheet.Cell(row, 1).Style.DateFormat.Format = "dd/mm/yyyy hh:mm";
            sheet.Cell(row, 2).Value = item.UserName;
            sheet.Cell(row, 3).Value = item.Summary is null ? actions.GetValueOrDefault(item.Action, item.Action) : "Cuenta";
            sheet.Cell(row, 4).Value = item.TableLabel;
            if (item.RecordId is long record)
            {
                sheet.Cell(row, 5).Value = record;
            }

            sheet.Cell(row, 6).Value = item.Summary ?? item.Description ?? "";
            sheet.Cell(row, 7).Value = string.Join("\n", item.Changes.Select(change => item.Action switch
            {
                AuditLogEntry.Insert => $"{change.Label}: {change.After}",
                AuditLogEntry.Delete => $"{change.Label}: {change.Before}",
                _ => $"{change.Label}: {change.Before ?? "vacío"} → {change.After ?? "vacío"}",
            }));
            sheet.Cell(row, 7).Style.Alignment.WrapText = true;
            row++;
        }

        SalesExportService.Finish(sheet, 3, row - 1, [17, 20, 12, 24, 10, 36, 70]);
        if (rows.Count == MaxExport)
        {
            sheet.Cell(row + 1, 1).Value = $"Solo se incluyen los {MaxExport:N0} cambios más recientes; acota las fechas para ver el resto.";
        }

        using var stream = new MemoryStream();
        book.SaveAs(stream);
        return (stream.ToArray(), $"bitacora-{Core.RanchClock.Today:yyyy-MM-dd}.xlsx");
    }

    private IQueryable<AuditLogEntry> Filter(string? table, string? action, int? userId, long? recordId, DateOnly? from, DateOnly? to, bool logins)
    {
        var query = db.AuditLog.AsNoTracking();
        if (!logins)
        {
            // Cada inicio de sesión actualiza users.last_login_at: son movimientos de la cuenta, no cambios de datos.
            query = query.Where(entry => !(entry.TableName == "users" && entry.Action == AuditLogEntry.Update && entry.NewData != null
                && EF.Functions.JsonExists(entry.NewData, "last_login_at")));
        }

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

        return query;
    }

    private async Task<List<AuditItem>> ToItemsAsync(List<AuditLogEntry> rows, CancellationToken cancellationToken)
    {
        var users = rows.Where(row => row.UserId is not null).Select(row => row.UserId!.Value).Distinct().ToList();
        var names = await db.Users.IgnoreQueryFilters().AsNoTracking().Where(item => users.Contains(item.Id))
            .ToDictionaryAsync(item => item.Id, item => item.FullName, cancellationToken);

        var parsed = rows.Select(row => (Row: row, Before: Parse(row.OldData), After: Parse(row.NewData))).ToList();

        // Un cambio solo trae lo que cambió: para nombrar el registro se usa también su alta.
        var unnamed = parsed.Where(entry => entry.Row.Action != AuditLogEntry.Insert && entry.Row.RecordId is not null
                && TableKind(entry.Row.TableName) is null && !HasName(entry.Before) && !HasName(entry.After))
            .Select(entry => entry.Row).ToList();
        var unnamedIds = unnamed.Select(row => row.RecordId!.Value).Distinct().ToList();
        var unnamedTables = unnamed.Select(row => row.TableName).Distinct().ToList();
        var births = unnamed.Count == 0 ? [] : (await db.AuditLog.AsNoTracking()
                .Where(entry => entry.Action == AuditLogEntry.Insert && entry.RecordId != null && unnamedIds.Contains(entry.RecordId.Value)
                    && unnamedTables.Contains(entry.TableName))
                .Select(entry => new { entry.TableName, entry.RecordId, entry.NewData })
                .ToListAsync(cancellationToken))
            .GroupBy(entry => (entry.TableName, entry.RecordId!.Value))
            .ToDictionary(group => group.Key, group => Parse(group.First().NewData));

        var wanted = new Dictionary<string, HashSet<int>>();
        void Want(string kind, long id) => (wanted.TryGetValue(kind, out var ids) ? ids : wanted[kind] = []).Add((int)id);
        var contexts = new List<Dictionary<string, string?>>();
        foreach (var (row, before, after) in parsed)
        {
            var context = row.RecordId is long recordKey && births.TryGetValue((row.TableName, recordKey), out var birth)
                ? new Dictionary<string, string?>(birth) : [];
            foreach (var (field, value) in before.Concat(after).Where(pair => pair.Value is not null))
            {
                context[field] = value;
            }

            contexts.Add(context);
            foreach (var (field, value) in context.Concat(before))
            {
                if (ReferenceKind(row.TableName, field) is { } kind && int.TryParse(value, out var id))
                {
                    Want(kind, id);
                }
            }

            if (TableKind(row.TableName) is { } own && row.RecordId is long self)
            {
                Want(own, self);
            }
        }

        var references = await ResolveAsync(wanted, cancellationToken);
        var items = parsed.Select((entry, index) => new AuditItem(entry.Row.Id, entry.Row.ChangedAt, entry.Row.TableName,
                Labels.GetValueOrDefault(entry.Row.TableName, entry.Row.TableName), entry.Row.RecordId,
                Describe(entry.Row, contexts[index], references), Summarize(entry.Row, entry.Before, entry.After), entry.Row.Action, entry.Row.UserId,
                entry.Row.UserId is int id ? names.GetValueOrDefault(id, $"Usuario {id}") : "Página pública o sistema",
                Summarize(entry.Row, entry.Before, entry.After) is null ? Changes(entry.Row, entry.Before, entry.After, references) : []))
            .ToList();
        return items;
    }

    private static bool HasName(Dictionary<string, string?> data) => AuditFormat.NameFields.Any(field => data.GetValueOrDefault(field) is { Length: > 0 });

    /// <summary>Tablas cuyo registro se nombra directamente (su nombre actual), aunque el cambio no traiga el nombre.</summary>
    private static string? TableKind(string table) => table switch
    {
        "users" => "user", "animals" => "animal", "products" => "product", "customers" => "customer", "suppliers" => "supplier",
        "supplies" => "supply", "veterinarians" => "veterinarian", "cheese_batches" => "cheese_batch", "cheese_purchases" => "cheese_purchase",
        "milk_lots" => "milk_lot", "milk_purchases" => "milk_purchase", "slaughter_runs" => "slaughter_run", "web_orders" => "web_order",
        "roles" => "role", "breeds" => "breed", "animal_lots" => "lot", "species" => "species", "customer_types" => "customer_type",
        "product_types" => "product_type", "supply_types" => "supply_type", "vet_visits" => "vet_visit", "cheese_batch_outputs" => "cheese_batch_output",
        "kid_slaughters" => "kid_slaughter",
        _ => null,
    };

    /// <summary>Movimientos de la cuenta (entrar, equivocarse de contraseña) en una frase, sin tabla de campos.</summary>
    private static string? Summarize(AuditLogEntry entry, Dictionary<string, string?> before, Dictionary<string, string?> after)
    {
        if (entry.TableName != "users" || entry.Action != AuditLogEntry.Update)
        {
            return null;
        }

        var fields = after.Keys.Union(before.Keys).Where(field => !Noise.Contains(field)).ToHashSet();
        if (fields.Count == 0 || !fields.IsSubsetOf(["last_login_at", "failed_logins", "locked_until"]))
        {
            return null;
        }

        if (after.GetValueOrDefault("locked_until") is { } locked)
        {
            return $"Se bloqueó la cuenta por intentos fallidos hasta {AuditFormat.Value("locked_until", locked, null)}";
        }

        if (fields.Contains("last_login_at") && after.GetValueOrDefault("last_login_at") is not null)
        {
            return "Entró al sistema";
        }

        return int.TryParse(after.GetValueOrDefault("failed_logins"), out var failed) && failed > 0
            ? $"Escribió mal su contraseña (intento {failed} de 5)"
            : "Se reiniciaron sus intentos de acceso";
    }

    /// <summary>Qué registro apunta un campo (*_id) para mostrar su nombre en lugar del número.</summary>
    private static string? ReferenceKind(string table, string field) => field switch
    {
        "parent_id" when table == "web_orders" => "web_order",
        "animal_id" or "dam_id" or "sire_id" => "animal",
        "product_id" or "customer_id" or "species_id" or "breed_id" or "lot_id" or "supplier_id" or "supply_id" or "veterinarian_id"
            or "cheese_batch_id" or "cheese_batch_output_id" or "cheese_purchase_id" or "milk_lot_id" or "milk_purchase_id" or "slaughter_run_id"
            or "kid_slaughter_id" or "web_order_id" or "role_id" or "user_id" or "customer_type_id" or "product_type_id" or "supply_type_id"
            or "vet_visit_id" => field[..^3],
        _ => null,
    };

    /// <summary>Nombre de cada registro referido, por tipo. Incluye los dados de baja: la bitácora habla del pasado.</summary>
    private async Task<Dictionary<string, Dictionary<int, string>>> ResolveAsync(Dictionary<string, HashSet<int>> wanted, CancellationToken token)
    {
        var result = new Dictionary<string, Dictionary<int, string>>();
        foreach (var (kind, set) in wanted)
        {
            var ids = set.ToList();
            result[kind] = kind switch
            {
                "product" => await db.Products.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Name, token),
                "animal" => await db.Animals.IgnoreQueryFilters().Where(x => ids.Contains(x.Id))
                    .ToDictionaryAsync(x => x.Id, x => x.Name == null ? x.VisualTag : x.VisualTag + " · " + x.Name, token),
                "customer" => await db.Customers.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.LegalName, token),
                "species" => await db.Species.IgnoreQueryFilters().Where(x => ids.Contains((int)x.Id)).ToDictionaryAsync(x => (int)x.Id, x => x.Name, token),
                "breed" => await db.Breeds.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Name, token),
                "lot" => await db.AnimalLots.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Code, token),
                "supplier" => await db.Suppliers.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.CompanyName, token),
                "supply" => await db.Supplies.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.CommercialName, token),
                "veterinarian" => await db.Veterinarians.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.FullName, token),
                "cheese_batch" => await db.CheeseBatches.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => "Tanda " + x.Code, token),
                "cheese_batch_output" => await (
                        from output in db.CheeseBatchOutputs.IgnoreQueryFilters()
                        join batch in db.CheeseBatches.IgnoreQueryFilters() on output.CheeseBatchId equals batch.Id
                        join product in db.Products.IgnoreQueryFilters() on output.ProductId equals product.Id
                        where ids.Contains(output.Id)
                        select new { output.Id, Text = product.Name + " de la tanda " + batch.Code })
                    .ToDictionaryAsync(x => x.Id, x => x.Text, token),
                "cheese_purchase" => await db.CheesePurchases.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => "Compra " + x.Code, token),
                "milk_lot" => await db.MilkLots.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => "Ordeña " + x.Code, token),
                "milk_purchase" => await db.MilkPurchases.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => "Compra " + x.Code, token),
                "slaughter_run" => (await db.SlaughterRuns.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).Select(x => new { x.Id, x.RunDate }).ToListAsync(token))
                    .ToDictionary(x => x.Id, x => "Matanza del " + AuditFormat.Day(x.RunDate)),
                "kid_slaughter" => await (
                        from kid in db.KidSlaughters.IgnoreQueryFilters()
                        join animal in db.Animals.IgnoreQueryFilters() on kid.AnimalId equals animal.Id
                        where ids.Contains(kid.Id)
                        select new { kid.Id, Text = "Canal de " + animal.VisualTag })
                    .ToDictionaryAsync(x => x.Id, x => x.Text, token),
                "web_order" => await db.WebOrders.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => "Pedido " + x.Folio, token),
                "role" => await db.Roles.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Name, token),
                "user" => await db.Users.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.FullName, token),
                "customer_type" => await db.CustomerTypes.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Name, token),
                "product_type" => await db.ProductTypes.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Name, token),
                "supply_type" => await db.SupplyTypes.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).ToDictionaryAsync(x => x.Id, x => x.Name, token),
                "vet_visit" => (await db.VetVisits.IgnoreQueryFilters().Where(x => ids.Contains(x.Id)).Select(x => new { x.Id, x.VisitDate }).ToListAsync(token))
                    .ToDictionary(x => x.Id, x => "Visita del " + AuditFormat.Day(x.VisitDate)),
                _ => [],
            };
        }

        return result;
    }

    private static string? Reference(string table, string field, string? raw, Dictionary<string, Dictionary<int, string>> references)
    {
        if (raw is null || !int.TryParse(raw, out var id))
        {
            return null;
        }

        if (field == "order_id")
        {
            return $"Venta #{id}";
        }

        return ReferenceKind(table, field) is { } kind && references.TryGetValue(kind, out var map) && map.TryGetValue(id, out var name) ? name : null;
    }

    /// <summary>Título del cambio: el nombre del registro o, si no tiene, sus dos referencias principales.</summary>
    private static string? Describe(AuditLogEntry entry, Dictionary<string, string?> data, Dictionary<string, Dictionary<int, string>> references)
    {
        string? Read(string field) => data.GetValueOrDefault(field);

        if (entry.TableName == "animals" && Read("visual_tag") is { } tag)
        {
            return Read("name") is { Length: > 0 } animalName ? $"{tag} · {animalName}" : tag;
        }

        if (entry.TableName == "web_orders" && Read("folio") is { } folio)
        {
            return Read("customer_name") is { Length: > 0 } customer ? $"Pedido {folio} · {customer}" : $"Pedido {folio}";
        }

        foreach (var field in AuditFormat.NameFields)
        {
            if (Read(field) is { Length: > 0 } name)
            {
                return name;
            }
        }

        if (TableKind(entry.TableName) is { } kind && entry.RecordId is long record && references.TryGetValue(kind, out var map)
            && map.TryGetValue((int)record, out var own))
        {
            return own;
        }

        if (entry.TableName == "orders" && entry.RecordId is long sale)
        {
            var customer = AuditFormat.Value("customer_id", Read("customer_id"), Reference(entry.TableName, "customer_id", Read("customer_id"), references));
            return customer is null ? $"Venta #{sale}" : $"Venta #{sale} · {customer}";
        }

        var parts = AuditFormat.DescribingReferences
            .Select(field => AuditFormat.Value(field, Read(field), Reference(entry.TableName, field, Read(field), references)))
            .OfType<string>()
            .Take(2)
            .ToList();
        return parts.Count == 0 ? null : string.Join(" · ", parts);
    }

    private static List<AuditChange> Changes(AuditLogEntry entry, Dictionary<string, string?> before, Dictionary<string, string?> after,
        Dictionary<string, Dictionary<int, string>> references)
    {
        string? Shown(string field, string? raw) => AuditFormat.Value(field, raw, Reference(entry.TableName, field, raw, references));

        return before.Keys.Union(after.Keys)
            .Where(field => !Noise.Contains(field) && !AuditFormat.Hidden.Contains(field))
            .Select(field => new AuditChange(field, AuditFormat.Label(field), Shown(field, before.GetValueOrDefault(field)), Shown(field, after.GetValueOrDefault(field))))
            // En altas y bajas se omiten los campos vacíos.
            .Where(change => entry.Action == AuditLogEntry.Update || entry.Action == AuditLogEntry.Restore || change.Before is not null || change.After is not null)
            .OrderBy(change => AuditFormat.Rank(change.Field))
            .ThenBy(change => change.Label, StringComparer.Create(System.Globalization.CultureInfo.GetCultureInfo("es-MX"), true))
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
