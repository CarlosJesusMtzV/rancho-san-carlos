namespace TecNM.Api.Core.Entities;

/// <summary>Cabrito macho que va hacia la venta en pie: 40 días de edad u 8 kg (vista v_kid_sale_candidates).</summary>
public sealed class KidSaleCandidate
{
    public int AnimalId { get; set; }
    public string VisualTag { get; set; } = string.Empty;
    public string? Name { get; set; }
    public int BreedId { get; set; }
    public int? LotId { get; set; }
    public int? DamId { get; set; }
    public DateOnly BirthDate { get; set; }
    public int AgeDays { get; set; }
    public decimal? LastWeightKg { get; set; }
    public DateOnly? LastWeighedOn { get; set; }
    public DateOnly? MeatAllowedFrom { get; set; }
    public bool ReachedSaleTarget { get; set; }
}
