using Microsoft.AspNetCore.Mvc;

namespace TecNM.Api.Modules.Dashboard;

/// <summary>Tablero del dueño. Cualquier usuario con sesión entra; cada sección se llena según sus permisos.</summary>
[ApiController]
[Route("api/dashboard")]
public sealed class DashboardController(DashboardService dashboard) : ControllerBase
{
    [HttpGet]
    public Task<DashboardSummary> Get(CancellationToken cancellationToken) => dashboard.GetSummaryAsync(cancellationToken);

    /// <summary>
    /// group: day, week, month o year. from/to: rango de fechas (opcional; sin él, los últimos 30 días, 12 semanas, 12 meses o 5 años).
    /// only: births, milking, milkPurchases, batches, sold o cheese (las tres de quesería), separadas por coma (opcional).
    /// </summary>
    [HttpGet("charts")]
    public Task<DashboardCharts> Charts([FromQuery] string? group, [FromQuery] string? only, [FromQuery] DateOnly? from, [FromQuery] DateOnly? to,
        CancellationToken cancellationToken) =>
        dashboard.GetChartsAsync(group, only, from, to, cancellationToken);
}
