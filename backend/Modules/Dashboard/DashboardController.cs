using Microsoft.AspNetCore.Mvc;

namespace TecNM.Api.Modules.Dashboard;

/// <summary>Tablero del dueño. Cualquier usuario con sesión entra; cada sección se llena según sus permisos.</summary>
[ApiController]
[Route("api/dashboard")]
public sealed class DashboardController(DashboardService dashboard) : ControllerBase
{
    [HttpGet]
    public Task<DashboardSummary> Get(CancellationToken cancellationToken) => dashboard.GetSummaryAsync(cancellationToken);

    /// <summary>group: day (30 días), week (12 semanas) o month (12 meses).</summary>
    [HttpGet("charts")]
    public Task<DashboardCharts> Charts([FromQuery] string? group, CancellationToken cancellationToken) =>
        dashboard.GetChartsAsync(group, cancellationToken);
}
