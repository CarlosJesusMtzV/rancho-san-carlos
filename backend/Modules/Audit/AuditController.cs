using Microsoft.AspNetCore.Mvc;
using TecNM.Api.Core.Security;

namespace TecNM.Api.Modules.Audit;

/// <summary>Bitácora de cambios (solo lectura). La llenan los triggers de la base; la consulta el dueño.</summary>
[ApiController]
[Route("api/audit")]
[RequirePermission(Permissions.UsersManage)]
public sealed class AuditController(AuditService audit) : ControllerBase
{
    /// <summary>
    /// Cambios del más reciente al más viejo, de 20 en 20. Filtros opcionales: tabla, acción (insert, update, delete o restore),
    /// usuario, registro y rango de fechas (from/to, AAAA-MM-DD, hora del rancho). Las entradas al sistema (último acceso)
    /// solo aparecen con logins=true.
    /// </summary>
    [HttpGet]
    public Task<AuditPage> List([FromQuery] string? table, [FromQuery] string? action, [FromQuery] int? userId, [FromQuery] long? recordId,
        [FromQuery] DateOnly? from, [FromQuery] DateOnly? to, [FromQuery] bool logins = false, [FromQuery] int page = 1,
        CancellationToken cancellationToken = default) =>
        audit.ListAsync(table, action, userId, recordId, from, to, logins, page, cancellationToken);

    /// <summary>Los cambios con los mismos filtros en Excel (.xlsx), como máximo los 10,000 más recientes.</summary>
    [HttpGet("export")]
    public async Task<FileContentResult> Export([FromQuery] string? table, [FromQuery] string? action, [FromQuery] int? userId, [FromQuery] long? recordId,
        [FromQuery] DateOnly? from, [FromQuery] DateOnly? to, [FromQuery] bool logins = false, CancellationToken cancellationToken = default)
    {
        var (file, name) = await audit.ExportAsync(table, action, userId, recordId, from, to, logins, cancellationToken);
        return File(file, TecNM.Api.Modules.Sales.SalesExportService.ExcelType, name);
    }
}
