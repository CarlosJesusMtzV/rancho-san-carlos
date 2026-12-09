namespace TecNM.Api.Core.Entities;

/// <summary>Pase de lista del ganado bovino: el día que se le echó alimento, qué se le echó y quiénes vinieron.</summary>
public sealed class AttendanceCheck : AuditableEntity
{
    public int Id { get; set; }
    public DateOnly CheckDate { get; set; }
    public string? Feed { get; set; }
    public string? Notes { get; set; }

    public List<AttendanceEntry> Entries { get; set; } = [];
}

/// <summary>Si un bovino vino o faltó en un pase de lista. SpeciesId siempre es 1 (bovino).</summary>
public sealed class AttendanceEntry : AuditableEntity
{
    public int Id { get; set; }
    public int AttendanceCheckId { get; set; }
    public int AnimalId { get; set; }
    public short SpeciesId { get; set; } = Species.CattleId;
    public bool Present { get; set; }

    public AttendanceCheck AttendanceCheck { get; set; } = null!;
    public Animal Animal { get; set; } = null!;
}
