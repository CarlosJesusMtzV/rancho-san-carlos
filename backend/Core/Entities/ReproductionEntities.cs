namespace TecNM.Api.Core.Entities;

/// <summary>Parto. El padre es opcional: en agostadero no siempre se sabe qué semental cargó a la vaca.</summary>
public sealed class BirthEvent : AuditableEntity
{
    public int Id { get; set; }
    public int DamId { get; set; }
    public int? SireId { get; set; }
    public DateOnly BirthDate { get; set; }
    public short OffspringCount { get; set; }
    public short StillbornCount { get; set; }
    public string? Complications { get; set; }

    public Animal Dam { get; set; } = null!;
    public Animal? Sire { get; set; }
    public List<Animal> Offspring { get; set; } = [];
}
