using Microsoft.AspNetCore.Mvc;
using TecNM.Api.Core.Security;

namespace TecNM.Api.Modules.Reproduction;

[ApiController]
[Route("api/reproduction")]
public sealed class ReproductionController(ReproductionService reproduction) : ControllerBase
{
    [RequirePermission(Permissions.ReproRead)]
    [HttpGet("births")]
    public Task<IReadOnlyList<BirthItem>> ListBirths([FromQuery] int? damId, [FromQuery] DateOnly? from, [FromQuery] DateOnly? to,
        [FromQuery] string? q, [FromQuery] short? speciesId, [FromQuery] int? breedId, CancellationToken cancellationToken) =>
        reproduction.ListBirthsAsync(damId, from, to, cancellationToken, q, speciesId, breedId);

    [RequirePermission(Permissions.ReproWrite)]
    [HttpPost("births")]
    public async Task<ActionResult<BirthItem>> CreateBirth(CreateBirthRequest request, CancellationToken cancellationToken) =>
        StatusCode(StatusCodes.Status201Created, await reproduction.CreateBirthAsync(request, cancellationToken));
}
