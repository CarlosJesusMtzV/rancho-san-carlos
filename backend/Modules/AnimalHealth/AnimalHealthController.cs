using Microsoft.AspNetCore.Mvc;
using TecNM.Api.Core.Security;

namespace TecNM.Api.Modules.AnimalHealth;

[ApiController]
[Route("api/animal-health")]
public sealed class AnimalHealthController(AnimalHealthService health) : ControllerBase
{
    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("catalog")]
    public Task<HealthCatalog> GetCatalog(CancellationToken cancellationToken) =>
        health.GetCatalogAsync(cancellationToken);

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPost("medications")]
    public async Task<ActionResult<MedicationItem>> CreateMedication(MedicationInput input, CancellationToken cancellationToken) =>
        StatusCode(StatusCodes.Status201Created, await health.CreateMedicationAsync(input, cancellationToken));

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPut("medications/{id:int}")]
    public Task<MedicationItem> UpdateMedication(int id, MedicationInput input, CancellationToken cancellationToken) =>
        health.UpdateMedicationAsync(id, input, cancellationToken);

    /// <summary>Movimientos del almacén de medicamentos (envases), del más reciente al más antiguo.</summary>
    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("storage-movements")]
    public Task<IReadOnlyList<SupplyMovementItem>> ListMovements([FromQuery] int? medicationId, CancellationToken cancellationToken) =>
        health.ListMovementsAsync(medicationId, cancellationToken);

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPost("medications/{id:int}/movements")]
    public async Task<ActionResult<SupplyMovementItem>> CreateMovement(int id, SupplyMovementInput input, CancellationToken cancellationToken) =>
        StatusCode(StatusCodes.Status201Created, await health.CreateMovementAsync(id, input, cancellationToken));

    [RequirePermission(Permissions.HealthDelete)]
    [HttpDelete("storage-movements/{id:int}")]
    public async Task<IActionResult> DeleteMovement(int id, CancellationToken cancellationToken)
    {
        await health.DeleteMovementAsync(id, cancellationToken);
        return NoContent();
    }

    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("veterinarians")]
    public Task<IReadOnlyList<VeterinarianItem>> ListVeterinarians([FromQuery] bool all, CancellationToken cancellationToken) =>
        health.ListVeterinariansAsync(all, cancellationToken);

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPost("veterinarians")]
    public async Task<ActionResult<VeterinarianItem>> CreateVeterinarian(VeterinarianInput input, CancellationToken cancellationToken) =>
        StatusCode(StatusCodes.Status201Created, await health.CreateVeterinarianAsync(input, cancellationToken));

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPut("veterinarians/{id:int}")]
    public Task<VeterinarianItem> UpdateVeterinarian(int id, VeterinarianInput input, CancellationToken cancellationToken) =>
        health.UpdateVeterinarianAsync(id, input, cancellationToken);

    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("visits")]
    public Task<IReadOnlyList<VetVisitSummary>> ListVisits([FromQuery] DateOnly? from, [FromQuery] DateOnly? to, CancellationToken cancellationToken) =>
        health.ListVisitsAsync(from, to, cancellationToken);

    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("visits/{id:int}", Name = nameof(GetVisit))]
    public Task<VetVisitDetail> GetVisit(int id, CancellationToken cancellationToken) =>
        health.GetVisitAsync(id, cancellationToken);

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPost("visits")]
    public async Task<ActionResult<VetVisitDetail>> CreateVisit(VetVisitInput input, CancellationToken cancellationToken)
    {
        var visit = await health.CreateVisitAsync(input, cancellationToken);
        return CreatedAtRoute(nameof(GetVisit), new { id = visit.Id }, visit);
    }

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPut("visits/{id:int}")]
    public Task<VetVisitDetail> UpdateVisit(int id, VetVisitInput input, CancellationToken cancellationToken) =>
        health.UpdateVisitAsync(id, input, cancellationToken);

    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("events")]
    public Task<HealthEventPage> ListEvents([FromQuery] HealthEventQuery query, CancellationToken cancellationToken) =>
        health.ListEventsAsync(query, cancellationToken);

    [RequirePermission(Permissions.HealthWrite)]
    [HttpPost("events")]
    public async Task<ActionResult<CreatedEvents>> CreateEvents(CreateEventsRequest request, CancellationToken cancellationToken) =>
        StatusCode(StatusCodes.Status201Created, await health.CreateEventsAsync(request, cancellationToken));

    [RequirePermission(Permissions.HealthDelete)]
    [HttpDelete("events/{id:int}")]
    public async Task<IActionResult> DeleteEvent(int id, CancellationToken cancellationToken)
    {
        await health.DeleteEventAsync(id, cancellationToken);
        return NoContent();
    }

    [RequirePermission(Permissions.HealthRead)]
    [HttpGet("withdrawals")]
    public Task<IReadOnlyList<ActiveWithdrawalItem>> ListWithdrawals(CancellationToken cancellationToken) =>
        health.ListWithdrawalsAsync(cancellationToken);
}
