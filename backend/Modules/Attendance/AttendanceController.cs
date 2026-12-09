using Microsoft.AspNetCore.Mvc;
using TecNM.Api.Core.Security;

namespace TecNM.Api.Modules.Attendance;

/// <summary>Asistencia del ganado bovino: pases de lista al echarle alimento.</summary>
[ApiController]
[Route("api/herd")]
public sealed class AttendanceController(AttendanceService attendance) : ControllerBase
{
    /// <summary>Pases de lista del más reciente al más viejo, de 20 en 20, con cuántos vinieron y cuántos faltaron.</summary>
    [RequirePermission(Permissions.HerdRead)]
    [HttpGet("attendance")]
    public Task<AttendancePage> List([FromQuery] int page = 1, CancellationToken cancellationToken = default) =>
        attendance.ListAsync(page, cancellationToken);

    /// <summary>Bovinos activos que faltaron en su último pase de lista, con cuántas veces seguidas.</summary>
    [RequirePermission(Permissions.HerdRead)]
    [HttpGet("attendance/missing")]
    public Task<IReadOnlyList<MissingAnimal>> Missing(CancellationToken cancellationToken) =>
        attendance.MissingAsync(cancellationToken);

    [RequirePermission(Permissions.HerdRead)]
    [HttpGet("attendance/{id:int}", Name = nameof(GetAttendance))]
    public Task<AttendanceDetail> GetAttendance(int id, CancellationToken cancellationToken) =>
        attendance.GetAsync(id, cancellationToken);

    [RequirePermission(Permissions.HerdWrite)]
    [HttpPost("attendance")]
    public async Task<ActionResult<AttendanceDetail>> Create(SaveAttendanceRequest request, CancellationToken cancellationToken)
    {
        var check = await attendance.CreateAsync(request, cancellationToken);
        return CreatedAtRoute(nameof(GetAttendance), new { id = check.Id }, check);
    }

    [RequirePermission(Permissions.HerdWrite)]
    [HttpPut("attendance/{id:int}")]
    public Task<AttendanceDetail> Update(int id, SaveAttendanceRequest request, CancellationToken cancellationToken) =>
        attendance.UpdateAsync(id, request, cancellationToken);

    [RequirePermission(Permissions.HerdDelete)]
    [HttpDelete("attendance/{id:int}")]
    public async Task<IActionResult> Delete(int id, CancellationToken cancellationToken)
    {
        await attendance.DeleteAsync(id, cancellationToken);
        return NoContent();
    }

    /// <summary>Los últimos 12 pases de lista de un animal (vino o faltó).</summary>
    [RequirePermission(Permissions.HerdRead)]
    [HttpGet("animals/{id:int}/attendance")]
    public Task<IReadOnlyList<AnimalAttendanceItem>> ForAnimal(int id, CancellationToken cancellationToken) =>
        attendance.ForAnimalAsync(id, cancellationToken);
}
